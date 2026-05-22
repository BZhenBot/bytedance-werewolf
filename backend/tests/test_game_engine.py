import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.game.game_engine import GameEngine, GameState
from src.communication.message_bus import MessageBus
from src.logs.game_logger import GameLogger
from src.game.role_manager import Role, Team, Player


class TestGameEngine(unittest.TestCase):
    
    def setUp(self):
        self.logger = GameLogger()
        self.message_bus = MessageBus()
        self.engine = GameEngine(self.logger, self.message_bus)
        self.player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"]
    
    def test_initialize_game(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.assertEqual(self.engine.game_id, "test_game_001")
        self.assertEqual(self.engine.round_number, 1)
        self.assertEqual(len(self.engine.state.players), 12)
        
        for pid in self.player_ids:
            self.assertIn(pid, self.engine.state.players)
            self.assertTrue(self.engine.state.players[pid].alive)
    
    def test_get_alive_players(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        alive = self.engine.get_alive_players()
        self.assertEqual(len(alive), 12)
        
        self.engine.state.players["p1"].alive = False
        alive = self.engine.get_alive_players()
        self.assertEqual(len(alive), 11)
    
    def test_get_werewolves(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        wolves = self.engine.get_werewolves()
        self.assertEqual(len(wolves), 4)
        for wolf in wolves:
            self.assertEqual(wolf.role, Role.WEREWOLF)
    
    def test_check_game_end_wolf_win(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        for pid, player in self.engine.state.players.items():
            if player.role != Role.WEREWOLF:
                player.alive = False
        
        result = self.engine.check_game_end()
        self.assertEqual(result, Team.WEREWOLF)
    
    def test_check_game_end_good_win(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        for pid, player in self.engine.state.players.items():
            if player.role == Role.WEREWOLF:
                player.alive = False
        
        result = self.engine.check_game_end()
        self.assertEqual(result, Team.GOOD)
    
    def test_check_game_end_continue(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        result = self.engine.check_game_end()
        self.assertIsNone(result)
    
    def test_process_night_actions_kill(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.set_night_kill("p1")
        eliminated = self.engine.process_night_actions()
        
        self.assertEqual(len(eliminated), 1)
        self.assertIn("p1", eliminated)
        self.assertFalse(self.engine.state.players["p1"].alive)
        self.assertTrue(self.engine.state.players["p1"].killed_at_night)
    
    def test_process_night_actions_heal_protected(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.set_night_kill("p1")
        self.engine.set_night_heal("p1")
        eliminated = self.engine.process_night_actions()
        
        self.assertEqual(len(eliminated), 0)
        self.assertTrue(self.engine.state.players["p1"].alive)
    
    def test_process_night_actions_poison(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.set_night_poison("p1")
        eliminated = self.engine.process_night_actions()
        
        self.assertEqual(len(eliminated), 1)
        self.assertIn("p1", eliminated)
        self.assertTrue(self.engine.state.players["p1"].poisoned)
    
    def test_process_vote(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.cast_vote("p1", "p2")
        self.engine.cast_vote("p3", "p2")
        self.engine.cast_vote("p4", "p5")
        
        eliminated = self.engine.process_vote()
        self.assertEqual(eliminated, "p2")
        self.assertFalse(self.engine.state.players["p2"].alive)
        self.assertTrue(self.engine.state.players["p2"].voted_out)
    
    def test_process_vote_tie(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.cast_vote("p1", "p2")
        self.engine.cast_vote("p3", "p4")
        
        eliminated = self.engine.process_vote()
        self.assertIsNone(eliminated)
    
    def test_process_hunter_shoot(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        hunter_pid = None
        for pid, player in self.engine.state.players.items():
            if player.role == Role.HUNTER:
                hunter_pid = pid
                break
        
        self.engine.state.players[hunter_pid].alive = False
        self.engine.process_hunter_shoot(hunter_pid, "p1")
        
        self.assertFalse(self.engine.state.players["p1"].alive)
        self.assertIn("p1", self.engine.state.eliminated_players)
    
    def test_cast_vote_invalid_voter(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        self.engine.state.players["p1"].alive = False
        result = self.engine.cast_vote("p1", "p2")
        self.assertFalse(result)
    
    def test_cast_vote_invalid_target(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        result = self.engine.cast_vote("p1", "invalid_target")
        self.assertFalse(result)
    
    def test_get_partial_info_werewolf(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        wolf_pid = None
        for pid, player in self.engine.state.players.items():
            if player.role == Role.WEREWOLF:
                wolf_pid = pid
                break
        
        info = self.engine.get_partial_info(wolf_pid)
        self.assertIn('wolf_team', info)
        self.assertEqual(len(info['wolf_team']), 4)
    
    def test_get_partial_info_seer(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        
        seer_pid = None
        for pid, player in self.engine.state.players.items():
            if player.role == Role.SEER:
                seer_pid = pid
                break
        
        self.engine.set_night_seer("p1")
        info = self.engine.get_partial_info(seer_pid)
        self.assertIn('seer_results', info)
        self.assertIn('p1', info['seer_results'])
    
    def test_get_public_info(self):
        self.engine.initialize_game(self.player_ids, "test_game_001")
        info = self.engine.get_public_info()
        
        self.assertIn('alive_players', info)
        self.assertIn('eliminated_players', info)
        self.assertIn('phase', info)
        self.assertIn('round_number', info)


if __name__ == '__main__':
    unittest.main()