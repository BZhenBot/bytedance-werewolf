"""报告生成 — 从聚合指标生成 Markdown 报告"""

import os
from pathlib import Path
from datetime import datetime
from .metrics import AggregateMetrics


def generate_metrics_json(metrics: AggregateMetrics, output_path: str) -> str:
    """生成 JSON 格式的指标文件"""
    import json

    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    data = metrics.to_dict()
    output.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(output)


def generate_final_report(metrics: AggregateMetrics, output_path: str) -> str:
    """生成最终评估报告 (Markdown)"""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    m = metrics
    n = m.total_games

    md = f"""# 狼人杀多智能体评估报告

**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**总局数**: {n}

---

## 1. 总体胜负统计

| 指标 | 数值 |
|------|------|
| 总局数 | {n} |
| 狼人胜利 | {m.werewolf_wins} |
| 好人胜利 | {m.good_wins} |
| 狼人胜率 | {m.werewolf_win_rate:.2%} |
| 好人胜率 | {m.good_win_rate:.2%} |

---

## 2. 行为指标统计（跨局平均）

| 指标 | 平均值 | 说明 |
|------|--------|------|
| 攻击率 | {m.avg_attack_rate:.2%} | 狼刀成功致死比例 |
| 跟票率 | {m.avg_follow_vote_rate:.2%} | 投票与多数票一致的比例 |
| 改票率 | {m.avg_vote_change_rate:.2%} | 重投时改变投票的比例 |
| 言行一致率 | {m.avg_speech_vote_consistency:.2%} | 发言指认与投票一致的比例 |
| 反打率 | {m.avg_counter_attack_rate:.2%} | 投票给上一轮投自己者的比例 |
| 平均存活轮数 | {m.avg_survival_rounds:.2f} | 玩家平均存活轮数 |
| 非法动作率 | {m.avg_illegal_action_rate:.2%} | 非法/降级动作比例 |
| 投狼命中率 | {m.avg_wolf_vote_accuracy:.2%} | 好人投票命中狼人的比例 |
| 记忆预测准确率 | {m.avg_memory_prediction_accuracy:.2%} | 记忆启用前后预测准确率差值 |

---

## 3. 指标分析

### 3.1 胜负平衡性

- 狼人胜率 {m.werewolf_win_rate:.2%}，好人胜率 {m.good_win_rate:.2%}
- {"狼人占优" if m.werewolf_win_rate > 0.55 else "好人占优" if m.good_win_rate > 0.55 else "双方相对均衡"}

### 3.2 投票行为

- 跟票率 {m.avg_follow_vote_rate:.2%}：{"存在较明显的从众投票行为" if m.avg_follow_vote_rate > 0.6 else "投票分布较为独立"}
- 改票率 {m.avg_vote_change_rate:.2%}：{"重投时玩家倾向于调整策略" if m.avg_vote_change_rate > 0.3 else "重投时玩家倾向于维持原有判断"}
- 投狼命中率 {m.avg_wolf_vote_accuracy:.2%}：{"好人阵营对狼人的识别能力较强" if m.avg_wolf_vote_accuracy > 0.5 else "好人阵营对狼人的识别能力有待提升"}

### 3.3 发言与行动一致性

- 言行一致率 {m.avg_speech_vote_consistency:.2%}：{"发言与投票行为高度一致" if m.avg_speech_vote_consistency > 0.5 else "存在言行不一的情况"}

### 3.4 记忆系统影响

- 记忆预测准确率差值 {m.avg_memory_prediction_accuracy:.2%}：{"记忆系统对预测能力有正向影响" if m.avg_memory_prediction_accuracy > 0 else "记忆系统暂未启用或无明显影响"}

---

## 4. 逐局明细

| 局号 | 胜者 | 轮数 | 攻击率 | 跟票率 | 改票率 | 言行一致 | 反打率 | 存活轮 | 非法率 | 投狼命中 |
|------|------|------|--------|--------|--------|----------|--------|--------|--------|----------|
"""

    for pg in m.per_game:
        md += (
            f"| {pg['game_id']} | {pg['winner']} | {pg['total_rounds']} | "
            f"{pg['attack_rate']:.2%} | {pg['follow_vote_rate']:.2%} | "
            f"{pg['vote_change_rate']:.2%} | {pg['speech_vote_consistency']:.2%} | "
            f"{pg['counter_attack_rate']:.2%} | {pg['avg_survival_rounds']:.1f} | "
            f"{pg['illegal_action_rate']:.2%} | {pg['wolf_vote_accuracy']:.2%} |\n"
        )

    md += f"""
---

*报告由 scripts/generate_report.py 自动生成*
"""

    output.write_text(md, encoding="utf-8")
    return str(output)


def generate_memory_summary(metrics: AggregateMetrics, output_path: str) -> str:
    """生成记忆系统专项总结报告 (Markdown)"""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    m = metrics
    n = m.total_games

    md = f"""# 记忆系统专项总结

**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

---

## 1. 记忆数据概况

| 项目 | 数值 |
|------|------|
| 评估总局数 | {n} |
| 记忆启用 | {"是" if m.avg_memory_prediction_accuracy != 0 else "否"} |

---

## 2. 记忆对预测准确率的影响

| 指标 | 数值 |
|------|------|
| 记忆预测准确率差值 | {m.avg_memory_prediction_accuracy:.2%} |

### 分析

"""

    if m.avg_memory_prediction_accuracy > 0:
        md += f"""记忆启用后，预测准确率提升了 {m.avg_memory_prediction_accuracy:.2%}。
这表明长期记忆对 Agent 的行为预测能力有正面影响。

建议：
- 继续扩展记忆存储策略，增加记忆维度
- 优化记忆检索的相关性排序
"""
    elif m.avg_memory_prediction_accuracy < 0:
        md += f"""记忆启用后，预测准确率下降了 {abs(m.avg_memory_prediction_accuracy):.2%}。
这可能意味着记忆中存在噪声或过时信息干扰了 Agent 的判断。

建议：
- 检查记忆压缩策略是否丢失了关键信息
- 增强记忆时效性权重，降低旧记忆的影响
"""
    else:
        md += """当前未检测到记忆系统的影响数据。可能原因：
- 记忆系统尚未启用
- 游戏数据中缺少记忆相关字段
- 所有游戏都在记忆停用状态下运行

建议：
- 运行带记忆系统的游戏以收集对比数据
- 确保游戏日志中包含 `memory.prediction_accuracy_before` 和
  `memory.prediction_accuracy_after` 字段
"""

    md += f"""
---

## 3. 关键行为指标（与记忆相关）

| 指标 | 平均值 | 记忆相关性 |
|------|--------|-----------|
| 言行一致率 | {m.avg_speech_vote_consistency:.2%} | 记忆有助于维持一致的发言风格 |
| 跟票率 | {m.avg_follow_vote_rate:.2%} | 记忆可能强化从众行为模式 |
| 投狼命中率 | {m.avg_wolf_vote_accuracy:.2%} | 记忆可积累对狼人的识别经验 |
| 反打率 | {m.avg_counter_attack_rate:.2%} | 记忆可能强化报复行为模式 |

---

*报告由 scripts/generate_report.py 自动生成*
"""

    output.write_text(md, encoding="utf-8")
    return str(output)
