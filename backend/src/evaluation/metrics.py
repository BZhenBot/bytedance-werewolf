from typing import List, Dict, Any, Optional
import json
import os
from pathlib import Path


class GameMetrics:
    """游戏指标计算器"""
    
    @staticmethod
    def calculate_game_metrics(game_summary: Dict[str, Any]) -> Dict[str, Any]:
        """计算单局游戏指标"""
        metrics = {}
        
        # 基础信息
        metrics["game_id"] = game_summary.get("game_id")
        metrics["winner"] = game_summary.get("winner")
        metrics["total_days"] = game_summary.get("total_days", 0)
        metrics["total_actions"] = game_summary.get("total_actions", 0)
        metrics["fallback_count"] = game_summary.get("fallback_count", 0)
        metrics["invalid_action_count"] = game_summary.get("invalid_action_count", 0)
        metrics["llm_error_count"] = game_summary.get("llm_error_count", 0)
        metrics["duration_ms"] = game_summary.get("duration_ms", 0)
        
        # LLM Token 和费用统计 (如果存在)
        metrics["use_real_llm"] = game_summary.get("use_real_llm", False)
        if metrics["use_real_llm"]:
            metrics["total_prompt_tokens"] = game_summary.get("total_prompt_tokens", 0)
            metrics["total_completion_tokens"] = game_summary.get("total_completion_tokens", 0)
            metrics["total_tokens"] = game_summary.get("total_tokens", 0)
            metrics["estimated_cost"] = game_summary.get("estimated_cost", 0.0)
            metrics["llm_call_count"] = game_summary.get("llm_call_count", 0)
            metrics["average_latency_ms"] = game_summary.get("average_latency_ms", 0.0)
            metrics["average_tokens_per_action"] = game_summary.get("average_tokens_per_action", 0.0)
        
        # 衍生指标
        total_actions = metrics["total_actions"]
        if total_actions > 0:
            metrics["fallback_rate"] = round(metrics["fallback_count"] / total_actions, 4)
            metrics["invalid_action_rate"] = round(metrics["invalid_action_count"] / total_actions, 4)
        else:
            metrics["fallback_rate"] = 0.0
            metrics["invalid_action_rate"] = 0.0
        
        metrics["success"] = metrics["llm_error_count"] == 0 and metrics["winner"] != "draw"
        
        return metrics
    
    @staticmethod
    def calculate_batch_metrics(game_summaries: List[Dict[str, Any]]) -> Dict[str, Any]:
        """计算批量游戏指标"""
        if not game_summaries:
            return {}
        
        total_games = len(game_summaries)
        game_metrics_list = [GameMetrics.calculate_game_metrics(s) for s in game_summaries]
        
        # 统计胜场
        villager_wins = sum(1 for m in game_metrics_list if m["winner"] == "good")
        werewolf_wins = sum(1 for m in game_metrics_list if m["winner"] == "werewolf")
        draw_games = sum(1 for m in game_metrics_list if m["winner"] == "draw")
        success_games = sum(1 for m in game_metrics_list if m["success"])
        failure_games = total_games - success_games
        
        total_valid_games = villager_wins + werewolf_wins
        
        # 胜率
        metrics = {
            "total_games": total_games,
            "success_count": success_games,
            "failure_count": failure_games,
            "villager_win_count": villager_wins,
            "werewolf_win_count": werewolf_wins,
            "draw_count": draw_games,
            "villager_win_rate": round(villager_wins / total_valid_games, 4) if total_valid_games > 0 else 0.0,
            "werewolf_win_rate": round(werewolf_wins / total_valid_games, 4) if total_valid_games > 0 else 0.0
        }
        
        # 平均指标
        total_days = sum(m["total_days"] for m in game_metrics_list)
        total_actions = sum(m["total_actions"] for m in game_metrics_list)
        total_fallback = sum(m["fallback_count"] for m in game_metrics_list)
        total_invalid = sum(m["invalid_action_count"] for m in game_metrics_list)
        total_duration = sum(m["duration_ms"] for m in game_metrics_list)
        
        metrics["average_days"] = round(total_days / total_games, 2)
        metrics["average_actions"] = round(total_actions / total_games, 2)
        metrics["total_fallback_count"] = total_fallback
        metrics["total_invalid_action_count"] = total_invalid
        metrics["fallback_rate"] = round(total_fallback / total_actions, 4) if total_actions > 0 else 0.0
        metrics["invalid_action_rate"] = round(total_invalid / total_actions, 4) if total_actions > 0 else 0.0
        metrics["total_duration_ms"] = total_duration
        metrics["average_duration_ms"] = round(total_duration / total_games, 2)
        
        # LLM Token 和费用统计 (仅统计真实 LLM 的游戏)
        real_llm_games = [m for m in game_metrics_list if m.get("use_real_llm", False)]
        if real_llm_games:
            metrics["real_llm_game_count"] = len(real_llm_games)
            metrics["total_prompt_tokens"] = sum(m.get("total_prompt_tokens", 0) for m in real_llm_games)
            metrics["total_completion_tokens"] = sum(m.get("total_completion_tokens", 0) for m in real_llm_games)
            metrics["total_tokens"] = sum(m.get("total_tokens", 0) for m in real_llm_games)
            metrics["total_estimated_cost"] = sum(m.get("estimated_cost", 0.0) for m in real_llm_games)
            metrics["total_llm_call_count"] = sum(m.get("llm_call_count", 0) for m in real_llm_games)
            
            metrics["average_prompt_tokens_per_game"] = round(metrics["total_prompt_tokens"] / len(real_llm_games), 2)
            metrics["average_completion_tokens_per_game"] = round(metrics["total_completion_tokens"] / len(real_llm_games), 2)
            metrics["average_tokens_per_game"] = round(metrics["total_tokens"] / len(real_llm_games), 2)
            metrics["average_cost_per_game"] = round(metrics["total_estimated_cost"] / len(real_llm_games), 4)
            metrics["average_latency_ms"] = sum(m.get("average_latency_ms", 0.0) for m in real_llm_games) / len(real_llm_games)
        
        return metrics
    
    @staticmethod
    def generate_evaluation_report(
        game_summaries: Optional[List[Dict[str, Any]]] = None,
        batch_summary: Optional[Dict[str, Any]] = None,
        log_dir: Optional[str] = None,
        output_path: str = "evaluation_report.json"
    ) -> Dict[str, Any]:
        """生成完整评测报告"""
        # 读取数据
        if game_summaries is None:
            game_summaries = []
            
            # 如果提供了log_dir，读取所有_summary.json文件
            if log_dir and os.path.exists(log_dir):
                for file in Path(log_dir).glob("*_summary.json"):
                    try:
                        with open(file, 'r') as f:
                            summary = json.load(f)
                            game_summaries.append(summary)
                    except Exception:
                        pass
            
            # 如果提供了batch_summary，使用其中的game_summaries
            elif batch_summary and "game_summaries" in batch_summary:
                game_summaries = batch_summary["game_summaries"]
        
        if not game_summaries:
            raise ValueError("No game summaries provided")
        
        # 计算指标
        batch_metrics = GameMetrics.calculate_batch_metrics(game_summaries)
        
        # 生成报告
        report = {
            "report_version": "1.0",
            "generated_at": __import__("datetime").datetime.now().isoformat(),
            "batch_metrics": batch_metrics,
            "game_metrics": [GameMetrics.calculate_game_metrics(s) for s in game_summaries]
        }
        
        # 保存报告
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"评测报告已生成到: {output_path}")
        print(f"总游戏数: {batch_metrics['total_games']}")
        print(f"成功局数: {batch_metrics['success_count']}")
        print(f"好人胜率: {batch_metrics['villager_win_rate']:.2%}")
        print(f"狼人胜率: {batch_metrics['werewolf_win_rate']:.2%}")
        print(f"平均天数: {batch_metrics['average_days']:.1f}")
        print(f"Fallback率: {batch_metrics['fallback_rate']:.2%}")
        
        # 打印 LLM 统计信息 (如果存在)
        if 'real_llm_game_count' in batch_metrics and batch_metrics['real_llm_game_count'] > 0:
            print(f"\n📊 真实 LLM 统计 ({batch_metrics['real_llm_game_count']}局):")
            print(f"   总 Token 消耗: {batch_metrics['total_tokens']:,}")
            print(f"   输入 Token: {batch_metrics['total_prompt_tokens']:,}")
            print(f"   输出 Token: {batch_metrics['total_completion_tokens']:,}")
            print(f"   总调用次数: {batch_metrics['total_llm_call_count']}")
            print(f"   总估算费用: ¥{batch_metrics['total_estimated_cost']:.4f}")
            print(f"   平均每局 Token: {batch_metrics['average_tokens_per_game']:,.0f}")
            print(f"   平均每局费用: ¥{batch_metrics['average_cost_per_game']:.4f}")
            if 'average_latency_ms' in batch_metrics:
                print(f"   平均延迟: {batch_metrics['average_latency_ms']:.0f}ms")
        
        return report


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="生成游戏评测报告")
    parser.add_argument("--log-dir", type=str, default="logs", help="游戏日志目录")
    parser.add_argument("--batch-summary", type=str, default=None, help="批量总结文件路径")
    parser.add_argument("--output", type=str, default="evaluation_report.json", help="输出报告路径")
    
    args = parser.parse_args()
    
    batch_summary = None
    if args.batch_summary and os.path.exists(args.batch_summary):
        with open(args.batch_summary, 'r') as f:
            batch_summary = json.load(f)
    
    GameMetrics.generate_evaluation_report(
        batch_summary=batch_summary,
        log_dir=args.log_dir,
        output_path=args.output
    )
