import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.game.game_engine import GameEngine
from src.communication.message_bus import MessageBus
from src.logs.game_logger import GameLogger
from src.agents.werewolf_agent import WerewolfAgent
from src.agents.seer_agent import SeerAgent
from src.agents.witch_agent import WitchAgent
from src.agents.hunter_agent import HunterAgent
from src.agents.guard_agent import GuardAgent
from src.agents.villager_agent import VillagerAgent
from src.game.role_manager import Role


def create_agent(player_id: str, role: Role, logger):
    if role == Role.WEREWOLF:
        return WerewolfAgent(player_id, logger)
    elif role == Role.SEER:
        return SeerAgent(player_id, logger)
    elif role == Role.WITCH:
        return WitchAgent(player_id, logger)
    elif role == Role.HUNTER:
        return HunterAgent(player_id, logger)
    elif role == Role.GUARD:
        return GuardAgent(player_id, logger)
    elif role == Role.VILLAGER:
        return VillagerAgent(player_id, logger)
    return None


def test_game_flow():
    print("=== 测试狼人杀游戏流程 ===")
    
    logger = GameLogger()
    message_bus = MessageBus()
    engine = GameEngine(logger, message_bus)
    
    player_ids = ["player_1", "player_2", "player_3", "player_4", "player_5", 
                  "player_6", "player_7", "player_8", "player_9", "player_10",
                  "player_11", "player_12"]
    
    engine.initialize_game(player_ids, "test_game_001")
    
    print(f"游戏ID: test_game_001")
    print(f"玩家数量: {len(engine.state.players)}")
    
    role_counts = {}
    for pid, player in engine.state.players.items():
        role_counts[player.role.value] = role_counts.get(player.role.value, 0) + 1
    
    print("\n角色分配:")
    for role, count in role_counts.items():
        print(f"  {role}: {count} 人")
    
    wolf_team = [pid for pid, player in engine.state.players.items() if player.role == Role.WEREWOLF]
    print(f"\n狼人团队: {wolf_team}")
    
    agents = {}
    for pid, player in engine.state.players.items():
        agent = create_agent(pid, player.role, logger)
        if agent:
            agents[pid] = agent
            message_bus.subscribe(pid, lambda msg, pid=pid: None)
    
    wolf_agents = [agent for agent in agents.values() if isinstance(agent, WerewolfAgent)]
    wolf_ids = [a.agent_id for a in wolf_agents]
    for agent in wolf_agents:
        agent.set_wolf_team(wolf_ids)
    
    print("\n=== 夜晚阶段 ===")
    print("当前阶段:", engine.phase_manager.current_phase.value)
    
    for pid, agent in agents.items():
        if not engine.state.players[pid].alive:
            continue
        
        partial_info = engine.get_partial_info(pid)
        partial_info['game_id'] = "test_game_001"
        
        decision = agent.decide(partial_info)
        action = decision.get('action')
        target = decision.get('target')
        
        if action == 'kill' and isinstance(agent, WerewolfAgent):
            engine.set_night_kill(target)
            print(f"狼人 {pid} 选择刀杀: {target}")
        elif action == 'check' and isinstance(agent, SeerAgent):
            result = engine.set_night_seer(target)
            print(f"预言家 {pid} 查验: {target} -> {result.value}")
        elif action == 'heal' and isinstance(agent, WitchAgent):
            engine.set_night_heal(target)
            print(f"女巫 {pid} 使用解药救: {target}")
        elif action == 'poison' and isinstance(agent, WitchAgent):
            engine.set_night_poison(target)
            print(f"女巫 {pid} 使用毒药毒杀: {target}")
        elif action == 'guard' and isinstance(agent, GuardAgent):
            engine.set_night_guard(target)
            print(f"守卫 {pid} 守护: {target}")
    
    eliminated = engine.process_night_actions()
    print(f"\n夜晚结束，出局玩家: {eliminated}")
    
    print("\n=== 白天阶段 ===")
    engine.phase_manager.advance_to_vote()
    
    print("玩家发言:")
    for pid, agent in agents.items():
        if engine.state.players[pid].alive:
            speech = agent.speak()
            print(f"{pid}: {speech}")
    
    print("\n=== 投票阶段 ===")
    candidates = engine.get_alive_player_ids()
    
    for pid, agent in agents.items():
        if engine.state.players[pid].alive:
            target = agent.vote(candidates)
            if target and target != pid:
                engine.cast_vote(pid, target)
                print(f"{pid} 投票给: {target}")
    
    vote_results = engine.get_vote_results()
    print("\n投票结果:")
    for target, count in vote_results.items():
        print(f"  {target}: {count} 票")
    
    eliminated = engine.process_vote()
    if eliminated:
        print(f"\n{eliminated} 被投票淘汰")
    
    winner = engine.check_game_end()
    if winner:
        print(f"\n=== 游戏结束 ===")
        print(f"获胜方: {winner.value}")
    else:
        print("\n=== 游戏继续 ===")
        print("进入下一轮")
    
    print("\n=== 测试完成 ===")
    logger.export_logs("test_game_001")
    print("日志已导出")


if __name__ == "__main__":
    test_game_flow()
