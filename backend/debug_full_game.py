#!/usr/bin/env python3
"""
完整的狼人杀debug脚本 - 完整一局，记录所有思考过程
"""

import requests
import json
import time

BASE_URL = "http://localhost:8000"

# 用于存储所有debug信息
all_debug_logs = []

def log_debug(phase: str, player_id: str, role: str, info: str):
    """记录debug信息"""
    log_entry = {
        "phase": phase,
        "player_id": player_id,
        "role": role,
        "time": time.strftime("%H:%M:%S"),
        "info": info
    }
    all_debug_logs.append(log_entry)
    print(f"[{log_entry['time']}] {role} {player_id}: {info}")

def get_game_state(game_id: str):
    """获取游戏状态"""
    response = requests.get(f"{BASE_URL}/api/games/{game_id}")
    return response.json()

def print_full_game_state(state: dict):
    """打印完整的游戏状态"""
    print("\n" + "="*80)
    print(f"当前状态 - 阶段: {state['phase']}")
    print("="*80)
    
    print("\n🎭 玩家状态:")
    for pid, pinfo in state['players'].items():
        status = "✅ 存活" if pinfo['alive'] else "❌ 淘汰"
        emoji = {
            'werewolf': '🔴',
            'seer': '👁️',
            'witch': '🧙',
            'hunter': '🎯',
            'guard': '🛡️',
            'villager': '🧑‍🌾'
        }.get(pinfo['role'], '❓')
        print(f"  {emoji} {pid}: {pinfo['role']} - {status}")

def main():
    print("="*100)
    print("🎮 🌙 完整狼人杀Debug模式 🌙 🎮")
    print("="*100)
    
    # 1. 创建游戏
    print("\n1. 创建游戏中...")
    response = requests.post(f"{BASE_URL}/api/games/start?player_count=9")
    data = response.json()
    game_id = data["game_id"]
    print(f"✅ 游戏创建成功！ID: {game_id}")
    
    time.sleep(1)
    
    # 2. 获取初始状态
    state = get_game_state(game_id)
    
    print_full_game_state(state)
    
    # 存储所有玩家角色
    players_info = {pid: pinfo['role'] for pid, pinfo in state['players'].items()}
    
    # 3. 游戏循环
    print("\n" + "="*100)
    print("🌙 开始完整游戏，直到一方获胜！")
    print("="*100)
    
    round_count = 0
    while True:
        round_count += 1
        print(f"\n📋 第 {round_count} 轮游戏")
        print("-"*80)
        
        # 获取最新状态
        state = get_game_state(game_id)
        
        # 检查是否有赢家
        if state.get('winner'):
            print(f"\n🎉 游戏结束！{state['winner']} 获胜！")
            print_full_game_state(state)
            break
        
        # 检查阶段
        if state['phase'] == 'night':
            print("🌙 现在是夜晚阶段")
            
            # 获取夜晚行动顺序
            alive_ids = state['alive_players']
            
            # 夜晚行动顺序
            night_actions = []
            for pid in alive_ids:
                role = players_info[pid]
                if role == 'werewolf':
                    night_actions.append( ('werewolf', pid) )
                elif role == 'seer':
                    night_actions.append( ('seer', pid) )
                elif role == 'witch':
                    night_actions.append( ('witch', pid) )
                elif role == 'guard':
                    night_actions.append( ('guard', pid) )
            
            # 执行夜晚行动
            for role_name, pid in night_actions:
                # 只对当前需要行动的角色
                try:
                    response = requests.post(
                        f"{BASE_URL}/api/games/{game_id}/ai/act?player_id={pid}"
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        
                        if 'action' in result:
                            print(f"  🔄 {role_name} {pid} 行动:")
                            print(f"      📌 Action: {result['action']}")
                            if 'target' in result:
                                print(f"      🎯 Target: {result['target']}")
                            if 'reasoning' in result:
                                print(f"      💭 Reasoning: {result['reasoning']}")
                            log_debug('night_action', pid, role_name, f"{result['action']} -> {result.get('target')}")
                        time.sleep(1)
                    
                    # 推进夜晚子阶段
                    requests.post(f"{BASE_URL}/api/games/{game_id}/advance")
                except Exception as e:
                    print(f"  ⚠️ Error with {role_name} {pid}: {e}")
            
            # 夜晚结算
            print("\n🌙 夜晚结束，结算中...")
            for i in range(3):
                requests.post(f"{BASE_URL}/api/games/{game_id}/advance")
            
        elif state['phase'] == 'day':
            print("☀️ 现在是白天发言阶段")
            
            # 所有存活玩家发言
            alive_ids = state['alive_players']
            print(f"\n📢 发言玩家: {alive_ids}")
            
            for idx, pid in enumerate(alive_ids):
                role = players_info[pid]
                try:
                    response = requests.post(
                        f"{BASE_URL}/api/games/{game_id}/ai/speak?player_id={pid}"
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        
                        print(f"\n  [{idx+1}] {role} {pid} 发言:")
                        print(f"      📢 {result.get('speech', '无发言')}")
                        
                        log_debug('speak', pid, role, result.get('speech', ''))
                        
                        time.sleep(0.5)
                except Exception as e:
                    print(f"  ⚠️ Error with {role} {pid} 发言: {e}")
            
            # 进入投票阶段
            print("\n📋 推进到投票阶段...")
            requests.post(f"{BASE_URL}/api/games/{game_id}/advance")
            
        elif state['phase'] == 'vote':
            print("🗳️ 现在是投票阶段")
            
            # 所有存活玩家投票
            alive_ids = state['alive_players']
            print(f"\n🗳️ 投票玩家: {alive_ids}")
            
            for idx, pid in enumerate(alive_ids):
                role = players_info[pid]
                try:
                    response = requests.post(
                        f"{BASE_URL}/api/games/{game_id}/ai/vote?player_id={pid}"
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        
                        print(f"  [{idx+1}] {role} {pid} 投票给: {result.get('target', '无投票')}")
                        log_debug('vote', pid, role, f"投票给 {result.get('target')}")
                        
                        time.sleep(0.3)
                except Exception as e:
                    print(f"  ⚠️ Error with {role} {pid} 投票: {e}")
            
            # 推进到裁决阶段
            print("\n📋 推进到裁决阶段...")
            requests.post(f"{BASE_URL}/api/games/{game_id}/advance")
            
            # 打印结果
            state = get_game_state(game_id)
            print("\n📋 投票结果:")
            if 'vote_results' in state:
                for target, count in state['vote_results'].items():
                    print(f"  {target}: {count}票")
            
        elif state['phase'] == 'judgement':
            print("⚖️ 现在是裁决阶段")
            
            # 推进到下一阶段
            requests.post(f"{BASE_URL}/api/games/{game_id}/advance")
        
        # 检查一下状态
        state = get_game_state(game_id)
        print_full_game_state(state)
        
        # 避免无限循环
        if round_count > 30:
            print("\n⚠️ 达到最大轮数，结束游戏")
            break
    
    print("\n" + "="*100)
    print("🎉 完整的一局游戏结束！")
    print("="*100)
    
    # 保存debug日志
    with open(f"game_debug_{game_id}.json", "w", encoding="utf-8") as f:
        json.dump(all_debug_logs, f, ensure_ascii=False, indent=2)
    
    print(f"\n📄 Debug日志已保存到: game_debug_{game_id}.json")
    
    print("\n📊 游戏统计:")
    print(f"  总轮数: {round_count}")
    print(f"  总事件数: {len(all_debug_logs)}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⏹️ 用户中断游戏")
    except Exception as e:
        print(f"\n\n❌ 游戏错误: {e}")
        import traceback
        traceback.print_exc()
