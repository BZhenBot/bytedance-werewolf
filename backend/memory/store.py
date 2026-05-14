"""记忆系统核心存储 — 管理 PlayerProfile、PatternMemory、SelfReflection"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import (
    PlayerProfile,
    RoleStats,
    GameSummary,
    PatternEntry,
    SelfReflection,
)

try:
    from .chroma_store import ChromaStore
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False

FACTION_MAP = {
    "werewolf": "wolf",
    "seer": "good",
    "witch": "good",
    "villager": "good",
}

GOOD_ROLES = {"seer", "witch", "villager"}
WOLF_ROLES = {"werewolf"}


class MemoryStore:
    """管理所有长期记忆的读写、更新与持久化"""

    def __init__(self, output_dir: str = None, use_chroma: bool = True):
        if output_dir is None:
            output_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "outputs",
                "memory",
            )
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.use_chroma = use_chroma and CHROMA_AVAILABLE

        self.profiles: dict[str, PlayerProfile] = {}
        self.patterns: list[PatternEntry] = []
        self.reflections: list[SelfReflection] = []

        self._chroma: Optional[ChromaStore] = None
        if self.use_chroma:
            chroma_dir = self.output_dir / "chroma"
            self._chroma = ChromaStore(str(chroma_dir))

    # ─── update_after_game — 核心入口 ────────────────────────────

    def update_after_game(self, game_record: dict) -> None:
        """处理一局游戏记录，更新所有玩家的记忆"""
        game_id = game_record.get("game_id", "unknown")
        winner = game_record.get("winner", "")
        players = game_record.get("players", {})
        vote_history = game_record.get("vote_history", [])
        eliminated_players = game_record.get("eliminated_players", [])

        # 构建淘汰信息映射
        eliminated_map: dict[str, dict] = {}
        for elim in eliminated_players:
            eliminated_map[elim["player_id"]] = elim

        # 更新每个玩家的画像
        for player_id, player_data in players.items():
            role = player_data.get("role", "")
            if not role:
                continue

            faction = FACTION_MAP.get(role, "good")
            won = (winner == faction) if winner else False

            # 计算存活轮次
            eliminated_info = eliminated_map.get(player_id)
            if eliminated_info:
                survived_rounds = eliminated_info.get("round", 0)
                eliminated_by = eliminated_info.get("reason", "unknown")
            else:
                survived_rounds = game_record.get("round", 0)
                eliminated_by = "survived"

            # 确保 profile 存在
            if player_id not in self.profiles:
                self.profiles[player_id] = PlayerProfile(agent_id=player_id)

            profile = self.profiles[player_id]

            # 更新全局计数
            profile.total_games += 1
            if won:
                profile.games_won += 1

            # 更新角色统计
            role_stats = profile.get_role_stats(role)
            role_stats.games += 1
            if won:
                role_stats.wins += 1
            role_stats.survived_rounds_total += survived_rounds

            # 更新 as_good（如果属于好人阵营）
            if faction == "good":
                profile.as_good.games += 1
                if won:
                    profile.as_good.wins += 1
                profile.as_good.survived_rounds_total += survived_rounds

            # 分析投票正确性
            vote_correct, vote_incorrect = self._analyze_votes(
                player_id, faction, vote_history, eliminated_map
            )
            role_stats.votes_correct += vote_correct
            role_stats.votes_incorrect += vote_incorrect
            if faction == "good":
                profile.as_good.votes_correct += vote_correct
                profile.as_good.votes_incorrect += vote_incorrect

            # 添加游戏摘要
            profile.recent_games.append(GameSummary(
                game_id=game_id,
                role=role,
                won=won,
                survived_rounds=survived_rounds,
                eliminated_by=eliminated_by,
            ))

            # 生成自我反思
            reflection = self._generate_reflection(
                agent_id=player_id,
                game_id=game_id,
                role=role,
                won=won,
                survived_rounds=survived_rounds,
                eliminated_by=eliminated_by,
                vote_correct=vote_correct,
                vote_incorrect=vote_incorrect,
            )
            self.reflections.append(reflection)

        # 提取行为模式
        self._extract_patterns(game_record)

        # 持久化到文件
        self.save()

        # 同步到 Chroma 向量索引
        if self._chroma:
            self._chroma.upsert_reflections([r.to_dict() for r in self.reflections])
            self._chroma.upsert_patterns([p.to_dict() for p in self.patterns])

    # ─── 投票分析 ────────────────────────────────────────────────

    def _analyze_votes(
        self,
        player_id: str,
        faction: str,
        vote_history: list[dict],
        eliminated_map: dict[str, dict],
    ) -> tuple[int, int]:
        """分析玩家的投票正确/错误数。返回 (correct, incorrect)。"""
        correct, incorrect = 0, 0

        # 按轮次收集被放逐的玩家及其角色
        eliminated_by_vote: dict[int, set[str]] = {}
        for pid, info in eliminated_map.items():
            if info.get("reason") == "voted_out":
                r = info.get("round", 0)
                eliminated_by_vote.setdefault(r, set()).add(pid)

        for vote_round in vote_history:
            r = vote_round.get("round", 0)
            votes = vote_round.get("votes", {})
            if player_id not in votes:
                continue
            target = votes[player_id]

            # 如果这轮有玩家被放逐，检查投票是否正确
            eliminated_set = eliminated_by_vote.get(r, set())
            if not eliminated_set:
                continue  # 平票轮次，不计分

            eliminated_pid = next(iter(eliminated_set))  # 一般只有一人被放逐

            if faction == "good":
                # 好人：投狼人 = 正确，投好人 = 错误
                eliminated_role = self._get_role_from_eliminated(eliminated_pid, eliminated_map)
                if eliminated_role in WOLF_ROLES:
                    if target == eliminated_pid:
                        correct += 1
                    else:
                        incorrect += 1
                else:
                    if target == eliminated_pid:
                        incorrect += 1
                    else:
                        correct += 1
            else:
                # 狼人：投好人 = 正确，投狼人 = 错误
                eliminated_role = self._get_role_from_eliminated(eliminated_pid, eliminated_map)
                if eliminated_role in WOLF_ROLES:
                    if target == eliminated_pid:
                        incorrect += 1
                    else:
                        correct += 1
                else:
                    if target == eliminated_pid:
                        correct += 1
                    else:
                        incorrect += 1

        return correct, incorrect

    def _get_role_from_eliminated(self, player_id: str, eliminated_map: dict) -> str:
        info = eliminated_map.get(player_id, {})
        return info.get("role", "")

    # ─── 模式提取 ────────────────────────────────────────────────

    def _extract_patterns(self, game_record: dict) -> None:
        """从游戏中提取可复用的行为模式"""
        game_id = game_record.get("game_id", "")
        eliminated_players = game_record.get("eliminated_players", [])
        vote_history = game_record.get("vote_history", [])

        # 模式1：首夜击杀目标是否为预言家
        first_night_kills = [
            e for e in eliminated_players
            if e.get("round") == 1 and e.get("phase") == "night" and e.get("reason") == "killed"
        ]
        for kill in first_night_kills:
            if kill.get("role") == "seer":
                self._add_pattern(PatternEntry(
                    pattern="首夜击杀预言家成功率高",
                    category="killing",
                    evidence_games=[game_id],
                ))

        # 模式2：女巫首夜用毒
        poison_events = [
            e for e in eliminated_players
            if e.get("round") == 1 and e.get("reason") == "poisoned"
        ]
        if poison_events:
            self._add_pattern(PatternEntry(
                pattern="女巫倾向于在首夜使用毒药",
                category="strategy",
                evidence_games=[game_id],
            ))

        # 模式3：投票一致性（同一玩家多次投同一目标）
        for vote_round in vote_history:
            votes = vote_round.get("votes", {})
            tally = vote_round.get("tally", {})
            if not tally:
                continue
            max_votes = max(tally.values()) if tally else 0
            if max_votes >= 3:
                # 高度一致的投票轮次
                top = [pid for pid, c in tally.items() if c == max_votes]
                if len(top) == 1:
                    self._add_pattern(PatternEntry(
                        pattern=f"投票高度集中（{max_votes}票），目标单一",
                        category="voting",
                        evidence_games=[game_id],
                    ))

    def _add_pattern(self, entry: PatternEntry) -> None:
        """添加或合并模式条目"""
        for existing in self.patterns:
            if existing.pattern == entry.pattern and existing.category == entry.category:
                existing.confidence = min(1.0, existing.confidence + 0.1)
                for gid in entry.evidence_games:
                    if gid not in existing.evidence_games:
                        existing.evidence_games.append(gid)
                return
        self.patterns.append(entry)

    # ─── 自我反思生成 ────────────────────────────────────────────

    def _generate_reflection(
        self,
        agent_id: str,
        game_id: str,
        role: str,
        won: bool,
        survived_rounds: int,
        eliminated_by: str,
        vote_correct: int,
        vote_incorrect: int,
    ) -> SelfReflection:
        """生成规则驱动的自我反思（MVP 阶段不使用 LLM）"""
        parts = []

        # 角色与结果
        role_cn = {"werewolf": "狼人", "seer": "预言家", "witch": "女巫", "villager": "村民"}.get(role, role)
        result_cn = "胜利" if won else "失败"
        parts.append(f"本局我扮演{role_cn}，最终{result_cn}。")

        # 存活情况
        if eliminated_by == "survived":
            parts.append(f"我存活到了最后（共{survived_rounds}轮）。")
        elif eliminated_by == "killed":
            parts.append(f"我在第{survived_rounds}轮夜晚被击杀。")
        elif eliminated_by == "voted_out":
            parts.append(f"我在第{survived_rounds}轮白天被投票放逐。")
        elif eliminated_by == "poisoned":
            parts.append(f"我在第{survived_rounds}轮被女巫毒杀。")

        # 投票表现
        total_votes = vote_correct + vote_incorrect
        if total_votes > 0:
            accuracy = vote_correct / total_votes
            if accuracy >= 0.7:
                parts.append("投票表现良好，多数轮次做出了正确判断。")
            elif accuracy >= 0.4:
                parts.append("投票表现一般，需要更仔细地分析发言和投票模式。")
            else:
                parts.append("投票判断不佳，应该更多地关注矛盾的发言和异常的投票行为。")
        else:
            parts.append("本轮未参与有效投票。")

        # 策略建议
        if role == "werewolf" and won:
            parts.append("作为狼人取胜，伪装策略是有效的。")
        elif role == "werewolf" and not won:
            parts.append("作为狼人失败，可能需要改进伪装或在白天表现得更加自然。")
        elif role == "seer" and eliminated_by == "killed":
            parts.append("预言家过早暴露身份导致被刀，需要更谨慎地选择公开时机。")
        elif role == "witch" and eliminated_by == "survived":
            parts.append("女巫存活到最后，隐藏身份的策略奏效了。")

        return SelfReflection(
            agent_id=agent_id,
            game_id=game_id,
            role=role,
            won=won,
            reflection="".join(parts),
        )

    # ─── 语义搜索 ────────────────────────────────────────────────

    def search(self, query: str, category: str = None, limit: int = 10) -> list[dict]:
        """通过 Chroma 向量索引进行语义搜索，未启用时返回空列表"""
        if not self._chroma:
            return []

        if category in ("reflection", "reflections"):
            return self._chroma.search(query, "reflections", limit)
        elif category in ("pattern", "patterns"):
            return self._chroma.search(query, "patterns", limit)
        else:
            result = self._chroma.search_all(query, max(limit // 2, 1))
            combined = result.get("reflections", []) + result.get("patterns", [])
            combined.sort(key=lambda x: x.get("score", 0.0))
            return combined[:limit]

    # ─── 查询 ────────────────────────────────────────────────────

    def get_profile(self, agent_id: str) -> Optional[PlayerProfile]:
        return self.profiles.get(agent_id)

    def get_all_profiles(self) -> dict[str, PlayerProfile]:
        return dict(self.profiles)

    # ─── 持久化 ──────────────────────────────────────────────────

    def save(self) -> dict[str, str]:
        """保存所有记忆文件，返回各文件路径"""
        paths = {}

        # 1. player_profiles.json
        profiles_path = self.output_dir / "player_profiles.json"
        profiles_data = {
            pid: profile.to_dict()
            for pid, profile in sorted(self.profiles.items())
        }
        with open(profiles_path, "w", encoding="utf-8") as f:
            json.dump(profiles_data, f, ensure_ascii=False, indent=2)
        paths["profiles"] = str(profiles_path)

        # 2. pattern_memory.json
        patterns_path = self.output_dir / "pattern_memory.json"
        patterns_data = [p.to_dict() for p in self.patterns]
        with open(patterns_path, "w", encoding="utf-8") as f:
            json.dump(patterns_data, f, ensure_ascii=False, indent=2)
        paths["patterns"] = str(patterns_path)

        # 3. agent_self_reflections.json
        reflections_path = self.output_dir / "agent_self_reflections.json"
        reflections_data = [r.to_dict() for r in self.reflections]
        with open(reflections_path, "w", encoding="utf-8") as f:
            json.dump(reflections_data, f, ensure_ascii=False, indent=2)
        paths["reflections"] = str(reflections_path)

        return paths

    @classmethod
    def load(cls, output_dir: str = None) -> "MemoryStore":
        """从文件加载已有记忆"""
        store = cls(output_dir=output_dir)

        # 加载 profiles
        profiles_path = store.output_dir / "player_profiles.json"
        if profiles_path.exists():
            with open(profiles_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            store.profiles = {
                pid: PlayerProfile.from_dict(pdata)
                for pid, pdata in data.items()
            }

        # 加载 patterns
        patterns_path = store.output_dir / "pattern_memory.json"
        if patterns_path.exists():
            with open(patterns_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            store.patterns = [PatternEntry.from_dict(p) for p in data]

        # 加载 reflections
        reflections_path = store.output_dir / "agent_self_reflections.json"
        if reflections_path.exists():
            with open(reflections_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            store.reflections = [SelfReflection.from_dict(r) for r in data]

        return store
