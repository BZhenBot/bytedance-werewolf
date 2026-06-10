from enum import Enum
from typing import Callable, List, Optional


class GamePhase(Enum):
    NIGHT = "night"
    DAY = "day"
    SPEECH = "speech"  # 新增发言阶段
    DISCUSSION = "discussion"  # 自由讨论阶段
    VOTE = "vote"
    JUDGEMENT = "judgement"
    GAME_OVER = "game_over"
    HUNTER_SHOOT = "hunter_shoot"  # 猎人开枪阶段


class NightPhase(Enum):
    WEREWOLF_ACTION = "werewolf_action"
    SEER_ACTION = "seer_action"
    WITCH_ACTION = "witch_action"
    GUARD_ACTION = "guard_action"
    NIGHT_RESOLVE = "night_resolve"


def normalize_phase(phase: str | GamePhase) -> GamePhase:
    """统一转换phase为GamePhase枚举"""
    if isinstance(phase, GamePhase):
        return phase
    if isinstance(phase, str):
        phase_lower = phase.lower()
        for p in GamePhase:
            if p.value == phase_lower:
                return p
        raise ValueError(f"Invalid phase string: {phase}")
    raise TypeError(f"Invalid phase type: {type(phase)}")


def phase_to_str(phase: str | GamePhase) -> str:
    """统一转换phase为字符串"""
    if isinstance(phase, GamePhase):
        return phase.value
    if isinstance(phase, str):
        return phase.lower()
    raise TypeError(f"Invalid phase type: {type(phase)}")


class PhaseManager:
    def __init__(self):
        self.current_phase: GamePhase = GamePhase.NIGHT
        self.night_subphase: Optional[NightPhase] = NightPhase.WEREWOLF_ACTION
        self.day_count: int = 1
        self.listeners: List[Callable[[GamePhase, Optional[NightPhase]], None]] = []
    
    def add_listener(self, callback: Callable[[GamePhase, Optional[NightPhase]], None]) -> None:
        self.listeners.append(callback)
    
    def remove_listener(self, callback: Callable[[GamePhase, Optional[NightPhase]], None]) -> None:
        self.listeners.remove(callback)
    
    def notify_listeners(self) -> None:
        for callback in self.listeners:
            callback(self.current_phase, self.night_subphase)
    
    def advance_night_phase(self) -> None:
        phases = list(NightPhase)
        if self.night_subphase is not None:
            current_index = phases.index(self.night_subphase)
            if current_index < len(phases) - 1:
                self.night_subphase = phases[current_index + 1]
            else:
                self.night_subphase = None
                self.current_phase = GamePhase.DAY
        self.notify_listeners()
    
    def advance_to_vote(self) -> None:
        self.current_phase = GamePhase.VOTE
        self.notify_listeners()

    def advance_to_speech(self) -> None:
        self.current_phase = GamePhase.SPEECH
        self.notify_listeners()

    def advance_to_discussion(self) -> None:
        self.current_phase = GamePhase.DISCUSSION
        self.notify_listeners()

    def advance_to_day(self) -> None:
        self.current_phase = GamePhase.DAY
        self.night_subphase = None
        self.notify_listeners()
    
    def advance_to_judgement(self) -> None:
        self.current_phase = GamePhase.JUDGEMENT
        self.notify_listeners()

    def advance_to_hunter_shoot(self) -> None:
        self.current_phase = GamePhase.HUNTER_SHOOT
        self.night_subphase = None
        self.notify_listeners()
    
    def advance_to_next_night(self) -> None:
        self.day_count += 1
        self.current_phase = GamePhase.NIGHT
        self.night_subphase = NightPhase.WEREWOLF_ACTION
        self.notify_listeners()
    
    def set_game_over(self) -> None:
        self.current_phase = GamePhase.GAME_OVER
        self.night_subphase = None
        self.notify_listeners()
    
    def reset(self) -> None:
        self.current_phase = GamePhase.NIGHT
        self.night_subphase = NightPhase.WEREWOLF_ACTION
        self.day_count = 1
        self.notify_listeners()
    
    def is_night_phase(self) -> bool:
        return self.current_phase == GamePhase.NIGHT
    
    def is_day_phase(self) -> bool:
        return self.current_phase == GamePhase.DAY

    def is_discussion_phase(self) -> bool:
        return self.current_phase == GamePhase.DISCUSSION
    
    def is_vote_phase(self) -> bool:
        return self.current_phase == GamePhase.VOTE

    def is_hunter_shoot_phase(self) -> bool:
        return self.current_phase == GamePhase.HUNTER_SHOOT
    
    def is_game_over(self) -> bool:
        return self.current_phase == GamePhase.GAME_OVER
    
    def get_phase_description(self) -> str:
        if self.current_phase == GamePhase.NIGHT:
            return f"夜晚 - {self.night_subphase.value if self.night_subphase else '结束'}"
        elif self.current_phase == GamePhase.DAY:
            return f"第{self.day_count}天 - 讨论阶段"
        elif self.current_phase == GamePhase.SPEECH:
            return f"第{self.day_count}天 - 轮流发言阶段"
        elif self.current_phase == GamePhase.DISCUSSION:
            return f"第{self.day_count}天 - 自由讨论阶段"
        elif self.current_phase == GamePhase.VOTE:
            return f"第{self.day_count}天 - 投票阶段"
        elif self.current_phase == GamePhase.JUDGEMENT:
            return f"第{self.day_count}天 - 裁决阶段"
        elif self.current_phase == GamePhase.HUNTER_SHOOT:
            return f"第{self.day_count}天 - 猎人开枪阶段"
        elif self.current_phase == GamePhase.GAME_OVER:
            return "游戏结束"
        return "未知阶段"
