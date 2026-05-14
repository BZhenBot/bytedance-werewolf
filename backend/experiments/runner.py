"""实验运行器 — 批量运行 50 局狼人杀对局"""

import json
import os
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from game.engine import GameEngine
from game.models import Role, Faction, GamePhase, assign_roles, PLAYER_IDS, ROLE_FACTION
from agents.heuristic_agent import HeuristicAgent
from agents.llm_agent import LLMAgent
from llm.client import MockLLMClient
from memory.store import MemoryStore


@dataclass
class ExperimentConfig:
    num_games: int = 50
    seed: int = 42
    output_dir: str = ""
    cold_start_games: int = 10  # 前 N 局为 cold start


@dataclass
class GameResult:
    game_id: str
    game_index: int
    winner: Optional[str]
    rounds: int
    memory_enabled: bool
    cold_start: bool
    roles: dict
    eliminated_count: int
    error: Optional[str] = None


@dataclass
class ExperimentSummary:
    experiment_id: str
    config: dict
    started_at: str
    finished_at: str = ""
    total_games: int = 0
    completed: int = 0
    failed: int = 0
    games: list[dict] = field(default_factory=list)
    aggregate: dict = field(default_factory=dict)


def _derive_seed(base_seed: int, game_index: int) -> int:
    """从基础 seed 和局号派生出每局的独立 seed"""
    return base_seed * 1000 + game_index


def _build_agents(
    roles: dict[str, Role],
    seed: int,
    agent_type: str = "heuristic",
) -> dict[str, HeuristicAgent]:
    """为 6 个固定玩家创建 Agent 实例

    Args:
        roles: {player_id: Role} 映射
        seed: 随机种子
        agent_type: "heuristic"（规则驱动）, "llm_mock"（LLM + Mock 客户端）, "llm"（真实 LLM API）
    """
    agents = {}
    for pid in PLAYER_IDS:
        role = roles[pid]

        if agent_type in ("llm_mock", "llm"):
            if agent_type == "llm":
                from llm.openai_client import OpenAIClient
                llm_client = OpenAIClient()
            else:
                from llm.client import MockLLMClient
                llm_client = MockLLMClient(seed=seed)
            agent = LLMAgent(pid, role, llm_client, seed=seed)
        else:
            agent = HeuristicAgent(pid, role, seed=seed)

        agent.set_known_info("role", role.value)
        agent.set_known_info("faction", ROLE_FACTION[role].value)
        agents[pid] = agent

    for pid, agent in agents.items():
        if agent.role == Role.WEREWOLF:
            teammates = [p for p in PLAYER_IDS if roles[p] == Role.WEREWOLF and p != pid]
            agent.set_known_info("wolf_teammates", teammates)

    return agents


def _run_one_game(
    engine: GameEngine,
    agents: dict[str, any],
    roles: dict[str, Role],
    rng: random.Random,
    event_callback=None,
) -> None:
    """运行一局完整游戏（Agent 驱动引擎）

    Args:
        event_callback: 可选，每产生关键事件时调用 callback(game_id, event_dict)
    """
    game_id = engine.state.game_id
    role_map = {pid: r.value for pid, r in roles.items()}

    def _emit(etype: str, data: dict, visibility: str = "public") -> None:
        if event_callback:
            event_callback(game_id, {
                "event_type": etype,
                "round": engine.state.round,
                "phase": engine.state.phase.value,
                "data": data,
                "visibility": visibility,
            })

    def _emit_belief(agent) -> None:
        """发射 Agent 信念状态更新事件"""
        if event_callback:
            b = agent.belief

            # 从 suspicion 推导角色预测
            role_predictions = {}
            for pid, score in b.suspicion.items():
                if score > 0.5:
                    role_predictions[pid] = "werewolf"
                elif score > 0.3:
                    role_predictions[pid] = "suspicious"
            for pid, score in b.trust.items():
                if score > 0.7:
                    role_predictions.setdefault(pid, "good")

            event_callback(game_id, {
                "type": "belief_update",
                "game_id": game_id,
                "agent_id": agent.agent_id,
                "role": agent.role.value,
                "known_info": {
                    "role": agent.role.value,
                    "faction": agent._known_info.get("faction", ""),
                    "wolf_teammates": agent._known_info.get("wolf_teammates", []),
                },
                "suspicion": dict(b.suspicion),
                "trust": dict(b.trust),
                "role_predictions": role_predictions,
                "public_claims": dict(b.public_claims),
                "checked_players": dict(b.checked_players),
                "observed_votes": list(b.observed_votes[-10:]),
                "night_deaths": list(b.night_deaths),
                "round": b.round,
            })

    engine.setup(roles=roles)
    engine.start_night()
    engine.state.add_event("game_start", {"player_count": 6})
    _emit("phase_change", {"phase": "night_wolf"})

    max_rounds = 50
    while engine.state.phase != GamePhase.GAME_OVER and max_rounds > 0:
        phase = engine.state.phase

        if phase == GamePhase.NIGHT_WOLF:
            alive_wolves = engine.state.get_alive_wolves()
            if alive_wolves:
                for wolf in alive_wolves:
                    agent = agents[wolf.player_id]
                    agent.update_belief(engine.state)
                    _emit_belief(agent)
                    target = agent.choose_kill_target(engine.state)
                    if target:
                        try:
                            engine.wolf_kill(target, wolf_id=wolf.player_id)
                            _emit("wolf_kill", {"wolf_id": wolf.player_id, "target": target, "role": role_map.get(wolf.player_id)}, visibility="private")
                        except ValueError:
                            pass
            engine.advance_to_seer()
            _emit("phase_change", {"phase": "night_seer"})

        elif phase == GamePhase.NIGHT_SEER:
            seers = [p for p in engine.state.get_alive_players() if p.role == Role.SEER]
            if seers:
                seer = seers[0]
                agent = agents[seer.player_id]
                agent.update_belief(engine.state)
                _emit_belief(agent)
                target = agent.choose_seer_check(engine.state)
                if target:
                    try:
                        engine.seer_check(target)
                        checked = engine.state.seer_check
                        if checked:
                            agent.belief.checked_players[checked["target"]] = checked["faction"]
                            agent.set_known_info("checked_players", dict(agent.belief.checked_players))
                            _emit("seer_check", {"seer_id": seer.player_id, "target": target, "faction": checked["faction"], "role": "seer"}, visibility="private")
                    except ValueError:
                        pass
            engine.advance_to_witch()
            _emit("phase_change", {"phase": "night_witch"})

        elif phase == GamePhase.NIGHT_WITCH:
            witches = [p for p in engine.state.get_alive_players() if p.role == Role.WITCH]
            if witches:
                witch = witches[0]
                agent = agents[witch.player_id]
                agent.update_belief(engine.state)
                _emit_belief(agent)
                use_a = agent.choose_antidote(engine.state)
                poison = agent.choose_poison_target(engine.state)
                try:
                    engine.witch_act(use_antidote=use_a, poison_target=poison)
                    _emit("witch_act", {
                        "witch_id": witch.player_id,
                        "antidote": use_a,
                        "poison_target": poison,
                        "saved": engine.state.night_kill_target if use_a else None,
                        "role": "witch",
                    }, visibility="private")
                except ValueError:
                    engine.witch_act(use_antidote=False, poison_target=None)
            else:
                engine.witch_act(use_antidote=False, poison_target=None)
            engine.resolve_night()
            # 通知夜间死者
            for elim in engine.state.eliminated_players:
                if elim.get("round") == engine.state.round and elim.get("phase") == "night":
                    _emit("player_eliminated", elim)
            if engine.state.phase != GamePhase.GAME_OVER:
                engine.start_day()
                _emit("phase_change", {"phase": "day_speech"})

        elif phase == GamePhase.DAY_SPEECH:
            while engine.get_current_speaker() is not None:
                speaker = engine.get_current_speaker()
                agent = agents[speaker]
                agent.update_belief(engine.state)
                _emit_belief(agent)
                speech = agent.choose_speech(engine.state)
                engine.state.add_event("speech", {
                    "player_id": speaker,
                    "content": speech,
                })
                _emit("speech", {"player_id": speaker, "content": speech, "role": role_map.get(speaker)})
                engine.advance_speaker()
                if engine.state.phase == GamePhase.DAY_VOTE:
                    _emit("phase_change", {"phase": "day_vote"})
                    break

        elif phase == GamePhase.DAY_VOTE:
            alive_ids = engine.state.get_alive_player_ids()
            for voter_id in alive_ids:
                agent = agents[voter_id]
                agent.update_belief(engine.state)
                _emit_belief(agent)
                vote = agent.choose_vote(engine.state)
                vote = agent.validate_vote_target(engine.state, vote)
                try:
                    engine.submit_vote(voter_id, vote)
                    _emit("vote", {"voter_id": voter_id, "target": vote, "role": role_map.get(voter_id)})
                except ValueError:
                    fallback = agent._fallback_vote(engine.state)
                    try:
                        engine.submit_vote(voter_id, fallback)
                        _emit("vote", {"voter_id": voter_id, "target": fallback, "role": role_map.get(voter_id)})
                    except ValueError:
                        pass
            if engine.all_votes_submitted():
                engine.tally_votes()
                # 通知投票结果和白天放逐者
                _emit("vote_tally", {
                    "tally": engine.state.events[-1].data if engine.state.events else {},
                })
                for elim in engine.state.eliminated_players:
                    if elim.get("round") == engine.state.round and elim.get("phase") == "day_vote":
                        _emit("player_eliminated", elim)
                if engine.state.phase == GamePhase.GAME_OVER:
                    _emit("game_over", {"winner": engine.state.winner})
                else:
                    _emit("phase_change", {"phase": "night_wolf"})

        max_rounds -= 1


def _save_game(state_dict: dict, game_id: str, output_dir: Path) -> str:
    """保存单局 JSON 到 outputs/games/"""
    games_dir = output_dir / "games"
    games_dir.mkdir(parents=True, exist_ok=True)
    filepath = games_dir / f"{game_id}.json"
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(state_dict, f, ensure_ascii=False, indent=2)
    return str(filepath)


def _save_summary(summary: ExperimentSummary, output_dir: Path) -> str:
    """保存实验元数据到 outputs/experiment_summary.json"""
    output_dir.mkdir(parents=True, exist_ok=True)
    filepath = output_dir / "experiment_summary.json"
    data = {
        "experiment_id": summary.experiment_id,
        "config": summary.config,
        "started_at": summary.started_at,
        "finished_at": summary.finished_at,
        "total_games": summary.total_games,
        "completed": summary.completed,
        "failed": summary.failed,
        "games": summary.games,
        "aggregate": summary.aggregate,
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return str(filepath)


def _compute_aggregate(games: list[dict]) -> dict:
    """计算汇总统计"""
    completed_games = [g for g in games if g.get("error") is None]
    if not completed_games:
        return {"good_wins": 0, "wolf_wins": 0, "avg_rounds": 0, "total_completed": 0}

    good_wins = sum(1 for g in completed_games if g["winner"] == "good")
    wolf_wins = sum(1 for g in completed_games if g["winner"] == "wolf")
    avg_rounds = sum(g["rounds"] for g in completed_games) / len(completed_games)

    return {
        "good_wins": good_wins,
        "wolf_wins": wolf_wins,
        "good_win_rate": round(good_wins / len(completed_games), 4) if completed_games else 0,
        "wolf_win_rate": round(wolf_wins / len(completed_games), 4) if completed_games else 0,
        "avg_rounds": round(avg_rounds, 2),
        "total_completed": len(completed_games),
    }


def run_experiment(
    num_games: int = 50,
    seed: int = 42,
    output_dir: str = None,
    cold_start_games: int = 10,
    agent_type: str = "heuristic",
    use_chroma: bool = False,
    event_callback=None,
    progress_callback=None,
    stop_check=None,
) -> ExperimentSummary:
    """批量运行狼人杀对局实验

    Args:
        num_games: 运行局数
        seed: 基础随机种子
        output_dir: 输出目录，默认为仓库根目录下的 outputs/
        cold_start_games: 前 N 局为 cold start（不启用记忆）
        agent_type: Agent 类型 — "heuristic"（规则）或 "llm_mock"（Mock LLM）或 "llm"（真实 LLM API，需配置环境变量）
        use_chroma: 是否启用 Chroma 向量索引（默认 False，因嵌入模型下载慢）
        event_callback: 可选，每局内关键事件回调 callback(game_id, event_dict)
        progress_callback: 可选，每局完成后回调 callback(game_result_dict)

    Returns:
        ExperimentSummary 包含所有局的汇总信息
    """
    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "outputs",
        )
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # 初始化记忆系统
    memory_store = MemoryStore(
        output_dir=str(output_path / "memory"),
        use_chroma=use_chroma,
    )

    experiment_id = f"exp_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    started_at = datetime.now(timezone.utc).isoformat()

    config = {
        "num_games": num_games,
        "seed": seed,
        "output_dir": str(output_path),
        "cold_start_games": cold_start_games,
    }

    summary = ExperimentSummary(
        experiment_id=experiment_id,
        config=config,
        started_at=started_at,
        total_games=num_games,
    )

    base_rng = random.Random(seed)

    for game_index in range(1, num_games + 1):
        if stop_check and stop_check():
            break
        game_id = f"game_{game_index:03d}"
        memory_enabled = game_index > cold_start_games
        cold_start = game_index <= cold_start_games
        game_seed = _derive_seed(seed, game_index)
        game_rng = random.Random(game_seed)

        try:
            engine = GameEngine(game_id=game_id)
            roles = assign_roles(seed=game_seed)
            agents = _build_agents(roles, seed=game_seed, agent_type=agent_type)

            _run_one_game(engine, agents, roles, game_rng, event_callback=event_callback)

            state_dict = engine.state.to_dict()
            state_dict["memory_enabled"] = memory_enabled
            state_dict["cold_start"] = cold_start
            state_dict["game_index"] = game_index
            state_dict["seed"] = game_seed

            _save_game(state_dict, game_id, output_path)

            # 更新记忆系统（cold start 阶段后启用）
            if not cold_start:
                memory_store.update_after_game(state_dict)

            result = GameResult(
                game_id=game_id,
                game_index=game_index,
                winner=engine.state.winner,
                rounds=engine.state.round,
                memory_enabled=memory_enabled,
                cold_start=cold_start,
                roles={k: v.value for k, v in roles.items()},
                eliminated_count=len(engine.state.eliminated_players),
            )
            summary.completed += 1

        except Exception as exc:
            result = GameResult(
                game_id=game_id,
                game_index=game_index,
                winner=None,
                rounds=0,
                memory_enabled=memory_enabled,
                cold_start=cold_start,
                roles={},
                eliminated_count=0,
                error=str(exc),
            )
            summary.failed += 1

        summary.games.append({
            "game_id": result.game_id,
            "game_index": result.game_index,
            "winner": result.winner,
            "rounds": result.rounds,
            "memory_enabled": result.memory_enabled,
            "cold_start": result.cold_start,
            "roles": result.roles,
            "eliminated_count": result.eliminated_count,
            "error": result.error,
        })

        if progress_callback:
            progress_callback({
                "game_id": result.game_id,
                "game_index": result.game_index,
                "winner": result.winner,
                "rounds": result.rounds,
                "cold_start": result.cold_start,
                "memory_enabled": result.memory_enabled,
                "error": result.error,
            })

    summary.finished_at = datetime.now(timezone.utc).isoformat()
    summary.aggregate = _compute_aggregate(summary.games)
    _save_summary(summary, output_path)

    return summary
