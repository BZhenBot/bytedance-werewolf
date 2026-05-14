"""评估指标计算模块

从游戏日志中计算 11 个核心指标。
"""

import json
import os
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field
from collections import defaultdict


@dataclass
class GameMetrics:
    """单局游戏的所有指标"""
    game_id: str
    winner: str = ""

    # 1. 攻击率: 狼刀成功致死率
    attack_rate: float = 0.0
    # 2. 跟票率: 跟从多数票的比例
    follow_vote_rate: float = 0.0
    # 3. 改票率: 重投时改变投票的比例
    vote_change_rate: float = 0.0
    # 4. 言行一致率: 发言指认目标与投票目标一致的比例
    speech_vote_consistency: float = 0.0
    # 5. 反打率: 投票给上一轮投自己者的比例
    counter_attack_rate: float = 0.0
    # 6. 狼人胜率(全局，跨局计算)
    # 7. 好人胜率(全局，跨局计算)
    # 8. 平均存活轮数
    avg_survival_rounds: float = 0.0
    # 9. 非法动作率
    illegal_action_rate: float = 0.0
    # 10. 投狼命中率: 好人投票命中狼人的比例
    wolf_vote_accuracy: float = 0.0
    # 11. 记忆启用前后预测准确率
    memory_prediction_accuracy: float = 0.0

    # 单局明细
    player_metrics: dict = field(default_factory=dict)
    total_rounds: int = 0
    werewolf_win: bool = False


@dataclass
class AggregateMetrics:
    """跨局聚合指标"""
    total_games: int = 0
    werewolf_wins: int = 0
    good_wins: int = 0
    werewolf_win_rate: float = 0.0
    good_win_rate: float = 0.0

    avg_attack_rate: float = 0.0
    avg_follow_vote_rate: float = 0.0
    avg_vote_change_rate: float = 0.0
    avg_speech_vote_consistency: float = 0.0
    avg_counter_attack_rate: float = 0.0
    avg_survival_rounds: float = 0.0
    avg_illegal_action_rate: float = 0.0
    avg_wolf_vote_accuracy: float = 0.0
    avg_memory_prediction_accuracy: float = 0.0

    per_game: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total_games": self.total_games,
            "werewolf_wins": self.werewolf_wins,
            "good_wins": self.good_wins,
            "werewolf_win_rate": round(self.werewolf_win_rate, 4),
            "good_win_rate": round(self.good_win_rate, 4),
            "avg_attack_rate": round(self.avg_attack_rate, 4),
            "avg_follow_vote_rate": round(self.avg_follow_vote_rate, 4),
            "avg_vote_change_rate": round(self.avg_vote_change_rate, 4),
            "avg_speech_vote_consistency": round(self.avg_speech_vote_consistency, 4),
            "avg_counter_attack_rate": round(self.avg_counter_attack_rate, 4),
            "avg_survival_rounds": round(self.avg_survival_rounds, 4),
            "avg_illegal_action_rate": round(self.avg_illegal_action_rate, 4),
            "avg_wolf_vote_accuracy": round(self.avg_wolf_vote_accuracy, 4),
            "avg_memory_prediction_accuracy": round(self.avg_memory_prediction_accuracy, 4),
            "per_game": self.per_game,
        }


PLAYER_PATTERN = re.compile(r"player_\d")


def load_game(game_path: str) -> dict:
    """加载单局 JSON 记录"""
    try:
        with open(game_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def load_all_games(games_dir: str) -> list[dict]:
    """加载所有对局记录"""
    games = []
    dir_path = Path(games_dir)
    if not dir_path.exists():
        return games
    for f in sorted(dir_path.glob("game_*.json")):
        games.append(json.loads(f.read_text(encoding="utf-8")))
    return games


def compute_attack_rate(game: dict) -> float:
    """攻击率：狼刀成功致死次数 / 狼刀夜晚次数

    狼刀夜晚 = wolf_kill_final 事件数
    成功致死 = night_deaths 事件中因 killed 死亡的玩家数（排除被解药救活的）
    """
    events = game.get("events", [])
    kill_nights = 0
    successful_kills = 0

    for e in events:
        if e["event_type"] == "wolf_kill_final":
            if e["data"].get("target") is not None:
                kill_nights += 1
        elif e["event_type"] == "night_deaths":
            deaths = e["data"].get("deaths", [])
            for d in deaths:
                successful_kills += 1

    if kill_nights == 0:
        return 0.0
    return successful_kills / kill_nights


def compute_follow_vote_rate(game: dict) -> float:
    """跟票率：投票与多数票一致的次数 / 总投票次数

    逐轮检查：如果投票目标 == 该轮得票最多者，算跟票。
    """
    vote_history = game.get("vote_history", [])
    if not vote_history:
        # fallback to events
        return _compute_follow_vote_from_events(game)

    total_votes = 0
    follow_votes = 0

    for vh in vote_history:
        if vh.get("tie", False):
            continue
        tally = vh.get("tally", {})
        votes = vh.get("votes", {})
        if not tally or not votes:
            continue
        max_votes = max(tally.values())
        majority_targets = {pid for pid, cnt in tally.items() if cnt == max_votes}

        for voter, target in votes.items():
            total_votes += 1
            if target in majority_targets:
                follow_votes += 1

    if total_votes == 0:
        return 0.0
    return follow_votes / total_votes


def _compute_follow_vote_from_events(game: dict) -> float:
    """从 events 中推断跟票率"""
    events = game.get("events", [])
    vote_rounds = {}
    for e in events:
        if e["event_type"] == "vote_submitted":
            r = e["round"]
            if r not in vote_rounds:
                vote_rounds[r] = []
            vote_rounds[r].append(e["data"])

    total = 0
    follow = 0

    for r, submissions in vote_rounds.items():
        tally_events = [
            ev for ev in events
            if ev["event_type"] == "vote_tally" and ev["round"] == r
        ]
        if not tally_events:
            continue
        tally_data = tally_events[-1]["data"].get("tally", {})
        if not tally_data:
            continue
        max_votes = max(tally_data.values())
        majority = {pid for pid, c in tally_data.items() if c == max_votes}

        for sub in submissions:
            total += 1
            if sub.get("target") in majority:
                follow += 1

    if total == 0:
        return 0.0
    return follow / total


def compute_vote_change_rate(game: dict) -> float:
    """改票率：重投时改票人数 / 重投时总投票人数

    比较相邻两轮投票：前一轮 tie=True，后一轮是同一 round 的重投。
    """
    vote_history = game.get("vote_history", [])

    total_changes = 0
    total_opportunities = 0

    for i in range(1, len(vote_history)):
        prev = vote_history[i - 1]
        curr = vote_history[i]

        if not prev.get("tie", False):
            continue

        prev_votes = prev.get("votes", {})
        curr_votes = curr.get("votes", {})

        common_voters = set(prev_votes.keys()) & set(curr_votes.keys())
        if not common_voters:
            continue

        total_opportunities += len(common_voters)
        for voter in common_voters:
            if prev_votes[voter] != curr_votes[voter]:
                total_changes += 1

    if total_opportunities == 0:
        return 0.0
    return total_changes / total_opportunities


def compute_speech_vote_consistency(game: dict) -> float:
    """言行一致率：发言中指认的玩家与投票目标一致的次数 / 有效发言次数

    从 speech 事件中提取 player_id 引用，与随后的 vote 对比。
    """
    events = game.get("events", [])
    players = game.get("players", {})

    # 按 round 组织发言和投票
    speech_targets = {}  # {voter_id: suspected_player_id}
    consistency_count = 0
    total_pairs = 0

    # 收集每轮每个玩家的发言指认目标
    # speech 事件格式: {"player_id": "player_X", "content": "..."}
    round_speeches = defaultdict(dict)  # {round: {speaker: content}}
    round_votes = defaultdict(dict)  # {round: {voter: target}}

    for e in events:
        r = e["round"]
        if e["event_type"] == "speech":
            speaker = e["data"].get("player_id", "")
            content = e["data"].get("content", "")
            if speaker and content:
                round_speeches[r][speaker] = content
        elif e["event_type"] == "vote_submitted":
            voter = e["data"].get("voter", "")
            target = e["data"].get("target", "")
            if voter and target:
                round_votes[r][voter] = target

    for r in round_speeches:
        speeches = round_speeches[r]
        votes = round_votes.get(r, {})

        for speaker, content in speeches.items():
            if speaker not in votes:
                continue

            target_in_speech = _extract_target_from_speech(content, players, speaker)
            if target_in_speech is not None:
                total_pairs += 1
                if target_in_speech == votes[speaker]:
                    consistency_count += 1

    if total_pairs == 0:
        return 0.0
    return consistency_count / total_pairs


def _extract_target_from_speech(content: str, players: dict, speaker_id: str) -> Optional[str]:
    """从发言内容中提取指认的玩家 ID"""
    found = PLAYER_PATTERN.findall(content)
    for pid in found:
        if pid != speaker_id and pid in players:
            return pid
    return None


def compute_counter_attack_rate(game: dict) -> float:
    """反打率：投票给上一轮投自己的人 / 有被投记录者的投票总数

    如果玩家 A 在第 N 轮投了玩家 B，而 B 在 N+1 轮投了 A，算反打。
    """
    vote_history = game.get("vote_history", [])

    counter_count = 0
    total_opportunities = 0

    for i in range(1, len(vote_history)):
        prev = vote_history[i - 1]
        curr = vote_history[i]

        prev_votes = prev.get("votes", {})
        curr_votes = curr.get("votes", {})

        for voter, target in curr_votes.items():
            if voter in prev_votes:
                prev_target = prev_votes[voter]
                continue
            total_opportunities += 1

            prev_target_of_voter = prev_votes.get(voter, "")
            # 检查是否有人在上轮投了当前投票者
            for prev_voter, prev_target in prev_votes.items():
                if prev_target == voter and curr_votes.get(prev_voter) == voter:
                    continue

            # 简化：如果当前投票者在上一轮被某人投了，且本轮投票者投了那个人
            for prev_voter, prev_target in prev_votes.items():
                if prev_target == voter:
                    total_opportunities += 1
                    if target == prev_voter:
                        counter_count += 1
                    break

    if total_opportunities == 0:
        return 0.0
    return counter_count / total_opportunities


def compute_avg_survival_rounds(game: dict) -> float:
    """平均存活轮数：所有玩家存活轮数的平均值"""
    eliminated = game.get("eliminated_players", [])
    total_rounds = game.get("round", 0)
    players = game.get("players", {})

    if not players:
        return 0.0

    # 每个玩家的死亡轮数
    death_rounds = {}
    for elim in eliminated:
        pid = elim["player_id"]
        death_rounds[pid] = elim["round"]

    survival_sum = 0.0
    player_count = len(players)

    for pid in players:
        if pid in death_rounds:
            survival_sum += death_rounds[pid]
        else:
            survival_sum += total_rounds

    return survival_sum / player_count


def compute_illegal_action_rate(game: dict) -> float:
    """非法动作率：非法/降级动作数 / 总动作数

    正向追踪存活状态：从游戏开始所有玩家存活，按事件顺序处理死亡。
    检测：刀已死玩家、投已死玩家。
    """
    events = game.get("events", [])
    players = game.get("players", {})

    # 初始所有玩家存活
    alive_set = set(players.keys())

    illegal_count = 0
    total_actions = 0

    for e in events:
        etype = e["event_type"]
        data = e.get("data", {})

        if etype == "night_deaths":
            for pid in data.get("deaths", []):
                alive_set.discard(pid)

        elif etype == "player_eliminated":
            pid = data.get("player_id", "")
            alive_set.discard(pid)

        elif etype == "wolf_kill_choice":
            total_actions += 1
            target = data.get("target", "")
            if target and target not in alive_set:
                illegal_count += 1

        elif etype == "vote_submitted":
            total_actions += 1
            target = data.get("target", "")
            if target and target not in alive_set:
                illegal_count += 1

    if total_actions == 0:
        return 0.0
    return illegal_count / total_actions


def compute_wolf_vote_accuracy(game: dict) -> float:
    """投狼命中率：好人阵营投票命中狼人的次数 / 好人阵营总投票次数"""
    players = game.get("players", {})
    vote_history = game.get("vote_history", [])

    # 角色映射
    role_map = {pid: p.get("role", "") for pid, p in players.items()}

    total_good_votes = 0
    hits_on_wolves = 0

    for vh in vote_history:
        votes = vh.get("votes", {})
        for voter, target in votes.items():
            if role_map.get(voter) != "werewolf":
                total_good_votes += 1
                if role_map.get(target) == "werewolf":
                    hits_on_wolves += 1

    if total_good_votes == 0:
        return 0.0
    return hits_on_wolves / total_good_votes


def compute_memory_prediction_accuracy(game: dict) -> float:
    """记忆启用前后预测准确率：对比记忆启用前后的预测准确率。

    当前无记忆系统，返回 0.0 占位。
    """
    memory_data = game.get("memory", {})
    if not memory_data:
        return 0.0
    before = memory_data.get("prediction_accuracy_before", 0.0)
    after = memory_data.get("prediction_accuracy_after", 0.0)
    return round(after - before, 4)


def compute_all_metrics(game: dict) -> GameMetrics:
    """计算单局所有指标"""
    gm = GameMetrics(
        game_id=game.get("game_id", "unknown"),
        winner=game.get("winner", "unknown"),
        total_rounds=game.get("round", 0),
        werewolf_win=(game.get("winner") == "wolf"),
    )

    gm.attack_rate = compute_attack_rate(game)
    gm.follow_vote_rate = compute_follow_vote_rate(game)
    gm.vote_change_rate = compute_vote_change_rate(game)
    gm.speech_vote_consistency = compute_speech_vote_consistency(game)
    gm.counter_attack_rate = compute_counter_attack_rate(game)
    gm.avg_survival_rounds = compute_avg_survival_rounds(game)
    gm.illegal_action_rate = compute_illegal_action_rate(game)
    gm.wolf_vote_accuracy = compute_wolf_vote_accuracy(game)
    gm.memory_prediction_accuracy = compute_memory_prediction_accuracy(game)

    return gm


def compute_aggregate(games: list[dict]) -> AggregateMetrics:
    """从多局游戏计算聚合指标"""
    agg = AggregateMetrics()
    agg.total_games = len(games)

    all_metrics = []
    for g in games:
        m = compute_all_metrics(g)
        all_metrics.append(m)

        if m.werewolf_win:
            agg.werewolf_wins += 1
        else:
            agg.good_wins += 1

        agg.per_game.append({
            "game_id": m.game_id,
            "winner": m.winner,
            "total_rounds": m.total_rounds,
            "attack_rate": round(m.attack_rate, 4),
            "follow_vote_rate": round(m.follow_vote_rate, 4),
            "vote_change_rate": round(m.vote_change_rate, 4),
            "speech_vote_consistency": round(m.speech_vote_consistency, 4),
            "counter_attack_rate": round(m.counter_attack_rate, 4),
            "avg_survival_rounds": round(m.avg_survival_rounds, 4),
            "illegal_action_rate": round(m.illegal_action_rate, 4),
            "wolf_vote_accuracy": round(m.wolf_vote_accuracy, 4),
            "memory_prediction_accuracy": round(m.memory_prediction_accuracy, 4),
        })

    n = max(agg.total_games, 1)
    agg.werewolf_win_rate = agg.werewolf_wins / n
    agg.good_win_rate = agg.good_wins / n

    agg.avg_attack_rate = sum(m.attack_rate for m in all_metrics) / n
    agg.avg_follow_vote_rate = sum(m.follow_vote_rate for m in all_metrics) / n
    agg.avg_vote_change_rate = sum(m.vote_change_rate for m in all_metrics) / n
    agg.avg_speech_vote_consistency = sum(m.speech_vote_consistency for m in all_metrics) / n
    agg.avg_counter_attack_rate = sum(m.counter_attack_rate for m in all_metrics) / n
    agg.avg_survival_rounds = sum(m.avg_survival_rounds for m in all_metrics) / n
    agg.avg_illegal_action_rate = sum(m.illegal_action_rate for m in all_metrics) / n
    agg.avg_wolf_vote_accuracy = sum(m.wolf_vote_accuracy for m in all_metrics) / n
    agg.avg_memory_prediction_accuracy = sum(m.memory_prediction_accuracy for m in all_metrics) / n

    return agg
