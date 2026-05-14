"""LLM 提示词构建 — 为不同角色和决策类型生成中文提示词"""

from game.models import Role, GameState, ROLE_FACTION


ROLE_NAMES = {
    Role.WEREWOLF: "狼人",
    Role.SEER: "预言家",
    Role.WITCH: "女巫",
    Role.VILLAGER: "村民",
}

FACTION_NAMES = {
    "wolf": "狼人阵营",
    "good": "好人阵营",
}


def build_system_prompt(role: Role, agent_id: str, known_info: dict) -> str:
    """构建系统级角色设定提示词"""
    role_name = ROLE_NAMES.get(role, role.value)
    faction = ROLE_FACTION[role].value
    faction_name = FACTION_NAMES.get(faction, faction)

    prompt = f"""你是一名狼人杀玩家，你的 ID 是 {agent_id}。
你的角色是 {role_name}，属于 {faction_name}。

游戏规则：
- 6 人标准局：2 狼人、1 预言家、1 女巫、2 村民
- 夜晚阶段：狼人选目标击杀，预言家查验一名玩家身份，女巫可以使用解药或毒药
- 白天阶段：每名存活玩家轮流发言，然后投票放逐一名玩家
- 胜利条件：狼人阵营 — 存活狼人数 ≥ 存活好人数；好人阵营 — 消灭所有狼人

你的目标：{faction_name}获胜。请根据你的角色和阵营做出最优决策。

发言规则：每次白天发言控制在1-2句话。不要重复他人已说过的内容。如果你没有新发现或局势没有变化，可以说"我没什么要补充的"或简单附和他人的分析。
"""

    if role == Role.WEREWOLF:
        teammates = known_info.get("wolf_teammates", [])
        if teammates:
            prompt += f"\n你的狼队友是：{', '.join(teammates)}。请保护队友，避免投票给他们。"
        prompt += "\n夜晚你可以选择击杀目标。白天发言时要伪装成好人，避免被怀疑。"

    elif role == Role.SEER:
        prompt += "\n夜晚你可以查验一名玩家的身份（狼人或好人）。你可以选择在白天发言中透露查验结果，但要小心狼人知道后优先击杀你。"

    elif role == Role.WITCH:
        prompt += "\n你有一瓶解药（可救活一名被狼人击杀的玩家）和一瓶毒药（可毒杀一名玩家）。每种药水只能使用一次。请谨慎决定使用时机。"

    elif role == Role.VILLAGER:
        prompt += "\n你没有特殊能力，但你的发言和投票至关重要。请仔细分析每名玩家的行为，找出狼人。"

    if known_info:
        prompt += f"\n你已知的信息：{_format_known_info(known_info)}"

    return prompt


def _format_known_info(known_info: dict) -> str:
    """格式化已知信息为可读文本"""
    parts = []
    for k, v in known_info.items():
        if k == "wolf_teammates":
            parts.append(f"狼队友: {v}")
        elif k == "role":
            parts.append(f"角色: {v}")
        elif k == "faction":
            parts.append(f"阵营: {v}")
        elif k == "checked_players":
            if isinstance(v, dict):
                checked = ", ".join(f"{pid}={faction}" for pid, faction in v.items())
                parts.append(f"已查验: {checked}")
    return "; ".join(parts)


def build_decision_prompt(
    game_state: GameState,
    decision_type: str,
    agent_id: str,
    role: Role,
) -> str:
    """构建具体决策任务的提示词"""
    state_desc = _describe_game_state(game_state, agent_id)

    decision_prompts = {
        "kill_target": _build_kill_prompt,
        "vote": _build_vote_prompt,
        "speech": _build_speech_prompt,
        "suspect": _build_suspect_prompt,
        "seer_check": _build_seer_check_prompt,
        "antidote": _build_antidote_prompt,
        "poison_target": _build_poison_prompt,
    }

    builder = decision_prompts.get(decision_type, _build_unknown_prompt)
    task = builder(agent_id, role, game_state)

    return f"""{state_desc}

{task}

请用指定的 XML 标签格式回复。"""


def _describe_game_state(game_state: GameState, agent_id: str) -> str:
    """描述当前游戏状态"""
    lines = [f"第 {game_state.round} 回合，当前阶段：{game_state.phase.value}"]

    alive_players = game_state.get_alive_players()
    lines.append("\n存活玩家：")
    for p in alive_players:
        role_hint = ""
        if p.player_id == agent_id:
            role_hint = f"（你，{ROLE_NAMES.get(p.role, p.role.value)}）"
        lines.append(f"  - {p.player_id}{role_hint}")

    dead_players = [p for p in game_state.players.values() if not p.alive]
    if dead_players:
        lines.append("\n已淘汰玩家：")
        for p in dead_players:
            lines.append(f"  - {p.player_id}（{ROLE_NAMES.get(p.role, p.role.value)}）")

    recent_events = game_state.events[-10:]
    if recent_events:
        lines.append("\n最近事件：")
        for e in recent_events:
            lines.append(f"  [{e.phase}] {e.event_type}: {_format_event_data(e.data)}")

    return "\n".join(lines)


def _format_event_data(data: dict) -> str:
    """格式化事件数据为简洁文本"""
    if not data:
        return ""
    parts = []
    for k, v in data.items():
        if isinstance(v, dict):
            parts.append(f"{k}={_format_dict(v)}")
        elif isinstance(v, list):
            parts.append(f"{k}={v}")
        else:
            parts.append(f"{k}={v}")
    return ", ".join(parts)


def _format_dict(d: dict) -> str:
    """格式化小字典"""
    return "{" + ", ".join(f"{k}: {v}" for k, v in d.items()) + "}"


def _build_kill_prompt(agent_id: str, role: Role, state: GameState) -> str:
    alive = [p for p in state.get_alive_players() if p.player_id != agent_id]
    candidates = ", ".join(p.player_id for p in alive)
    return f"""你需要选择今晚的击杀目标。
可选目标：{candidates}
请不要选择狼队友。
回复格式：<target>player_id</target>"""


def _build_vote_prompt(agent_id: str, role: Role, state: GameState) -> str:
    alive = [p for p in state.get_alive_players() if p.player_id != agent_id]
    candidates = ", ".join(p.player_id for p in alive)
    return f"""你需要投票放逐一名你认为最可能是狼人的玩家。
可选目标：{candidates}
回复格式：<target>player_id</target>"""


def _build_speech_prompt(agent_id: str, role: Role, state: GameState) -> str:
    role_name = ROLE_NAMES.get(role, role.value)
    alive_players = [p.player_id for p in state.get_alive_players()]
    recent_events = state.events[-6:] if state.events else []
    events_lines = []
    for e in recent_events:
        data_str = str(e.data) if e.data else ""
        if len(data_str) > 80:
            data_str = data_str[:80] + "..."
        events_lines.append(f"  - {e.event_type}: {data_str}")
    events_summary = "\n".join(events_lines) if events_lines else "（游戏开始）"

    strategies = {
        "werewolf": "你是狼人，伪装成村民。避免暴露身份，合理引导怀疑方向。分析局势时表面上保持中立，暗中将怀疑引向好人。必要时可以牺牲狼队友。",
        "seer": "你是预言家。如有查验结果请明确报出，争取村民信任。语气要坚定自信，但也要注意保护自己不被狼人盯上。",
        "witch": "你是女巫。可以隐藏身份，但适当透露信息能引领好人阵营。如果你已经使用了解药或毒药，可以暗示这些信息来增强说服力。",
        "villager": "你是普通村民，没有特殊能力。通过逻辑分析找出狼人是你的唯一武器。仔细倾听每个人的发言，找出逻辑矛盾。",
    }

    return f"""你是 {role_name}。
{strategies.get(role.value, strategies["villager"])}

当前存活玩家：{', '.join(alive_players)}
最近事件：
{events_summary}

请发表你的白天发言。表达你的观点、分析和怀疑对象。指定具体的玩家 ID 和怀疑理由。
回复格式：直接回复发言内容（1-2句话即可。如果你没有有价值的分析或新信息，可以说"我没什么要说的"或"我暂时没有补充信息"或简单附和前一位发言者）。"""


def _build_suspect_prompt(agent_id: str, role: Role, state: GameState) -> str:
    alive = [p for p in state.get_alive_players() if p.player_id != agent_id]
    candidates = ", ".join(p.player_id for p in alive)
    return f"""请指出你目前最怀疑的玩家。
可选对象：{candidates}
回复格式：<target>player_id</target>"""


def _build_seer_check_prompt(agent_id: str, role: Role, state: GameState) -> str:
    alive = [p for p in state.get_alive_players() if p.player_id != agent_id]
    unchecked = [p for p in alive if p.player_id not in getattr(state, "_checked", set())]
    if not unchecked:
        unchecked = alive
    candidates = ", ".join(p.player_id for p in unchecked)
    return f"""请选择要查验的目标玩家。
可选目标：{candidates}
回复格式：<target>player_id</target>"""


def _build_antidote_prompt(agent_id: str, role: Role, state: GameState) -> str:
    target = state.night_kill_target
    target_info = f"今晚的击杀目标是 {target}。" if target else "今晚无人被击杀。"
    return f"""{target_info}
你是否要使用解药救活被击杀的玩家？
回复格式：<antidope>true</antidope> 或 <antidope>false</antidope>"""


def _build_poison_prompt(agent_id: str, role: Role, state: GameState) -> str:
    alive = [p for p in state.get_alive_players() if p.player_id != agent_id]
    candidates = ", ".join(p.player_id for p in alive)
    return f"""你是否要使用毒药毒杀一名玩家？
可选目标：{candidates}
如果不使用毒药，请回复 <poison_target>none</poison_target>
回复格式：<poison_target>player_id</poison_target>"""


def _build_unknown_prompt(agent_id: str, role: Role, state: GameState) -> str:
    return "请做出你的决策。"
