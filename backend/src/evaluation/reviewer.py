import json
import os
from typing import Dict, Any, Optional, List
from datetime import datetime


class GameReviewer:
    def __init__(self, logs_dir: str = 'logs', reports_dir: str = 'reports'):
        self.logs_dir = logs_dir
        self.reports_dir = reports_dir
        os.makedirs(reports_dir, exist_ok=True)
    
    def find_latest_game(self) -> Optional[str]:
        """查找最新的游戏 ID"""
        if not os.path.exists(self.logs_dir):
            return None
        
        summary_files = [f for f in os.listdir(self.logs_dir) if f.endswith('_summary.json')]
        if not summary_files:
            return None
        
        summary_files.sort(
            key=lambda f: os.path.getmtime(os.path.join(self.logs_dir, f)),
            reverse=True
        )
        
        latest = summary_files[0]
        game_id = latest.replace('_summary.json', '')
        return game_id
    
    def generate_review(self, game_id: str, use_llm: bool = False) -> Dict[str, Any]:
        summary_path = os.path.join(self.logs_dir, f'{game_id}_summary.json')
        log_path = os.path.join(self.logs_dir, f'{game_id}.json')
        llm_full_log_path = os.path.join(self.logs_dir, f'{game_id}_llm_full.json')
        llm_output_log_path = os.path.join(self.logs_dir, f'{game_id}_llm_output.json')
        
        summary = self._load_json(summary_path)
        game_log = self._load_json(log_path)
        llm_full_log = self._load_json(llm_full_log_path)
        llm_output_log = self._load_json(llm_output_log_path)
        
        if not summary:
            return {'error': 'Game summary not found'}
        
        review = {
            'game_id': game_id,
            'generated_at': datetime.now().isoformat(),
            'game_summary': summary,
            'key_events': self._extract_key_events(game_log),
            'player_analysis': self._analyze_players(game_log),
            'vote_summary': self._extract_vote_summary(game_log),
            'team_performance': self._analyze_team_performance(game_log, summary),
            'turning_points': self._identify_turning_points(game_log),
            'improvement_suggestions': self._generate_improvement_suggestions(game_log, summary),
            'prompt_adjustments': self._suggest_prompt_adjustments(game_log, summary)
        }
        
        # 添加 LLM 统计信息 (如果存在)
        if llm_output_log:
            review['llm_stats'] = self._extract_llm_stats(llm_output_log, llm_full_log)
        
        if use_llm:
            review['llm_narrative'] = self._generate_llm_narrative(review)
        
        return review
    
    def save_review(self, review: Dict[str, Any]) -> str:
        game_id = review['game_id']
        review_path = os.path.join(self.reports_dir, f'review_{game_id}.json')
        
        with open(review_path, 'w', encoding='utf-8') as f:
            json.dump(review, f, ensure_ascii=False, indent=2)
        
        return review_path
    
    def save_markdown_report(self, review: Dict[str, Any]) -> str:
        """保存 Markdown 格式的复盘报告"""
        game_id = review['game_id']
        md_path = os.path.join(self.reports_dir, f'review_{game_id}.md')
        
        md_content = self._generate_markdown(review)
        
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_content)
        
        return md_path
    
    def _generate_markdown(self, review: Dict[str, Any]) -> str:
        """生成 Markdown 格式的报告"""
        game_id = review['game_id']
        summary = review.get('game_summary', {})
        winner = summary.get('winner', 'unknown')
        total_days = summary.get('total_days', 0)
        total_players = 12  # 默认12人局
        use_real_llm = summary.get('use_real_llm', False)
        
        md = f'# 狼人杀游戏复盘报告\n\n'
        md += f'**游戏 ID**: {game_id}  \n'
        md += f'**生成时间**: {review.get("generated_at", "")}  \n\n'
        
        md += '## 📊 游戏概览\n\n'
        md += f'- **获胜方**: {"🐺 狼人阵营" if winner == "werewolf" else "🔮 好人阵营"}\n'
        md += f'- **游戏天数**: {total_days} 天\n'
        md += f'- **玩家数量**: {total_players} 人\n'
        md += f'- **总行动数**: {summary.get("total_actions", 0)}\n'
        md += f'- **Fallback 次数**: {summary.get("fallback_count", 0)}\n'
        md += f'- **非法行动次数**: {summary.get("invalid_action_count", 0)}\n'
        md += f'- **使用真实 LLM**: {"✅ 是" if use_real_llm else "❌ 否"}\n\n'
        
        # LLM 统计信息 (如果存在)
        if 'llm_stats' in review and review['llm_stats']:
            llm_stats = review['llm_stats']
            md += '## 🤖 LLM 统计信息\n\n'
            md += f'- **使用模型**: {llm_stats.get("model_used", "unknown")}\n'
            md += f'- **总调用次数**: {llm_stats.get("llm_call_count", 0)}\n'
            md += f'- **输入 Token**: {llm_stats.get("total_prompt_tokens", 0):,}\n'
            md += f'- **输出 Token**: {llm_stats.get("total_completion_tokens", 0):,}\n'
            md += f'- **总 Token**: {llm_stats.get("total_tokens", 0):,}\n'
            md += f'- **平均延迟**: {llm_stats.get("average_latency_ms", 0):.0f} ms\n'
            md += f'- **估算费用**: ¥{llm_stats.get("estimated_cost", 0):.4f}\n\n'
            
            # 代表性发言
            speeches = llm_stats.get('representative_speeches', [])
            if speeches:
                md += '### 🗣️ 代表性发言样本\n\n'
                for i, speech in enumerate(speeches, 1):
                    md += f'{i}. {speech.get("message", "")}\n\n'
            
            # 投票理由
            vote_explanations = llm_stats.get('key_vote_explanations', [])
            if vote_explanations:
                md += '### 📋 关键投票理由\n\n'
                for i, vote in enumerate(vote_explanations, 1):
                    md += f'{i}. {vote.get("reason", "")}\n\n'
        
        md += '## 🔑 关键事件\n\n'
        key_events = review.get('key_events', [])
        if key_events:
            for event in key_events[:15]:  # 显示前15个关键事件
                event_type = event.get('event_type', 'unknown')
                md += f'- **{event_type}**: {json.dumps(event, ensure_ascii=False)[:100]}...\n'
        else:
            md += '- 无关键事件记录\n'
        md += '\n'
        
        md += '## 👥 玩家分析\n\n'
        player_analysis = review.get('player_analysis', {})
        if player_analysis:
            for player_id, info in sorted(player_analysis.items()):
                role = info.get('role', 'unknown')
                alive = info.get('alive', True)
                speech_count = info.get('speech_count', 0)
                vote_count = info.get('vote_count', 0)
                fallback_count = info.get('fallback_count', 0)
                
                status_emoji = '✅' if alive else '💀'
                md += f'### {status_emoji} {player_id}\n\n'
                md += f'- **角色**: {role}\n'
                md += f'- **状态**: {"存活" if alive else "死亡"}\n'
                md += f'- **发言次数**: {speech_count}\n'
                md += f'- **投票次数**: {vote_count}\n'
                md += f'- **Fallback 次数**: {fallback_count}\n\n'
        else:
            md += '- 无玩家分析数据\n'
        
        md += '## 🗳️ 投票统计\n\n'
        vote_summary = review.get('vote_summary', [])
        if vote_summary:
            for vote_info in vote_summary:
                day = vote_info.get('day', 'N/A')
                eliminated = vote_info.get('eliminated', 'N/A')
                votes = vote_info.get('votes', {})
                
                md += f'### 第 {day} 天投票\n\n'
                md += f'- **被投票出局**: {eliminated}\n'
                md += f'- **投票详情**: {json.dumps(votes, ensure_ascii=False)}\n\n'
        else:
            md += '- 无投票统计数据\n'
        
        md += '## 🎯 转折点\n\n'
        turning_points = review.get('turning_points', [])
        if turning_points:
            for i, tp in enumerate(turning_points, 1):
                md += f'{i}. {tp.get("description", "N/A")}\n'
        else:
            md += '- 未识别到明显转折点\n'
        md += '\n'
        
        md += '## 💡 改进建议\n\n'
        suggestions = review.get('improvement_suggestions', [])
        if suggestions:
            for i, suggestion in enumerate(suggestions, 1):
                md += f'{i}. {suggestion}\n'
        else:
            md += '- 无改进建议\n'
        md += '\n'
        
        md += '---\n'
        md += '*报告由 GameReviewer 自动生成*\n'
        
        return md
    
    def _load_json(self, path: str) -> Optional[Any]:
        try:
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass
        return None
    
    def _extract_key_events(self, game_log: Optional[List[Dict]]) -> List[Dict[str, Any]]:
        if not game_log or not isinstance(game_log, list):
            return []
        
        key_events = []
        key_event_types = [
            'game_start', 'game_end', 'night_end', 'vote_end', 
            'player_eliminated', 'wolf_discussion', 'phase_change'
        ]
        
        for event in game_log:
            event_type = event.get('event_type', '')
            if event_type in key_event_types:
                key_events.append(event)
        
        return key_events
    
    def _extract_vote_summary(self, game_log: Optional[List[Dict]]) -> List[Dict[str, Any]]:
        """提取投票统计信息"""
        if not game_log or not isinstance(game_log, list):
            return []
        
        vote_summary = []
        current_votes = {}
        current_day = 0
        
        for event in game_log:
            event_type = event.get('event_type', '')
            
            if event_type == 'phase_change':
                phase = event.get('data', {}).get('phase', '')
                if phase == 'day':
                    current_day += 1
            
            if event_type == 'vote':
                voter = event.get('data', {}).get('voter', '')
                target = event.get('data', {}).get('target', '')
                if voter and target:
                    current_votes[voter] = target
            
            if event_type == 'vote_end':
                eliminated = event.get('data', {}).get('eliminated', '')
                if current_votes:
                    vote_summary.append({
                        'day': current_day,
                        'votes': current_votes.copy(),
                        'eliminated': eliminated
                    })
                current_votes = {}
        
        return vote_summary
    
    def _analyze_players(self, game_log: Optional[List[Dict]]) -> Dict[str, Any]:
        if not game_log or not isinstance(game_log, list):
            return {}
        
        player_analysis = {}
        role_map = {}
        
        # 首先找到角色分配事件
        for event in game_log:
            if event.get('event_type') == 'role_assignment':
                player_id = event.get('player_id')
                role = event.get('role')
                role_map[player_id] = role
                player_analysis[player_id] = {
                    'role': role,
                    'alive': True,
                    'action_count': 0,
                    'speech_count': 0,
                    'vote_count': 0,
                    'fallback_count': 0
                }
        
        # 统计行动
        for event in game_log:
            player_id = event.get('player_id')
            event_type = event.get('event_type', '')
            
            if player_id and player_id in player_analysis:
                if event_type == 'speech':
                    player_analysis[player_id]['speech_count'] += 1
                    player_analysis[player_id]['action_count'] += 1
                elif event_type == 'vote':
                    player_analysis[player_id]['vote_count'] += 1
                    player_analysis[player_id]['action_count'] += 1
                elif event_type in ['night_action', 'day_action']:
                    player_analysis[player_id]['action_count'] += 1
                elif event.get('fallback', False):
                    player_analysis[player_id]['fallback_count'] += 1
                elif event_type == 'player_eliminated':
                    player_analysis[player_id]['alive'] = False
        
        return player_analysis
    
    def _analyze_team_performance(self, game_log: Optional[List[Dict]], summary: Dict[str, Any]) -> Dict[str, Any]:
        winner = summary.get('winner', 'unknown')

        wolf_kills = 0
        wolf_attempts = 0
        good_votes_correct = 0
        good_votes_total = 0
        wolf_eliminated = 0
        good_eliminated = 0

        if game_log and isinstance(game_log, list):
            # 统计夜晚淘汰（狼人行动结果）
            for event in game_log:
                event_type = event.get('event_type', '')
                if event_type == 'night_end':
                    eliminated = event.get('data', {}).get('eliminated', [])
                    if isinstance(eliminated, list):
                        wolf_kills += len(eliminated)
                    elif eliminated:
                        wolf_kills += 1
                    wolf_attempts += 1

                elif event_type == 'vote_end':
                    eliminated = event.get('data', {}).get('eliminated', '')
                    if eliminated:
                        # Good team votes that eliminated wolves are successful
                        if winner == 'werewolf':
                            good_eliminated += 1
                        else:
                            wolf_eliminated += 1

        wolf_success_rate = wolf_kills / wolf_attempts if wolf_attempts > 0 else 0.0
        vote_accuracy = wolf_eliminated / (wolf_eliminated + good_eliminated) if (wolf_eliminated + good_eliminated) > 0 else 0.5

        return {
            'winner': winner,
            'werewolf_performance': {
                'eliminated_count': wolf_kills,
                'kill_success_rate': round(wolf_success_rate, 2)
            },
            'good_team_performance': {
                'eliminated_count': wolf_eliminated,
                'vote_accuracy': round(vote_accuracy, 2)
            }
        }
    
    def _identify_turning_points(self, game_log: Optional[List[Dict]]) -> List[Dict[str, Any]]:
        if not game_log or not isinstance(game_log, list):
            return []
        
        turning_points = []
        
        for i, event in enumerate(game_log):
            event_type = event.get('event_type', '')
            if event_type == 'vote_end':
                eliminated = event.get('data', {}).get('eliminated', '')
                if eliminated:
                    turning_points.append({
                        'type': 'vote_elimination',
                        'description': f'投票淘汰 {eliminated}',
                        'event': event
                    })
            elif event_type == 'night_end':
                eliminated = event.get('data', {}).get('eliminated', [])
                if eliminated:
                    eliminated_str = ', '.join(eliminated) if isinstance(eliminated, list) else str(eliminated)
                    turning_points.append({
                        'type': 'night_elimination',
                        'description': f'夜晚淘汰 {eliminated_str}',
                        'event': event
                    })
        
        return turning_points
    
    def _generate_improvement_suggestions(self, game_log: Optional[List[Dict]], summary: Dict[str, Any]) -> List[str]:
        suggestions = []
        
        fallback_count = summary.get('fallback_count', 0)
        if fallback_count > 0:
            suggestions.append(f'减少 fallback 行动（当前: {fallback_count}）')
        
        invalid_action_count = summary.get('invalid_action_count', 0)
        if invalid_action_count > 0:
            suggestions.append(f'提高行动有效性（非法行动: {invalid_action_count}）')
        
        suggestions.append('增强玩家发言时的角色代入感')
        suggestions.append('基于游戏状态改进战略决策')
        
        return suggestions
    
    def _suggest_prompt_adjustments(self, game_log: Optional[List[Dict]], summary: Dict[str, Any]) -> List[str]:
        adjustments = []
        
        fallback_count = summary.get('fallback_count', 0)
        if fallback_count > 0:
            adjustments.append('在 prompts 中添加更清晰的输出格式说明')
        
        adjustments.append('改进长游戏的上下文窗口管理')
        adjustments.append('为每个角色添加更具体的角色扮演指南')
        adjustments.append('增强 prompts 中的游戏状态理解')
        
        return adjustments
    
    def _extract_llm_stats(self, llm_output_log: Dict[str, Any], llm_full_log: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """从 LLM 日志中提取统计信息"""
        stats = {
            'total_prompt_tokens': llm_output_log.get('total_prompt_tokens', 0),
            'total_completion_tokens': llm_output_log.get('total_completion_tokens', 0),
            'total_tokens': llm_output_log.get('total_tokens', 0),
            'llm_call_count': 0,
            'average_latency_ms': 0.0,
            'model_used': None,
            'representative_speeches': [],
            'key_vote_explanations': [],
            'error_samples': []
        }
        
        calls = llm_output_log.get('calls', [])
        stats['llm_call_count'] = len(calls)
        
        # 计算平均延迟
        if calls:
            total_latency = sum(call.get('latency_ms', 0) for call in calls)
            stats['average_latency_ms'] = round(total_latency / len(calls), 2)
            stats['model_used'] = calls[0].get('model', 'unknown')
        
        # 提取代表性发言和关键投票
        if llm_full_log:
            full_calls = llm_full_log.get('calls', [])
            for i, call in enumerate(full_calls):
                output = call.get('output', '')
                
                # 提取公开发言样本
                if 'action_type' in output and 'speak' in output and 'public_message' in output:
                    try:
                        parsed = json.loads(output) if output.startswith('{') else None
                        if parsed and 'public_message' in parsed:
                            if len(stats['representative_speeches']) < 5:  # 最多5个
                                stats['representative_speeches'].append({
                                    'index': i,
                                    'message': parsed['public_message'][:200] + '...' if len(parsed['public_message']) > 200 else parsed['public_message']
                                })
                    except:
                        pass
                
                # 提取投票理由样本
                elif 'action_type' in output and 'vote' in output:
                    try:
                        parsed = json.loads(output) if output.startswith('{') else None
                        if parsed and 'reason_summary' in parsed:
                            if len(stats['key_vote_explanations']) < 5:  # 最多5个
                                stats['key_vote_explanations'].append({
                                    'index': i,
                                    'reason': parsed['reason_summary'][:200] + '...' if len(parsed['reason_summary']) > 200 else parsed['reason_summary']
                                })
                    except:
                        pass
        
        # 估算费用 (基于模型价格)
        model = stats.get('model_used', '')
        input_price = 0.0003  # 默认价格
        output_price = 0.0006
        
        if 'deepseek' in model.lower():
            input_price = 0.0003
            output_price = 0.0006
        elif 'gpt-4' in model:
            input_price = 0.01
            output_price = 0.03
        elif 'gpt-3.5' in model:
            input_price = 0.001
            output_price = 0.002
        
        input_cost = stats['total_prompt_tokens'] * input_price / 1000
        output_cost = stats['total_completion_tokens'] * output_price / 1000
        stats['estimated_cost'] = round(input_cost + output_cost, 6)
        
        return stats
    
    def _generate_llm_narrative(self, review: Dict[str, Any]) -> str:
        winner = review.get('game_summary', {}).get('winner', 'unknown')
        game_id = review.get('game_id', 'unknown')
        
        return f'Game {game_id} Review:\n\nThe game concluded with {winner} emerging victorious. \n\nKey moments:\n- The game had several critical turning points that shaped the outcome\n- Player strategies evolved throughout the game\n- Team performance varied across different phases\n\nFor a detailed analysis, please refer to the structured data sections in this review.\n'
