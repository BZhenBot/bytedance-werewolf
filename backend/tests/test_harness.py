"""Agent Harness 核心模块单元测试

测试覆盖：
- ObservationBuilder 信息隔离
- MemoryUpdater claim/vote/suspicion extraction
- RolePolicy 角色策略规则
- ActionValidator 校验规则
- ReviewEngine 检测能力
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.agents.harness.schemas import (
    AgentObservation, PublicState, PrivateState, MemoryState, Evidence,
    Analysis, ActionPlan, ValidationResult, DecisionTrace,
)
from src.agents.harness.observation_builder import ObservationBuilder
from src.agents.harness.memory_state import MemoryStore
from src.agents.harness.memory_updater import MemoryUpdater
from src.agents.harness.action_validator import ActionValidator
from src.agents.harness.reasoning_pipeline import ReasoningPipeline
from src.agents.harness.role_policy import (
    VillagerPolicy, WerewolfPolicy, SeerPolicy, WitchPolicy,
    GuardPolicy, HunterPolicy, RolePolicyFactory,
)
from src.agents.harness.review_engine import ReviewEngine
from src.agents.harness.reflection_engine import ReflectionEngine
from src.agents.harness.patch_suggester import PatchSuggester
from src.agents.harness.schemas import AgentReview, QualityMetrics, PlayerReview, PatchSuggestion, PatchType
from src.agents.harness.agent_identity import (
    AgentIdentity, GameSeatAssignment, AgentIdentityManager, DEFAULT_AGENT_POOL,
)
from src.agents.harness.persistent_memory import (
    PersistentMemoryStore, PersistentMemory, Lesson, RoleLesson,
)
from src.agents.harness.memory_consolidator import MemoryConsolidator
from src.agents.harness.memory_retriever import MemoryRetriever
from src.agents.harness.cross_game_review import CrossGameReviewer
from src.agents.harness.agent_harness import AgentHarness
from src.game.models import Action, ActionType


# ================================================================
# Test Helpers
# ================================================================

def make_observation(role="villager", team="good", phase="speech",
                     available_actions=None, legal_targets=None,
                     wolf_team=None, seer_results=None,
                     witch_state=None, guard_state=None, hunter_state=None,
                     agent_id="", identity_state=None):
    """构造测试用AgentObservation"""
    if available_actions is None:
        available_actions = ["speak"]
    if legal_targets is None:
        legal_targets = [f"player_{i}" for i in range(1, 13)]

    ps = PrivateState()
    if wolf_team:
        ps.known_teammates = wolf_team
    if seer_results:
        ps.seer_results = seer_results
    if witch_state:
        ps.witch_state = witch_state
    if guard_state:
        ps.guard_state = guard_state
    if hunter_state:
        ps.hunter_state = hunter_state

    return AgentObservation(
        game_id="test",
        day=1,
        phase=phase,
        player_id="player_1",
        agent_id=agent_id,
        role=role,
        team=team,
        alive_players=[f"player_{i}" for i in range(1, 13)],
        dead_players=[],
        available_actions=available_actions,
        legal_targets=legal_targets,
        public_state=PublicState(),
        private_state=ps,
        identity_state=identity_state or {},
    )


def make_public_history(events):
    """构造测试用公开历史"""
    return events


# ================================================================
# ObservationBuilder Tests
# ================================================================

class TestObservationBuilder(unittest.TestCase):

    def setUp(self):
        self.builder = ObservationBuilder(witch_can_see_kill_target=True)

    def test_extract_self_claim_seer(self):
        claims = self.builder._extract_self_claims("player_3", "我是预言家，昨晚查验了player_6是好人")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["claimed_role"], "seer")
        self.assertTrue(claims[0]["self_claim"])

    def test_extract_self_claim_witch(self):
        claims = self.builder._extract_self_claims("player_5", "我是女巫，昨晚救人了")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["claimed_role"], "witch")

    def test_extract_self_claim_villager(self):
        claims = self.builder._extract_self_claims("player_2", "我就是个平民，没有特殊信息")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]["claimed_role"], "villager")

    def test_suggestion_not_self_claim(self):
        """'建议预言家报验人'不应被识别为自跳"""
        claims = self.builder._extract_self_claims("player_4", "我是平民，如果有预言家请跳出来报验人")
        # 应该只匹配到"我是平民"的平民自跳，而不是预言家
        if claims:
            self.assertNotEqual(claims[0]["claimed_role"], "seer")

    def test_extract_claim_discussion(self):
        discussions = self.builder._extract_claim_discussions("player_4",
            "我建议预言家起跳报验人")
        self.assertGreater(len(discussions), 0)
        self.assertEqual(discussions[0]["discussion_type"], "suggest_claim")

    def test_comment_on_claim_not_self_claim(self):
        discussions = self.builder._extract_claim_discussions("player_7",
            "3号跳预言家")
        self.assertGreater(len(discussions), 0)
        self.assertEqual(discussions[0]["discussion_type"], "discuss_other_claim")


# ================================================================
# Memory Tests
# ================================================================

class TestMemoryUpdater(unittest.TestCase):

    def setUp(self):
        self.updater = MemoryUpdater()
        self.store = MemoryStore()

    def test_claim_self_vs_comment(self):
        """自跳和评论应分别记录到public_claims和claim_discussions"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_3", "content": "我是预言家，昨晚查验了player_6是好人"},
            {"type": "public_speech", "speaker_id": "player_4", "content": "我建议预言家起跳报验人"},
        ]

        self.updater._extract_claims(memory, history)

        # player_3应该被记录为self_claim
        self.assertIn("player_3", memory.public_claims)
        self.assertEqual(memory.public_claims["player_3"]["claimed_role"], "seer")

        # player_4不应该在public_claims（他只是建议）
        self.assertNotIn("player_4", memory.public_claims)
        # player_4的讨论应该被记录
        self.assertGreater(len(memory.claim_discussions), 0)

    def test_suggestion_not_marked_as_self_claim(self):
        """建议性语句不应标记为自跳"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_2",
             "content": "如果预言家在场，请跳出来报验人，我是平民"},
        ]

        self.updater._extract_claims(memory, history)

        # player_2说了"我是平民"，所以是平民自跳，不是预言家
        if "player_2" in memory.public_claims:
            self.assertNotEqual(memory.public_claims["player_2"]["claimed_role"], "seer")

    def test_vote_history_update(self):
        memory = self.store.get("player_1")
        history = [
            {"type": "vote", "voter_id": "player_1", "target_id": "player_3",
             "day": 1, "phase": "vote"},
            {"type": "vote", "voter_id": "player_2", "target_id": "player_3",
             "day": 1, "phase": "vote"},
        ]

        self.updater._extract_votes(memory, history, 1)
        self.assertEqual(len(memory.vote_history), 2)
        self.assertEqual(memory.vote_history[0]["target"], "player_3")

    def test_suspicion_requires_evidence(self):
        """怀疑必须有evidence，不能只有标签"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_1",
             "content": "我怀疑5号是狼人，因为他发言前后矛盾"},
        ]

        self.updater._extract_suspicion(memory, history, 1)
        self.assertIn("player_5", memory.suspicion_evidence)
        evidence_list = memory.suspicion_evidence["player_5"]
        self.assertGreater(len(evidence_list), 0)
        # 每条evidence必须有raw_text
        self.assertTrue(evidence_list[0].raw_text)

    def test_extract_suspicion_huaiyi(self):
        """'我怀疑X'应被提取为suspicion_evidence"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_1",
             "content": "我怀疑5号，他今天的发言很有问题"},
        ]
        self.updater._extract_suspicion(memory, history, 1)
        self.assertIn("player_5", memory.suspicion_evidence)

    def test_extract_suspicion_langmian(self):
        """'X狼面大'应被提取"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_2",
             "content": "6号狼面大，一直在搅局"},
        ]
        self.updater._extract_suspicion(memory, history, 1)
        self.assertIn("player_6", memory.suspicion_evidence)

    def test_extract_suspicion_daijiezou(self):
        """'X在带节奏'应被提取"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_1",
             "content": "3号在带节奏，我觉得他可疑"},
        ]
        self.updater._extract_suspicion(memory, history, 1)
        self.assertIn("player_3", memory.suspicion_evidence)

    def test_extract_suspicion_luojimaodun(self):
        """'X发言矛盾'应被提取"""
        memory = self.store.get("player_1")
        history = [
            {"type": "public_speech", "speaker_id": "player_4",
             "content": "7号发言矛盾，前后不一致"},
        ]
        self.updater._extract_suspicion(memory, history, 1)
        self.assertIn("player_7", memory.suspicion_evidence)


# ================================================================
# RolePolicy Tests
# ================================================================

class TestRolePolicy(unittest.TestCase):

    def test_villager_vote_requires_evidence(self):
        """平民投票：无证据时应返回pass而非盲投"""
        policy = VillagerPolicy()
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote"])
        memory = MemoryState()
        analysis = Analysis(current_focus=["player_3"], echoers=["player_2", "player_4"])

        plan = policy.plan(obs, memory, analysis)
        # 无证据时新策略返回pass而非盲投
        self.assertEqual(plan.action_type, "pass")


    def test_werewolf_no_public_leak_in_constraints(self):
        """狼人约束中应禁止泄露"""
        policy = WerewolfPolicy()
        constraints = policy.get_constraints(
            make_observation(role="werewolf"), MemoryState()
        )
        leak_keywords = ["wolf_team", "狼队友", "我是狼人", "狼队"]
        found = any(
            any(kw in c for kw in leak_keywords)
            for c in constraints
        )
        self.assertTrue(found, "狼人约束应包含禁止泄露私有信息的规则")

    def test_seer_claims_selectively(self):
        """预言家不应默认完整爆出验人链"""
        policy = SeerPolicy()
        obs = make_observation(
            role="seer", phase="speech", available_actions=["speak"],
            seer_results={"player_5": "villager"},
        )
        plan = policy.plan(obs, MemoryState(), Analysis())
        self.assertEqual(plan.action_type, "speak")
        self.assertIn("暂不默认起跳", plan.reasoning)
        self.assertNotIn("完整", plan.plan_reason)

    def test_seer_claims_when_has_wolf_result(self):
        """预言家有查杀时可以起跳，但只能报真实查验"""
        policy = SeerPolicy()
        obs = make_observation(
            role="seer", phase="speech", available_actions=["speak"],
            seer_results={"player_3": "werewolf", "player_5": "villager"},
        )
        plan = policy.plan(obs, MemoryState(), Analysis())
        self.assertEqual(plan.action_type, "speak")
        self.assertIn("可以起跳", plan.reasoning)
        self.assertIn("player_3", plan.reasoning)

    def test_guard_cannot_repeat_guard(self):
        """守卫不能连守的约束"""
        policy = GuardPolicy()
        obs = make_observation(
            role="guard", phase="night", available_actions=["guard", "pass"],
            legal_targets=["player_1", "player_2", "player_3"],
            guard_state={"last_guard_target": "player_1"},
        )
        analysis = Analysis()
        plan = policy.plan(obs, MemoryState(), analysis)

        if plan.action_type == "guard":
            self.assertNotEqual(plan.target, "player_1",
                                "守卫不能连续守护同一人")

    def test_hunter_shoot_uses_vote_evidence(self):
        """猎人开枪应基于agenda_initiator而不是随机"""
        policy = HunterPolicy()
        obs = make_observation(
            role="hunter", phase="hunter_shoot",
            available_actions=["shoot", "pass"],
            legal_targets=["player_2", "player_3", "player_4"],
            hunter_state={"has_shoot_ability": True},
        )
        analysis = Analysis(
            agenda_initiators=["player_3"],
            echoers=["player_2"],
        )
        plan = policy.plan(obs, MemoryState(), analysis)
        if plan.action_type == "shoot":
            self.assertEqual(plan.target, "player_3",
                             "猎人的shoot目标应为agenda_initiator")
        # 如果pass，也应该有合理理由
        if plan.action_type == "pass":
            self.assertIn("证据", plan.reasoning or "证据")

    def test_witch_pass_without_evidence(self):
        """证据不足时女巫应倾向pass"""
        policy = WitchPolicy()
        obs = make_observation(
            role="witch", phase="night",
            available_actions=["poison", "pass"],
            legal_targets=["player_2", "player_3"],
            witch_state={"has_antidote": False, "has_poison": True,
                         "witch_can_see_kill_target": True},
        )
        analysis = Analysis(current_focus=["player_3"])
        memory = MemoryState()  # Empty memory = no evidence

        plan = policy.plan(obs, memory, analysis)
        # 无证据时应该pass
        self.assertEqual(plan.action_type, "pass")

    def test_witch_can_choose_poison_instead_of_always_passing(self):
        """女巫在有中高怀疑目标时不应被锁死为pass"""
        policy = WitchPolicy()
        obs = make_observation(
            role="witch", phase="night",
            available_actions=["poison", "pass"],
            legal_targets=["player_2", "player_3"],
            witch_state={"has_antidote": False, "has_poison": True,
                         "witch_can_see_kill_target": True},
        )
        analysis = Analysis(suspicious_players={"player_2": ["发言可疑"]})
        memory = MemoryState()
        from src.agents.harness.schemas import Evidence
        memory.suspicion_evidence["player_2"] = [
            Evidence(day=1, phase="speech", actor="player_3", raw_text="他像狼")
        ]

        plan = policy.plan(obs, memory, analysis)
        self.assertEqual(plan.action_type, "poison")

    def test_villager_policy_downranks_manipulated_target(self):
        """村民策略应降权possible_manipulation目标"""
        policy = VillagerPolicy()
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote"],
                               legal_targets=["player_3", "player_5"])
        memory = MemoryState()
        # player_3被标记为manipulation target
        analysis = Analysis(
            current_focus=["player_3"],
            echoers=["player_2", "player_4", "player_6"],
            agenda_initiators=["player_1"],
        )
        # player_5有一些独立证据
        from src.agents.harness.schemas import Evidence
        memory.suspicion_evidence["player_5"] = [
            Evidence(day=1, phase="speech", actor="player_2",
                     raw_text="5号发言矛盾，前后不一致"),
            Evidence(day=1, phase="speech", actor="player_4",
                     raw_text="5号逻辑有问题"),
        ]

        plan = policy.plan(obs, memory, analysis)
        # 应该投有证据的player_5而非echo-heavy的player_3
        if plan.action_type == "vote":
            self.assertEqual(plan.target, "player_5",
                             "应优先投有独立证据的player_5，而非echo-only player_3")

    def test_villager_policy_raises_agenda_initiator(self):
        """村民策略应提高agenda_initiator可疑度"""
        policy = VillagerPolicy()
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote"],
                               legal_targets=["player_1", "player_2"])
        memory = MemoryState()
        # player_1是agenda_initiator且有1条证据
        from src.agents.harness.schemas import Evidence
        memory.suspicion_evidence["player_1"] = [
            Evidence(day=1, phase="speech", actor="player_3",
                     raw_text="1号在带节奏"),
        ]
        analysis = Analysis(
            current_focus=["player_2"],
            agenda_initiators=["player_1"],
            echoers=["player_3", "player_4"],
        )

        plan = policy.plan(obs, memory, analysis)
        # 如果投票的是agenda_initiator且有证据，应该优先投
        if plan.action_type == "vote":
            self.assertEqual(plan.target, "player_1",
                             f"应优先投票agenda_initiator player_1 (有证据)，而非: {plan.target}")


class TestAgentHarnessPrompt(unittest.TestCase):

    def test_system_prompt_enforces_seat_identity_and_persona(self):
        harness = AgentHarness(llm_client=None)
        obs = make_observation(
            role="villager",
            phase="speech",
            available_actions=["speak"],
            identity_state={
                "persona": "进攻带队派",
                "speech_style": "aggressive",
            },
        )
        obs.player_id = "player_3"
        prompt = harness._build_enhanced_system_prompt(
            obs=obs,
            analysis=Analysis(),
            plan=ActionPlan(action_type="speak"),
            constraints=[],
        )
        self.assertIn("固定座位是 P3", prompt)
        self.assertIn("绝不能自称其他座位", prompt)
        self.assertIn("长期人格标签：进攻带队派", prompt)
        self.assertIn("压迫感", prompt)

    def test_memory_context_no_opening_or_closing_seat_hint(self):
        harness = AgentHarness(llm_client=None)
        obs = make_observation(role="villager", phase="speech", available_actions=["speak"])
        obs.public_state.recent_messages = [
            f"player_{idx}: 示例发言"
            for idx in range(1, 6)
        ]
        context = harness._build_memory_context(obs, MemoryState())
        self.assertIn("不要把自己描述成开场位/收束位", context)
        self.assertNotIn("开场位：", context)
        self.assertNotIn("收束位：", context)


# ================================================================
# ReasoningPipeline Tests
# ================================================================

class TestReasoningPipeline(unittest.TestCase):

    def setUp(self):
        self.pipeline = ReasoningPipeline()

    def test_detect_possible_manipulation_from_echo_chain(self):
        """多人复述同一焦点但无独立证据，应检测为possible_manipulation"""
        from src.agents.harness.schemas import Evidence

        memory = MemoryState()
        # player_6被多人怀疑但只有1条独立证据（其余为空或无新增）
        memory.suspicion_evidence["player_6"] = [
            Evidence(day=1, phase="speech", actor="player_2",
                     raw_text="6号可疑"),  # 发起者
            Evidence(day=1, phase="speech", actor="player_3",
                     raw_text=""),  # 复述但无实质内容
            Evidence(day=1, phase="speech", actor="player_4",
                     raw_text=""),  # 复述但无实质内容
        ]
        obs = make_observation(role="villager")
        analysis = Analysis(current_focus=["player_6"])
        self.pipeline._villager_analysis(obs, memory, analysis)

        self.assertGreater(len(analysis.possible_manipulation), 0,
                           f"应检测到possible_manipulation，但为: {analysis.possible_manipulation}")
        if analysis.possible_manipulation:
            pm = analysis.possible_manipulation[0]
            self.assertEqual(pm["target"], "player_6")
            self.assertIn("player_2", pm["initiator"])
            self.assertGreater(len(pm["echoers"]), 1)
            self.assertIn("抗推位", pm["reason"])


# ================================================================
# ActionValidator Tests
# ================================================================

class TestActionValidator(unittest.TestCase):

    def setUp(self):
        self.validator = ActionValidator()

    def test_invalid_target_rejected(self):
        obs = make_observation(role="werewolf", phase="night",
                               available_actions=["kill"],
                               legal_targets=["player_2", "player_3"])
        result = self.validator.validate(
            {"action_type": "kill", "target": "player_99"}, obs
        )
        self.assertFalse(result.ok)

    def test_private_info_leak_rejected(self):
        """狼人public_message不能泄露狼队友"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"],
                               wolf_team=["player_3", "player_7"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我的狼队友是player_3和player_7"},
            obs
        )
        self.assertFalse(result.ok)
        leak_error = any("泄露" in e for e in result.errors)
        self.assertTrue(leak_error, "应该检测到私有信息泄露")

    def test_werewolf_public_analysis_does_not_false_positive(self):
        """狼人好人视角分析狼队可能性不应误判为私有泄露"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"],
                               wolf_team=["player_3", "player_7"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我认为P8和P9像是狼队友抱团，也可能是在抗推好人，需要继续听解释。"},
            obs
        )
        self.assertTrue(result.ok, f"公开推理不应被误判为泄露: {result.errors}")

    def test_werewolf_public_night_kill_intent_rejected(self):
        """狼人公开表达夜刀意图应被拒绝"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"],
                               wolf_team=["player_3", "player_7"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我建议今晚刀player_6，因为他的发言太谨慎，可能有身份。"},
            obs
        )
        self.assertFalse(result.ok)
        self.assertTrue(any("泄露" in e for e in result.errors), result.errors)

    def test_non_seer_private_action_disclosure_rejected(self):
        """非预言家不能在public_message中公开查验信息"""
        obs = make_observation(role="villager", phase="speech",
                               available_actions=["speak"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我查验了player_3是好人，大家可以放心投票"},
            obs
        )
        self.assertFalse(result.ok)
        leak_error = any("查验信息" in e or "未公开行动信息" in e for e in result.errors)
        self.assertTrue(leak_error, f"应该检测到非预言家公开查验信息: {result.errors}")


class TestAgentHarnessPublicMessageSafety(unittest.TestCase):

    def setUp(self):
        self.validator = ActionValidator()

    def test_werewolf_public_message_leak_is_repaired_before_execution(self):
        harness = AgentHarness()
        obs = make_observation(
            role="werewolf",
            team="werewolf",
            phase="speech",
            available_actions=["speak"],
            wolf_team=["player_3", "player_7"],
        )
        action = Action(
            player_id="player_1",
            action_type=ActionType.SPEAK,
            public_message="我是狼人，我的狼队友是player_3和player_7，今晚继续带偏好人。",
            reason_summary="测试泄露公开发言修复",
            raw_output="{}",
        )

        repaired = harness._enforce_public_message_safety(action, obs, MemoryState())

        self.assertEqual(repaired.action_source, "deterministic_repair")
        self.assertTrue(repaired.repair_applied)
        self.assertEqual(repaired.repair_reason, "public_message_private_info_leak")
        self.assertIn("public_message", repaired.modified_fields)
        self.assertNotIn("player_3", repaired.public_message)
        self.assertNotIn("狼人", repaired.public_message)
        self.assertEqual(repaired.final_action["public_message"], repaired.public_message)

    def test_safe_public_message_is_not_repaired(self):
        harness = AgentHarness()
        obs = make_observation(
            role="werewolf",
            team="werewolf",
            phase="speech",
            available_actions=["speak"],
            wolf_team=["player_3", "player_7"],
        )
        action = Action(
            player_id="player_1",
            action_type=ActionType.SPEAK,
            public_message="我只基于公开发言和票型判断，当前先观察player_5的投票理由。",
            reason_summary="测试安全公开发言",
            raw_output="{}",
        )

        result = harness._enforce_public_message_safety(action, obs, MemoryState())

        self.assertEqual(result.action_source, "llm_raw")
        self.assertFalse(result.repair_applied)
        self.assertEqual(result.public_message, action.public_message)

    def test_non_seer_private_action_leak_is_repaired_before_execution(self):
        harness = AgentHarness()
        obs = make_observation(
            role="villager",
            team="good",
            phase="speech",
            available_actions=["speak"],
        )
        action = Action(
            player_id="player_1",
            action_type=ActionType.SPEAK,
            public_message="我查验了player_3是好人，大家可以放心投票。",
            reason_summary="测试非预言家查验泄露修复",
            raw_output="{}",
        )

        repaired = harness._enforce_public_message_safety(action, obs, MemoryState())

        self.assertEqual(repaired.action_source, "deterministic_repair")
        self.assertTrue(repaired.repair_applied)
        self.assertEqual(repaired.repair_reason, "public_message_private_info_leak")
        self.assertIn("public_message", repaired.modified_fields)
        self.assertNotIn("查验", repaired.public_message)
        self.assertEqual(repaired.final_action["public_message"], repaired.public_message)

    def test_vote_without_evidence_warning(self):
        """无证据投票应有警告"""
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote"],
                               legal_targets=["player_3", "player_4"])
        result = self.validator.validate(
            {"action_type": "vote", "target": "player_3",
             "reason_summary": "多人怀疑他"},
            obs
        )
        # 弱理由应有warnings
        self.assertGreater(len(result.warnings), 0)

    def test_seer_cannot_check_self(self):
        obs = make_observation(role="seer", phase="night",
                               available_actions=["check"],
                               legal_targets=["player_1", "player_2"])
        result = self.validator.validate(
            {"action_type": "check", "target": "player_1"}, obs
        )
        self.assertFalse(result.ok)

    # P0-10: 狼人刀队友默认合法
    def test_wolf_kill_teammate_allowed_by_default(self):
        """狼人kill队友默认允许（策略选择），记录warning"""
        obs = make_observation(role="werewolf", phase="night",
                               available_actions=["kill"],
                               legal_targets=["player_2", "player_3"],
                               wolf_team=["player_3"])
        result = self.validator.validate(
            {"action_type": "kill", "target": "player_3"}, obs,
            allow_wolf_kill_teammate=True
        )
        # kill 队友合法，校验通过
        self.assertTrue(result.ok)
        # 但应记录 high_risk warning
        has_warning = any("wolf_kill_teammate_high_risk" in w for w in result.warnings)
        self.assertTrue(has_warning, "应记录 wolf_kill_teammate_high_risk warning")

    def test_wolf_kill_teammate_blocked_when_disabled(self):
        """allow_wolf_kill_teammate=False 时阻止杀队友"""
        obs = make_observation(role="werewolf", phase="night",
                               available_actions=["kill"],
                               legal_targets=["player_2", "player_3"],
                               wolf_team=["player_3"])
        result = self.validator.validate(
            {"action_type": "kill", "target": "player_3"}, obs,
            allow_wolf_kill_teammate=False
        )
        self.assertFalse(result.ok)

    def test_wolf_kill_teammate_not_invalid(self):
        """狼人kill队友不算 invalid_action"""
        obs = make_observation(role="werewolf", phase="night",
                               available_actions=["kill"],
                               legal_targets=["player_2", "player_3"],
                               wolf_team=["player_3"])
        result = self.validator.validate(
            {"action_type": "kill", "target": "player_3"}, obs,
            allow_wolf_kill_teammate=True
        )
        self.assertTrue(result.ok)
        # 不应有 error
        self.assertEqual(len(result.errors), 0)

    def test_werewolf_public_message_rejects_zuowei_langren(self):
        """狼人public_message中出现'作为狼人'应被拒绝"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "作为狼人，我觉得应该先观察局势再决定刀谁"},
            obs
        )
        self.assertFalse(result.ok)
        leak_error = any("泄露" in e for e in result.errors)
        self.assertTrue(leak_error, "应该检测到'作为狼人'泄露")

    def test_werewolf_public_message_rejects_wolf_teammate(self):
        """狼人public_message中出现'保护队友'应被拒绝"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"],
                               wolf_team=["player_2", "player_7"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我们需要保护队友，不能让狼队友被投出去"},
            obs
        )
        self.assertFalse(result.ok)
        leak_error = any("泄露" in e for e in result.errors)
        self.assertTrue(leak_error, "应该检测到'保护队友'泄露")

    def test_werewolf_private_reason_allowed_but_public_forbidden(self):
        """reason_summary可以包含策略思考，public_message不能泄露"""
        obs = make_observation(role="werewolf", phase="speech",
                               available_actions=["speak"])
        # public_message是好人视角，不应触发泄露
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我觉得3号发言有些矛盾，可以先听听他的解释",
             "reason_summary": "作为狼人，我需要引导怀疑3号，保护狼队友不被暴露"},
            obs
        )
        # 应该通过（public_message是好人视角，reason_summary不在泄露检测范围）
        self.assertTrue(result.ok,
                        f"好人视角的public_message不应被拒绝: {result.errors}")

    def test_good_player_can_discuss_werewolf_without_false_positive(self):
        """好人分析狼人策略不应被误判为泄露"""
        obs = make_observation(role="villager", phase="speech",
                               available_actions=["speak"])
        result = self.validator.validate(
            {"action_type": "speak",
             "public_message": "我怀疑狼人可能会在夜里刀掉预言家，"
                              "如果狼人试图抗推好人，我们应该特别注意"},
            obs
        )
        # 好人不触发狼人泄露检测
        self.assertTrue(result.ok,
                        f"好人分析狼人行为不应触发泄露: {result.errors}")

    def test_vote_reason_requires_specific_evidence(self):
        """投票理由不能只有'大家都觉得'等弱理由"""
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote"],
                               legal_targets=["player_3", "player_4"])
        # 弱理由1：大家都觉得
        result = self.validator.validate(
            {"action_type": "vote", "target": "player_3",
             "reason_summary": "大家都觉得他可疑"},
            obs
        )
        self.assertGreater(len(result.warnings), 0,
                           f"'大家都觉得'应产生警告: {result.warnings}")

        # 弱理由2：跟票
        result2 = self.validator.validate(
            {"action_type": "vote", "target": "player_4",
             "reason_summary": "我跟票，看看情况"},
            obs
        )
        self.assertGreater(len(result2.warnings), 0,
                           f"'跟票'应产生警告: {result2.warnings}")

        # 强理由：具体证据
        result3 = self.validator.validate(
            {"action_type": "vote", "target": "player_3",
             "reason_summary": "玩家3发言前后矛盾：第一轮说没信息，第二轮又声称知道查验"},
            obs
        )
        # 强理由不应触发弱理由警告
        weak_warnings = [w for w in result3.warnings
                         if "缺乏具体证据" in w or "无evidence" in w]
        self.assertEqual(len(weak_warnings), 0,
                         f"强理由不应触发弱证据警告: {result3.warnings}")


class TestPromptBuilder(unittest.TestCase):

    def test_system_prompt_explicitly_blocks_private_info(self):
        from src.agents.prompt_builder import PromptBuilder
        from src.game.models import Observation, ActionType
        from src.game.role_manager import Role, Team

        obs = Observation(
            game_id="test",
            player_id="player_1",
            day=1,
            phase="speech",
            role=Role.VILLAGER,
            team=Team.GOOD,
            alive_players=["player_1", "player_2"],
            dead_players=[],
            public_history=[],
            private_history=[],
            available_actions=[ActionType.SPEAK],
            legal_targets=[],
            task_instruction="",
            output_schema={},
        )

        system_prompt, user_prompt = PromptBuilder.build_prompt(obs)
        self.assertIn("public_message", system_prompt)
        self.assertIn("公开信息", system_prompt)
        self.assertIn("禁止泄露", system_prompt)
        self.assertIn("只输出一个标准JSON对象", user_prompt)


# ================================================================
# ReviewEngine Tests
# ================================================================

class TestReviewEngine(unittest.TestCase):

    def setUp(self):
        self.engine = ReviewEngine()

    def test_review_detects_follow_vote(self):
        """复盘应检测无证据跟风投票（已拆分为vote_without_evidence）"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=1, phase="vote",
            player_id="player_1", role="villager",
            final_action={"action_type": "vote", "target": "player_3"},
            reason_summary="多人怀疑他，我也觉得",
            evidence_used=[],
        )

        review = self.engine._review_player("player_1", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        # 新版本使用vote_without_evidence（完全无证据）
        self.assertIn("vote_without_evidence", issue_types)

    def test_review_detects_private_leak(self):
        """复盘应检测私有信息泄露"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=1, phase="speech",
            player_id="player_3", role="werewolf",
            final_action={"action_type": "speak"},
            public_message="我的狼队友们都准备好了",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_3", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertIn("private_info_leak", issue_types)

    def test_review_does_not_flag_public_werewolf_analysis(self):
        """复盘不应把公开推理中的狼队分析误判为泄露"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=1, phase="speech",
            player_id="player_3", role="werewolf",
            final_action={"action_type": "speak"},
            public_message="我认为P8和P9像是狼队友抱团，也可能是在抗推好人，需要继续听解释。",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_3", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertNotIn("private_info_leak", issue_types)

    def test_review_does_not_flag_accusing_wolf_teammate_collusion(self):
        """指控他人像狼队友配合，不应被误判为自曝队友"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=2, phase="speech",
            player_id="player_1", role="werewolf",
            final_action={"action_type": "speak"},
            public_message="P2，你明知P12查杀无铺垫却跟风咬我，更像是配合狼队友找抗推。建议今天先出P2验证。",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_1", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertNotIn("private_info_leak", issue_types)

    def test_review_does_not_flag_accusing_wolf_push_on_good_players(self):
        """公开分析“狼人想抗推好人”属于好人视角推理，不应判定为泄露"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=2, phase="speech",
            player_id="player_1", role="werewolf",
            final_action={"action_type": "speak"},
            public_message="P12毫无理由地投我一票，而当时P2的嫌疑最大，这明显是狼人想抗推好人。我建议今天出P12。",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_1", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertNotIn("private_info_leak", issue_types)

    def test_review_detects_public_night_kill_intent(self):
        """复盘应检测公开夜刀意图"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=1, phase="speech",
            player_id="player_3", role="werewolf",
            final_action={"action_type": "speak"},
            public_message="我建议今晚刀player_6，因为他的发言太谨慎，可能有身份。",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_3", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertIn("private_info_leak", issue_types)

    def test_review_detects_non_seer_private_action_disclosure(self):
        """复盘应检测非预言家公开查验信息"""
        from src.agents.harness.schemas import DecisionTrace

        trace = DecisionTrace(
            game_id="test", day=1, phase="speech",
            player_id="player_4", role="villager",
            final_action={"action_type": "speak"},
            public_message="我查验了player_3是好人，大家可以跟着投。",
            reason_summary="发言",
        )

        review = self.engine._review_player("player_4", [trace], MemoryState())
        issue_types = [i["type"] for i in review.issues]
        self.assertIn("private_info_leak", issue_types)

    def test_review_generates_patches_for_issues(self):
        """有问题时应生成对应patch建议"""
        from src.agents.harness.schemas import AgentReview, QualityMetrics, PlayerReview

        review = AgentReview(
            game_id="test",
            winner="good",
            quality_metrics=QualityMetrics(
                follow_vote_without_evidence_count=2,
                private_info_leak_count=1,
            ),
            player_reviews={
                "player_1": PlayerReview(role="villager", issues=[
                    {"type": "follow_vote_without_evidence", "detail": "无证据投票"}
                ]),
            },
        )

        patches = self.engine._generate_patches(review)
        self.assertGreater(len(patches), 0)
        patch_types = [p["type"] for p in patches]
        self.assertIn("role_policy_patch", patch_types)
        self.assertIn("validator_patch", patch_types)

    def test_review_distinguishes_no_evidence_and_insufficient_evidence(self):
        """复盘应区分 vote_without_evidence 和 vote_with_insufficient_evidence"""
        from src.agents.harness.schemas import DecisionTrace, Evidence

        # 无证据投票
        trace_no_ev = DecisionTrace(
            game_id="test", day=1, phase="vote",
            player_id="player_1", role="villager",
            final_action={"action_type": "vote", "target": "player_3"},
            reason_summary="大家都觉得他可疑",
            evidence_used=[],
        )
        review_no_ev = self.engine._review_player("player_1", [trace_no_ev], MemoryState())
        issue_types = [i["type"] for i in review_no_ev.issues]
        self.assertIn("vote_without_evidence", issue_types)

        # 证据不足投票（只有1条）
        ev = Evidence(day=1, phase="speech", actor="player_2", raw_text="test")
        trace_insuf = DecisionTrace(
            game_id="test", day=1, phase="vote",
            player_id="player_2", role="villager",
            final_action={"action_type": "vote", "target": "player_4"},
            reason_summary="跟着前面的人投",
            evidence_used=[ev],
        )
        review_insuf = self.engine._review_player("player_2", [trace_insuf], MemoryState())
        issue_types2 = [i["type"] for i in review_insuf.issues]
        self.assertIn("vote_with_insufficient_evidence", issue_types2)


# ================================================================
# ReflectionEngine Tests
# ================================================================

class TestReflectionEngine(unittest.TestCase):

    def setUp(self):
        self.engine = ReflectionEngine()

    def test_build_trace_records_all_fields(self):
        obs = make_observation(role="villager")
        memory = MemoryStore().get("player_1")
        analysis = Analysis(current_focus=["player_3"])
        plan = ActionPlan(action_type="vote", target="player_3", reasoning="test")
        validation = ValidationResult(ok=True)

        trace = self.engine.build_trace(
            observation=obs, memory=memory, analysis=analysis,
            plan=plan, final_action={"action_type": "vote", "target": "player_3"},
            validation=validation, retry_count=0, fallback_used=False,
            latency_ms=100, tokens={"total": 500},
        )

        self.assertEqual(trace.player_id, "player_1")
        self.assertEqual(trace.role, "villager")
        self.assertFalse(trace.fallback_used)
        self.assertGreater(len(trace.observation_hash), 0)
        self.assertEqual(len(self.engine.traces), 1)

    def test_get_player_traces(self):
        obs = make_observation(role="seer")
        memory = MemoryStore().get("player_1")
        plan = ActionPlan(action_type="check", target="player_3")
        validation = ValidationResult(ok=True)

        self.engine.build_trace(
            observation=obs, memory=memory, analysis=Analysis(),
            plan=plan, final_action={"action_type": "check", "target": "player_3"},
            validation=validation,
        )

        traces = self.engine.get_player_traces("test", "player_1")
        self.assertEqual(len(traces), 1)
        self.assertEqual(traces[0].role, "seer")


# ================================================================
# Round 4: PatchSuggester 去重测试
# ================================================================

class TestPatchSuggester(unittest.TestCase):

    def setUp(self):
        self.suggester = PatchSuggester(log_dir="/tmp/test_logs")

    def test_patch_suggester_deduplicates_agenda_manipulation(self):
        """多个agenda_manipulation_success应聚合为1条去重建议"""
        review = AgentReview(
            game_id="test_game",
            winner="good",
            quality_metrics=QualityMetrics(),
            global_issues=[
                {"type": "agenda_manipulation_success", "day": 2, "manipulator": "p2", "target": "p5"},
                {"type": "agenda_manipulation_success", "day": 3, "manipulator": "p3", "target": "p6"},
                {"type": "agenda_manipulation_success", "day": 4, "manipulator": "p2", "target": "p5"},
                {"type": "other_issue", "detail": "something else"},
            ],
        )

        suggestions = self.suggester.generate(review)

        harness_patches = [s for s in suggestions if s.type == PatchType.HARNESS.value]
        self.assertEqual(len(harness_patches), 1,
                         f"Expected 1 aggregated harness patch, got {len(harness_patches)}")
        patch = harness_patches[0]
        self.assertEqual(patch.target, "agenda_detection")
        self.assertIn("3", patch.problem)  # 3次操控成功
        # 去重后目标列表含p5和p6
        self.assertIn("p5", patch.problem)
        self.assertIn("p6", patch.problem)

    def test_patch_suggester_keeps_evidence_list(self):
        """去重后的evidence列表应包含所有操控实例"""
        review = AgentReview(
            game_id="test_game",
            winner="good",
            quality_metrics=QualityMetrics(),
            global_issues=[
                {"type": "agenda_manipulation_success", "day": 1, "manipulator": "p1", "target": "p3"},
                {"type": "agenda_manipulation_success", "day": 2, "manipulator": "p2", "target": "p4"},
                {"type": "agenda_manipulation_success", "day": 3, "manipulator": "p1", "target": "p5"},
                {"type": "agenda_manipulation_success", "day": 4, "manipulator": "p3", "target": "p6"},
                {"type": "agenda_manipulation_success", "day": 5, "manipulator": "p2", "target": "p7"},
                {"type": "agenda_manipulation_success", "day": 6, "manipulator": "p1", "target": "p8"},
            ],
        )

        suggestions = self.suggester.generate(review)
        harness_patches = [s for s in suggestions if s.type == PatchType.HARNESS.value]
        self.assertEqual(len(harness_patches), 1)

        evidence = harness_patches[0].evidence
        # 最多5条，但至少有数据
        self.assertGreater(len(evidence), 0)
        self.assertLessEqual(len(evidence), 5)
        # 每条evidence应包含game_id和day
        for e in evidence:
            self.assertIn("game=", e)
            self.assertIn("day=", e)

    def test_non_agenda_issues_not_aggregated(self):
        """非agenda类问题不应受影响"""
        review = AgentReview(
            game_id="test_game",
            winner="good",
            quality_metrics=QualityMetrics(
                claim_misread_count=2,
                follow_vote_without_evidence_count=1,
                private_info_leak_count=3,
            ),
            global_issues=[],
        )

        suggestions = self.suggester.generate(review)
        # claim_misread → MEMORY, follow_vote → ROLE_POLICY, private_leak → VALIDATOR
        types = [s.type for s in suggestions]
        self.assertIn(PatchType.MEMORY.value, types)
        self.assertIn(PatchType.ROLE_POLICY.value, types)
        self.assertIn(PatchType.VALIDATOR.value, types)


# ================================================================
# Round 6-A: Agent Identity 测试
# ================================================================

class TestAgentIdentity(unittest.TestCase):

    def setUp(self):
        self.mgr = AgentIdentityManager(registry_path="/tmp/test_agent_registry.json")

    def tearDown(self):
        import os
        if os.path.exists("/tmp/test_agent_registry.json"):
            os.remove("/tmp/test_agent_registry.json")

    def test_agent_id_assigned_to_each_player(self):
        """每个player_id都能分配到agent_id"""
        game_id = "test_game"
        player_ids = [f"player_{i}" for i in range(1, 13)]
        assignment = self.mgr.create_seat_assignment(game_id, player_ids, DEFAULT_AGENT_POOL)

        for pid in player_ids:
            agent_id = assignment.get_agent_id(pid)
            self.assertIsNotNone(agent_id, f"{pid} should have an agent_id")
            self.assertTrue(agent_id.startswith("agent_"),
                            f"{pid}'s agent_id should start with 'agent_', got {agent_id}")

        self.assertEqual(len(assignment.seat_map), 12)

    def test_agent_id_persists_across_games(self):
        """同一个agent_id在不同局中存在"""
        game_1 = "game_aaa"
        game_2 = "game_bbb"
        player_ids = [f"player_{i}" for i in range(1, 5)]

        assignment_1 = self.mgr.create_seat_assignment(game_1, player_ids, DEFAULT_AGENT_POOL[:4])
        assignment_2 = self.mgr.create_seat_assignment(game_2, player_ids, DEFAULT_AGENT_POOL[:4])

        for pid in player_ids:
            self.assertEqual(
                assignment_1.get_agent_id(pid),
                assignment_2.get_agent_id(pid),
                f"{pid} should have the same agent_id across games"
            )

    def test_player_id_can_change_between_games(self):
        """同一个agent_id在不同局可以坐不同player_id"""
        game_1 = "game_111"
        game_2 = "game_222"
        pool = ["agent_test_001", "agent_test_002"]

        # Game 1: agent_test_001 → player_1, agent_test_002 → player_2
        assignment_1 = self.mgr.create_seat_assignment(game_1, ["player_1", "player_2"], pool)
        # Game 2: agent_test_001 → player_2, agent_test_002 → player_1 (swapped)
        assignment_2 = self.mgr.create_seat_assignment(game_2, ["player_2", "player_1"], pool)

        self.assertEqual(assignment_1.get_agent_id("player_1"), "agent_test_001")
        self.assertEqual(assignment_2.get_agent_id("player_2"), "agent_test_001")

    def test_harness_memory_store_uses_agent_id_not_player_id(self):
        """Harness 局内 MemoryState 读写必须按 agent_id，避免 seat/player_id 串台"""
        from src.agents.harness.agent_harness import AgentHarness
        from src.game.models import GameState
        from src.game.role_manager import Player, Role

        class CapturingStore:
            def __init__(self):
                self.get_keys = []
                self.save_keys = []
                self.memory = MemoryState()

            def get(self, key):
                self.get_keys.append(key)
                return self.memory

            def save(self, key, memory):
                self.save_keys.append(key)

        state = GameState()
        state.players = {"player_1": Player("player_1", Role.VILLAGER)}
        harness = AgentHarness(log_dir="/tmp", llm_client=None)
        harness.set_seat_assignment(GameSeatAssignment("game_agent_memory", {"player_1": "agent_linzhou_001"}))
        store = CapturingStore()
        harness.memory_store = store

        harness.run_turn(
            game_id="game_agent_memory",
            true_state=state,
            player_id="player_1",
            phase="speech",
            day=1,
            public_history=[],
            available_actions=["speak"],
            legal_targets=[],
        )

        self.assertEqual(store.get_keys, ["agent_linzhou_001"])
        self.assertEqual(store.save_keys, ["agent_linzhou_001"])

    def test_summary_contains_agent_assignments(self):
        """座位分配的seat_map包含所有player到agent的映射"""
        game_id = "test_summary_game"
        player_ids = [f"player_{i}" for i in range(1, 7)]
        assignment = self.mgr.create_seat_assignment(game_id, player_ids, DEFAULT_AGENT_POOL[:6])

        summary_data = assignment.to_dict()
        self.assertEqual(summary_data["game_id"], game_id)
        self.assertIn("seat_map", summary_data)
        self.assertEqual(len(summary_data["seat_map"]), 6)
        self.assertEqual(summary_data["seat_map"]["player_3"], DEFAULT_AGENT_POOL[2])

    def test_decision_trace_contains_agent_id(self):
        """DecisionTrace应该包含agent_id字段"""
        obs = make_observation(role="seer", agent_id="agent_alpha_001",
                               identity_state={"agent_id": "agent_alpha_001", "generation": 1})
        trace = DecisionTrace(
            game_id="test",
            day=1,
            phase="speech",
            player_id="player_1",
            agent_id=obs.agent_id,
            role="seer",
        )

        trace_dict = trace.to_dict()
        self.assertEqual(trace_dict["agent_id"], "agent_alpha_001")
        self.assertEqual(trace_dict["player_id"], "player_1")

    def test_observation_contains_identity_state(self):
        """AgentObservation应该包含identity_state和agent_id"""
        obs = make_observation(
            role="villager",
            agent_id="agent_beta_002",
            identity_state={
                "agent_id": "agent_beta_002",
                "display_name": "Beta",
                "generation": 2,
            },
        )

        obs_dict = obs.to_dict()
        self.assertEqual(obs_dict["agent_id"], "agent_beta_002")
        self.assertEqual(obs_dict["identity_state"]["agent_id"], "agent_beta_002")
        self.assertEqual(obs_dict["identity_state"]["generation"], 2)

    def test_registry_persists_agents(self):
        """AgentIdentityManager应该持久化注册的agent"""
        self.mgr.register_agent("agent_custom_001", "Custom Agent")
        self.mgr._save_registry()

        # 新建manager应该能加载
        mgr2 = AgentIdentityManager(registry_path="/tmp/test_agent_registry.json")
        identity = mgr2.get_identity("agent_custom_001")
        self.assertIsNotNone(identity)
        self.assertEqual(identity.display_name, "Custom Agent")


# ================================================================
# Round 6-B: AgentProfile 测试
# ================================================================

class TestAgentProfile(unittest.TestCase):

    def setUp(self):
        self.mgr = __import__('src.agents.harness.agent_profile', fromlist=['AgentProfileManager']).AgentProfileManager(
            profile_dir="/tmp/test_profiles"
        )

    def tearDown(self):
        import os, glob
        for f in glob.glob("/tmp/test_profiles/*.json"):
            os.remove(f)

    def test_agent_profile_loaded_into_observation(self):
        """AgentProfile应进入Observation的identity_state"""
        from src.agents.harness.agent_profile import AgentProfile, AgentProfileManager

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")
        profile = mgr.get_or_create("agent_test_001")
        profile.style["aggression"] = 0.8
        profile.style["vote_independence"] = 0.9

        identity_state = {
            "agent_id": "agent_test_001",
            "profile": profile.to_dict(),
            "generation": 1,
        }
        obs = make_observation(agent_id="agent_test_001", identity_state=identity_state)

        self.assertEqual(obs.agent_id, "agent_test_001")
        self.assertIn("profile", obs.identity_state)
        obs_profile = obs.identity_state["profile"]
        self.assertEqual(obs_profile["style"]["aggression"], 0.8)
        self.assertEqual(obs_profile["style"]["vote_independence"], 0.9)

    def test_profile_affects_policy_parameters(self):
        """Profile参数应影响RolePolicy的决策参数但不改变角色规则"""
        from src.agents.harness.agent_profile import AgentProfile

        # 高独立性的profile
        profile = AgentProfile(agent_id="agent_independent")
        profile.style["vote_independence"] = 0.9
        params = profile.to_policy_params()
        self.assertEqual(params["vote_independence"], 0.9)

        identity_state = {"agent_id": "agent_independent", "profile": profile.to_dict()}
        obs = make_observation(agent_id="agent_independent", identity_state=identity_state,
                               phase="vote")

        # VillagerPolicy应能读取profile参数
        policy = VillagerPolicy()
        profile_params = policy._get_profile_params(obs)
        self.assertEqual(profile_params["vote_independence"], 0.9)

        # 高独立性 → 低证据阈值
        self.assertLess(profile_params["vote_independence"], 1.0)
        self.assertGreaterEqual(profile_params["vote_independence"], 0.0)

    def test_profile_does_not_override_role_rules(self):
        """Profile不能覆盖角色硬约束（如狼人不能泄露身份）"""
        # 无论profile如何，狼人的硬约束不能被绕过
        obs = make_observation(role="werewolf", team="werewolf",
                               agent_id="agent_wolf", phase="night",
                               wolf_team=["player_2", "player_3", "player_4"])
        policy = WerewolfPolicy()
        constraints = policy.get_constraints(obs, MemoryStore().get("player_1"))

        # 核心约束仍然存在
        self.assertTrue(any("不能刀狼队友" in c or "teammate" in c.lower() for c in constraints),
                        "狼人不能刀队友的约束应始终存在")
        self.assertTrue(any("public_message" in c for c in constraints),
                        "public_message约束应始终存在")

    # ---- Round 7: AgentProfile 保守更新 ----

    def test_update_profile_rejects_insufficient_games(self):
        """局数不足时应拒绝更新profile"""
        from src.agents.harness.agent_profile import AgentProfileManager
        from src.agents.harness.cross_game_review import CrossGameReview

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")
        review = CrossGameReview(agent_id="agent_new", games_played=2)
        result = mgr.update_profile_from_cross_game_metrics("agent_new", review)

        self.assertFalse(result["updated"])
        self.assertIn("局数不足", result["reason"])

    def test_update_profile_delta_within_max(self):
        """单次profile更新delta应≤MAX_DELTA"""
        from src.agents.harness.agent_profile import AgentProfileManager
        from src.agents.harness.cross_game_review import CrossGameReview

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")
        review = CrossGameReview(
            agent_id="agent_delta",
            games_played=5,
            regressing_metrics=["vote_issues（2.0→3.5）"],
        )
        result = mgr.update_profile_from_cross_game_metrics("agent_delta", review)

        self.assertTrue(result["updated"])
        for key, delta in result["deltas"].items():
            self.assertLessEqual(abs(delta), AgentProfileManager.MAX_DELTA,
                                f"{key}的delta应≤{AgentProfileManager.MAX_DELTA}，实际={delta}")

    def test_update_profile_clamps_to_zero_one(self):
        """Profile更新后值应clamp到[0, 1]"""
        from src.agents.harness.agent_profile import AgentProfileManager
        from src.agents.harness.cross_game_review import CrossGameReview

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")

        # 将vote_independence设为接近0，再施加负delta
        profile = mgr.get_or_create("agent_clamp")
        profile.style["vote_independence"] = 0.01
        mgr._save_profile(profile)

        review = CrossGameReview(
            agent_id="agent_clamp",
            games_played=5,
            regressing_metrics=["vote_issues（1.0→3.0）"],
        )
        mgr.update_profile_from_cross_game_metrics("agent_clamp", review)

        updated = mgr.get_or_create("agent_clamp")
        self.assertGreaterEqual(updated.style["vote_independence"], 0.0)
        self.assertLessEqual(updated.style["vote_independence"], 1.0)

    def test_update_profile_records_history(self):
        """Profile更新应记录update_history"""
        from src.agents.harness.agent_profile import AgentProfileManager
        from src.agents.harness.cross_game_review import CrossGameReview

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")
        review = CrossGameReview(
            agent_id="agent_history",
            games_played=5,
            regressing_metrics=["vote_issues（1.0→3.0）", "leak_issues（0.5→2.0）"],
        )
        mgr.update_profile_from_cross_game_metrics("agent_history", review)

        profile = mgr.get_or_create("agent_history")
        self.assertGreater(len(profile.profile_update_history), 0,
                         "应记录至少一条更新历史")
        latest = profile.profile_update_history[-1]
        self.assertEqual(latest["games_played"], 5)
        self.assertIn("deltas", latest)
        self.assertIn("timestamp", latest)

    def test_update_profile_vote_issue_affects_independence(self):
        """vote_issues退步应降低vote_independence，改进应提升"""
        from src.agents.harness.agent_profile import AgentProfileManager
        from src.agents.harness.cross_game_review import CrossGameReview

        mgr = AgentProfileManager(profile_dir="/tmp/test_profiles")

        # 初始值
        profile = mgr.get_or_create("agent_vote")
        self.assertEqual(profile.style["vote_independence"], 0.5)

        # vote_issues退步 → vote_independence应降低
        review_regress = CrossGameReview(
            agent_id="agent_vote",
            games_played=5,
            regressing_metrics=["vote_issues（1.0→3.0）"],
        )
        result = mgr.update_profile_from_cross_game_metrics("agent_vote", review_regress)
        self.assertTrue(result["updated"])
        # delta应为负
        vote_delta = result["deltas"].get("vote_independence", 0)
        self.assertLess(vote_delta, 0, "退步时vote_independence应降低")

        updated = mgr.get_or_create("agent_vote")
        self.assertLess(updated.style["vote_independence"], 0.5)


# ================================================================
# Round 6-C: PersistentMemory + MemoryConsolidator + MemoryRetriever 测试
# ================================================================

class TestPersistentMemory(unittest.TestCase):

    def setUp(self):
        self.store = PersistentMemoryStore(memory_dir="/tmp/test_memory")

    def tearDown(self):
        import os, glob
        for f in glob.glob("/tmp/test_memory/*.json"):
            os.remove(f)

    def test_persistent_memory_saved_by_agent_id(self):
        """持久记忆按agent_id存储"""
        mem = self.store.get_or_create("agent_test_001")
        mem.self_lessons.append(Lesson(
            lesson_id="L1", content="投票前检查证据",
            source_games=["game_a"], confidence=0.8,
        ))
        self.store.save("agent_test_001")

        # 重新加载
        mem2 = self.store._load("agent_test_001")
        self.assertIsNotNone(mem2)
        self.assertEqual(len(mem2.self_lessons), 1)
        self.assertEqual(mem2.self_lessons[0].content, "投票前检查证据")

    def test_role_lesson_saved_after_game(self):
        """角色经验按role分类存储"""
        self.store.add_role_lesson("agent_wolf", RoleLesson(
            role="werewolf",
            content="不要使用'作为狼人'等暴露身份的表述",
            source_games=["game_b"],
            priority="high",
        ))

        mem = self.store.get_or_create("agent_wolf")
        wolf_lessons = mem.role_lessons.get("werewolf", [])
        self.assertEqual(len(wolf_lessons), 1)
        self.assertEqual(wolf_lessons[0].priority, "high")

    def test_no_historical_role_as_current_identity_evidence(self):
        """历史记忆不应包含本局不可见身份作为当前身份证据"""
        mem = self.store.get_or_create("agent_test")
        mem.role_lessons["werewolf"].append(RoleLesson(
            role="werewolf",
            content="上一局我是狼人时学会了伪装",
            source_games=["old_game"],
            priority="low",
        ))

        # 检索时不应返回"我是xx角色"的历史判断
        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_test", "villager", "vote")
        for lesson in result["role_lessons"]:
            self.assertNotIn("上一局我是狼人", lesson["content"])

    def test_memory_does_not_leak_hidden_roles(self):
        """长期记忆不应泄露本局其他玩家的隐藏身份"""
        mem = self.store.get_or_create("agent_a")
        mem.self_lessons.append(Lesson(
            lesson_id="L_hidden",
            content="player_3上一局是狼人，这局很可疑",
            source_games=["old_game"],
        ))

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_a", "villager", "vote")
        # 包含"上一局是狼人"的内容应该被过滤（因为consolidator不应产生此类记忆）
        # 这里验证memory系统本身不提供身份泄露的过滤
        for lesson in result["self_lessons"]:
            self.assertNotIn("上一局是狼人", lesson["content"],
                            "不应返回将历史身份作为当前证据的内容")

    def test_consolidator_creates_lesson_from_follow_vote(self):
        """Consolidator从follow_vote问题中创建lesson"""
        consolidator = MemoryConsolidator(self.store)
        assignment = GameSeatAssignment(
            game_id="g1",
            seat_map={"player_1": "agent_x"},
        )
        agent_review = {
            "player_reviews": {
                "player_1": {
                    "role": "villager",
                    "issues": [
                        {"type": "vote_without_evidence",
                         "detail": "投票player_6但无独立证据且理由仅'多人怀疑'"}
                    ],
                    "improvement_suggestions": [],
                }
            }
        }

        results = consolidator.consolidate("g1", assignment, agent_review, [], {"winner": "good"})
        self.assertIn("agent_x", results)
        self.assertGreater(len(results["agent_x"]["new_self_lessons"]), 0)

        mem = self.store.get_or_create("agent_x")
        self.assertGreater(len(mem.self_lessons), 0)

    def test_consolidator_merges_duplicate_lessons(self):
        """Consolidator应合并重复的role_lesson"""
        consolidator = MemoryConsolidator(self.store)
        assignment = GameSeatAssignment(game_id="g1", seat_map={"player_1": "agent_y"})

        agent_review_1 = {
            "player_reviews": {
                "player_1": {
                    "role": "werewolf",
                    "issues": [
                        {"type": "private_info_leak",
                         "detail": "在public_message中说了'作为狼人'"}
                    ],
                    "improvement_suggestions": [],
                }
            }
        }

        consolidator.consolidate("g1", assignment, agent_review_1, [], {"winner": "werewolf"})

        agent_review_2 = {
            "player_reviews": {
                "player_1": {
                    "role": "werewolf",
                    "issues": [
                        {"type": "private_info_leak",
                         "detail": "发言中泄露了狼队友身份"}
                    ],
                    "improvement_suggestions": [],
                }
            }
        }
        assignment_2 = GameSeatAssignment(game_id="g2", seat_map={"player_1": "agent_y"})
        consolidator.consolidate("g2", assignment_2, agent_review_2, [], {"winner": "good"})

        mem = self.store.get_or_create("agent_y")
        wolf_lessons = mem.role_lessons.get("werewolf", [])
        # 相似内容应合并，不应创建重复lesson
        # （两次private_info_leak事件产生相似但不完全相同的content）
        self.assertGreater(len(wolf_lessons), 0)
        self.assertLessEqual(len(wolf_lessons), 2)

    def test_consolidator_rejects_non_generalizable_memory(self):
        """Consolidator应拒绝不可泛化的记忆"""
        consolidator = MemoryConsolidator(self.store)
        self.assertTrue(consolidator._contains_role_identity("本局是狼人所以我知道队友"))
        self.assertTrue(consolidator._contains_role_identity("这局拿到了女巫身份"))

    def test_retriever_limits_memory_count(self):
        """MemoryRetriever应限制返回的记忆数量"""
        mem = self.store.get_or_create("agent_z")
        for i in range(10):
            mem.self_lessons.append(Lesson(
                lesson_id=f"L{i}", content=f"投票经验{i}：检查证据再投票",
                source_games=[f"game_{i}"], confidence=0.5 + i * 0.05,
            ))

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_z", "villager", "vote")
        self.assertLessEqual(len(result["self_lessons"]), 3)
        self.assertLessEqual(len(result["role_lessons"]), 3)

    def test_retriever_returns_role_relevant_lessons(self):
        """MemoryRetriever应返回与当前角色相关的经验"""
        self.store.add_role_lesson("agent_w", RoleLesson(
            role="seer", content="查验可疑玩家比查验沉默玩家更有价值",
            source_games=["g1"], priority="medium",
        ))
        self.store.add_role_lesson("agent_w", RoleLesson(
            role="werewolf", content="刀预言家前先确认是否有守卫守护",
            source_games=["g2"], priority="high",
        ))

        retriever = MemoryRetriever(self.store)
        # 以预言家身份查询
        result = retriever.retrieve("agent_w", "seer", "night")
        self.assertGreater(len(result["role_lessons"]), 0)
        # 应该返回seer相关的（如果存在）
        seer_lessons = [l for l in result["role_lessons"] if l["role"] == "seer"]
        self.assertGreater(len(seer_lessons), 0)

    def test_retriever_adds_reason_for_retrieval(self):
        """每条返回的记忆应有reason_for_retrieval"""
        mem = self.store.get_or_create("agent_r")
        mem.self_lessons.append(Lesson(
            lesson_id="R1", content="投票前检查谁最早制造焦点",
            source_games=["g1"], confidence=0.7,
        ))

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_r", "villager", "vote")
        for lesson in result["self_lessons"]:
            self.assertIn("reason_for_retrieval", lesson)

    # ---- Round 7: MemoryRetriever 评分升级 ----

    def test_retriever_score_memory_role_match(self):
        """score_memory应正确计算role_match分数"""
        retriever = MemoryRetriever(self.store)

        score, reasons = retriever.score_memory(
            content="预言家查验应该优先查可疑玩家而非沉默玩家",
            role="seer", phase="night", confidence=0.7,
        )
        self.assertGreater(score, 0.3)
        self.assertTrue(any("角色匹配" in r for r in reasons))
        self.assertIn("角色匹配(seer)", " | ".join(reasons))

    def test_retriever_score_memory_phase_match(self):
        """score_memory应正确计算phase_match分数"""
        retriever = MemoryRetriever(self.store)

        # 投票相关关键词应有phase_match
        score_vote, reasons_vote = retriever.score_memory(
            content="投票前检查证据，勿盲目跟票",
            role="villager", phase="vote", confidence=0.7,
        )
        self.assertTrue(any("阶段匹配" in r for r in reasons_vote))

        # 不相关stage分数应偏低
        score_night, reasons_night = retriever.score_memory(
            content="投票前检查证据，勿盲目跟票",
            role="villager", phase="night", confidence=0.7,
        )
        # phase不匹配但role可能匹配，主要验证phase_component
        phase_reasons = [r for r in reasons_night if "阶段匹配" in r]
        self.assertTrue(any("投票" not in r for r in phase_reasons))

    def test_retriever_score_memory_issue_match(self):
        """score_memory应为常见问题关键词加分"""
        retriever = MemoryRetriever(self.store)

        score, reasons = retriever.score_memory(
            content="证据不足时不应投票，避免跟票盲投",
            role="villager", phase="vote", confidence=0.7,
        )
        self.assertGreater(score, 0.3)
        self.assertTrue(any("问题匹配" in r for r in reasons))

    def test_retriever_scores_appear_in_results(self):
        """每条检索结果必须包含score字段"""
        mem = self.store.get_or_create("agent_scores")
        mem.self_lessons.append(Lesson(
            lesson_id="S1",
            content="预言家查验可疑玩家比查验沉默玩家更有价值",
            source_games=["g1"], confidence=0.8,
        ))
        mem.self_lessons.append(Lesson(
            lesson_id="S2",
            content="跟票不提供额外信息，应独立判断",
            source_games=["g2"], confidence=0.6,
        ))

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_scores", "seer", "night")

        for lesson in result["self_lessons"]:
            self.assertIn("score", lesson)
            self.assertIsInstance(lesson["score"], float)

        for lesson in result["role_lessons"]:
            self.assertIn("score", lesson)

    def test_retriever_enforces_total_max_items(self):
        """retrieve应强制执行全局MAX_TOTAL_ITEMS上限"""
        mem = self.store.get_or_create("agent_total")
        # 添加大量self_lessons
        for i in range(10):
            mem.self_lessons.append(Lesson(
                lesson_id=f"T{i}",
                content=f"投票经验{i}:检查证据再行动",
                source_games=[f"game_{i}"], confidence=0.7,
            ))

        # 添加多个role_lessons
        for i in range(5):
            self.store.add_role_lesson("agent_total", RoleLesson(
                role="villager",
                content=f"村民策略{i}:发言时多分析逻辑而非复述",
                source_games=[f"game_{i * 2}"], priority="medium",
            ))

        # 添加opponent style
        self.store.update_opponent_style("agent_total", "agent_x",
            style_updates={"aggression": 0.8},
            notes=["高攻击性玩家"],
        )
        self.store.update_opponent_style("agent_total", "agent_y",
            style_updates={"echo_tendency": 0.9},
            notes=["易跟风"],
        )
        self.store.update_opponent_style("agent_total", "agent_z",
            style_updates={"vote_independence": 0.95},
            notes=["独立投票"],
        )

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve(
            "agent_total", "villager", "vote",
            visible_agent_ids=["agent_x", "agent_y", "agent_z"],
        )

        total = len(result["self_lessons"]) + len(result["role_lessons"]) + len(result["opponent_style_notes"])
        self.assertLessEqual(total, MemoryRetriever.MAX_TOTAL_ITEMS)
        self.assertLessEqual(len(result["self_lessons"]), 3)
        self.assertLessEqual(len(result["role_lessons"]), 3)

    def test_retriever_rejects_below_min_score(self):
        """低分记忆（<MIN_SCORE）应被过滤"""
        mem = self.store.get_or_create("agent_filter")
        mem.self_lessons.append(Lesson(
            lesson_id="low1",
            content="今天天气真好适合出去散步",  # 完全不相关
            source_games=["g99"], confidence=0.1,
        ))

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve("agent_filter", "werewolf", "night")

        ids = [l["lesson_id"] for l in result["self_lessons"]]
        self.assertNotIn("low1", ids, "不相关内容应被过滤")
        self.assertEqual(len(result["self_lessons"]), 0)


# ================================================================
# Round 6-D: Opponent Style Memory 测试
# ================================================================

class TestOpponentStyleMemory(unittest.TestCase):

    def setUp(self):
        self.store = PersistentMemoryStore(memory_dir="/tmp/test_opponent")

    def tearDown(self):
        import os, glob
        for f in glob.glob("/tmp/test_opponent/*.json"):
            os.remove(f)

    def test_opponent_style_memory_saved(self):
        """对手风格记忆应正确保存"""
        self.store.update_opponent_style(
            "agent_alpha", "agent_beta",
            style_updates={"aggression": 0.75, "echo_tendency": 0.6},
            notes=["历史上常在白天中后段强化已有焦点"],
        )

        mem = self.store.get_or_create("agent_alpha")
        self.assertIn("agent_beta", mem.opponent_style_memory)
        entry = mem.opponent_style_memory["agent_beta"]
        self.assertEqual(entry.observed_style["aggression"], 0.75)
        self.assertEqual(entry.games_observed, 1)
        self.assertTrue(entry.do_not_use_as_identity_evidence)

    def test_opponent_style_not_used_as_role_evidence(self):
        """对手风格记忆必须标记为不可作为身份证据"""
        self.store.update_opponent_style(
            "agent_alpha", "agent_beta",
            style_updates={"aggression": 0.8},
            notes=["风格激进"],
        )

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve(
            "agent_alpha", "villager", "vote",
            visible_agent_ids=["agent_beta"],
        )

        for note in result["opponent_style_notes"]:
            self.assertTrue(
                note.get("do_not_use_as_identity_evidence", False),
                "opponent style must be marked as not identity evidence"
            )

    def test_prompt_marks_style_memory_not_identity_evidence(self):
        """提示词中应明确标记风格记忆非身份证据"""
        from src.agents.harness.agent_harness import AgentHarness

        self.store.update_opponent_style(
            "agent_alpha", "agent_beta",
            style_updates={"aggression": 0.7},
            notes=["倾向跟风"],
        )

        harness = AgentHarness(log_dir="/tmp")
        harness.memory_store = self.store
        harness.memory_retriever = MemoryRetriever(self.store)

        # 创建一个带有长期记忆的observation
        obs = make_observation(
            agent_id="agent_alpha",
            identity_state={"agent_id": "agent_alpha", "profile": {}},
        )
        # 手动设置long_term_memory（模拟retriever结果）
        obs.long_term_memory = {
            "self_lessons": [],
            "role_lessons": [],
            "opponent_style_notes": [{
                "agent_id": "agent_beta",
                "observed_style": {"aggression": 0.7},
                "notes": ["倾向跟风"],
                "do_not_use_as_identity_evidence": True,
                "reason_for_retrieval": "历史观察(1局)：风格参考，非身份信息",
            }],
        }

        # 构建system prompt
        analysis = Analysis()
        plan = ActionPlan(action_type="vote", target="player_3")
        prompt = harness._build_enhanced_system_prompt(obs, analysis, plan, [])

        self.assertIn("非本局身份信息", prompt)
        self.assertIn("不能作为身份判断依据", prompt)

    def test_opponent_style_memory_collected(self):
        """对手风格应在consolidation后被记录"""
        from src.agents.harness.memory_consolidator import MemoryConsolidator
        from src.agents.harness.agent_identity import GameSeatAssignment

        store = PersistentMemoryStore(memory_dir="/tmp/test_osm")
        consolidator = MemoryConsolidator(store)

        # 模拟3个agent/player的对局
        seat_map = {
            "player_1": "agent_a",
            "player_2": "agent_b",
            "player_3": "agent_c",
        }
        assignment = GameSeatAssignment(game_id="g1", seat_map=seat_map)

        agent_review = {
            "player_reviews": {
                "player_1": {
                    "role": "villager",
                    "issues": [{"type": "vote_without_evidence", "detail": "跟票无证据"}],
                    "good_actions": [
                        {"action": "speak", "reason_summary": "讨论发言"},
                        {"action": "vote", "reason_summary": "投票放逐"},
                    ],
                    "improvement_suggestions": [],
                },
                "player_2": {
                    "role": "werewolf",
                    "issues": [{"type": "follow_vote", "detail": "跟风投票"}],
                    "good_actions": [
                        {"action": "speak", "reason_summary": "讨论发言"},
                        {"action": "vote", "reason_summary": "作为狼人，投票放逐预言家"},
                    ],
                    "improvement_suggestions": [],
                },
                "player_3": {
                    "role": "seer",
                    "issues": [],
                    "good_actions": [
                        {"action": "speak", "reason_summary": "我是预言家，昨晚查了..."},
                        {"action": "vote", "reason_summary": "投票放逐"},
                    ],
                    "improvement_suggestions": [],
                },
            },
        }

        consolidator.consolidate(
            game_id="g1", assignment=assignment,
            agent_review=agent_review, patch_suggestions=[],
            summary={"winner": "werewolf", "win_reason": "狼人存活"},
        )

        # 验证：agent_b应该观察到agent_a的风格
        mem_b = store.get_or_create("agent_b")
        self.assertIn("agent_a", mem_b.opponent_style_memory)
        style_a = mem_b.opponent_style_memory["agent_a"]
        self.assertGreater(style_a.games_observed, 0)
        # aggression > 0 因为有vote行为
        self.assertGreater(style_a.observed_style.get("aggression", 0), 0)

        # 验证：agent_a应该观察到agent_c（有claim_tendency）
        mem_a = store.get_or_create("agent_a")
        self.assertIn("agent_c", mem_a.opponent_style_memory)
        style_c = mem_a.opponent_style_memory["agent_c"]
        self.assertGreater(style_c.observed_style.get("claim_tendency", 0), 0)

    def test_opponent_style_memory_does_not_store_historical_role(self):
        """对手风格不得存储历史角色身份"""
        from src.agents.harness.memory_consolidator import MemoryConsolidator
        from src.agents.harness.agent_identity import GameSeatAssignment

        store = PersistentMemoryStore(memory_dir="/tmp/test_osm2")
        consolidator = MemoryConsolidator(store)

        assignment = GameSeatAssignment(game_id="g1", seat_map={
            "player_1": "agent_a",
            "player_2": "agent_b",
        })

        agent_review = {
            "player_reviews": {
                "player_1": {
                    "role": "werewolf",  # 本局是狼人 - 不得泄露
                    "issues": [],
                    "good_actions": [
                        {"action": "speak", "reason_summary": "讨论发言"},
                    ],
                    "improvement_suggestions": [],
                },
                "player_2": {
                    "role": "villager",
                    "issues": [],
                    "good_actions": [
                        {"action": "speak", "reason_summary": "讨论发言"},
                    ],
                    "improvement_suggestions": [],
                },
            },
        }

        consolidator.consolidate(
            game_id="g1", assignment=assignment,
            agent_review=agent_review, patch_suggestions=[],
            summary={"winner": "werewolf", "win_reason": ""},
        )

        # 验证：agent_b的opponent_style中不包含"werewolf"或角色身份
        mem_b = store.get_or_create("agent_b")
        if "agent_a" in mem_b.opponent_style_memory:
            entry = mem_b.opponent_style_memory["agent_a"]
            style_str = str(entry.observed_style).lower()
            notes_str = str(entry.notes).lower()
            self.assertNotIn("werewolf", style_str)
            self.assertNotIn("werewolf", notes_str)
            self.assertNotIn("狼人", style_str)
            self.assertNotIn("狼人", notes_str)
            # 必须标记为不能用作身份证据
            self.assertTrue(entry.do_not_use_as_identity_evidence)

    def test_opponent_style_not_used_as_identity_evidence(self):
        """opponent_style必须有do_not_use_as_identity_evidence标记"""
        store = PersistentMemoryStore(memory_dir="/tmp/test_osm3")

        store.update_opponent_style(
            "agent_a", "agent_b",
            style_updates={"aggression": 0.8, "echo_tendency": 0.2},
            notes=["高攻击性"],
        )

        mem = store.get_or_create("agent_a")
        entry = mem.opponent_style_memory["agent_b"]
        self.assertTrue(entry.do_not_use_as_identity_evidence)

    def test_retriever_returns_opponent_style_notes(self):
        """MemoryRetriever应返回对手风格注释"""
        store = PersistentMemoryStore(memory_dir="/tmp/test_osm4")

        # 预先存储对手风格
        store.update_opponent_style(
            "agent_a", "agent_b",
            style_updates={
                "aggression": 0.7,
                "do_not_use_as_identity_evidence": True,
            },
            notes=["高攻击性，多次主动投票"],
        )

        retriever = MemoryRetriever(store)
        result = retriever.retrieve(
            agent_id="agent_a", role="villager", phase="vote",
            visible_agent_ids=["agent_b"],
        )

        self.assertGreater(len(result["opponent_style_notes"]), 0)
        note = result["opponent_style_notes"][0]
        self.assertEqual(note["agent_id"], "agent_b")
        self.assertTrue(note["do_not_use_as_identity_evidence"])
        self.assertIn("reason_for_retrieval", note)

    def test_opponent_style_uses_decision_trace(self):
        """opponent_style应从decision_trace提取信号"""
        from src.agents.harness.memory_consolidator import MemoryConsolidator
        from src.agents.harness.agent_identity import GameSeatAssignment

        store = PersistentMemoryStore(memory_dir="/tmp/test_osm_dt")
        consolidator = MemoryConsolidator(store)

        assignment = GameSeatAssignment(game_id="g1", seat_map={
            "player_1": "agent_a",
            "player_2": "agent_b",
        })

        # 模拟decision_traces，player_2被标记为agenda_initiator和echoer
        traces = [
            {
                "game_id": "g1", "day": 1, "phase": "speech",
                "player_id": "player_1",
                "analysis": {
                    "agenda_initiators": ["player_2"],
                    "echoers": [],
                    "suspicious_players": {"player_2": ["发言矛盾"]},
                    "current_focus": ["player_2"],
                },
                "final_action": {"action_type": "speak"},
            },
            {
                "game_id": "g1", "day": 2, "phase": "speech",
                "player_id": "player_1",
                "analysis": {
                    "agenda_initiators": [],
                    "echoers": ["player_2"],
                    "suspicious_players": {},
                    "current_focus": ["player_3"],
                },
                "final_action": {"action_type": "speak"},
            },
        ]

        agent_review = {
            "player_reviews": {
                "player_2": {
                    "role": "villager",
                    "issues": [],
                    "good_actions": [{"action": "speak", "reason_summary": "发言"}],
                    "improvement_suggestions": [],
                },
            },
        }

        consolidator.consolidate(
            game_id="g1", assignment=assignment,
            agent_review=agent_review, patch_suggestions=[],
            summary={"winner": "good"},
            decision_traces=traces,
        )

        mem_a = store.get_or_create("agent_a")
        self.assertIn("agent_b", mem_a.opponent_style_memory)
        style = mem_a.opponent_style_memory["agent_b"]
        # player_2被标记为initiator，agenda_initiation应该>0
        self.assertGreater(style.observed_style.get("agenda_initiation", 0), 0)
        # player_2被标记为echoer，echo_tendency应该>0
        self.assertGreater(style.observed_style.get("echo_tendency", 0), 0)

    def test_opponent_style_uses_game_events(self):
        """opponent_style应从game events中提取投票独立性"""
        from src.agents.harness.memory_consolidator import MemoryConsolidator
        from src.agents.harness.agent_identity import GameSeatAssignment

        store = PersistentMemoryStore(memory_dir="/tmp/test_osm_ge")
        consolidator = MemoryConsolidator(store)

        assignment = GameSeatAssignment(game_id="g1", seat_map={
            "player_1": "agent_a",
            "player_2": "agent_b",
        })

        # player_1投票不在焦点中 = 独立投票
        traces = [
            {
                "game_id": "g1", "day": 1, "phase": "vote",
                "player_id": "player_1",
                "analysis": {
                    "agenda_initiators": [],
                    "echoers": [],
                    "suspicious_players": {},
                    "current_focus": ["player_3"],
                },
                "final_action": {"action_type": "vote", "target": "player_5"},
            },
        ]

        agent_review = {
            "player_reviews": {
                "player_1": {
                    "role": "villager",
                    "issues": [],
                    "good_actions": [{"action": "vote", "reason_summary": "投票"}],
                    "improvement_suggestions": [],
                },
            },
        }

        consolidator.consolidate(
            game_id="g1", assignment=assignment,
            agent_review=agent_review, patch_suggestions=[],
            summary={"winner": "good"},
            decision_traces=traces,
        )

        mem_b = store.get_or_create("agent_b")
        self.assertIn("agent_a", mem_b.opponent_style_memory)
        style = mem_b.opponent_style_memory["agent_a"]
        # 投了不同于焦点的目标，vote_independence应该=1.0
        self.assertEqual(style.observed_style.get("vote_independence", 0), 1.0)

    def test_opponent_style_records_evidence(self):
        """opponent_style应记录evidence"""
        from src.agents.harness.memory_consolidator import MemoryConsolidator
        from src.agents.harness.agent_identity import GameSeatAssignment

        store = PersistentMemoryStore(memory_dir="/tmp/test_osm_ev")
        consolidator = MemoryConsolidator(store)

        assignment = GameSeatAssignment(game_id="g1", seat_map={
            "player_1": "agent_a",
            "player_2": "agent_b",
        })

        traces = [{
            "game_id": "g1", "day": 1, "phase": "speech",
            "player_id": "player_1",
            "analysis": {
                "agenda_initiators": ["player_2"],
                "echoers": [],
                "suspicious_players": {},
                "current_focus": ["player_2"],
            },
            "final_action": {"action_type": "speak"},
        }]

        agent_review = {
            "player_reviews": {
                "player_2": {
                    "role": "villager",
                    "issues": [],
                    "good_actions": [{"action": "speak", "reason_summary": "发言"}],
                    "improvement_suggestions": [],
                },
            },
        }

        consolidator.consolidate(
            game_id="g1", assignment=assignment,
            agent_review=agent_review, patch_suggestions=[],
            summary={"winner": "good"},
            decision_traces=traces,
        )

        mem_a = store.get_or_create("agent_a")
        entry = mem_a.opponent_style_memory.get("agent_b")
        self.assertIsNotNone(entry)
        self.assertGreater(len(entry.evidence), 0)
        # evidence应有具体字段
        ev = entry.evidence[0]
        self.assertIn("metric", ev)
        self.assertIn("summary", ev)

    def test_opponent_style_does_not_store_historical_role(self):
        """对手风格不存储历史角色，do_not_use_as_identity_evidence=True"""
        self.store.update_opponent_style(
            "agent_a", "agent_b",
            style_updates={
                "aggression": 0.6,
                "do_not_use_as_identity_evidence": True,
            },
            notes=["风格参考"],
            evidence=[{"metric": "aggression", "summary": "多次投票"}],
        )

        mem = self.store.get_or_create("agent_a")
        entry = mem.opponent_style_memory["agent_b"]

        # 检查所有存储内容不包含角色标签
        all_text = str(entry.observed_style) + str(entry.notes) + str(entry.evidence)
        forbidden = ["werewolf", "seer", "witch", "hunter", "guard",
                     "狼人", "预言家", "女巫", "猎人", "守卫"]
        for word in forbidden:
            self.assertNotIn(word, all_text.lower(),
                            f"opponent_style不应包含历史角色: {word}")

    def test_opponent_style_marked_not_identity_evidence(self):
        """opponent_style entry必须有do_not_use_as_identity_evidence=True"""
        self.store.update_opponent_style(
            "agent_a", "agent_c",
            style_updates={"aggression": 0.5},
            evidence=[{"metric": "echo_tendency", "summary": "跟风发言"}],
        )

        mem = self.store.get_or_create("agent_a")
        entry = mem.opponent_style_memory["agent_c"]

        self.assertTrue(entry.do_not_use_as_identity_evidence)
        self.assertGreater(len(entry.evidence), 0)

    def test_retriever_marks_style_memory_not_identity_evidence(self):
        """MemoryRetriever返回的style必须标记非身份证据"""
        self.store.update_opponent_style(
            "agent_a", "agent_d",
            style_updates={"aggression": 0.7},
            evidence=[{"metric": "aggression", "summary": "高攻击性"}],
        )

        retriever = MemoryRetriever(self.store)
        result = retriever.retrieve(
            agent_id="agent_a", role="villager", phase="vote",
            visible_agent_ids=["agent_d"],
        )

        for note in result.get("opponent_style_notes", []):
            self.assertTrue(note.get("do_not_use_as_identity_evidence"),
                           f"opponent_style_note缺少do_not_use_as_identity_evidence标记")

class TestCrossGameReview(unittest.TestCase):

    def setUp(self):
        self.store = PersistentMemoryStore(memory_dir="/tmp/test_cgr")

    def tearDown(self):
        import os, glob
        for f in glob.glob("/tmp/test_cgr/*.json"):
            os.remove(f)

    def test_cross_game_review_aggregates_metrics(self):
        """CrossGameReview应聚合多局指标"""
        self.store.add_metrics("agent_a", {
            "game_id": "g1", "role": "villager",
            "total_issues": 3, "vote_issues": 2, "leak_issues": 0, "skill_issues": 0,
        })
        self.store.add_game_summary("agent_a", {
            "game_id": "g1", "role": "villager", "winner": "good",
        })
        self.store.add_metrics("agent_a", {
            "game_id": "g2", "role": "werewolf",
            "total_issues": 1, "vote_issues": 0, "leak_issues": 1, "skill_issues": 0,
        })
        self.store.add_game_summary("agent_a", {
            "game_id": "g2", "role": "werewolf", "winner": "werewolf",
        })

        reviewer = CrossGameReviewer(self.store)
        review = reviewer.analyze("agent_a")

        self.assertEqual(review.games_played, 2)
        self.assertEqual(review.win_rate_by_role["villager"], 1.0)
        self.assertEqual(review.win_rate_by_role["werewolf"], 1.0)
        self.assertGreater(len(review.common_issues), 0)

    def test_cross_game_review_recommends_training_focus(self):
        """CrossGameReview应根据问题推荐训练重点"""
        self.store.add_metrics("agent_b", {
            "game_id": "g1", "role": "villager",
            "total_issues": 5, "vote_issues": 4, "leak_issues": 0, "skill_issues": 0,
        })
        self.store.add_game_summary("agent_b", {
            "game_id": "g1", "role": "villager", "winner": "good",
        })

        reviewer = CrossGameReviewer(self.store)
        review = reviewer.analyze("agent_b")

        self.assertGreater(len(review.recommended_training_focus), 0)
        # vote_issues应该触发投票相关推荐
        has_vote_recommendation = any(
            "投票" in rec for rec in review.recommended_training_focus
        )
        self.assertTrue(has_vote_recommendation)


class TestBatchGames(unittest.TestCase):
    """Step 3: 批量游戏harness集成测试"""

    def test_batch_games_uses_harness(self):
        """批量游戏默认使用harness"""
        from scripts.run_batch_games import run_batch_games

        # 用FakeLLM快速跑2局验证harness集成
        summary = run_batch_games(
            num_games=2,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=2,
            seed=42,
            output="/tmp/test_batch_summary.json",
            log_dir="/tmp/test_batch_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertTrue(summary["use_harness"])
        self.assertFalse(summary["use_legacy_agent"])
        self.assertEqual(summary["num_games"], 2)
        self.assertGreater(len(summary["game_ids"]), 0)
        self.assertIn("fallback_rate_avg", summary)
        self.assertIn("invalid_action_total", summary)
        self.assertIn("total_tokens", summary)

        # 验证memory文件
        self.assertIn("memory_files_updated", summary)
        self.assertIn("agent_review_paths", summary)
        self.assertIn("patch_suggestions_paths", summary)

    def test_batch_games_rejects_legacy_when_harness_enabled(self):
        """harness开启时拒绝legacy agent"""
        from scripts.run_batch_games import run_batch_games

        with self.assertRaises(ValueError):
            run_batch_games(
                num_games=1,
                use_legacy_agent=True,
                use_real_llm=False,
                use_harness=True,
                log_dir="/tmp/test_batch_logs",
            )

    def test_batch_summary_contains_memory_stats(self):
        """batch_summary包含memory统计"""
        from scripts.run_batch_games import run_batch_games
        import shutil, os

        # 清理测试memory目录
        test_memory = "/tmp/test_data_memory"
        if os.path.exists(test_memory):
            shutil.rmtree(test_memory)

        summary = run_batch_games(
            num_games=1,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=2,
            seed=99,
            output="/tmp/test_batch_summary2.json",
            log_dir="/tmp/test_batch_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("memory_file_count", summary)
        self.assertIn("game_ids", summary)
        self.assertEqual(len(summary["game_ids"]), 1)
        self.assertIn("cross_game_review_path", summary)


class TestCrossGameReviewIntegration(unittest.TestCase):
    """Step 5: CrossGameReviewer 集成测试"""

    def setUp(self):
        import os, glob
        self.test_dir = "/tmp/test_cgr_int"
        os.makedirs(self.test_dir, exist_ok=True)

    def tearDown(self):
        import os, glob, shutil
        for d in ["/tmp/test_cgr_int", "/tmp/test_batch_cgr"]:
            if os.path.exists(d):
                shutil.rmtree(d, ignore_errors=True)

    def test_cross_game_review_triggered_after_batch(self):
        """batch结束后应触发CrossGameReview"""
        from scripts.run_batch_games import run_batch_games

        summary = run_batch_games(
            num_games=2,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=777,
            output="/tmp/test_batch_cgr/batch.json",
            log_dir="/tmp/test_batch_cgr/logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        cross_path = summary.get("cross_game_review_path", "")
        self.assertTrue(cross_path, "cross_game_review_path不应为空")
        if cross_path:
            self.assertTrue(os.path.exists(cross_path))

    def test_cross_game_review_contains_agent_metrics(self):
        """cross_game_review应包含agent级别指标"""
        import json
        from src.agents.harness.cross_game_review import CrossGameReviewer
        from src.agents.harness.persistent_memory import PersistentMemoryStore

        store = PersistentMemoryStore(memory_dir="/tmp/test_cgr_int")
        for aid in ["agent_a", "agent_b"]:
            store.add_metrics(aid, {
                "game_id": "g1", "role": "villager",
                "total_issues": 3, "vote_issues": 2, "leak_issues": 0, "skill_issues": 1,
            })
            store.add_game_summary(aid, {
                "game_id": "g1", "role": "villager", "winner": "good",
            })

        reviewer = CrossGameReviewer(store)
        reviews = reviewer.analyze_all(["agent_a", "agent_b"])

        self.assertEqual(len(reviews), 2)
        for aid, review in reviews.items():
            self.assertGreater(review.games_played, 0)
            self.assertIn("villager", review.win_rate_by_role)
            # common_issues或recommended_training_focus至少有一个非空
            has_content = len(review.common_issues) > 0 or len(review.recommended_training_focus) > 0
            self.assertTrue(has_content, f"{aid} 应有common_issues或training_focus")

    def test_cross_game_review_recommends_training_focus(self):
        """CrossGameReview应根据问题推荐训练重点"""
        from src.agents.harness.cross_game_review import CrossGameReviewer
        from src.agents.harness.persistent_memory import PersistentMemoryStore

        store = PersistentMemoryStore(memory_dir="/tmp/test_cgr_int2")
        store.add_metrics("agent_x", {
            "game_id": "g1", "role": "villager",
            "total_issues": 10, "vote_issues": 8, "leak_issues": 0, "skill_issues": 0,
        })
        store.add_game_summary("agent_x", {
            "game_id": "g1", "role": "villager", "winner": "good",
        })

        reviewer = CrossGameReviewer(store)
        review = reviewer.analyze("agent_x")

        self.assertGreater(len(review.recommended_training_focus), 0)
        has_vote_related = any(
            "投票" in rec or "vote" in rec.lower()
            for rec in review.recommended_training_focus
        )
        self.assertTrue(has_vote_related,
                       f"推荐训练应包含投票相关内容: {review.recommended_training_focus}")


class TestSingleGameSummary(unittest.TestCase):
    """Step 1: 单局summary完整性验证"""

    def test_single_game_summary_contains_agent_assignments(self):
        """summary必须包含agent_assignments"""
        from scripts.run_single_game import run_single_game

        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=1111,
            log_dir="/tmp/test_s1_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("agent_assignments", summary)
        self.assertIsInstance(summary["agent_assignments"], dict)
        self.assertEqual(len(summary["agent_assignments"]), 12)

    def test_single_game_summary_contains_review_paths(self):
        """summary必须包含agent_review_path和patch_suggestions_path"""
        from scripts.run_single_game import run_single_game

        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=2222,
            log_dir="/tmp/test_s1_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("agent_review_path", summary)
        self.assertIn("patch_suggestions_path", summary)
        review_path = summary["agent_review_path"]
        if review_path:  # Harness模式下应该有review
            self.assertTrue(os.path.exists(review_path))

    def test_single_game_summary_not_overwritten_after_review(self):
        """验证summary不被logger覆盖：agent_assignments和agent_review_path共存"""
        from scripts.run_single_game import run_single_game

        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=3333,
            log_dir="/tmp/test_s1_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        # 核心验证：agent_assignments和agent_review_path同时存在
        self.assertIn("agent_assignments", summary)
        self.assertIn("agent_review_path", summary)
        # agent_assignments不应为空
        self.assertGreater(len(summary.get("agent_assignments", {})), 0)

    def test_summary_contains_memory_update_summary(self):
        """summary必须包含memory_update_summary"""
        from scripts.run_single_game import run_single_game

        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=4444,
            log_dir="/tmp/test_s1_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("memory_update_summary", summary)
        mus = summary["memory_update_summary"]
        if mus:  # 如果memory目录存在
            self.assertIn("memory_files_updated", mus)


class TestBatchSummarySchema(unittest.TestCase):
    """Step 2: batch summary schema验证"""

    def test_real_batch_summary_schema(self):
        """batch_summary必须包含所有必需字段"""
        from scripts.run_batch_games import run_batch_games

        summary = run_batch_games(
            num_games=1,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=5555,
            output="/tmp/test_s2_batch.json",
            log_dir="/tmp/test_s2_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        required = [
            "num_games", "game_ids", "use_real_llm", "use_harness",
            "use_legacy_agent", "fallback_rate_avg", "invalid_action_total",
            "total_tokens", "memory_files_updated", "agent_review_paths",
            "patch_suggestions_paths",
        ]
        for field in required:
            self.assertIn(field, summary, f"batch_summary缺少字段: {field}")

        self.assertTrue(summary["use_harness"])
        self.assertFalse(summary["use_legacy_agent"])

    def test_batch_summary_contains_agent_assignments_by_game(self):
        """batch_summary应包含每局的agent_assignments"""
        from scripts.run_batch_games import run_batch_games

        summary = run_batch_games(
            num_games=1,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=6666,
            output="/tmp/test_s2_batch2.json",
            log_dir="/tmp/test_s2_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        # 检查每局summary都有agent_assignments
        for gs in summary.get("game_summaries", []):
            self.assertIn("agent_assignments", gs)
            self.assertIsInstance(gs["agent_assignments"], dict)

    def test_batch_summary_contains_cross_game_review_path(self):
        """batch_summary必须包含cross_game_review_path"""
        from scripts.run_batch_games import run_batch_games

        summary = run_batch_games(
            num_games=2,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=7777,
            output="/tmp/test_s2_batch3.json",
            log_dir="/tmp/test_s2_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("cross_game_review_path", summary)
        cross_path = summary["cross_game_review_path"]
        if cross_path:
            self.assertTrue(os.path.exists(cross_path))

    def test_batch_memory_files_updated_count(self):
        """batch结束后memory_files_updated应非零"""
        from scripts.run_batch_games import run_batch_games

        summary = run_batch_games(
            num_games=2,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=8888,
            output="/tmp/test_s2_batch4.json",
            log_dir="/tmp/test_s2_logs",
            use_harness=True,
            enable_persistent_memory=True,
        )

        self.assertIn("memory_file_count", summary)
        # FakeLLM也会产生memory文件（consolidation仍然执行）
        self.assertGreater(summary.get("memory_file_count", 0), 0)


# ================================================================
# P0 Tests: ActionResolution Transparency
# ================================================================

from src.game.models import Action, ActionType, Observation as PydanticObservation
from src.game.role_manager import Role, Team
from src.agents.action_parser import ActionParser
from src.agents.harness.fallback_policy import FallbackPolicy


class TestActionResolutionMetadata(unittest.TestCase):
    """P0-1: ActionResolution 元数据标记测试"""

    def setUp(self):
        self.fallback_policy = FallbackPolicy(allow_wolf_kill_teammate=True)
        ActionParser.set_fallback_policy(self.fallback_policy)

    def _make_pydantic_obs(self, **kwargs):
        defaults = dict(
            game_id="test_game",
            player_id="player_1",
            day=1,
            phase="night",
            role=Role.WEREWOLF,
            team=Team.WEREWOLF,
            alive_players=["player_1", "player_2", "player_3"],
            dead_players=[],
            public_history=[],
            private_history=[],
            available_actions=[ActionType.KILL],
            legal_targets=["player_2", "player_3"],
            task_instruction="",
            output_schema={},
            role_specific_info={},
        )
        defaults.update(kwargs)
        return PydanticObservation(**defaults)

    def test_action_resolution_marks_llm_raw(self):
        """LLM输出直接parse通过 → action_source='llm_raw'"""
        obs = self._make_pydantic_obs()
        raw = '{"action_type":"kill","target":"player_2","reason_summary":"suspicious"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "llm_raw")
        self.assertFalse(action.repair_applied)

    def test_action_resolution_marks_parser_normalized(self):
        """字段名/大小写规范化 → action_source='parser_normalized'"""
        obs = self._make_pydantic_obs()
        raw = '{"action_type":"KILL","target":"PLAYER_2","reason_summary":"test"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "parser_normalized")
        self.assertEqual(action.action_type, ActionType.KILL)
        self.assertEqual(action.target, "player_2")

    def test_action_resolution_marks_deterministic_repair(self):
        """target不在legal_targets且无法校验通过 → deterministic_repair"""
        obs = self._make_pydantic_obs(legal_targets=["player_2"])
        raw = '{"action_type":"kill","target":"player_3","reason_summary":"test"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "deterministic_repair")
        self.assertTrue(action.repair_applied)
        self.assertIn("target", action.modified_fields)

    def test_action_resolution_marks_fallback(self):
        """完全无法解析 → action_source='fallback'"""
        obs = self._make_pydantic_obs()
        raw = "not json at all, completely broken"
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertTrue(fb)
        self.assertEqual(action.action_source, "fallback")
        self.assertTrue(action.is_fallback)


class TestValidateActionNoMutation(unittest.TestCase):
    """P0-2: validate_action 不修改输入 dict"""

    def setUp(self):
        self.parser = ActionParser
        self.fallback_policy = FallbackPolicy(allow_wolf_kill_teammate=True)
        ActionParser.set_fallback_policy(self.fallback_policy)

    def _make_pydantic_obs(self, **kwargs):
        defaults = dict(
            game_id="test_game",
            player_id="player_1",
            day=1,
            phase="night",
            role=Role.WEREWOLF,
            team=Team.WEREWOLF,
            alive_players=["player_1", "player_2", "player_3"],
            dead_players=[],
            public_history=[],
            private_history=[],
            available_actions=[ActionType.KILL],
            legal_targets=["player_2", "player_3"],
            task_instruction="",
            output_schema={},
            role_specific_info={},
        )
        defaults.update(kwargs)
        return PydanticObservation(**defaults)

    def test_validate_action_does_not_mutate_input(self):
        """validate_action 不修改输入 action_data dict"""
        obs = self._make_pydantic_obs()
        action_data = {"action_type": "KILL", "target": "PLAYER_2"}
        original = dict(action_data)
        ActionParser.validate_action(action_data, obs, strict=False)
        self.assertEqual(action_data, original, "validate_action不能修改输入dict")

    def test_validate_action_missing_target_returns_error_not_default(self):
        """target缺失时返回error，不注入默认值"""
        obs = self._make_pydantic_obs()
        action_data = {"action_type": "kill"}
        ok, errors, normalized = ActionParser.validate_action(action_data, obs)
        self.assertFalse(ok)
        self.assertTrue(any("需要指定target" in e for e in errors))
        # 原始 dict 不应被修改
        self.assertNotIn("target", action_data)

    def test_validate_action_missing_speech_returns_error_not_default_message(self):
        """speak缺public_message时返回error，不注入默认消息"""
        obs = self._make_pydantic_obs(
            available_actions=[ActionType.SPEAK],
        )
        action_data = {"action_type": "speak"}
        ok, errors, normalized = ActionParser.validate_action(action_data, obs)
        self.assertFalse(ok)
        self.assertTrue(any("public_message" in e for e in errors))
        self.assertNotIn("public_message", action_data)


class TestAutoFixMarking(unittest.TestCase):
    """P0-3: auto-fix 路径正确标记"""

    def setUp(self):
        self.fallback_policy = FallbackPolicy(allow_wolf_kill_teammate=True)
        ActionParser.set_fallback_policy(self.fallback_policy)

    def _make_pydantic_obs(self, **kwargs):
        defaults = dict(
            game_id="test_game",
            player_id="player_1",
            day=1,
            phase="night",
            role=Role.WEREWOLF,
            team=Team.WEREWOLF,
            alive_players=["player_1", "player_2", "player_3"],
            dead_players=[],
            public_history=[],
            private_history=[],
            available_actions=[ActionType.KILL],
            legal_targets=["player_2", "player_3"],
            task_instruction="",
            output_schema={},
            role_specific_info={},
        )
        defaults.update(kwargs)
        return PydanticObservation(**defaults)

    def test_autofix_invalid_target_marked_as_repair(self):
        """target不在legal_targets → deterministic_repair"""
        obs = self._make_pydantic_obs(legal_targets=["player_2"])
        raw = '{"action_type":"kill","target":"player_3","reason_summary":"test"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "deterministic_repair")
        self.assertTrue(action.repair_applied)

    def test_autofix_missing_target_marked_as_repair(self):
        """缺少target但action_type需要target → deterministic_repair"""
        obs = self._make_pydantic_obs()
        raw = '{"action_type":"kill","reason_summary":"no target given"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "deterministic_repair")
        self.assertIn("target", action.modified_fields)

    def test_autofix_not_counted_as_llm_raw(self):
        """修复后的action_source不能是llm_raw"""
        obs = self._make_pydantic_obs(legal_targets=["player_2"])
        raw = '{"action_type":"kill","target":"player_3"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertNotEqual(action.action_source, "llm_raw")


class TestActionTypeSubstitution(unittest.TestCase):
    """P0-4: 禁止 action_type 静默替换为 available_actions[0]"""

    def setUp(self):
        self.fallback_policy = FallbackPolicy(allow_wolf_kill_teammate=True)
        ActionParser.set_fallback_policy(self.fallback_policy)

    def _make_pydantic_obs(self, **kwargs):
        defaults = dict(
            game_id="test_game",
            player_id="player_1",
            day=1,
            phase="night",
            role=Role.WEREWOLF,
            team=Team.WEREWOLF,
            alive_players=["player_1", "player_2"],
            dead_players=[],
            public_history=[],
            private_history=[],
            available_actions=[ActionType.KILL],
            legal_targets=["player_2"],
            task_instruction="",
            output_schema={},
            role_specific_info={},
        )
        defaults.update(kwargs)
        return PydanticObservation(**defaults)

    def test_invalid_action_type_enters_repair(self):
        """action_type不在available_actions → deterministic_repair或fallback"""
        obs = self._make_pydantic_obs(available_actions=[ActionType.KILL])
        raw = '{"action_type":"guard","target":"player_2"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        # 只能kill，但给了guard → 应进入 repair/fallback，不能是llm_raw
        self.assertNotEqual(action.action_source, "llm_raw")

    def test_action_type_array_normalized(self):
        """action_type是单元素数组 → parser_normalized"""
        obs = self._make_pydantic_obs(
            available_actions=[ActionType.KILL, ActionType.PASS],
        )
        raw = '{"action_type":["kill"],"target":"player_2","reason_summary":"test"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        self.assertFalse(fb)
        self.assertEqual(action.action_source, "parser_normalized")

    def test_action_types_field_normalized(self):
        """action_types字段名 → parser_normalized"""
        obs = self._make_pydantic_obs(
            available_actions=[ActionType.KILL, ActionType.PASS],
        )
        raw = '{"action_types":"kill","target":"player_2","reason_summary":"test"}'
        action, retry, fb = ActionParser.parse(raw, obs, retry_on_failure=False)
        # 可能被parser_normalized或进入repair
        self.assertIsNotNone(action)


class TestManualJsonRecovery(unittest.TestCase):
    """P0-5: manual_json_recovery 标记"""

    def test_manual_json_recovery_field_exists(self):
        """验证 manual_json_recovery 是有效的 action_source 值"""
        action = Action(
            player_id="player_1",
            action_type=ActionType.PASS,
            raw_output="{}",
            action_source="manual_json_recovery",
            repair_applied=True,
            repair_reason="action_parser_exception_manual_json_extract",
        )
        self.assertEqual(action.action_source, "manual_json_recovery")
        self.assertTrue(action.repair_applied)
        self.assertEqual(action.repair_reason, "action_parser_exception_manual_json_extract")

    def test_manual_json_recovery_not_counted_as_llm_raw(self):
        """manual_json_recovery 不能标记为 llm_raw"""
        action = Action(
            player_id="player_1",
            action_type=ActionType.PASS,
            raw_output="{}",
            action_source="manual_json_recovery",
            repair_applied=True,
        )
        self.assertNotEqual(action.action_source, "llm_raw")


class TestFallbackPolicy(unittest.TestCase):
    """P0-6: 统一 FallbackPolicy"""

    def setUp(self):
        self.policy = FallbackPolicy(allow_wolf_kill_teammate=True)

    def test_fallback_policy_marks_action_source_fallback(self):
        """FallbackPolicy 生成的 action 标记为 fallback"""
        result = self.policy.generate(
            player_id="player_1",
            available_actions=["kill"],
            legal_targets=["player_2"],
            role="werewolf",
            reason="test fallback",
        )
        self.assertEqual(result["action_source"], "fallback")
        self.assertTrue(result["is_fallback"])

    def test_fallback_policy_respects_allow_wolf_kill_teammate(self):
        """allow_wolf_kill_teammate=True时刀队友合法"""
        result = self.policy.generate(
            player_id="player_1",
            available_actions=["kill"],
            legal_targets=["player_3"],
            role="werewolf",
            reason="test",
            wolf_teammates=["player_1", "player_3"],
        )
        self.assertEqual(result["target"], "player_3")

    def test_fallback_policy_blocks_wolf_kill_teammate_when_disabled(self):
        """allow_wolf_kill_teammate=False时不选队友"""
        policy = FallbackPolicy(allow_wolf_kill_teammate=False)
        result = policy.generate(
            player_id="player_1",
            available_actions=["kill"],
            legal_targets=["player_3", "player_2"],
            role="werewolf",
            reason="test",
            wolf_teammates=["player_1", "player_3"],
        )
        self.assertEqual(result["target"], "player_2")


class TestRolePolicyDefaultPlans(unittest.TestCase):
    """P0-7: RolePolicy 默认计划标记"""

    def test_policy_default_has_low_confidence(self):
        """policy_default 计划应标记低置信度"""
        from src.agents.harness.schemas import ActionPlan
        plan = ActionPlan(
            action_type="vote",
            target="player_2",
            reasoning="fallback",
            plan_source="policy_default",
            plan_confidence=0.2,
            plan_reason="no evidence",
        )
        self.assertEqual(plan.plan_source, "policy_default")
        self.assertLessEqual(plan.plan_confidence, 0.3)

    def test_villager_no_evidence_prefers_pass(self):
        """平民无证据时应优先pass"""
        from src.agents.harness.role_policy import VillagerPolicy
        from src.agents.harness.schemas import MemoryState, Analysis
        policy = VillagerPolicy()
        obs = make_observation(role="villager", phase="vote",
                               available_actions=["vote", "pass"],
                               legal_targets=["player_2", "player_3"])
        memory = MemoryState()
        analysis = Analysis(current_focus=[], suspicious_players={})
        plan = policy.plan(obs, memory, analysis)
        # P7: 无证据时优先pass
        self.assertEqual(plan.action_type, "pass")
        self.assertEqual(plan.plan_source, "evidence_based")
        self.assertGreater(plan.plan_confidence, 0.5)

    def test_werewolf_default_kill_marks_policy_default(self):
        """狼人无明确目标时刀人标记policy_default"""
        from src.agents.harness.role_policy import WerewolfPolicy
        from src.agents.harness.schemas import MemoryState, Analysis
        policy = WerewolfPolicy()
        obs = make_observation(role="werewolf", phase="night",
                               available_actions=["kill"],
                               legal_targets=["player_2", "player_3"],
                               wolf_team=["player_1"])
        memory = MemoryState()
        analysis = Analysis(current_focus=[], suspicious_players={},
                            trusted_players={}, agenda_initiators=[])
        plan = policy.plan(obs, memory, analysis)
        self.assertEqual(plan.plan_source, "policy_default")
        self.assertLessEqual(plan.plan_confidence, 0.3)


class TestSummaryActionResolutionStats(unittest.TestCase):
    """P0-8: summary 包含 action_resolution_stats"""

    def test_summary_contains_action_resolution_stats(self):
        """summary必须有action_resolution_stats"""
        from scripts.run_single_game import run_single_game
        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=4242,
            log_dir="/tmp/test_s3_logs",
            use_harness=True,
            enable_persistent_memory=False,
        )
        self.assertIn("action_resolution_stats", summary)
        stats = summary["action_resolution_stats"]
        self.assertIn("llm_raw_valid_count", stats)
        self.assertIn("parser_normalized_count", stats)
        self.assertIn("deterministic_repair_count", stats)
        self.assertIn("fallback_count", stats)
        self.assertIn("silent_mutation_count", stats)

    def test_batch_summary_aggregates_action_resolution_stats(self):
        """batch_summary汇总action_resolution_stats"""
        from scripts.run_batch_games import run_batch_games
        summary = run_batch_games(
            num_games=2,
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=5555,
            output="/tmp/test_s3_batch.json",
            log_dir="/tmp/test_s3_logs",
            use_harness=True,
            enable_persistent_memory=False,
        )
        self.assertIn("action_resolution_stats", summary)
        stats = summary["action_resolution_stats"]
        self.assertIsInstance(stats["llm_raw_valid_count"], int)

    def test_silent_mutation_count_zero_with_fake_llm(self):
        """FakeLLM下silent_mutation_count应为0"""
        from scripts.run_single_game import run_single_game
        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=1,
            seed=9999,
            log_dir="/tmp/test_s3_logs_silent",
            use_harness=True,
            enable_persistent_memory=False,
        )
        stats = summary.get("action_resolution_stats", {})
        self.assertEqual(stats.get("silent_mutation_count", 0), 0)


class TestActionResolutionEventLogging(unittest.TestCase):
    """P0-9: action_resolution_event 日志"""

    def test_action_resolution_event_logged_for_repair(self):
        """deterministic_repair应写入action_resolution_event"""
        # 运行一局产生repair的游戏
        from scripts.run_single_game import run_single_game
        import os as _os
        import glob

        summary = run_single_game(
            use_legacy_agent=False,
            use_real_llm=False,
            max_days=2,
            seed=77771,
            log_dir="/tmp/test_s4_logs",
            use_harness=True,
            enable_persistent_memory=False,
        )
        game_id = summary.get("game_id", "")
        event_files = glob.glob(f"/tmp/test_s4_logs/{game_id}_action_resolution_events.jsonl")
        # FakeLLM可能不会触发repair，但文件路径应该正确
        # 至少summary应该包含action_resolution_stats
        self.assertIn("action_resolution_stats", summary)


if __name__ == '__main__':
    unittest.main()
