import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from src.communication.message_bus import MessageBus
from src.game.game_engine import GameEngine
from src.logs.game_logger import GameLogger
from src.game.role_manager import Role


if __name__ == '__main__':
    logger = GameLogger()
    message_bus = MessageBus()
    engine = GameEngine(logger, message_bus, use_unified_player_agent=False)
    player_ids = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "p8", "p9"]
    
    engine.initialize_game(player_ids, "test_wolf_tie_no_leader")
    
    wolves = [pid for pid, player in engine.state.players.items() if player.role == Role.WEREWOLF]
    print(f"Wolves: {wolves}")
    print(f"Wolf votes before: {engine.state.wolf_votes}")
    
    engine.set_wolf_vote(wolves[0], "p5")
    engine.set_wolf_vote(wolves[1], "p6")
    engine.set_wolf_vote(wolves[2], "p7")
    
    print(f"Wolf votes after: {engine.state.wolf_votes}")
    result = engine.resolve_wolf_votes()
    print(f"Result: {result}")
    print(f"Resolution rule: {result['resolution_rule']}")
    print(f"Top candidates: {result['top_candidates']}")
    print(f"Vote counts: {result['vote_counts']}")
