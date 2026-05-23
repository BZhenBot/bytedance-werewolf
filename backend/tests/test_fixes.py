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
        self.assertEqual(shoot_triggered_events[0]['player_id'], hunter_pid)
        self.assertEqual(shoot_triggered_events[0]['reason'], '被投票出局')
        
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
        
        self.assertEqual(result['resolution_rule'], 'majority')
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


if __name__ == '__main__':
    unittest.main()