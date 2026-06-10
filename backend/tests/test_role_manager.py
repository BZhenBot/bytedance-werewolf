import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.game.role_manager import Role, Team, Player, RoleManager


class TestRoleManager(unittest.TestCase):
    
    def test_role_enum_values(self):
        self.assertEqual(Role.WEREWOLF.value, "werewolf")
        self.assertEqual(Role.SEER.value, "seer")
        self.assertEqual(Role.WITCH.value, "witch")
        self.assertEqual(Role.HUNTER.value, "hunter")
        self.assertEqual(Role.GUARD.value, "guard")
        self.assertEqual(Role.VILLAGER.value, "villager")
    
    def test_team_enum_values(self):
        self.assertEqual(Team.WEREWOLF.value, "werewolf")
        self.assertEqual(Team.GOOD.value, "good")
    
    def test_player_creation(self):
        player = Player("test_player", Role.SEER)
        self.assertEqual(player.player_id, "test_player")
        self.assertEqual(player.role, Role.SEER)
        self.assertTrue(player.alive)
        self.assertFalse(player.voted_out)
        self.assertFalse(player.killed_at_night)
    
    def test_player_get_team(self):
        wolf = Player("wolf1", Role.WEREWOLF)
        seer = Player("seer1", Role.SEER)
        self.assertEqual(wolf.get_team(), Team.WEREWOLF)
        self.assertEqual(seer.get_team(), Team.GOOD)
    
    def test_default_role_distribution_12_players(self):
        roles = RoleManager.get_default_role_distribution(12)
        self.assertEqual(len(roles), 12)
        self.assertEqual(roles.count(Role.WEREWOLF), 4)
        self.assertEqual(roles.count(Role.SEER), 1)
        self.assertEqual(roles.count(Role.WITCH), 1)
        self.assertEqual(roles.count(Role.HUNTER), 1)
        self.assertEqual(roles.count(Role.GUARD), 1)
        self.assertEqual(roles.count(Role.VILLAGER), 4)
    
    def test_default_role_distribution_9_players(self):
        roles = RoleManager.get_default_role_distribution(9)
        self.assertEqual(len(roles), 9)
        self.assertEqual(roles.count(Role.WEREWOLF), 3)
        self.assertEqual(roles.count(Role.SEER), 1)
        self.assertEqual(roles.count(Role.WITCH), 1)
        self.assertEqual(roles.count(Role.HUNTER), 1)
        self.assertEqual(roles.count(Role.VILLAGER), 3)
    
    def test_assign_roles(self):
        player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9", "p10", "p11", "p12"]
        assignments = RoleManager.assign_roles(player_ids)
        
        self.assertEqual(len(assignments), 12)
        self.assertEqual(set(assignments.keys()), set(player_ids))
        
        role_counts = {}
        for role in assignments.values():
            role_counts[role] = role_counts.get(role, 0) + 1
        
        self.assertEqual(role_counts.get(Role.WEREWOLF), 4)
        self.assertEqual(role_counts.get(Role.SEER), 1)
        self.assertEqual(role_counts.get(Role.WITCH), 1)
    
    def test_get_role_description(self):
        desc = RoleManager.get_role_description(Role.WEREWOLF)
        self.assertIn("狼人", desc)
        self.assertIn("刀杀", desc)
    
    def test_get_team_members(self):
        players = [
            Player("p1", Role.WEREWOLF),
            Player("p2", Role.SEER),
            Player("p3", Role.WEREWOLF),
            Player("p4", Role.VILLAGER),
        ]
        
        wolves = RoleManager.get_team_members(players, Team.WEREWOLF)
        self.assertEqual(len(wolves), 2)
        
        good = RoleManager.get_team_members(players, Team.GOOD)
        self.assertEqual(len(good), 2)
    
    def test_invalid_player_count(self):
        with self.assertRaises(ValueError):
            RoleManager.get_default_role_distribution(10)


if __name__ == '__main__':
    unittest.main()