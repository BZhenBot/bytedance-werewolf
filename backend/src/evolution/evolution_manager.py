from typing import Dict, Any, Optional, List
from .analyzer import GameAnalyzer
from .optimizer import StrategyOptimizer
from .experience_store import ExperienceStore
from ..game.game_engine import GameEngine
from ..game.role_manager import Role
from ..communication.message_bus import MessageBus
from ..logs.game_logger import GameLogger
from ..agents.werewolf_agent import WerewolfAgent
from ..agents.seer_agent import SeerAgent
from ..agents.witch_agent import WitchAgent
from ..agents.hunter_agent import HunterAgent
from ..agents.guard_agent import GuardAgent
from ..agents.villager_agent import VillagerAgent
import asyncio
import json
import os


class EvolutionManager:
    def __init__(self):
        self.analyzer = GameAnalyzer(GameLogger())
        self.optimizer = StrategyOptimizer(self.analyzer)
        self.experience_store = ExperienceStore()
        self.evolution_history: List[Dict] = []
        self.current_generation = 0
        self.target_generations = 10
        self.stats = {
            'total_games_played': 0,
            'wolf_wins': 0,
            'good_wins': 0,
            'average_duration': 0,
            'improvements_made': 0
        }
    
    def create_agent(self, player_id: str, role: Role) -> Any:
        if role == Role.WEREWOLF:
            agent = WerewolfAgent(player_id, self.analyzer.logger)
            agent.target_priority = self.optimizer.strategy_templates['werewolf'].get('kill_priority', ['seer', 'witch', 'hunter', 'guard', 'villager'])
            return agent
        elif role == Role.SEER:
            return SeerAgent(player_id, self.analyzer.logger)
        elif role == Role.WITCH:
            agent = WitchAgent(player_id, self.analyzer.logger)
            agent.heal_strategy = self.optimizer.strategy_templates['witch'].get('heal_strategy', 'save_key')
            agent.poison_strategy = self.optimizer.strategy_templates['witch'].get('poison_strategy', 'aggressive')
            return agent
        elif role == Role.HUNTER:
            return HunterAgent(player_id, self.analyzer.logger)
        elif role == Role.GUARD:
            agent = GuardAgent(player_id, self.analyzer.logger)
            agent.protect_priority = self.optimizer.strategy_templates['guard'].get('protect_priority', ['seer', 'witch', 'self', 'hunter'])
            return agent
        elif role == Role.VILLAGER:
            return VillagerAgent(player_id, self.analyzer.logger)
        return None
    
    async def run_single_game(self, game_id: str) -> Dict[str, Any]:
        player_ids = [f"player_{i}" for i in range(1, 13)]
        logger = GameLogger()
        message_bus = MessageBus()
        engine = GameEngine(logger, message_bus)
        
        engine.initialize_game(player_ids, game_id)
        
        agents = {}
        for player_id in player_ids:
            player = engine.state.players[player_id]
            agent = self.create_agent(player_id, player.role)
            if agent:
                agents[player_id] = agent
        
        wolf_team = [pid for pid, agent in agents.items() if isinstance(agent, WerewolfAgent)]
        for pid in wolf_team:
            if isinstance(agents[pid], WerewolfAgent):
                agents[pid].set_wolf_team(wolf_team)
        
        while True:
            if engine.phase_manager.is_night_phase():
                for pid in engine.get_alive_player_ids():
                    agent = agents.get(pid)
                    if agent:
                        partial_info = engine.get_partial_info(pid)
                        partial_info['game_id'] = game_id
                        decision = agent.decide(partial_info)
                        action = decision.get('action')
                        target = decision.get('target')
                        
                        if action == 'kill' and isinstance(agent, WerewolfAgent):
                            engine.set_night_kill(target)
                        elif action == 'check' and isinstance(agent, SeerAgent):
                            engine.set_night_seer(target)
                        elif action == 'heal' and isinstance(agent, WitchAgent):
                            engine.set_night_heal(target)
                        elif action == 'poison' and isinstance(agent, WitchAgent):
                            engine.set_night_poison(target)
                        elif action == 'guard' and isinstance(agent, GuardAgent):
                            engine.set_night_guard(target)
            
                engine.process_night_actions()
                engine.phase_manager.advance_to_next_night()
            
            elif engine.phase_manager.is_day_phase():
                engine.phase_manager.advance_to_vote()
            
            elif engine.phase_manager.is_vote_phase():
                for pid in engine.get_alive_player_ids():
                    agent = agents.get(pid)
                    if agent:
                        candidates = [p for p in engine.get_alive_player_ids() if p != pid]
                        target = agent.vote(candidates)
                        if target:
                            engine.cast_vote(pid, target)
                
                eliminated = engine.process_vote()
                if eliminated:
                    engine.phase_manager.advance_to_judgement()
                elif getattr(engine.state, 'vote_max_retries_reached', False):
                    engine.state.vote_max_retries_reached = False
                    engine.phase_manager.advance_to_next_night()
                else:
                    engine.clear_votes()
                    continue
            
            elif engine.phase_manager.current_phase == engine.phase_manager.GamePhase.JUDGEMENT:
                winner = engine.check_game_end()
                if winner:
                    engine.phase_manager.set_game_over()
                    
                    end_result = engine.check_game_end_detailed()
                    alive_players = engine.get_alive_player_ids()
                    dead_players = engine.state.eliminated_players
                    
                    logger.log_game_end(
                        game_id, 
                        winner.value, 
                        end_result.get('win_reason', '游戏结束'),
                        win_condition_mode=end_result.get('win_condition_mode'),
                        alive_roles=end_result.get('alive_roles'),
                        dead_roles=end_result.get('dead_roles'),
                        alive_players=alive_players,
                        dead_players=dead_players,
                        total_tokens=0,
                        average_latency_ms=0,
                        fallback_rate=0
                    )
                    
                    for pid, agent in agents.items():
                        role = agent.role.value
                        self.experience_store.update_player_experience(
                            pid, role, int(agent.confidence * 100), winner.value
                        )
                    
                    return {
                        'game_id': game_id,
                        'winner': winner.value,
                        'duration': 0,
                        'rounds': engine.round_number,
                        'player_performance': {pid: agent.to_dict() for pid, agent in agents.items()},
                        'logs': logger.get_game_logs(game_id)
                    }
                else:
                    engine.phase_manager.advance_to_next_night()
            
            await asyncio.sleep(0.1)
    
    async def analyze_and_optimize(self, game_result: Dict[str, Any]) -> Dict[str, Any]:
        analysis = self.analyzer.analyze_game(game_result['game_id'])
        
        self.experience_store.record_game(
            game_result['game_id'],
            game_result['winner'],
            {
                'duration': game_result['duration'],
                'rounds': game_result['rounds'],
                'player_performance': game_result['player_performance'],
                'critical_moments': analysis.get('critical_moments', []),
                'strategy_effectiveness': analysis.get('strategy_effectiveness', {})
            }
        )
        
        improvements = {}
        for role in ['werewolf', 'seer', 'witch', 'hunter', 'guard', 'villager']:
            template = self.optimizer.optimize_strategy_template(role, analysis)
            if template.get('needs_revision') or template.get('proven_effective'):
                improvements[role] = template
        
        if improvements:
            self.stats['improvements_made'] += len(improvements)
        
        return {
            'analysis': analysis,
            'improvements': improvements,
            'learnings': analysis.get('learnings', [])
        }
    
    async def run_evolution_cycle(self, generations: int = 10) -> Dict[str, Any]:
        self.current_generation = 0
        self.target_generations = generations
        
        results = {
            'generations': [],
            'final_stats': {},
            'best_strategies': {}
        }
        
        for gen in range(generations):
            self.current_generation = gen + 1
            
            game_result = await self.run_single_game(f"evo_gen_{gen+1}")
            optimization_result = await self.analyze_and_optimize(game_result)
            
            self.stats['total_games_played'] += 1
            if game_result['winner'] == 'werewolf':
                self.stats['wolf_wins'] += 1
            else:
                self.stats['good_wins'] += 1
            
            generation_data = {
                'generation': gen + 1,
                'game_id': game_result['game_id'],
                'winner': game_result['winner'],
                'rounds': game_result['rounds'],
                'analysis_summary': {
                    'winner': optimization_result['analysis'].get('winner'),
                    'rounds': optimization_result['analysis'].get('rounds'),
                    'duration': optimization_result['analysis'].get('duration')
                },
                'improvements': optimization_result['improvements'],
                'learnings': optimization_result['learnings']
            }
            
            self.evolution_history.append(generation_data)
            results['generations'].append(generation_data)
            
            print(f"Generation {gen+1}/{generations}: {game_result['winner']} won in {game_result['rounds']} rounds")
            
            await asyncio.sleep(0.5)
        
        results['final_stats'] = self.get_stats()
        results['best_strategies'] = self.get_best_strategies()
        
        self.save_evolution_results(results)
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            **self.stats,
            'wolf_win_rate': self.stats['wolf_wins'] / max(self.stats['total_games_played'], 1),
            'good_win_rate': self.stats['good_wins'] / max(self.stats['total_games_played'], 1),
            'current_generation': self.current_generation,
            'target_generations': self.target_generations
        }
    
    def get_best_strategies(self) -> Dict[str, Any]:
        best_strategies = {}
        for role in ['werewolf', 'seer', 'witch', 'hunter', 'guard', 'villager']:
            best_strategy = self.experience_store.get_best_strategy(role)
            if best_strategy:
                best_strategies[role] = {
                    'best_strategy': best_strategy,
                    'template': self.optimizer.strategy_templates.get(role, {})
                }
        return best_strategies
    
    def get_top_performers(self, limit: int = 10) -> List[Dict]:
        return self.experience_store.get_top_performers(limit=limit)
    
    def save_evolution_results(self, results: Dict[str, Any]) -> None:
        output_path = os.path.join('evolution_data', 'evolution_results.json')
        os.makedirs('evolution_data', exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
    
    def export_strategies(self, output_path: str = 'strategies.json') -> None:
        self.optimizer.export_strategies(output_path)
    
    def reset(self) -> None:
        self.evolution_history = []
        self.current_generation = 0
        self.stats = {
            'total_games_played': 0,
            'wolf_wins': 0,
            'good_wins': 0,
            'average_duration': 0,
            'improvements_made': 0
        }
        self.experience_store.reset()


evolution_manager = EvolutionManager()