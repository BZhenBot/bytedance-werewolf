from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import uuid
import json
from datetime import datetime
from ..game.game_engine import GameEngine
from ..communication.message_bus import MessageBus, MessageType
from ..logs.game_logger import GameLogger
from ..agents.werewolf_agent import WerewolfAgent
from ..agents.seer_agent import SeerAgent
from ..agents.witch_agent import WitchAgent
from ..agents.hunter_agent import HunterAgent
from ..agents.guard_agent import GuardAgent
from ..agents.villager_agent import VillagerAgent
from ..agents.llm_integration import llm_client
from ..game.role_manager import Role
from ..game.phase_manager import GamePhase
import asyncio


@dataclass
class WebSocketConnection:
    websocket: WebSocket
    view_mode: str = "public"
    viewer_id: Optional[str] = None


app = FastAPI(title="狼人杀多智能体系统 API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

active_games: Dict[str, GameEngine] = {}
message_buses: Dict[str, MessageBus] = {}
logs: Dict[str, GameLogger] = {}
agents: Dict[str, Dict[str, Any]] = {}
websocket_connections: Dict[str, List[WebSocketConnection]] = {}


def create_agent(player_id: str, role: Role, logger: GameLogger) -> Any:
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


async def broadcast_game_state(game_id: str, event_type: str, data: Dict[str, Any]):
    if game_id not in websocket_connections or game_id not in active_games:
        return
    
    engine = active_games[game_id]
    timestamp = datetime.now().timestamp()
    
    connections = websocket_connections[game_id].copy()
    disconnected = []
    
    for conn in connections:
        try:
            visible_data = data.copy()
            if event_type in ['initial_state', 'state_update']:
                visible_state = engine.get_visible_state(view_mode=conn.view_mode, viewer_id=conn.viewer_id)
                visible_state.update({
                    'phase': engine.phase_manager.current_phase.value,
                    'subphase': engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else None,
                    'day_count': engine.phase_manager.day_count,
                    'vote_results': engine.get_vote_results(),
                    'winner': engine.check_game_end().value if engine.check_game_end() else None
                })
                if conn.view_mode == 'debug':
                    players_info = {}
                    for pid, player in engine.state.players.items():
                        players_info[pid] = {
                            'player_id': pid,
                            'role': player.role.value,
                            'alive': player.alive,
                            'team': player.get_team().value
                        }
                    visible_state['players'] = players_info
                    visible_state['votes'] = engine.state.votes
                visible_data = visible_state
            
            message = json.dumps({
                'event_type': event_type,
                'game_id': game_id,
                'data': visible_data,
                'timestamp': timestamp
            }, ensure_ascii=False)
            
            await conn.websocket.send_text(message)
        except Exception:
            disconnected.append(conn)
    
    for conn in disconnected:
        if conn in websocket_connections[game_id]:
            websocket_connections[game_id].remove(conn)


@app.post("/api/games/start")
async def start_game(
    player_count: int = 12,
    use_unified_player_agent: bool = Query(True, description="是否使用统一PlayerAgent"),
    use_legacy_agent: bool = Query(True, description="是否兼容旧的角色Agent")
) -> Dict[str, Any]:
    game_id = str(uuid.uuid4())[:8]
    player_ids = [f"player_{i}" for i in range(1, player_count + 1)]
    
    game_logger = GameLogger()
    message_bus = MessageBus()
    game_engine = GameEngine(
        game_logger, 
        message_bus,
        use_unified_player_agent=use_unified_player_agent,
        use_legacy_agent=use_legacy_agent
    )
    
    game_engine.initialize_game(player_ids, game_id)
    
    active_games[game_id] = game_engine
    message_buses[game_id] = message_bus
    logs[game_id] = game_logger
    websocket_connections[game_id] = []
    
    game_agents: Dict[str, Any] = {}
    for player_id in player_ids:
        player = game_engine.state.players[player_id]
        agent = create_agent(player_id, player.role, game_logger)
        if agent:
            game_agents[player_id] = agent
    
    agents[game_id] = game_agents
    
    wolf_team = [pid for pid, agent in game_agents.items() if isinstance(agent, WerewolfAgent)]
    for pid in wolf_team:
        if isinstance(game_agents[pid], WerewolfAgent):
            game_agents[pid].set_wolf_team(wolf_team)
    
    await broadcast_game_state(game_id, 'game_start', {
        'player_ids': player_ids,
        'phase': game_engine.phase_manager.current_phase.value,
        'day_count': game_engine.phase_manager.day_count
    })
    
    return {
        'game_id': game_id,
        'player_ids': player_ids,
        'phase': game_engine.phase_manager.current_phase.value,
        'day_count': 1,
        'message': '游戏已开始'
    }


@app.get("/api/games/{game_id}")
async def get_game_state(
    game_id: str, 
    view_mode: str = Query("public", description="视角模式：public/player/debug"),
    viewer_id: Optional[str] = Query(None, description="玩家视角ID，view_mode=player时必填")
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    visible_state = engine.get_visible_state(view_mode=view_mode, viewer_id=viewer_id)
    
    visible_state.update({
        'phase': engine.phase_manager.current_phase.value,
        'subphase': engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else None,
        'day_count': engine.phase_manager.day_count,
        'votes': engine.state.votes if view_mode == 'debug' else {},
        'vote_results': engine.get_vote_results(),
        'winner': engine.check_game_end().value if engine.check_game_end() else None
    })
    
    if view_mode == 'debug':
        players_info = {}
        for pid, player in engine.state.players.items():
            players_info[pid] = {
                'player_id': pid,
                'role': player.role.value,
                'alive': player.alive,
                'team': player.get_team().value
            }
            
            if pid in agents[game_id]:
                agent = agents[game_id][pid]
                if hasattr(agent, 'reasoning_summary'):
                    players_info[pid]['reasoning_summary'] = getattr(agent, 'reasoning_summary', '')
                if hasattr(agent, 'confidence'):
                    players_info[pid]['confidence'] = getattr(agent, 'confidence', 0.5)
        visible_state['players'] = players_info
    
    return visible_state


@app.get("/api/games/{game_id}/player/{player_id}")
async def get_player_info(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    full_info = engine.get_player_info(player_id)
    partial_info = engine.get_partial_info(player_id)
    
    if player_id in agents[game_id]:
        agent = agents[game_id][player_id]
        full_info['agent_data'] = agent.to_dict()
    
    return {
        'player_id': player_id,
        'full_info': full_info,
        'partial_info': partial_info
    }


@app.post("/api/games/{game_id}/night/action")
async def perform_night_action(
    game_id: str, 
    player_id: str, 
    action: str, 
    target_id: Optional[str] = None
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    if not engine.phase_manager.is_night_phase():
        return {'error': '当前不是夜晚阶段'}
    
    if player_id not in engine.get_alive_player_ids():
        return {'error': '玩家已出局'}
    
    player = engine.state.players[player_id]
    result_data = {'player': player_id}
    
    if action == 'kill' and player.role == Role.WEREWOLF:
        engine.set_night_kill(target_id)
        result_data.update({'action': 'kill', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        return {'success': True, 'message': f'狼人选择刀杀 {target_id}', **result_data}
    
    elif action == 'check' and player.role == Role.SEER:
        result = engine.set_night_seer(target_id)
        result_data.update({'action': 'check', 'target': target_id, 'result': result.value})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], SeerAgent):
            agents[game_id][player_id].add_check_result(target_id, result.value)
        
        return {'success': True, 'message': f'预言家查验 {target_id}', 'result': result.value, **result_data}
    
    elif action == 'heal' and player.role == Role.WITCH:
        engine.set_night_heal(target_id)
        result_data.update({'action': 'heal', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], WitchAgent):
            agents[game_id][player_id].use_antidote(target_id)
        
        return {'success': True, 'message': f'女巫使用解药救 {target_id}', **result_data}
    
    elif action == 'poison' and player.role == Role.WITCH:
        engine.set_night_poison(target_id)
        result_data.update({'action': 'poison', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], WitchAgent):
            agents[game_id][player_id].use_potion(target_id)
        
        return {'success': True, 'message': f'女巫使用毒药毒杀 {target_id}', **result_data}
    
    elif action == 'guard' and player.role == Role.GUARD:
        engine.set_night_guard(target_id)
        result_data.update({'action': 'guard', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], GuardAgent):
            agents[game_id][player_id].guard(target_id)
        
        return {'success': True, 'message': f'守卫守护 {target_id}', **result_data}
    
    return {'error': '无效操作'}


@app.post("/api/games/{game_id}/vote")
async def cast_vote(game_id: str, voter_id: str, target_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    if not engine.phase_manager.is_vote_phase():
        return {'error': '当前不是投票阶段'}
    
    success = engine.cast_vote(voter_id, target_id)
    
    if success:
        await broadcast_game_state(game_id, 'vote', {
            'voter': voter_id,
            'target': target_id,
            'vote_results': engine.get_vote_results()
        })
    
    return {'success': success, 'message': f'{voter_id} 投票给 {target_id}'}


@app.post("/api/games/{game_id}/advance")
async def advance_phase(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    phase_manager = engine.phase_manager
    
    if phase_manager.is_night_phase():
        if phase_manager.night_subphase:
            old_subphase = phase_manager.night_subphase.value
            phase_manager.advance_night_phase()
            new_subphase = phase_manager.night_subphase.value if phase_manager.night_subphase else None
            
            await broadcast_game_state(game_id, 'phase_change', {
                'phase': 'night',
                'subphase': new_subphase,
                'previous_subphase': old_subphase
            })
            
            return {'success': True, 'phase': 'night', 'subphase': new_subphase}
        else:
            eliminated = engine.process_night_actions()
            phase_manager.advance_to_next_night()
            
            await broadcast_game_state(game_id, 'night_end', {
                'eliminated': eliminated,
                'phase': 'day',
                'day_count': phase_manager.day_count
            })
            
            return {
                'success': True,
                'phase': 'day',
                'eliminated': eliminated,
                'day_count': phase_manager.day_count,
                'message': f'夜晚结束，出局玩家: {eliminated}'
            }
    
    elif phase_manager.is_day_phase():
        phase_manager.advance_to_vote()
        
        await broadcast_game_state(game_id, 'phase_change', {
            'phase': 'vote',
            'day_count': phase_manager.day_count
        })
        
        return {'success': True, 'phase': 'vote', 'message': '进入投票阶段'}
    
    elif phase_manager.is_vote_phase():
        eliminated = engine.process_vote()
        if eliminated:
            phase_manager.advance_to_judgement()
            
            await broadcast_game_state(game_id, 'vote_end', {
                'eliminated': eliminated,
                'phase': 'judgement'
            })
            
            return {
                'success': True,
                'phase': 'judgement',
                'eliminated': eliminated,
                'message': f'投票结束，{eliminated} 被淘汰'
            }
        else:
            engine.clear_votes()
            return {'success': True, 'phase': 'vote', 'message': '投票平局，请重新投票'}
    
    elif phase_manager.current_phase == GamePhase.JUDGEMENT:
        end_result = engine.check_game_end_detailed()
        winner = end_result.get('winner')
        if winner:
            phase_manager.set_game_over()
            
            alive_players = engine.get_alive_player_ids()
            dead_players = engine.state.eliminated_players
            
            llm_stats = llm_client.get_statistics()
            total_tokens = llm_stats.get('total_tokens', 0)
            avg_latency = llm_stats.get('average_latency_ms', 0)
            
            logs[game_id].log_game_end(
                game_id, 
                winner.value, 
                end_result.get('win_reason', '游戏结束'),
                win_condition_mode=end_result.get('win_condition_mode'),
                alive_roles=end_result.get('alive_roles'),
                dead_roles=end_result.get('dead_roles'),
                alive_players=alive_players,
                dead_players=dead_players,
                total_tokens=total_tokens,
                average_latency_ms=avg_latency,
                fallback_rate=0
            )
            
            await broadcast_game_state(game_id, 'game_end', {
                'winner': winner.value,
                'phase': 'game_over'
            })
            
            return {
                'success': True,
                'phase': 'game_over',
                'winner': winner.value,
                'message': f'游戏结束，{winner.value} 获胜'
            }
        else:
            engine.clear_votes()
            phase_manager.advance_to_next_night()
            
            await broadcast_game_state(game_id, 'phase_change', {
                'phase': 'night',
                'day_count': phase_manager.day_count
            })
            
            return {'success': True, 'phase': 'night', 'day_count': phase_manager.day_count, 'message': '进入下一个夜晚'}
    
    return {'success': True, 'phase': phase_manager.current_phase.value}


@app.post("/api/games/{game_id}/ai/act")
async def ai_action(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    if game_id not in agents:
        return {'error': 'Agent 未初始化'}
    
    if player_id not in agents[game_id]:
        return {'error': 'Agent 不存在'}
    
    engine = active_games[game_id]
    agent = agents[game_id][player_id]
    
    if not engine.state.players[player_id].alive:
        return {'error': '玩家已出局'}
    
    partial_info = engine.get_partial_info(player_id)
    partial_info['game_id'] = game_id
    partial_info['day_count'] = engine.phase_manager.day_count
    partial_info['night_kill_target'] = engine.state.night_kill_target
    
    agent.observe(partial_info)
    
    decision = agent.decide(partial_info)
    action = decision.get('action')
    target = decision.get('target')
    
    engine.add_event('night_action', player_id=player_id, action=action, target=target)
    
    if action == 'pass':
        return {'success': True, 'player_id': player_id, 'action': 'pass', 'reasoning_summary': decision.get('reasoning_summary', '')}
    
    if action in ['kill', 'check', 'heal', 'poison', 'guard']:
        result = await perform_night_action(game_id, player_id, action, target)
        if result.get('success'):
            agent.update_confidence(True)
        return result
    
    return {'success': True, 'player_id': player_id, 'action': action, 'target': target}


@app.post("/api/games/{game_id}/ai/speak")
async def ai_speak(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    if game_id not in agents:
        return {'error': 'Agent 未初始化'}
    
    if player_id not in agents[game_id]:
        return {'error': 'Agent 不存在'}
    
    engine = active_games[game_id]
    agent = agents[game_id][player_id]
    
    partial_info = engine.get_partial_info(player_id)
    agent.observe(partial_info)
    
    speech = agent.speak()
    
    engine.add_event('speech', player_id=player_id, content=speech)
    
    if game_id in message_buses:
        message_buses[game_id].broadcast_public_speech(game_id, player_id, speech)
    
    logs[game_id].log_public_speech(game_id, player_id, speech)
    
    await broadcast_game_state(game_id, 'speech', {
        'player_id': player_id,
        'content': speech,
        'day': engine.phase_manager.day_count
    })
    
    return {'success': True, 'player_id': player_id, 'speech': speech}


@app.post("/api/games/{game_id}/ai/vote")
async def ai_vote(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    if game_id not in agents:
        return {'error': 'Agent 未初始化'}
    
    if player_id not in agents[game_id]:
        return {'error': 'Agent 不存在'}
    
    engine = active_games[game_id]
    agent = agents[game_id][player_id]
    
    if not engine.state.players[player_id].alive:
        return {'error': '玩家已出局'}
    
    partial_info = engine.get_partial_info(player_id)
    agent.observe(partial_info)
    
    candidates = [pid for pid in engine.get_alive_player_ids() if pid != player_id]
    target = agent.vote(candidates)
    
    engine.add_event('vote', voter_id=player_id, target_id=target)
    
    if target:
        result = await cast_vote(game_id, player_id, target)
        return result
    
    return {'success': False, 'message': '未选择投票目标'}


@app.post("/api/games/{game_id}/ai/auto-night")
async def ai_auto_night(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    game_logger = logs[game_id]
    
    wolves = [pid for pid, player in engine.state.players.items() 
              if player.role == Role.WEREWOLF and player.alive]
    
    if wolves and len(wolves) > 0:
        discussions = [
            '今晚先刀预言家，他对我们威胁最大',
            '先刀民吧，民比较多，减少好人票数',
            '我觉得P3有问题，今晚先刀P3',
            '我们统一一下，今晚刀P5'
        ]
        
        discussion_event = {
            'event_type': 'wolf_discussion',
            'data': {
                'players': wolves,
                'discussion': discussions[int(engine.phase_manager.day_count) % len(discussions)]
            },
            'timestamp': datetime.now().timestamp()
        }
        
        game_logger.game_logs[game_id].append(discussion_event)
        await broadcast_game_state(game_id, 'wolf_discussion', discussion_event['data'])
    
    night_order = ['werewolf', 'seer', 'witch', 'guard']
    
    for role_name in night_order:
        role = Role[role_name.upper()]
        for pid, player in engine.state.players.items():
            if player.role == role and player.alive:
                await ai_action(game_id, pid)
    
    return {'success': True, 'message': '所有夜晚行动完成'}


@app.post("/api/games/{game_id}/ai/auto-day")
async def ai_auto_day(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    for pid in engine.get_alive_player_ids():
        await ai_speak(game_id, pid)
    
    return {'success': True, 'message': '所有白天发言完成'}


@app.post("/api/games/{game_id}/ai/auto-vote")
async def ai_auto_vote(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    for pid in engine.get_alive_player_ids():
        await ai_vote(game_id, pid)
    
    return {'success': True, 'message': '所有投票完成', 'vote_results': engine.get_vote_results()}


@app.post("/api/games/{game_id}/harness/act")
async def harness_act(
    game_id: str, 
    player_id: str, 
    phase: str
) -> Dict[str, Any]:
    """Harness统一行动接口，使用新的PlayerAgent流程"""
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    if not engine.use_unified_player_agent:
        return {'error': 'Unified PlayerAgent is not enabled for this game'}
    
    if player_id not in engine.player_agents:
        return {'error': 'Player agent not found'}
    
    try:
        action = await engine.request_player_action(player_id, phase)
        success = engine.apply_action(action)
        
        return {
            'success': success,
            'player_id': player_id,
            'action': action.action_type.value,
            'target': action.target,
            'public_message': action.public_message,
            'reason_summary': action.reason_summary,
            'is_fallback': action.is_fallback,
            'validation_errors': action.validation_errors
        }
    
    except Exception as e:
        return {'error': f'Action failed: {str(e)}'}


@app.websocket("/ws/games/{game_id}")
async def websocket_endpoint(websocket: WebSocket, game_id: str):
    await websocket.accept()
    
    conn = WebSocketConnection(websocket=websocket)
    
    if game_id not in websocket_connections:
        websocket_connections[game_id] = []
    websocket_connections[game_id].append(conn)
    
    if game_id in active_games:
        await broadcast_game_state(game_id, 'initial_state', {})
    
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                action = message.get('action')
                
                if action == 'subscribe':
                    view_mode = message.get('view_mode', 'public')
                    viewer_id = message.get('viewer_id')
                    conn.view_mode = view_mode
                    conn.viewer_id = viewer_id
                    
                    await websocket.send_text(json.dumps({
                        'event_type': 'subscribed',
                        'game_id': game_id,
                        'data': {'message': '已订阅游戏状态更新', 'view_mode': view_mode}
                    }, ensure_ascii=False))
                    
                    if game_id in active_games:
                        await broadcast_game_state(game_id, 'state_update', {})
                
                elif action == 'get_state' and game_id in active_games:
                    await broadcast_game_state(game_id, 'state_update', {})
                    
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        if game_id in websocket_connections:
            if conn in websocket_connections[game_id]:
                websocket_connections[game_id].remove(conn)


@app.get("/api/games/{game_id}/logs")
async def get_game_logs(game_id: str) -> Dict[str, Any]:
    if game_id not in logs:
        return {'error': '游戏不存在'}
    
    return {
        'game_id': game_id,
        'logs': logs[game_id].get_game_logs(game_id)
    }


@app.delete("/api/games/{game_id}")
async def end_game(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    winner = engine.check_game_end()
    if winner:
        end_result = engine.check_game_end_detailed()
        alive_players = engine.get_alive_player_ids()
        dead_players = engine.state.eliminated_players
        
        llm_stats = llm_client.get_statistics()
        total_tokens = llm_stats.get('total_tokens', 0)
        avg_latency = llm_stats.get('average_latency_ms', 0)
        
        logs[game_id].log_game_end(
            game_id, 
            winner.value, 
            end_result.get('win_reason', '游戏结束'),
            win_condition_mode=end_result.get('win_condition_mode'),
            alive_roles=end_result.get('alive_roles'),
            dead_roles=end_result.get('dead_roles'),
            alive_players=alive_players,
            dead_players=dead_players,
            total_tokens=total_tokens,
            average_latency_ms=avg_latency,
            fallback_rate=0
        )
    
    del active_games[game_id]
    del message_buses[game_id]
    del logs[game_id]
    del agents[game_id]
    
    if game_id in websocket_connections:
        for conn in websocket_connections[game_id]:
            try:
                await conn.websocket.close()
            except:
                pass
        del websocket_connections[game_id]
    
    return {'success': True, 'message': '游戏已结束'}


@app.get("/api/games")
async def list_games() -> Dict[str, Any]:
    game_list = []
    for game_id, engine in active_games.items():
        game_list.append({
            'game_id': game_id,
            'phase': engine.phase_manager.current_phase.value,
            'day_count': engine.phase_manager.day_count,
            'alive_count': len(engine.get_alive_player_ids()),
            'total_count': len(engine.state.players)
        })
    
    return {'games': game_list}


@app.get("/api/health")
async def health_check() -> Dict[str, str]:
    return {'status': 'healthy', 'timestamp': datetime.now().isoformat()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
