"""狼人杀游戏引擎 — 纯逻辑层，不依赖 LLM"""

from typing import Optional

from .models import (
    Role,
    Faction,
    GamePhase,
    PlayerState,
    GameState,
    GameEvent,
    assign_roles,
    PLAYER_IDS,
)


class GameEngine:
    """狼人杀标准 6 人局引擎（step-by-step 模式，决策由外部注入）"""

    def __init__(self, game_id: str = "game_001"):
        self.state = GameState(game_id=game_id)
        self._pending_kill: Optional[str] = None
        self._pending_seer_result: Optional[dict] = None
        self._pending_poison: Optional[str] = None
        self._vote_tie_count: int = 0

    # ─── setup ────────────────────────────────────────────────

    def setup(self, roles: dict[str, Role] = None, seed: int = None) -> GameState:
        """分配角色并返回初始状态"""
        if roles is None:
            roles = assign_roles(seed=seed)
        for pid in PLAYER_IDS:
            role = roles[pid]
            player = PlayerState(
                player_id=pid,
                role=role,
                antidote_available=(role == Role.WITCH),
                poison_available=(role == Role.WITCH),
            )
            self.state.players[pid] = player
        self.state.add_event("roles_assigned", {"roles": {k: v.value for k, v in roles.items()}})
        return self.state

    # ─── night phase ──────────────────────────────────────────

    def start_night(self) -> GameState:
        """进入夜晚阶段"""
        self.state.round += 1
        self.state.phase = GamePhase.NIGHT_WOLF
        self.state.night_kill_target = None
        self.state.antidote_saved = None
        self.state.poison_target = None
        self.state.seer_check = None
        self._pending_kill = None
        self._pending_seer_result = None
        self._pending_poison = None
        self.state.add_event("night_start", {"round": self.state.round})
        return self.state

    def wolf_kill(self, target_id: str, wolf_id: str = None) -> GameState:
        """狼人选刀目标。两狼都调用后取最后共识值。"""
        if self.state.phase != GamePhase.NIGHT_WOLF:
            raise ValueError(f"当前阶段不是狼人行动阶段: {self.state.phase}")
        target = self.state.players.get(target_id)
        if target is None:
            raise ValueError(f"玩家不存在: {target_id}")
        if not target.alive:
            raise ValueError(f"目标已死亡: {target_id}")
        if target.role == Role.WEREWOLF:
            raise ValueError(f"不能刀狼队友: {target_id}")
        self._pending_kill = target_id
        self.state.add_event("wolf_kill_choice", {"target": target_id, "wolf_id": wolf_id})
        return self.state

    def advance_to_seer(self) -> GameState:
        """狼人阶段结束，进入预言家阶段"""
        if self.state.phase != GamePhase.NIGHT_WOLF:
            raise ValueError(f"当前阶段不正确: {self.state.phase}")
        self.state.night_kill_target = self._pending_kill
        # 如果没有狼人存活，跳过刀人
        alive_wolves = self.state.get_alive_wolves()
        if not alive_wolves:
            self.state.night_kill_target = None
        self.state.add_event("wolf_kill_final", {"target": self.state.night_kill_target})
        self.state.phase = GamePhase.NIGHT_SEER
        return self.state

    def seer_check(self, target_id: str) -> GameState:
        """预言家验人，返回目标阵营信息。外部调用后读取 seer_check 字段。"""
        if self.state.phase != GamePhase.NIGHT_SEER:
            raise ValueError(f"当前阶段不是预言家行动阶段: {self.state.phase}")
        seers = [p for p in self.state.players.values() if p.alive and p.role == Role.SEER]
        if not seers:
            self.state.add_event("seer_check_skipped", {"reason": "预言家已死亡"})
            return self.state
        target = self.state.players.get(target_id)
        if target is None:
            raise ValueError(f"玩家不存在: {target_id}")
        if not target.alive:
            raise ValueError(f"目标已死亡: {target_id}")
        result = {"target": target_id, "faction": target.faction.value}
        self.state.seer_check = result
        self._pending_seer_result = result
        self.state.add_event("seer_check_result", result)
        return self.state

    def advance_to_witch(self) -> GameState:
        """预言家阶段结束，进入女巫阶段"""
        if self.state.phase != GamePhase.NIGHT_SEER:
            raise ValueError(f"当前阶段不正确: {self.state.phase}")
        self.state.phase = GamePhase.NIGHT_WITCH
        return self.state

    def witch_act(self, use_antidote: bool = False, poison_target: str = None) -> GameState:
        """女巫使用解药和/或毒药"""
        if self.state.phase != GamePhase.NIGHT_WITCH:
            raise ValueError(f"当前阶段不是女巫行动阶段: {self.state.phase}")

        witches = [p for p in self.state.players.values() if p.alive and p.role == Role.WITCH]
        if not witches:
            self.state.add_event("witch_skipped", {"reason": "女巫已死亡"})
            self.state.antidote_saved = None
            self.state.poison_target = None
            return self.state

        witch = witches[0]

        # 解药
        if use_antidote:
            if not witch.antidote_available:
                raise ValueError("解药已使用")
            if self.state.night_kill_target is None:
                raise ValueError("今夜无人被刀，不需要使用解药")
            witch.antidote_available = False
            self.state.antidote_saved = self.state.night_kill_target
            self.state.add_event("witch_antidote_used", {"saved": self.state.antidote_saved})
        else:
            self.state.antidote_saved = None
            self.state.add_event("witch_antidote_skipped", {})

        # 毒药
        if poison_target is not None:
            if not witch.poison_available:
                raise ValueError("毒药已使用")
            target = self.state.players.get(poison_target)
            if target is None:
                raise ValueError(f"玩家不存在: {poison_target}")
            if not target.alive:
                raise ValueError(f"目标已死亡: {poison_target}")
            witch.poison_available = False
            self.state.poison_target = poison_target
            self._pending_poison = poison_target
            self.state.add_event("witch_poison_used", {"poisoned": poison_target})
        else:
            self.state.poison_target = None
            self.state.add_event("witch_poison_skipped", {})

        return self.state

    def resolve_night(self) -> GameState:
        """结算夜晚结果：应用死亡（刀杀 + 毒杀 - 解药救活）"""
        deaths = []

        # 刀杀
        kill_target = self.state.night_kill_target
        if kill_target and kill_target != self.state.antidote_saved:
            deaths.append(kill_target)

        # 毒杀
        if self.state.poison_target and self.state.poison_target not in deaths:
            deaths.append(self.state.poison_target)

        for pid in deaths:
            self.state.players[pid].alive = False
            self.state.eliminated_players.append({
                "player_id": pid,
                "role": self.state.players[pid].role.value,
                "round": self.state.round,
                "phase": "night",
                "reason": "poisoned" if pid == self.state.poison_target else "killed",
            })

        if deaths:
            self.state.add_event("night_deaths", {"deaths": deaths})
        else:
            self.state.add_event("night_deaths", {"deaths": [], "note": "平安夜"})

        # 夜晚死亡后检查胜负
        winner = self._check_winner()
        if winner:
            self.state.winner = winner
            self.state.phase = GamePhase.GAME_OVER
            self.state.add_event("game_over", {"winner": winner})

        return self.state

    # ─── day phase ────────────────────────────────────────────

    def start_day(self) -> GameState:
        """进入白天阶段，生成发言顺序"""
        alive_ids = self.state.get_alive_player_ids()
        if not alive_ids:
            raise ValueError("没有存活玩家")
        self.state.phase = GamePhase.DAY_SPEECH
        self.state.speech_order = list(alive_ids)
        self.state.current_speaker_index = 0
        self.state.votes = {}
        self.state.add_event("day_start", {"speech_order": self.state.speech_order})
        return self.state

    def get_current_speaker(self) -> Optional[str]:
        """获取当前发言人"""
        if self.state.phase != GamePhase.DAY_SPEECH:
            return None
        if self.state.current_speaker_index >= len(self.state.speech_order):
            return None
        return self.state.speech_order[self.state.current_speaker_index]

    def advance_speaker(self) -> GameState:
        """推进到下一位发言人，全部发言完后自动进入投票阶段"""
        if self.state.phase != GamePhase.DAY_SPEECH:
            raise ValueError(f"当前阶段不是发言阶段: {self.state.phase}")
        current = self.get_current_speaker()
        if current is None:
            raise ValueError("所有玩家已发言完毕")
        self.state.current_speaker_index += 1
        self.state.add_event("speech_done", {"player_id": current})
        if self.get_current_speaker() is None:
            self.state.phase = GamePhase.DAY_VOTE
            self.state.votes = {}
            self.state.add_event("vote_start", {"voters": self.state.get_alive_player_ids()})
        return self.state

    # ─── voting ───────────────────────────────────────────────

    def submit_vote(self, voter_id: str, target_id: str) -> GameState:
        """玩家投票"""
        if self.state.phase != GamePhase.DAY_VOTE:
            raise ValueError(f"当前阶段不是投票阶段: {self.state.phase}")
        if voter_id not in self.state.get_alive_player_ids():
            raise ValueError(f"投票者已死亡或不存在: {voter_id}")
        if target_id not in self.state.get_alive_player_ids():
            raise ValueError(f"投票目标已死亡或不存在: {target_id}")
        self.state.votes[voter_id] = target_id
        self.state.add_event("vote_submitted", {"voter": voter_id, "target": target_id})
        return self.state

    def all_votes_submitted(self) -> bool:
        """检查是否所有存活玩家都已投票"""
        if self.state.phase != GamePhase.DAY_VOTE:
            return False
        return set(self.state.votes.keys()) == set(self.state.get_alive_player_ids())

    def tally_votes(self) -> GameState:
        """计票并判定结果：最高票出局，平票则标记 re-vote，二次平票为平安日"""
        if not self.all_votes_submitted():
            raise ValueError("还有玩家未投票")
        return self._resolve_votes()

    def _resolve_votes(self) -> GameState:
        alive_ids = self.state.get_alive_player_ids()
        vote_count = {pid: 0 for pid in alive_ids}
        for target_id in self.state.votes.values():
            if target_id in vote_count:
                vote_count[target_id] += 1

        max_votes = max(vote_count.values())
        top_candidates = [pid for pid, cnt in vote_count.items() if cnt == max_votes]

        self.state.vote_history.append({
            "round": self.state.round,
            "votes": dict(self.state.votes),
            "tally": dict(vote_count),
            "tie": len(top_candidates) > 1,
        })
        self.state.add_event("vote_tally", {
            "tally": vote_count,
            "max_votes": max_votes,
            "top_candidates": top_candidates,
        })

        if len(top_candidates) > 1:
            self._vote_tie_count += 1
            if self._vote_tie_count >= 2:
                # 二次平票 → 平安日
                self.state.add_event("peace_day", {"note": "再次平票，无人出局"})
                self._vote_tie_count = 0
                return self._end_day()
            else:
                # 第一次平票 → 重新发言
                self.state.add_event("vote_tie_revote", {"candidates": top_candidates})
                self.state.phase = GamePhase.DAY_SPEECH
                self.state.speech_order = list(alive_ids)
                self.state.current_speaker_index = 0
                self.state.votes = {}
                return self.state
        else:
            self._vote_tie_count = 0
            eliminated = top_candidates[0]
            self.state.players[eliminated].alive = False
            self.state.eliminated_players.append({
                "player_id": eliminated,
                "role": self.state.players[eliminated].role.value,
                "round": self.state.round,
                "phase": "day_vote",
                "reason": "voted_out",
            })
            self.state.add_event("player_eliminated", {
                "player_id": eliminated,
                "role": self.state.players[eliminated].role.value,
                "by": "vote",
            })
            return self._end_day()

    def _end_day(self) -> GameState:
        """白天结束后检查胜负条件"""
        winner = self._check_winner()
        if winner:
            self.state.winner = winner
            self.state.phase = GamePhase.GAME_OVER
            self.state.add_event("game_over", {"winner": winner})
        else:
            self.state.phase = GamePhase.NIGHT_WOLF
        return self.state

    # ─── win condition ────────────────────────────────────────

    def _check_winner(self) -> Optional[str]:
        """检查胜负条件。返回 'good' / 'wolf' / None"""
        alive_wolves = len(self.state.get_alive_wolves())
        alive_good = len(self.state.get_alive_good())
        if alive_wolves == 0:
            return "good"
        if alive_wolves >= alive_good:
            return "wolf"
        return None

    def check_winner(self) -> Optional[str]:
        """公开的胜负检查方法"""
        return self._check_winner()

    # ─── utilities ────────────────────────────────────────────

    def get_state(self) -> GameState:
        return self.state

    def get_alive_count(self) -> dict:
        return {
            "total": len(self.state.get_alive_players()),
            "wolves": len(self.state.get_alive_wolves()),
            "good": len(self.state.get_alive_good()),
        }
