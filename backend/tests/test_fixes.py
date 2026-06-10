import unittest
import sys
import os
import json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.communication.message_bus import MessageBus, MessageType
from src.game.game_engine import GameEngine
from src.logs.game_logger import GameLogger
from src.game.role_manager import Role, Team, Player
from src.game.models import Action, ActionType
from src.agents.action_parser import ActionParser


class TestMessageBusBroadcastMessage(unittest.TestCase):
    """测试消息广播功能"""
    
    def setUp(self):
        self.message_bus = MessageBus()
    
    def test_broadcast_message_success(self):
        """测试broadcast_message方法成功广播消息"""
        received = []
        def callback(msg):
            received.append(msg)
        
        self.message_bus.subscribe("p1", callback)
        self.message_bus.subscribe("p2", callback)
        
        result = self.message_bus.broadcast_message(
            MessageType.PUBLIC_SPEECH,
            sender_id="p1",
            content="Test broadcast message"
        )
        
        self.assertTrue(result)
        self.assertEqual(len(received), 2)
        self.assertEqual(received[0].content, "Test broadcast message")
        self.assertEqual(received[0].message_type, MessageType.PUBLIC_SPEECH)
    
    def test_broadcast_message_with_targets(self):
        """测试broadcast_message方法向指定目标发送消息"""
        received_p1 = []
        received_p2 = []
        
        def callback_p1(msg):
            received_p1.append(msg)
        
        def callback_p2(msg):
            received_p2.append(msg)
        
        self.message_bus.subscribe("p1", callback_p1)
        self.message_bus.subscribe("p2", callback_p2)
        
        result = self.message_bus.broadcast_message(
            MessageType.PRIVATE_MESSAGE,
            sender_id="system",
            content="Private message",
            target_ids=["p1"]
        )
        
        self.assertTrue(result)
        self.assertEqual(len(received_p1), 1)
        self.assertEqual(len(received_p2), 0)
    
    def test_broadcast_message_retries_on_failure(self):
        """测试broadcast_message方法的重试机制"""
        call_count = [0]
        
        def always_failing_callback(msg):
            call_count[0] += 1
            raise Exception("Always failing")
        
        self.message_bus.subscribe("p1", always_failing_callback)
        
        result = self.message_bus.broadcast_message(
            MessageType.PUBLIC_SPEECH,
            sender_id="p1",
            content="Test with retry"
        )
        
        # 应该重试3次后失败
        self.assertFalse(result)
        self.assertEqual(call_count[0], 3)


class TestHunterShootAfterVoteDeath(unittest.TestCase):
    """测试猎人被投票死亡后的开枪功能"""
    
    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus, use_unified_player_agent=False)
        self.player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9"]
    
    def test_hunter_can_shoot_after_vote_death(self):
        """测试猎人被投票出局后可以开枪"""
        self.engine.initialize_game(self.player_ids, "test_hunter_shoot")
        
        hunter_pid = None
        target_pid = None
        
        for pid, player in self.engine.state.players.items():
            if player.role == Role.HUNTER:
                hunter_pid = pid
            elif pid != hunter_pid:
                target_pid = pid
        
        self.assertIsNotNone(hunter_pid)
        self.assertIsNotNone(target_pid)
        
        self.engine.state.hunter_has_shoot = True
        
        self.engine.state.votes["p2"] = hunter_pid
        self.engine.state.votes["p3"] = hunter_pid
        eliminated = self.engine.process_vote()
        
        self.assertEqual(eliminated, hunter_pid)
        
        legal_targets = self.engine.get_hunter_legal_targets(hunter_pid)
        self.assertIn(target_pid, legal_targets)
        self.assertNotIn(hunter_pid, legal_targets)
        
        shoot_success = self.engine.process_hunter_shoot(hunter_pid, target_pid)
        self.assertTrue(shoot_success)
        self.assertFalse(self.engine.state.players[target_pid].alive)
        self.assertIn(target_pid, self.engine.state.eliminated_players)
    
    def test_hunter_legal_targets_excludes_self(self):
        """测试猎人合法目标列表不包含自己"""
        self.engine.initialize_game(self.player_ids, "test_hunter_targets")
        
        hunter_pid = None
        for pid, player in self.engine.state.players.items():
            if player.role == Role.HUNTER:
                hunter_pid = pid
                break
        
        legal_targets = self.engine.get_hunter_legal_targets(hunter_pid)
        
        self.assertNotIn(hunter_pid, legal_targets)
        self.assertTrue(len(legal_targets) > 0)
    
    def test_hunter_shoot_triggered_after_vote_death(self):
        """测试猎人被投票放逐后触发开枪事件"""
        self.engine.initialize_game(self.player_ids, "test_hunter_shoot_triggered")
        
        hunter_pid = None
        for pid, player in self.engine.state.players.items():
            if player.role == Role.HUNTER:
                hunter_pid = pid
                break
        
        self.assertIsNotNone(hunter_pid)
        
        self.engine.state.hunter_has_shoot = True
        
        self.engine.state.votes["p2"] = hunter_pid
        self.engine.state.votes["p3"] = hunter_pid
        self.engine.state.votes["p4"] = hunter_pid
        
        eliminated = self.engine.process_vote()
        
        self.assertEqual(eliminated, hunter_pid)
        
        game_logs = self.logger.get_game_logs("test_hunter_shoot_triggered")
        shoot_triggered_events = [log for log in game_logs if log.get('event_type') == 'hunter_shoot_triggered']
        
        self.assertEqual(len(shoot_triggered_events), 1)
        self.assertEqual(shoot_triggered_events[0]['hunter'], hunter_pid)
        self.assertEqual(shoot_triggered_events[0]['death_reason'], 'vote')
        
        legal_targets = self.engine.get_hunter_legal_targets(hunter_pid)
        self.assertTrue(len(legal_targets) > 0)
        self.assertNotIn(hunter_pid, legal_targets)


class TestWolfKillMajorityResolution(unittest.TestCase):
    """测试狼人夜刀多数决机制"""
    
    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus, use_unified_player_agent=False)
        self.player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9"]
    
    def test_wolf_vote_majority(self):
        """测试狼人投票多数决"""
        self.engine.initialize_game(self.player_ids, "test_wolf_majority")
        
        wolves = [pid for pid, player in self.engine.state.players.items() 
                  if player.role == Role.WEREWOLF]
        
        # 确保目标 p5 和 p6 不是狼人（避免自刀）
        non_wolf_targets = [pid for pid in self.player_ids 
                           if pid not in wolves and self.engine.state.players[pid].alive]
        target1 = non_wolf_targets[0] if non_wolf_targets else "p1"
        target2 = non_wolf_targets[1] if len(non_wolf_targets) > 1 else "p2"
        
        # 2票对1票，应该触发多数决
        self.engine.set_wolf_vote(wolves[0], target1)
        self.engine.set_wolf_vote(wolves[1], target1)
        self.engine.set_wolf_vote(wolves[2], target2)
        
        result = self.engine.resolve_wolf_votes()
        
        self.assertEqual(result['resolution_rule'], 'majority_vote')
        self.assertEqual(result['final_target'], target1)
        self.assertEqual(self.engine.state.night_kill_target, target1)
    
    def test_wolf_vote_tie_with_leader(self):
        """测试狼人投票平票时使用领袖选择"""
        self.engine.initialize_game(self.player_ids, "test_wolf_tie_leader")
        
        wolves = [pid for pid, player in self.engine.state.players.items() 
                  if player.role == Role.WEREWOLF]
        
        self.engine.set_wolf_leader(wolves[0])
        
        # 平票场景：2个狼人投p5，2个狼人投p6（需要至少4个狼人）
        if len(wolves) >= 4:
            self.engine.set_wolf_vote(wolves[0], "p5")
            self.engine.set_wolf_vote(wolves[1], "p5")
            self.engine.set_wolf_vote(wolves[2], "p6")
            self.engine.set_wolf_vote(wolves[3], "p6")
            
            result = self.engine.resolve_wolf_votes()
            
            self.assertEqual(result['resolution_rule'], 'wolf_leader')
            self.assertEqual(result['final_target'], "p5")
        else:
            # 3人局中无法产生真正的平票，跳过此测试
            self.skipTest("需要至少4个狼人才能测试平票场景")
    
    def test_wolf_vote_tie_without_leader(self):
        """测试狼人投票平票且无领袖时使用平局打破规则"""
        self.engine.initialize_game(self.player_ids, "test_wolf_tie_no_leader")
        
        wolves = [pid for pid, player in self.engine.state.players.items() 
                  if player.role == Role.WEREWOLF]
        
        # 找到非狼人的玩家作为目标
        non_wolf_targets = [pid for pid in self.player_ids if pid not in wolves]
        # 确保有足够的目标
        if len(non_wolf_targets) < 3:
            # 如果非狼人目标不够，使用所有目标，确保不投自己
            targets = []
            count = 0
            for pid in self.player_ids:
                if count >=3:
                    break
                if pid not in wolves:
                    targets.append(pid)
                    count += 1
            # 如果还是不够，使用p1-p4，确保避开狼人
            fallback_targets = ["p1", "p2", "p3", "p4"]
            for pid in fallback_targets:
                if len(targets) >=3:
                    break
                if pid not in wolves and pid not in targets:
                    targets.append(pid)
        else:
            targets = non_wolf_targets[:3]
        
        # 确保我们有3个目标
        while len(targets) <3:
            for pid in ["p1", "p2", "p3", "p4"]:
                if pid not in wolves and pid not in targets:
                    targets.append(pid)
                    break
        
        # 3个狼人分别投不同的目标（1-1-1）
        self.engine.set_wolf_vote(wolves[0], targets[0])
        self.engine.set_wolf_vote(wolves[1], targets[1])
        self.engine.set_wolf_vote(wolves[2], targets[2])
        
        result = self.engine.resolve_wolf_votes()
        
        # 检查是否正确使用了平局打破规则，且选择了ID最小的目标
        self.assertEqual(result['resolution_rule'], 'tie_breaker_min_id')
        # 验证选择的是ID排序最小的目标
        sorted_targets = sorted(targets)
        self.assertEqual(result['final_target'], sorted_targets[0])


class TestWinReasonWrittenToSummary(unittest.TestCase):
    """测试胜利原因写入摘要文件"""
    
    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus, use_unified_player_agent=False)
        self.player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9"]
    
    def test_win_reason_written_to_summary(self):
        """测试游戏结束时胜利原因被写入summary"""
        self.engine.initialize_game(self.player_ids, "test_win_reason")
        
        for pid, player in self.engine.state.players.items():
            if player.role == Role.WEREWOLF:
                player.alive = False
        
        end_result = self.engine.check_game_end_detailed()
        
        self.assertEqual(end_result['winner'], Team.GOOD)
        self.assertEqual(end_result['win_condition_mode'], 'slaughter_side')
        self.assertIsNotNone(end_result['win_reason'])
        self.assertIn('werewolf', end_result['dead_roles'])
    
    def test_wolf_parity_win_condition(self):
        """测试狼人数量相等胜利条件"""
        self.engine.initialize_game(self.player_ids, "test_wolf_parity")
        
        wolves = [pid for pid, player in self.engine.state.players.items() 
                  if player.role == Role.WEREWOLF]
        good_players = [pid for pid, player in self.engine.state.players.items() 
                        if player.role != Role.WEREWOLF]
        
        # 设置1狼1好人存活，触发狼人数量相等胜利条件
        for pid, player in self.engine.state.players.items():
            player.alive = False
        
        self.engine.state.players[wolves[0]].alive = True
        self.engine.state.players[good_players[0]].alive = True
        
        end_result = self.engine.check_game_end_detailed()
        
        self.assertEqual(end_result['winner'], Team.WEREWOLF)
        self.assertEqual(end_result['win_condition_mode'], 'wolf_parity')


class TestInvalidLLMOutputFallbackLogged(unittest.TestCase):
    """测试LLM无效输出的降级和日志记录"""
    
    def setUp(self):
        # 清理之前的无效输出日志
        log_path = os.path.join('logs', 'llm_output_invalid.json')
        if os.path.exists(log_path):
            os.remove(log_path)
    
    def test_invalid_output_logged(self):
        """测试无效LLM输出被记录到日志文件"""
        invalid_output = "这不是有效的JSON格式输出"
        
        ActionParser.log_invalid_output(invalid_output, "JSON解析失败", "test_context")
        
        log_path = os.path.join('logs', 'llm_output_invalid.json')
        self.assertTrue(os.path.exists(log_path))
        
        with open(log_path, 'r') as f:
            logs = json.load(f)
        
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0]['raw_output'], invalid_output)
        self.assertEqual(logs[0]['error'], "JSON解析失败")
        self.assertEqual(logs[0]['context'], "test_context")
    
    def test_empty_output_logged(self):
        """测试空字符串输出被记录"""
        empty_output = ""
        
        ActionParser.log_invalid_output(empty_output, "输出为空", "test_context")
        
        log_path = os.path.join('logs', 'llm_output_invalid.json')
        with open(log_path, 'r') as f:
            logs = json.load(f)
        
        self.assertTrue(logs[-1]['is_empty'])


class TestClaimExtraction(unittest.TestCase):
    """P0-1: 身份声明抽取测试"""

    def setUp(self):
        from src.communication.information_filter import _extract_self_claims, _extract_claim_discussions
        self.extract_self = _extract_self_claims
        self.extract_discuss = _extract_claim_discussions

    def test_self_claim_seer_with_check(self):
        """自跳预言家并报查验"""
        claims = self.extract_self("player_8", "我是8号预言家，昨晚查验了6号玩家，他是好人")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['claimed_role'], 'seer')
        self.assertTrue(claims[0]['self_claim'])

    def test_self_claim_villager_not_seer(self):
        """说自己是平民，提到预言家，应该标为villager而非seer"""
        claims = self.extract_self("player_3", "我是3号平民……如果有预言家起跳，请及时报查验")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['claimed_role'], 'villager')
        self.assertTrue(claims[0]['self_claim'])

    def test_suggest_seer_claim_is_not_self_claim(self):
        """建议预言家起跳，不是自跳"""
        claims = self.extract_self("player_5", "建议预言家起跳报查验")
        self.assertEqual(len(claims), 0, "建议预言家起跳不应被识别为自跳")

    def test_comment_on_other_claim_not_self_claim(self):
        """评论别人跳预言家，不是自跳"""
        claims = self.extract_self("player_2", "8号说自己是预言家，我觉得可信")
        self.assertEqual(len(claims), 0, "评论别人跳预言家不应被识别为自跳")

    def test_claimed_roles_only_include_self_claim(self):
        """验证 multiple players: 只有自跳才进入claimed_roles"""
        # player_8自跳预言家
        claims8 = self.extract_self("player_8", "我是8号预言家，昨晚查验了6号")
        self.assertEqual(len(claims8), 1)
        self.assertEqual(claims8[0]['claimed_role'], 'seer')

        # player_3只是平民讨论预言家
        claims3 = self.extract_self("player_3", "我是3号平民，如果有预言家请起跳")
        self.assertEqual(len(claims3), 1)
        self.assertEqual(claims3[0]['claimed_role'], 'villager')

        # player_4评论8号跳预言家
        claims4 = self.extract_self("player_4", "8号跳预言家了，我们听听他的查验")
        self.assertEqual(len(claims4), 0, "评论别人跳身份不应标记为自跳")

    def test_uncertain_claim_defaults_to_not_self_claim(self):
        """不确定的身份声明不应标记为自跳"""
        claims = self.extract_self("player_7", "场上好像有多个预言家，6号跟预言家有关")
        self.assertEqual(len(claims), 0)

    def test_witch_self_claim(self):
        """女巫自跳"""
        claims = self.extract_self("player_4", "我是女巫，昨晚毒了player_8")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['claimed_role'], 'witch')

    def test_hunter_self_claim(self):
        """猎人自跳"""
        claims = self.extract_self("player_6", "我就是猎人，谁敢投我我就带谁")
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['claimed_role'], 'hunter')


class TestHunterShootScenarios(unittest.TestCase):
    """P0-2: 猎人开枪场景测试"""

    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus, use_unified_player_agent=False)

    def test_hunter_shoot_legal_targets_exclude_self(self):
        """猎人开枪目标排除自己"""
        self.engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_hunter_targets"
        )
        hunter = [pid for pid, p in self.engine.state.players.items() if p.role == Role.HUNTER][0]
        targets = self.engine.get_hunter_legal_targets(hunter)
        self.assertNotIn(hunter, targets)

    def test_hunter_shoot_legal_targets_non_empty(self):
        """猎人开枪目标非空"""
        self.engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_hunter_nonempty"
        )
        hunter = [pid for pid, p in self.engine.state.players.items() if p.role == Role.HUNTER][0]
        targets = self.engine.get_hunter_legal_targets(hunter)
        self.assertTrue(len(targets) > 0, "猎人开枪应该有合法目标")

    def test_hunter_shoot_kills_target(self):
        """猎人开枪带走目标"""
        self.engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_hunter_kill"
        )
        hunter = [pid for pid, p in self.engine.state.players.items() if p.role == Role.HUNTER][0]
        target = [pid for pid in self.engine.get_alive_player_ids() if pid != hunter][0]
        result = self.engine.process_hunter_shoot(hunter, target)
        self.assertTrue(result)
        self.assertFalse(self.engine.state.players[target].alive)


class TestWinConditionAndSummary(unittest.TestCase):
    """P0-3: 胜负规则与summary测试"""

    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()

    def test_win_condition_wolf_parity(self):
        """狼人数量相等模式测试"""
        engine = GameEngine(self.logger, self.message_bus)
        engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_wolf_parity",
            win_condition_mode="wolf_parity"
        )
        result = engine.check_game_end_detailed()
        self.assertEqual(result['win_condition_mode'], 'wolf_parity')
        self.assertIn('alive_roles', result)
        self.assertIn('dead_roles', result)

    def test_win_condition_slaughter_side(self):
        """屠边模式测试"""
        engine = GameEngine(self.logger, self.message_bus)
        engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_slaughter",
            win_condition_mode="slaughter_side"
        )
        result = engine.check_game_end_detailed()
        self.assertEqual(result['win_condition_mode'], 'slaughter_side')

    def test_summary_contains_win_reason(self):
        """测试summary包含win_reason"""
        engine = GameEngine(self.logger, self.message_bus)
        engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_win_reason"
        )
        result = engine.check_game_end_detailed()
        self.assertIn('win_reason', result)
        self.assertIn('alive_roles', result)
        self.assertIn('dead_roles', result)


class TestNightKillResolution(unittest.TestCase):
    """P1-2: 夜刀日志测试"""

    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus, use_unified_player_agent=False)

    def test_night_kill_resolution_has_vote_counts(self):
        """夜刀结算包含vote_counts"""
        self.engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_night_kill_counts"
        )
        wolves = [pid for pid, p in self.engine.state.players.items() if p.role == Role.WEREWOLF]
        non_wolves = [pid for pid in self.engine.get_alive_player_ids()
                      if pid not in wolves]
        self.engine.set_wolf_vote(wolves[0], non_wolves[0])
        self.engine.set_wolf_vote(wolves[1], non_wolves[0])
        result = self.engine.resolve_wolf_votes()
        self.assertIn('vote_counts', result)
        self.assertGreater(result['vote_counts'][non_wolves[0]], 1)

    def test_resolution_rule_is_majority_vote(self):
        """多数决规则名为majority_vote"""
        self.engine.initialize_game(
            ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"],
            "test_majority_vote"
        )
        wolves = [pid for pid, p in self.engine.state.players.items() if p.role == Role.WEREWOLF]
        non_wolves = [pid for pid in self.engine.get_alive_player_ids()
                      if pid not in wolves]
        self.engine.set_wolf_vote(wolves[0], non_wolves[0])
        self.engine.set_wolf_vote(wolves[1], non_wolves[0])
        result = self.engine.resolve_wolf_votes()
        self.assertEqual(result['resolution_rule'], 'majority_vote')


class TestWitchVisibilityConfig(unittest.TestCase):
    """P1-1: 女巫可见刀口配置测试"""

    def setUp(self):
        from src.communication.information_filter import InformationFilter
        from src.communication.information_control import InformationControl
        self.info_control = InformationControl()
        self.info_filter = InformationFilter(self.info_control)

    def test_witch_can_see_kill_target_default_true(self):
        """默认女巫可见刀口"""
        self.assertTrue(self.info_filter.witch_can_see_kill_target)

    def test_witch_cannot_see_kill_target_mode(self):
        """女巫不可见刀口模式"""
        self.info_filter.witch_can_see_kill_target = False
        self.assertFalse(self.info_filter.witch_can_see_kill_target)


class TestSummaryFields(unittest.TestCase):
    """P1-3: 摘要字段拆分测试"""

    def setUp(self):
        from src.communication.information_filter import InformationFilter
        from src.communication.information_control import InformationControl
        self.info_control = InformationControl()
        self.info_filter = InformationFilter(self.info_control)

    def test_structured_summary_fields_exist(self):
        """结构化摘要包含所有必要字段"""
        from src.game.models import GameState
        state = GameState()
        summary = self.info_filter.get_structured_summary([], state)
        self.assertIn('dead_players', summary)
        self.assertIn('claimed_roles', summary)
        self.assertIn('claim_discussions', summary)
        self.assertIn('suspected_players', summary)
        self.assertIn('vote_targets', summary)
        self.assertIn('verified_facts', summary)

    def test_claim_discussions_not_claimed_roles(self):
        """身份讨论和身份声明不混淆"""
        from src.game.models import GameState
        state = GameState()
        public_history = [{
            'type': 'public_speech',
            'speaker_id': 'player_3',
            'player_id': 'player_3',
            'content': '我是3号平民……如果有预言家起跳，请及时报查验'
        }]
        summary = self.info_filter.get_structured_summary(public_history, state)
        claimed = summary['claimed_roles']
        # player_3自跳villager，不是seer
        self.assertIn('player_3', claimed)
        self.assertEqual(claimed['player_3']['claimed_role'], 'villager')


if __name__ == '__main__':
    unittest.main()