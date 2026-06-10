import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.game.phase_manager import GamePhase, NightPhase, PhaseManager


class TestPhaseManager(unittest.TestCase):
    
    def test_initial_state(self):
        pm = PhaseManager()
        self.assertEqual(pm.current_phase, GamePhase.NIGHT)
        self.assertEqual(pm.night_subphase, NightPhase.WEREWOLF_ACTION)
        self.assertEqual(pm.day_count, 1)
    
    def test_advance_night_phase(self):
        pm = PhaseManager()
        
        pm.advance_night_phase()
        self.assertEqual(pm.night_subphase, NightPhase.SEER_ACTION)
        
        pm.advance_night_phase()
        self.assertEqual(pm.night_subphase, NightPhase.WITCH_ACTION)
        
        pm.advance_night_phase()
        self.assertEqual(pm.night_subphase, NightPhase.GUARD_ACTION)
        
        pm.advance_night_phase()
        self.assertEqual(pm.night_subphase, NightPhase.NIGHT_RESOLVE)
        
        pm.advance_night_phase()
        self.assertEqual(pm.current_phase, GamePhase.DAY)
        self.assertIsNone(pm.night_subphase)
    
    def test_advance_to_vote(self):
        pm = PhaseManager()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        
        pm.advance_to_vote()
        self.assertEqual(pm.current_phase, GamePhase.VOTE)
    
    def test_advance_to_judgement(self):
        pm = PhaseManager()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_to_vote()
        
        pm.advance_to_judgement()
        self.assertEqual(pm.current_phase, GamePhase.JUDGEMENT)
    
    def test_advance_to_next_night(self):
        pm = PhaseManager()
        
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_to_vote()
        pm.advance_to_judgement()
        
        pm.advance_to_next_night()
        self.assertEqual(pm.current_phase, GamePhase.NIGHT)
        self.assertEqual(pm.night_subphase, NightPhase.WEREWOLF_ACTION)
        self.assertEqual(pm.day_count, 2)
    
    def test_set_game_over(self):
        pm = PhaseManager()
        pm.set_game_over()
        self.assertEqual(pm.current_phase, GamePhase.GAME_OVER)
        self.assertIsNone(pm.night_subphase)
    
    def test_reset(self):
        pm = PhaseManager()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_to_vote()
        pm.advance_to_judgement()
        pm.advance_to_next_night()
        
        pm.reset()
        self.assertEqual(pm.current_phase, GamePhase.NIGHT)
        self.assertEqual(pm.night_subphase, NightPhase.WEREWOLF_ACTION)
        self.assertEqual(pm.day_count, 1)
    
    def test_is_phase_methods(self):
        pm = PhaseManager()
        
        self.assertTrue(pm.is_night_phase())
        self.assertFalse(pm.is_day_phase())
        self.assertFalse(pm.is_vote_phase())
        self.assertFalse(pm.is_game_over())
        
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        
        self.assertFalse(pm.is_night_phase())
        self.assertTrue(pm.is_day_phase())
        
        pm.advance_to_vote()
        self.assertTrue(pm.is_vote_phase())
        
        pm.set_game_over()
        self.assertTrue(pm.is_game_over())
    
    def test_get_phase_description(self):
        pm = PhaseManager()
        self.assertIn("夜晚", pm.get_phase_description())
        
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        pm.advance_night_phase()
        
        self.assertIn("第1天", pm.get_phase_description())
        self.assertIn("讨论阶段", pm.get_phase_description())
        
        pm.advance_to_vote()
        self.assertIn("投票阶段", pm.get_phase_description())
        
        pm.set_game_over()
        self.assertEqual(pm.get_phase_description(), "游戏结束")


if __name__ == '__main__':
    unittest.main()