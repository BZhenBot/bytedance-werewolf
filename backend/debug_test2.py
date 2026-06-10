import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from src.game.game_engine import GameEngine
from src.communication.message_bus import MessageBus
from src.logs.game_logger import GameLogger
from src.game.models import Action, ActionType
from src.game.role_manager import Role


logger = GameLogger()
message_bus = MessageBus()
engine = GameEngine(logger, message_bus, use_unified_player_agent=True, use_legacy_agent=False)
player_ids = [f"player_{i}" for i in range(1, 13)]
engine.initialize_game(player_ids, "test_debug")

wolves = [pid for pid, player in engine.state.players.items() if player.role == Role.WEREWOLF]
print(f"Wolves: {wolves}")
print(f"All players: {list(engine.state.players.keys())}")

wolf_id = wolves[0]

action = Action(
    player_id=wolf_id,
    action_type=ActionType.KILL,
    target="player_2",
    reason_summary="test kill",
    raw_output="test"
)

success = engine.apply_action(action)
print(f"Apply action success: {success}")
print(f"Wolf votes: {engine.state.wolf_votes}")
print(f"Night kill target: {engine.state.night_kill_target}")
