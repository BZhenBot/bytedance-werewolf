"""AgentProfile — 长期风格画像，影响但不改变角色目标

每个 agent_id 有一个长期 profile，描述其行为风格倾向。
Profile 影响发言风格和策略参数，但不能改变角色目标或突破信息隔离。

字段说明：
- speech_style: 发言风格 (analytical/cautious/aggressive/deceptive)
- aggression: 提出怀疑的意愿 (0.0-1.0)
- risk_tolerance: 高风险操作的容忍度 (0.0-1.0)
- claim_tendency: 跳身份的倾向 (0.0-1.0)
- vote_independence: 独立投票的程度 (0.0-1.0)，高则更少无证据跟票
- cooperation: 合作程度 (0.0-1.0)
- profile_update_history: 记录每次跨局更新的 delta

保守更新规则：
- 单次 delta ≤ 0.05
- 需 ≥3 局数据
- clamp 到 [0, 1]
"""

import json
import os
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AgentProfile:
    """长期风格画像"""
    agent_id: str = ""
    style: dict = field(default_factory=lambda: {
        "speech_style": "analytical",
        "aggression": 0.5,
        "risk_tolerance": 0.5,
        "claim_tendency": 0.5,
        "vote_independence": 0.5,
        "cooperation": 0.5,
    })
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    current_training_focus: list[str] = field(default_factory=list)
    profile_update_history: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "agent_id": self.agent_id,
            "style": self.style,
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
            "current_training_focus": self.current_training_focus,
            "profile_update_history": self.profile_update_history,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AgentProfile":
        defaults = cls()
        return cls(
            agent_id=data.get("agent_id", ""),
            style={**defaults.style, **data.get("style", {})},
            strengths=data.get("strengths", []),
            weaknesses=data.get("weaknesses", []),
            current_training_focus=data.get("current_training_focus", []),
            profile_update_history=data.get("profile_update_history", []),
        )

    def to_policy_params(self) -> dict:
        """将风格转换为RolePolicy可用的参数

        不直接修改角色规则，而是提供倾向性参数。
        RolePolicy可在约束范围内参考这些参数。
        """
        s = self.style
        return {
            "vote_independence": s.get("vote_independence", 0.5),
            "aggression": s.get("aggression", 0.5),
            "risk_tolerance": s.get("risk_tolerance", 0.5),
            "claim_tendency": s.get("claim_tendency", 0.5),
            "cooperation": s.get("cooperation", 0.5),
            "speech_style": s.get("speech_style", "analytical"),
        }


class AgentProfileManager:
    """管理所有 agent 的长期 profile"""

    MAX_DELTA = 0.05          # 单次更新最大变化量
    MIN_GAMES_REQUIRED = 3    # 需要的最小游戏局数

    def __init__(self, profile_dir: str = "data/profiles"):
        self.profile_dir = profile_dir
        self.profiles: dict[str, AgentProfile] = {}
        os.makedirs(profile_dir, exist_ok=True)

    def get_or_create(self, agent_id: str) -> AgentProfile:
        """获取或创建默认profile"""
        if agent_id not in self.profiles:
            loaded = self._load_profile(agent_id)
            if loaded:
                self.profiles[agent_id] = loaded
            else:
                self.profiles[agent_id] = AgentProfile(agent_id=agent_id)
                self._save_profile(self.profiles[agent_id])
        return self.profiles[agent_id]

    def update_style(self, agent_id: str, updates: dict) -> AgentProfile:
        """增量更新风格参数（clamp到0-1范围）"""
        profile = self.get_or_create(agent_id)
        for key, value in updates.items():
            if key in profile.style and isinstance(value, (int, float)):
                profile.style[key] = max(0.0, min(1.0, value))
        self._save_profile(profile)
        return profile

    def update_profile_from_cross_game_metrics(
        self,
        agent_id: str,
        cross_game_review,  # CrossGameReview
    ) -> dict:
        """从跨局指标保守更新 Profile

        规则：
        - games_played < MIN_GAMES_REQUIRED → 跳过
        - 单维度单次 delta ≤ MAX_DELTA
        - clamp 到 [0, 1]
        - 记录 update_history

        Returns:
            {"updated": bool, "deltas": dict, "reason": str}
        """
        if cross_game_review.games_played < self.MIN_GAMES_REQUIRED:
            return {
                "updated": False,
                "deltas": {},
                "reason": f"局数不足 (需≥{self.MIN_GAMES_REQUIRED}, 当前 {cross_game_review.games_played})",
            }

        profile = self.get_or_create(agent_id)
        deltas = {}

        regressing_set = set(cross_game_review.regressing_metrics)
        improving_set = set(cross_game_review.improving_metrics)

        # vote_issues → vote_independence
        vote_regress = any("vote_issues" in r for r in regressing_set)
        vote_improve = any("vote_issues" in i for i in improving_set)
        if vote_regress:
            deltas["vote_independence"] = -self.MAX_DELTA
        elif vote_improve:
            deltas["vote_independence"] = self.MAX_DELTA * 0.6

        # leak_issues → claim_tendency (fewer leaks → lower claim_tendency)
        leak_regress = any("leak_issues" in r for r in regressing_set)
        leak_improve = any("leak_issues" in i for i in improving_set)
        if leak_regress:
            deltas["claim_tendency"] = -self.MAX_DELTA
        elif leak_improve:
            deltas["claim_tendency"] = self.MAX_DELTA * 0.4

        # total_issues → aggression (more issues → lower aggression)
        total_regress = any("total_issues" in r for r in regressing_set)
        total_improve = any("total_issues" in i for i in improving_set)
        if total_regress:
            deltas["aggression"] = -self.MAX_DELTA * 0.6
        elif total_improve:
            deltas["aggression"] = self.MAX_DELTA * 0.6

        # skill_issues → risk_tolerance
        skill_regress = any("skill_issues" in r for r in regressing_set)
        skill_improve = any("skill_issues" in i for i in improving_set)
        if skill_regress:
            deltas["risk_tolerance"] = -self.MAX_DELTA * 0.5
        elif skill_improve:
            deltas["risk_tolerance"] = self.MAX_DELTA * 0.4

        # 应用各维度delta
        for key, delta in deltas.items():
            if key in profile.style:
                old_val = profile.style[key]
                new_val = max(0.0, min(1.0, old_val + delta))
                profile.style[key] = round(new_val, 4)

        # 记录更新历史
        record = {
            "timestamp": _now_iso(),
            "games_played": cross_game_review.games_played,
            "deltas": {k: round(v, 4) for k, v in deltas.items()},
            "improving": cross_game_review.improving_metrics[:3],
            "regressing": cross_game_review.regressing_metrics[:3],
        }
        profile.profile_update_history.append(record)
        # 保留最近 20 条
        if len(profile.profile_update_history) > 20:
            profile.profile_update_history = profile.profile_update_history[-20:]

        self._save_profile(profile)

        return {
            "updated": len(deltas) > 0,
            "deltas": {k: round(v, 4) for k, v in deltas.items()},
            "reason": f"基于{cross_game_review.games_played}局数据更新",
        }

    def add_strength(self, agent_id: str, strength: str):
        profile = self.get_or_create(agent_id)
        if strength not in profile.strengths:
            profile.strengths.append(strength)
        self._save_profile(profile)

    def add_weakness(self, agent_id: str, weakness: str):
        profile = self.get_or_create(agent_id)
        if weakness not in profile.weaknesses:
            profile.weaknesses.append(weakness)
        self._save_profile(profile)

    def get_profile(self, agent_id: str) -> Optional[AgentProfile]:
        return self.profiles.get(agent_id)

    def _profile_path(self, agent_id: str) -> str:
        return os.path.join(self.profile_dir, f"{agent_id}_profile.json")

    def _save_profile(self, profile: AgentProfile):
        path = self._profile_path(profile.agent_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(profile.to_dict(), f, indent=2, ensure_ascii=False)

    def _load_profile(self, agent_id: str) -> Optional[AgentProfile]:
        path = self._profile_path(agent_id)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return AgentProfile.from_dict(json.load(f))
            except (json.JSONDecodeError, KeyError):
                pass
        return None
