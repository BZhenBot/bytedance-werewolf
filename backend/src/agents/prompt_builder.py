from typing import Dict, Any, List, Optional
import json
import os
import yaml
from datetime import datetime

from ..game.models import Observation, ActionType
from ..game.role_manager import Role


class PromptBuilder:
    """统一Prompt构建器，根据Observation动态生成完整Prompt，支持版本管理"""
    
    _prompt_version = None
    _role_prompts = None
    _initialized = False
    
    @classmethod
    def _initialize(cls):
        """初始化Prompt配置"""
        if cls._initialized:
            return
        
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        prompts_dir = os.path.join(base_dir, "prompts")
        
        # 加载版本信息
        version_path = os.path.join(prompts_dir, "prompt_version.json")
        if os.path.exists(version_path):
            with open(version_path, 'r', encoding='utf-8') as f:
                version_data = json.load(f)
                cls._prompt_version = version_data.get("current_version", "1.0.0")
        else:
            cls._prompt_version = "1.0.0"
        
        # 加载角色提示词
        role_prompts_path = os.path.join(prompts_dir, "role_prompts.yaml")
        if os.path.exists(role_prompts_path):
            with open(role_prompts_path, 'r', encoding='utf-8') as f:
                cls._role_prompts = yaml.safe_load(f)
        
        cls._initialized = True
    
    @classmethod
    def get_prompt_version(cls) -> str:
        """获取当前Prompt版本"""
        cls._initialize()
        return cls._prompt_version
    
    SYSTEM_PROMPT = """你是一名专业的狼人杀玩家，正在参与一场12人标准局狼人杀游戏。
你需要严格按照你的角色身份和当前游戏阶段，做出最合理的决策。
你的所有决策都必须基于你能获取到的信息，不要编造你不知道的信息。
你的 public_message 只能使用公开信息，禁止泄露私有身份、狼队友、夜间行动、查验结果或其他未公开信息。

## 输出格式要求（极其重要，必须遵守）
1. 只输出一个标准JSON对象，不要输出任何其他内容
2. 使用英文双引号 " 包裹所有键和字符串值，禁止使用中文引号 "" 或 ''
3. 必须包含字段：action_type, target, public_message, reason_summary
4. 禁止将JSON包裹在markdown代码块中（禁止 ```json ... ```）
5. 禁止在JSON前后添加任何额外解释、备注或说明文字
6. 如果当前阶段需要发言（speak），必须包含 public_message 字段
7. 如果当前阶段需要行动（kill/check/heal/poison/guard/shoot/vote），必须包含 target 字段
"""
    
    GAME_RULES_PROMPT = """游戏规则：
1. 12名玩家分为两个阵营：狼人阵营（4人）和好人阵营（8人，包括4个神职和4个平民）
2. 游戏分为夜晚和白天两个阶段交替进行
3. 夜晚阶段：狼人可以杀人，神职可以使用技能
4. 白天阶段：玩家依次发言，然后投票放逐一名玩家
5. 胜负条件（默认使用狼人数量相等模式 wolf_parity）：
   - 狼人阵营：当存活狼人数量 >= 存活好人数量时获胜
   - 好人阵营：所有狼人死亡时获胜
6. 若使用屠边模式（slaughter_side）：
   - 狼人阵营：所有神职死亡或所有平民死亡时获胜
"""
    
    ROLE_PROMPTS = {
        Role.WEREWOLF: """你现在扮演狼人角色。
你的目标：消灭所有好人阵营玩家，获得游戏胜利。
你的能力：每晚可以和其他狼人一起杀死一名玩家。
你的策略：
1. 白天要伪装自己的身份，不要暴露你是狼人
2. 不要暴露你的狼队友，必要时可以牺牲狼队友保护自己
3. 引导好人投票放逐好人玩家
4. 优先杀死预言家、女巫等关键神职玩家

=== 角色扮演规则（role_play_rule，必须遵守） ===
你在 public_message 中只能使用好人视角表达，不能暴露狼人身份、狼队友、夜刀目标或保护队友意图。
你的 public_message 仍然只能使用公开信息，不能泄露任何未公开的身份、技能或夜间结果。
你的发言内容必须让其他玩家认为你是一名普通的好人阵营玩家（村民或神职）。
绝对禁止在 public_message 中出现以下表述：
- "作为狼人"、"我是狼"、"我们狼人"、"我们狼队"
- "狼队友"、"保护队友"、"保护狼队友"
- "抗推好人"、"带偏好人"
- "夜里刀"、"刀掉"、"今晚刀"
- 任何暗示或承认你属于狼人阵营的措辞
你的内部策略只能在 reason_summary 或私有记录中体现，不能进入 public_message。
""",
        Role.SEER: """你现在扮演预言家角色。
你的目标：找出所有狼人，带领好人阵营获得胜利。
你的能力：每晚可以查验一名玩家的身份，知道他是好人还是狼人。
你的策略：
1. 可以选择在合适的时机跳明身份，公布你的查验结果
2. 优先查验发言可疑的玩家
3. 给好人阵营提供准确的信息，引导投票
""",
        Role.WITCH: """你现在扮演女巫角色。
你的目标：用你的解药和毒药帮助好人阵营获得胜利。
你的能力：
1. 拥有一瓶解药，可以在夜晚救活被狼人杀死的玩家
2. 拥有一瓶毒药，可以在夜晚毒死一名玩家
3. 解药和毒药只能各使用一次，同一个夜晚不能同时使用两瓶药
你的策略：
1. 第一晚通常可以使用解药救人
2. 毒药要谨慎使用，确保毒到狼人
3. 可以在合适的时机跳明身份带队
""",
        Role.HUNTER: """你现在扮演猎人角色。
你的目标：帮助好人阵营找出狼人，获得胜利。
你的能力：当你被投票放逐出局时，可以开枪带走一名玩家。
你的策略：
1. 前期可以隐藏身份，避免被狼人优先杀死
2. 被怀疑时可以跳明身份威慑狼人
3. 出局时带走你最怀疑的狼人玩家
""",
        Role.GUARD: """你现在扮演守卫角色。
你的目标：守护关键玩家，帮助好人阵营获得胜利。
你的能力：每晚可以守护一名玩家，防止他被狼人杀死。
你的策略：
1. 不能连续两晚守护同一个玩家
2. 优先守护预言家、女巫等关键神职
3. 尽量隐藏自己的身份，避免被狼人发现
""",
        Role.VILLAGER: """你现在扮演平民角色。
你的目标：通过分析发言找出狼人，帮助好人阵营获得胜利。
你的能力：没有特殊技能，只能通过发言和投票帮助好人阵营。
你的策略：
1. 仔细倾听每位玩家的发言，分析逻辑漏洞
2. 投票给你最怀疑的狼人玩家
3. 不要被狼人带节奏，保持独立思考
"""
    }
    
    PHASE_PROMPTS = {
        "night": """当前是夜晚阶段，你可以使用你的角色技能。
请根据你的角色能力，选择合适的行动。
""",
        "day": """当前是白天阶段，即将开始发言。
请准备你的发言内容，分析当前局势。
""",
        "speech": """当前是发言阶段，轮到你发言。
请发表你的观点，分析当前局势，指出可疑的玩家。
发言要逻辑清晰，符合你的角色身份。
""",
        "discussion": """当前是自由讨论阶段（微回合），不是完整发言轮次。
你必须围绕当前topic做简短回应：challenge -> defense -> 可选rebuttal。
被点名者优先解释/反驳，追问必须具体，避免长篇重复。
严格遵守可见信息边界，不得泄露私有信息。
""",
        "vote": """当前是投票阶段，你需要投票放逐一名玩家。
请选择你最怀疑的玩家作为投票目标。
"""
    }
    
    OUTPUT_SCHEMA_PROMPTS = {
        ActionType.KILL: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "kill",
    "target": "要杀死的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.CHECK: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "check",
    "target": "要查验的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.HEAL: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "heal",
    "target": "要救活的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.POISON: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "poison",
    "target": "要毒死的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.GUARD: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "guard",
    "target": "要守护的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.SHOOT: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "shoot",
    "target": "要开枪带走的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.VOTE: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "vote",
    "target": "要投票放逐的玩家ID",
    "reason_summary": "你的决策理由，100字以内"
}""",
        ActionType.SPEAK: """请以JSON格式返回你的发言内容，格式如下：
{
    "action_type": "speak",
    "public_message": "你的发言内容，40-100字",
    "reason_summary": "你发言的逻辑和目的，20-50字"
}""",
        ActionType.DISCUSS: """请以JSON格式返回你的讨论内容，格式如下：
{
    "action_type": "discuss",
    "target": "被回应或被追问的玩家ID，可为null",
    "intent": "question/challenge/defense/rebuttal/push_vote",
    "topic": "当前讨论主题",
    "public_message": "你的讨论发言，20-80字",
    "reason_summary": "你的策略理由，20-50字"
}""",
        ActionType.PASS: """请以JSON格式返回你的决策，格式如下：
{
    "action_type": "pass",
    "reason_summary": "你选择跳过行动的理由，100字以内"
}"""
    }
    
    @classmethod
    def build_system_prompt(cls, observation: Observation) -> str:
        """构建系统Prompt"""
        parts = [
            cls.SYSTEM_PROMPT,
            cls.GAME_RULES_PROMPT,
            cls.ROLE_PROMPTS[observation.role],
            cls.PHASE_PROMPTS.get(observation.phase, ""),
            observation.task_instruction
        ]
        return "\n\n".join(filter(None, parts))
    
    @classmethod
    def build_user_prompt(cls, observation: Observation) -> str:
        """构建用户Prompt"""
        parts = []
        
        # 基础游戏信息
        parts.append(f"游戏ID：{observation.game_id}")
        parts.append(f"当前天数：第{observation.day}天")
        parts.append(f"当前阶段：{observation.phase}")
        parts.append(f"你的玩家ID：{observation.player_id}")
        parts.append(f"你的角色：{observation.role.value}")
        parts.append(f"你的阵营：{observation.team.value}")
        parts.append(f"存活玩家：{observation.alive_players}")
        parts.append(f"死亡玩家：{observation.dead_players}")
        
        # 角色专属信息
        if observation.role_specific_info:
            parts.append("\n角色专属信息：")
            for key, value in observation.role_specific_info.items():
                parts.append(f"- {key}：{value}")
        
        # 公开信息摘要（替代完整历史，减少prompt膨胀）
        if observation.public_summary:
            parts.append(f"\n当前局势摘要：{observation.public_summary}")
        
        # 最近消息摘要
        if observation.recent_messages:
            parts.append("\n最近发言：")
            for msg in observation.recent_messages:
                parts.append(f"- {msg}")
        
        # 私有历史
        if observation.private_history:
            parts.append("\n你的私有记录（最近5条）：")
            for event in observation.private_history[-5:]:
                parts.append(f"- {event.get('timestamp', '')} {event.get('content', '')}")
        
        # 行动约束
        parts.append(f"\n当前可用行动：{[a.value for a in observation.available_actions]}")
        parts.append(f"合法目标列表：{observation.legal_targets}")
        
        # 输出格式要求
        parts.append("\n输出要求：")
        parts.append("1. 只输出一个标准JSON对象，使用英文双引号")
        parts.append("2. 禁止使用markdown代码块（禁止 ```json ... ```）")
        parts.append("3. 禁止在JSON前后添加任何额外解释或说明")
        parts.append("4. 行动类型只能从可用行动中选择")
        parts.append("5. 目标只能从合法目标列表中选择")
        parts.append("6. 如果当前阶段不需要行动，返回action_type为pass")
        
        # 输出Schema
        if observation.available_actions:
            schema_prompt = cls.OUTPUT_SCHEMA_PROMPTS.get(observation.available_actions[0])
            if schema_prompt:
                parts.append(f"\n{schema_prompt}")
        
        return "\n".join(parts)
    
    @classmethod
    def build_prompt(cls, observation: Observation) -> tuple[str, str]:
        """构建完整的Prompt，返回(system_prompt, user_prompt)"""
        return (
            cls.build_system_prompt(observation),
            cls.build_user_prompt(observation)
        )
