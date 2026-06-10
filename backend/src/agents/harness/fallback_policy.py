"""FallbackPolicy — 统一的fallback action生成器

所有fallback必须从同一个地方生成。
- 遵守 GameConfig 中的 allow_wolf_kill_teammate 配置
- 守卫自守/连守规则由 caller 传入
- action_source 统一为 "fallback"
"""

from typing import Optional


class FallbackPolicy:
    """统一的Fallback Action生成器"""

    def __init__(
        self,
        allow_wolf_kill_teammate: bool = True,
        allow_guard_self: bool = True,
        allow_guard_consecutive: bool = False,
    ):
        self.allow_wolf_kill_teammate = allow_wolf_kill_teammate
        self.allow_guard_self = allow_guard_self
        self.allow_guard_consecutive = allow_guard_consecutive

    def generate(
        self,
        player_id: str,
        available_actions: list,
        legal_targets: list,
        role: str = "villager",
        reason: str = "fallback",
        wolf_teammates: list = None,
        guard_last_target: str = None,
    ) -> dict:
        """生成统一的fallback action

        Returns:
            dict 包含 action 所需的所有字段，caller负责包装为 Action 对象
        """
        wolf_teammates = wolf_teammates or []

        action_type = self._select_action_type(available_actions)
        target = self._select_target(
            action_type, legal_targets, player_id, role,
            wolf_teammates, guard_last_target,
        )
        public_message = None
        if action_type in ("speak", "speech") or str(action_type).lower() == "speak":
            public_message = "我是好人，目前信息不多，继续观察局势。"

        return {
            "player_id": player_id,
            "action_type": action_type,
            "target": target,
            "public_message": public_message,
            "reason_summary": f"[fallback] {reason}",
            "confidence": 0.3,
            "is_fallback": True,
            "parsed_success": False,
            "action_source": "fallback",
            "repair_applied": False,
            "modified_fields": [],
            "repair_reason": reason,
            "validation_errors": [reason],
            "warnings": [],
        }

    def _select_action_type(self, available_actions: list) -> str:
        """选择最安全的fallback action_type"""
        if not available_actions:
            return "pass"

        # 优先pass，其次speak，最后第一个可用行动
        available_strs = [str(a) if hasattr(a, 'value') else str(a) for a in available_actions]

        for preferred in ("pass", "speak"):
            for a in available_actions:
                a_str = str(a.value) if hasattr(a, 'value') else str(a)
                if a_str.lower() == preferred:
                    return a_str

        first = available_actions[0]
        return str(first.value) if hasattr(first, 'value') else str(first)

    def _select_target(
        self,
        action_type: str,
        legal_targets: list,
        player_id: str,
        role: str,
        wolf_teammates: list,
        guard_last_target: str = None,
    ) -> Optional[str]:
        """选择fallback target"""
        at_lower = str(action_type).lower()
        needs_target = at_lower in ("kill", "check", "heal", "poison", "guard", "shoot", "vote")

        if not needs_target or not legal_targets:
            return None

        # GUARD: 优先守自己
        if at_lower == "guard":
            if self.allow_guard_self and player_id in legal_targets:
                if not self.allow_guard_consecutive or player_id != guard_last_target:
                    return player_id
            # 否则选第一个非last_target
            for t in legal_targets:
                if not self.allow_guard_consecutive and t == guard_last_target:
                    continue
                return t
            return legal_targets[0] if legal_targets else None

        # KILL: 狼人
        if at_lower == "kill":
            if self.allow_wolf_kill_teammate:
                return legal_targets[0]
            else:
                return self._first_non_wolf(legal_targets, wolf_teammates)

        # 其他需要target的行动
        return legal_targets[0] if legal_targets else None

    def _first_non_wolf(self, legal_targets: list, wolf_teammates: list) -> Optional[str]:
        for t in legal_targets:
            if t not in wolf_teammates:
                return t
        return legal_targets[0] if legal_targets else None
