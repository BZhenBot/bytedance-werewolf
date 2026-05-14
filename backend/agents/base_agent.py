"""Agent 基类 — 定义决策接口、信念状态和降级策略"""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

from game.models import Role, Faction, GamePhase, GameState, PlayerState


@dataclass
class BeliefState:
    """Agent 内部信念状态，跟踪对游戏世界的认知"""

    suspicion: dict[str, float] = field(default_factory=dict)
    trust: dict[str, float] = field(default_factory=dict)
    confirmed_roles: dict[str, str] = field(default_factory=dict)
    public_claims: dict[str, str] = field(default_factory=dict)
    checked_players: dict[str, str] = field(default_factory=dict)
    observed_votes: list[dict] = field(default_factory=list)
    night_deaths: list[str] = field(default_factory=list)
    round: int = 0

    def init_players(self, player_ids: list[str]) -> None:
        for pid in player_ids:
            self.suspicion.setdefault(pid, 0.0)
            self.trust.setdefault(pid, 0.5)

    def update_suspicion(self, player_id: str, delta: float) -> None:
        old = self.suspicion.get(player_id, 0.0)
        self.suspicion[player_id] = max(0.0, min(1.0, old + delta))

    def update_trust(self, player_id: str, delta: float) -> None:
        old = self.trust.get(player_id, 0.5)
        self.trust[player_id] = max(0.0, min(1.0, old + delta))

    def record_vote(self, voter: str, target: str) -> None:
        self.observed_votes.append({"voter": voter, "target": target, "round": self.round})

    def record_death(self, player_id: str) -> None:
        self.night_deaths.append(player_id)

    def is_suspicious(self, player_id: str, threshold: float = 0.5) -> bool:
        return self.suspicion.get(player_id, 0.0) >= threshold

    def most_suspicious(self, exclude: set = None) -> Optional[str]:
        exclude = exclude or set()
        candidates = [(pid, s) for pid, s in self.suspicion.items() if pid not in exclude]
        if not candidates:
            return None
        return max(candidates, key=lambda x: x[1])[0]


class BaseAgent(ABC):
    """Agent 基类 — 所有 Agent 必须实现 choose_* 方法"""

    def __init__(self, agent_id: str, role: Role, seed: int = None):
        self.agent_id = agent_id
        self.role = role
        self.rng = random.Random(seed) if seed is not None else random.Random()
        self.belief = BeliefState()
        self._known_info: dict = {}

    @property
    def faction(self) -> Faction:
        from game.models import ROLE_FACTION

        return ROLE_FACTION[self.role]

    @property
    def known_info(self) -> dict:
        """返回当前 Agent 有权知道的信息（信息边界检查用）"""
        return dict(self._known_info)

    def set_known_info(self, key: str, value) -> None:
        self._known_info[key] = value

    def update_belief(self, game_state: GameState) -> None:
        """从游戏状态同步公开信息到信念状态"""
        self.belief.round = game_state.round
        player_ids = list(game_state.players.keys())
        self.belief.init_players(player_ids)
        for pid in player_ids:
            if not game_state.players[pid].alive:
                self.belief.suspicion[pid] = max(self.belief.suspicion.get(pid, 0.0), 0.0)

    def perceive_events(self, game_state: GameState) -> None:
        """处理本回合新事件，更新信念"""
        for event in game_state.events:
            etype = event.event_type
            data = event.data

            if etype == "night_deaths":
                for pid in data.get("deaths", []):
                    self.belief.record_death(pid)

            elif etype == "vote_submitted":
                self.belief.record_vote(data.get("voter", ""), data.get("target", ""))

            elif etype == "player_eliminated":
                eliminated = data.get("player_id", "")
                if data.get("by") == "vote":
                    for v in self.belief.observed_votes:
                        if v.get("target") == eliminated and v.get("round") == self.belief.round:
                            self.belief.update_suspicion(v["voter"], 0.1)

            elif etype == "speech":
                speaker = data.get("player_id", "")
                content = data.get("content", "")
                if "预言家" in content and "查验" in content:
                    self.belief.public_claims[speaker] = "seer"

    # ─── 抽象方法 ───────────────────────────────────────────────

    @abstractmethod
    def choose_suspect(self, game_state: GameState) -> Optional[str]:
        """选择最怀疑的玩家"""
        ...

    @abstractmethod
    def choose_vote(self, game_state: GameState) -> str:
        """选择投票目标"""
        ...

    @abstractmethod
    def choose_kill_target(self, game_state: GameState) -> Optional[str]:
        """选择夜晚击杀目标（仅狼人调用）"""
        ...

    @abstractmethod
    def choose_speech(self, game_state: GameState) -> str:
        """生成白天发言内容"""
        ...

    # ─── 可选方法（子类可覆盖）──────────────────────────────────

    def choose_seer_check(self, game_state: GameState) -> Optional[str]:
        """选择预言家查验目标"""
        return None

    def choose_antidote(self, game_state: GameState) -> bool:
        """女巫是否使用解药"""
        return False

    def choose_poison_target(self, game_state: GameState) -> Optional[str]:
        """女巫选择毒药目标"""
        return None

    # ─── 降级与校验 ─────────────────────────────────────────────

    def _get_valid_alive_targets(self, game_state: GameState, exclude_self: bool = True) -> list[str]:
        alive = game_state.get_alive_player_ids()
        if exclude_self and self.agent_id in alive:
            alive.remove(self.agent_id)
        return alive

    def _fallback_vote(self, game_state: GameState) -> str:
        """投票降级：随机选一个存活的非己玩家"""
        candidates = self._get_valid_alive_targets(game_state, exclude_self=True)
        if not candidates:
            return self.agent_id
        return self.rng.choice(candidates)

    def _fallback_kill(self, game_state: GameState) -> Optional[str]:
        """击杀降级：随机选一个存活的非狼人玩家"""
        non_wolf = [
            p.player_id
            for p in game_state.get_alive_players()
            if p.role != Role.WEREWOLF and p.player_id != self.agent_id
        ]
        if not non_wolf:
            return None
        return self.rng.choice(non_wolf)

    def validate_kill_target(self, game_state: GameState, target: Optional[str]) -> Optional[str]:
        """校验击杀目标合法性，非法时降级"""
        if target is None:
            return self._fallback_kill(game_state)
        target_player = game_state.players.get(target)
        if target_player is None or not target_player.alive:
            return self._fallback_kill(game_state)
        if target_player.role == Role.WEREWOLF:
            return self._fallback_kill(game_state)
        return target

    def validate_vote_target(self, game_state: GameState, target: Optional[str]) -> str:
        """校验投票目标合法性，非法时降级"""
        alive = self._get_valid_alive_targets(game_state, exclude_self=True)
        if target is None or target not in alive:
            if not alive:
                return self.agent_id
            return self._fallback_vote(game_state)
        return target

    def validate_speech(self, speech: Optional[str]) -> str:
        """校验发言合法性"""
        if speech is None or len(speech.strip()) == 0:
            return "我没什么要说的了。"
        return speech

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.agent_id}, {self.role.value})"
