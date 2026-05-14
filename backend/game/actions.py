"""Agent 决策类型定义"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class KillAction:
    player_id: str
    target: Optional[str] = None
    reasoning: str = ""

    def is_valid(self) -> bool:
        return self.target is not None


@dataclass
class VoteAction:
    player_id: str
    target: Optional[str] = None
    reasoning: str = ""

    def is_valid(self) -> bool:
        return self.target is not None


@dataclass
class SpeechAction:
    player_id: str
    content: str = ""
    intent: str = ""

    def is_valid(self) -> bool:
        return len(self.content) > 0


@dataclass
class SeerCheckAction:
    player_id: str
    target: Optional[str] = None
    reasoning: str = ""

    def is_valid(self) -> bool:
        return self.target is not None


@dataclass
class WitchAction:
    player_id: str
    use_antidote: bool = False
    poison_target: Optional[str] = None
    reasoning: str = ""

    def is_valid(self) -> bool:
        return True
