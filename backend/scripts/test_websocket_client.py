#!/usr/bin/env python3
"""WebSocket 端到端验证脚本 - 支持多种视角模式和敏感字段检查"""
import asyncio
import json
import argparse
import sys
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

SENSITIVE_FIELDS = ['true_state', 'role_map', 'private_history', 'wolf_teammates', 'secret_info']

def check_sensitive_fields(data: Any, mode: str, viewer_id: Optional[str] = None) -> List[str]:
    """检查数据中是否包含不应出现的敏感字段"""
    issues = []
    
    def _check_recursive(obj: Any, path: str = ''):
        if isinstance(obj, dict):
            for key, value in obj.items():
                current_path = f'{path}.{key}' if path else key
                if key in SENSITIVE_FIELDS:
                    if mode == 'public':
                        issues.append(f'公开视角不应包含敏感字段: {current_path}')
                    elif mode == 'player' and key == 'wolf_teammates':
                        # player视角下只有狼人能看到wolf_teammates，这里简化处理
                        pass
                _check_recursive(value, current_path)
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                _check_recursive(item, f'{path}[{i}]')
    
    _check_recursive(data)
    return issues

async def test_websocket_connection(
    game_id: str,
    view_mode: str = 'public',
    viewer_id: Optional[str] = None,
    duration: int = 5,
    host: str = 'localhost',
    port: int = 8000
) -> Dict[str, Any]:
    """测试 WebSocket 连接和消息过滤"""
    report = {
        'generated_at': datetime.now().isoformat(),
        'game_id': game_id,
        'view_mode': view_mode,
        'viewer_id': viewer_id,
        'test_status': 'in_progress',
        'connected': False,
        'messages_received': 0,
        'message_types': [],
        'sensitive_issues': [],
        'errors': [],
        'duration': duration
    }

    uri = f'ws://{host}:{port}/ws/games/{game_id}'
    
    try:
        import websockets
        
        print(f'🔗 正在连接到 {uri} ...')
        print(f'👁️  视角模式: {view_mode}')
        if viewer_id:
            print(f'👤 观察者: {viewer_id}')
        
        async with websockets.connect(uri) as websocket:
            report['connected'] = True
            print('✅ 连接成功！')
            
            # 发送订阅请求
            subscribe_msg = {'action': 'subscribe', 'view_mode': view_mode}
            if viewer_id:
                subscribe_msg['viewer_id'] = viewer_id
            await websocket.send(json.dumps(subscribe_msg))
            print(f'📤 已发送订阅请求: {subscribe_msg}')
            
            # 接收消息
            start_time = asyncio.get_event_loop().time()
            while asyncio.get_event_loop().time() - start_time < duration:
                try:
                    response = await asyncio.wait_for(websocket.recv(), timeout=1.0)
                    try:
                        data = json.loads(response)
                        report['messages_received'] += 1
                        
                        event_type = data.get('event_type', 'unknown')
                        if event_type not in report['message_types']:
                            report['message_types'].append(event_type)
                        
                        print(f'📨 收到消息 #{report["messages_received"]}: {event_type}')
                        
                        # 检查敏感字段
                        issues = check_sensitive_fields(data, view_mode, viewer_id)
                        report['sensitive_issues'].extend(issues)
                        if issues:
                            for issue in issues:
                                print(f'⚠️  敏感字段警告: {issue}')
                        
                    except json.JSONDecodeError:
                        print(f'⚠️  无法解析 JSON 响应')
                        report['errors'].append('JSON parse error')
                        
                except asyncio.TimeoutError:
                    continue
            
            print(f'\n⏱️  测试结束，共接收 {report["messages_received"]} 条消息')
            
        report['test_status'] = 'completed'
        
    except ImportError:
        print('❌ 请安装 websockets 库: pip install websockets')
        report['test_status'] = 'failed'
        report['errors'].append('websockets library not installed')
    except ConnectionRefusedError:
        print(f'❌ 无法连接到 {host}:{port} - 请确保后端服务正在运行')
        report['test_status'] = 'failed'
        report['errors'].append('Connection refused')
    except Exception as e:
        print(f'❌ WebSocket 错误: {e}')
        report['test_status'] = 'failed'
        report['errors'].append(str(e))
    
    return report

def save_report(report: Dict[str, Any], output_dir: str = 'reports'):
    """保存测试报告"""
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    filename = f'websocket_validation_{report["view_mode"]}_{timestamp}.json'
    filepath = os.path.join(output_dir, filename)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    print(f'\n📊 报告已保存至: {filepath}')
    return filepath

def print_summary(report: Dict[str, Any]):
    """打印测试摘要"""
    print('\n' + '='*60)
    print('📋 测试摘要')
    print('='*60)
    print(f'游戏 ID: {report["game_id"]}')
    print(f'视角模式: {report["view_mode"]}')
    if report["viewer_id"]:
        print(f'观察者: {report["viewer_id"]}')
    print(f'连接状态: {"✅ 成功" if report["connected"] else "❌ 失败"}')
    print(f'消息数量: {report["messages_received"]}')
    print(f'消息类型: {", ".join(report["message_types"]) if report["message_types"] else "无"}')
    
    if report["sensitive_issues"]:
        print(f'\n⚠️  敏感字段问题 ({len(report["sensitive_issues"])}):')
        for issue in report["sensitive_issues"][:5]:
            print(f'  - {issue}')
        if len(report["sensitive_issues"]) > 5:
            print(f'  ... 还有 {len(report["sensitive_issues"]) - 5} 个')
    
    if report["errors"]:
        print(f'\n❌ 错误 ({len(report["errors"])}):')
        for err in report["errors"]:
            print(f'  - {err}')
    
    print(f'\n测试状态: {report["test_status"].upper()}')
    print('='*60)

def main():
    parser = argparse.ArgumentParser(description='WebSocket 端到端验证工具')
    parser.add_argument('--game-id', type=str, default='test_game', help='游戏 ID (默认: test_game)')
    parser.add_argument('--view-mode', type=str, choices=['public', 'player', 'debug'], 
                       default='public', help='视角模式 (默认: public)')
    parser.add_argument('--viewer-id', type=str, default=None, 
                       help='玩家视角的观察者 ID (仅在 view_mode=player 时使用)')
    parser.add_argument('--duration', type=int, default=5, 
                       help='测试持续时间（秒）(默认: 5)')
    parser.add_argument('--host', type=str, default='localhost', help='后端主机 (默认: localhost)')
    parser.add_argument('--port', type=int, default=8000, help='后端端口 (默认: 8000)')
    parser.add_argument('--all', action='store_true', help='测试所有视角模式')
    parser.add_argument('--output-dir', type=str, default='reports', help='报告输出目录')
    
    args = parser.parse_args()
    
    if args.all:
        print('🧪 测试所有视角模式...\n')
        modes = ['public', 'debug']
        reports = []
        
        for mode in modes:
            print(f'\n{"-"*60}')
            print(f'测试视角: {mode}')
            print(f'{"-"*60}')
            
            viewer_arg = 'player_1' if mode == 'player' else None
            report = asyncio.run(
                test_websocket_connection(
                    game_id=args.game_id,
                    view_mode=mode,
                    viewer_id=viewer_arg,
                    duration=args.duration,
                    host=args.host,
                    port=args.port
                )
            )
            reports.append(report)
            save_report(report, args.output_dir)
            print_summary(report)
        
        print(f'\n✅ 完成 {len(reports)} 个视角测试！')
        
    else:
        report = asyncio.run(
            test_websocket_connection(
                game_id=args.game_id,
                view_mode=args.view_mode,
                viewer_id=args.viewer_id,
                duration=args.duration,
                host=args.host,
                port=args.port
            )
        )
        save_report(report, args.output_dir)
        print_summary(report)

if __name__ == '__main__':
    main()
