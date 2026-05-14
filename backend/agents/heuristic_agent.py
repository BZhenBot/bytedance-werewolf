"""启发式 Agent — 基于规则的狼人杀决策，不依赖 LLM"""

from typing import Optional

from game.models import Role, Faction, GamePhase, GameState, PlayerState
from .base_agent import BaseAgent, BeliefState

ROLE_PRIORITY = {Role.SEER: 0, Role.WITCH: 1, Role.VILLAGER: 2}

SPEECH_TEMPLATES = {
    Role.VILLAGER: [
        # 逻辑分析（前5条）
        "我觉得{target}的发言有些可疑，逻辑上存在明显矛盾。建议大家多留意他后续的发言。",
        "我仔细听了大家的发言，{target}一直在回避关键问题，这很不正常。",
        "没有特殊信息，但从投票记录来看，{target}的行为模式值得警惕。",
        "我跟着大家的判断走，但{target}今天的发言和昨天完全不一致。",
        "作为村民，我主要靠逻辑判断。{target}的论据缺乏事实支撑。",
        # 质疑追踪（中5条）
        "{target}一直在带节奏，试图把注意力转移到其他人身上。我认为这正是狼人的典型行为。",
        "我注意到{target}在关键投票时总是跟风，没有自己的判断。这很可疑。",
        "从发言顺序来看，{target}总是最后一个表态，像是在观望。",
        "{target}解释自己行为时的理由很牵强，建议大家认真考虑投票给他。",
        "综合这几轮的观察，{target}的行为最符合狼人的特征。",
        # 理性推理（后5条）
        "我相信那些发言逻辑清晰的玩家，他们的分析比较可靠。{target}显然不在此列。",
        "我建议大家重新审视一下{target}在前几轮的投票规律，有明显的异常。",
        "作为村民，我们应该团结起来，集中力量找出狼人。我认为{target}就是突破口。",
        "没有更多信息的话，我倾向于投票给{target}，他的嫌疑最大。",
        "我已经做了自己的判断。{target}的表现让我无法信任他。",
    ],
    Role.WEREWOLF: [
        # 伪装村民（前5条）
        "我是普通村民，没有特殊信息。不过我注意到{target}的发言中有一些逻辑漏洞。",
        "我没什么特别的线索，但{target}今天的表现确实有些反常。",
        "作为一个普通村民，我觉得大家需要更冷静地分析局势。{target}似乎太急着引导方向了。",
        "我没有特殊能力帮不上忙，但我感觉{target}的发言带有明显的引导性。",
        "我只是村民，但我的直觉告诉我{target}不太对劲。",
        # 假装分析（中5条）
        "让我们理性分析一下。{target}的行为模式和其他人不同，这一点值得关注。",
        "我回顾了之前的讨论，{target}在几个关键节点上的选择都很奇怪。",
        "大家有没有注意到，只要有人提到狼人，{target}就会立刻转移话题。",
        "我觉得我们需要关注那些刻意引导舆论的人。{target}可能就是其中之一。",
        "从逻辑上讲，如果{target}真的是好人，他应该更愿意公开自己的推理过程才对。",
        # 自保与反制（后5条）
        "有人开始怀疑我了，这很正常。但我问心无愧，希望大家认真听听我的分析。",
        "如果你们要怀疑我，请拿出证据。我只在陈述我观察到的{target}的问题。",
        "我们不能再分散精力了。我建议今天就集中在{target}身上。",
        "我承认我的发言可能不够完美，但{target}的问题才是更根本的。",
        "时间不多了，大家做决定吧。我还是认为{target}最可疑。",
    ],
    Role.SEER: [
        # 报查验（前5条）
        "我是预言家，昨晚查验了{target}，身份是{result}。请大家认真考虑我的信息。",
        "我有查验结果要公布：{target}是{result}。希望好人阵营能相信我。",
        "作为预言家，我确认{target}的身份是{result}。如果女巫在场，请保护我。",
        "我报一下昨晚的查验：{target}的身份为{result}。请大家跟我投票。",
        "预言家在此。{target}是{result}。我知道可能会被怀疑，但这是我的真实查验。",
        # 引导投票（中5条）
        "既然查验结果已经很清楚了，我建议今天投票放逐{target}。",
        "我的查验指向{target}。如果有其他预言家也请站出来，但我确信我的判断。",
        "大家想想，如果我是假预言家，我不可能这么确定地报出{target}是{result}。",
        "我知道有人可能不信我。但请仔细想想，{target}的行为是否和我的查验结果吻合。",
        "作为预言家，我的责任就是给大家提供可靠的信息。{target}就是{result}，请相信我。",
        # 应对质疑（后5条）
        "有人质疑我的身份，这很正常。但我的查验结果不会说谎。",
        "如果今天我不能说服大家，那至少请记住我的查验。明天的结果会证明一切。",
        "我冒着被狼人盯上的风险站出来报查验，就是不想让好人阵营输在信息差上。",
        "你们可以怀疑我，但请不要忽视{target}是{result}这个事实。",
        "我相信女巫会做出正确的判断。我的任务完成了，剩下的交给好人阵营。",
    ],
    Role.WITCH: [
        # 隐藏身份 — 观察者视角（前5条）
        "我仔细听了大家的发言。{target}的逻辑有问题，建议大家多留意他。",
        "作为普通玩家，我注意到{target}的一些行为模式不太自然。",
        "没有特殊身份，但我认为我们应该更仔细地审视{target}的发言。",
        "我保持中立，但{target}的表现确实有些令人担忧。",
        "让我们冷静分析。{target}在关键问题上的回避态度很值得怀疑。",
        # 暗示信息 — 半亮身份（中5条）
        "我知道一些大家可能不知道的信息。{target}的行为和我知道的情况吻合。",
        "如果我所了解的是正确的，那么{target}确实值得被投票。请相信我。",
        "我说不上来具体原因，但我的感觉是{target}有问题。这种感觉通常不会错。",
        "有些信息我现在不方便说，但请大家这个回合信任我的判断。",
        "我有理由相信{target}的身份有问题。等时机成熟我会解释。",
        # 亮明身份 — 关键时刻（后5条）
        "好吧，我是女巫。我有解药和毒药，现在亮明身份是为了让大家相信{target}有问题。",
        "作为女巫，我一直在暗中观察。{target}的行为已经让我无法沉默下去了。",
        "我亮身份了——女巫。我用我的信誉担保{target}是狼人。",
        "女巫在此。我知道的信息比你们多，请相信我，投票给{target}。",
        "已经到关键时刻了。我是女巫，我的判断是{target}必须被放逐。",
    ],
}


class HeuristicAgent(BaseAgent):
    """启发式 Agent — 用规则模拟不同角色的决策行为"""

    def __init__(self, agent_id: str, role: Role, seed: int = None):
        super().__init__(agent_id, role, seed)
        self._seer_revealed = False
        self._speech_index = 0

    # ─── 核心决策方法 ───────────────────────────────────────────

    def choose_suspect(self, game_state: GameState) -> Optional[str]:
        """根据信念状态选择最怀疑的玩家"""
        alive = game_state.get_alive_player_ids()
        exclude = {self.agent_id}
        if self.role == Role.WEREWOLF:
            wolf_teammates = self._get_wolf_teammates(game_state)
            exclude.update(wolf_teammates)
        return self.belief.most_suspicious(exclude=exclude) or self._fallback_vote(game_state)

    def choose_vote(self, game_state: GameState) -> str:
        """选择白天投票目标"""
        self.update_belief(game_state)
        self.perceive_events(game_state)
        alive = game_state.get_alive_player_ids()

        if self.role == Role.WEREWOLF:
            return self._vote_as_wolf(game_state)

        if self.role == Role.SEER:
            return self._vote_as_seer(game_state)

        return self._vote_as_good(game_state)

    def choose_kill_target(self, game_state: GameState) -> Optional[str]:
        """狼人选刀目标"""
        if self.role != Role.WEREWOLF:
            return None
        self.update_belief(game_state)
        alive = game_state.get_alive_players()
        non_wolf = [p for p in alive if p.role != Role.WEREWOLF]
        if not non_wolf:
            return None
        non_wolf.sort(key=lambda p: ROLE_PRIORITY.get(p.role, 99))
        target = non_wolf[0].player_id
        return self.validate_kill_target(game_state, target)

    def choose_speech(self, game_state: GameState) -> str:
        """生成白天发言 — 根据轮次和上下文选择模板类别"""
        self.update_belief(game_state)
        self.perceive_events(game_state)
        suspect = self.choose_suspect(game_state)
        templates = SPEECH_TEMPLATES.get(self.role, SPEECH_TEMPLATES[Role.VILLAGER])

        speech = self._build_speech(game_state, suspect, templates)
        self._speech_index += 1
        return self.validate_speech(speech)

    def _build_speech(self, game_state: GameState, suspect: Optional[str], templates: list[str]) -> str:
        """根据角色、轮次和上下文构建发言 — 分类选择模板"""
        target = suspect or "某位玩家"
        round_num = game_state.round
        idx = self._speech_index

        # 15% 概率说"没什么要说的"
        if self.rng.random() < 0.12:
            return self.rng.choice([
                "我暂时没有补充信息。",
                "我同意前面的分析，没什么要补充的。",
                "今天的情况和之前差不多，我没什么要说的。",
                "我觉得前面的发言已经说得很清楚了，我附和一下。",
            ])

        # 根据角色和轮次决定模板类别
        if self.role == Role.SEER:
            # 预言家：优先报查验结果
            if self.belief.checked_players and self.rng.random() < 0.85:
                checked = list(self.belief.checked_players.items())
                target_pid, result = checked[-1]
                if game_state.players.get(target_pid) and game_state.players[target_pid].alive:
                    self._seer_revealed = True
                    result_cn = "狼人" if result == "wolf" else "好人"
                    # 使用"报查验"类模板（前5条）
                    report_templates = templates[:5]
                    template = report_templates[self._speech_index % len(report_templates)]
                    return template.format(target=target_pid, result=result_cn)
            # 未报查验时使用"应对质疑"类
            fallback = templates[10:] if len(templates) > 10 else templates
            template = fallback[idx % len(fallback)]
            return template.format(target=target)

        elif self.role == Role.WEREWOLF:
            # 狼人：前期伪装村民，后期分析引导
            if round_num <= 2:
                pool = templates[:5]  # 伪装村民
            elif round_num <= 4:
                pool = templates[5:10]  # 假装分析
            else:
                pool = templates[10:]  # 自保与反制
            template = pool[idx % len(pool)]
            return template.format(target=target)

        elif self.role == Role.WITCH:
            # 女巫：前期隐藏身份，中期暗示信息，后期亮明身份
            if round_num <= 2:
                pool = templates[:5]  # 隐藏身份
            elif round_num <= 4:
                pool = templates[5:10]  # 暗示信息
            else:
                pool = templates[10:]  # 亮明身份
            template = pool[idx % len(pool)]
            return template.format(target=target)

        else:
            # 村民：按发言轮次循环使用分析→质疑→推理
            if idx % 3 == 0:
                pool = templates[:5]    # 逻辑分析
            elif idx % 3 == 1:
                pool = templates[5:10]  # 质疑追踪
            else:
                pool = templates[10:]   # 理性推理
            template = pool[(idx // 3) % len(pool)]
            return template.format(target=target)

    # ─── 预言家方法 ─────────────────────────────────────────────

    def choose_seer_check(self, game_state: GameState) -> Optional[str]:
        """选择预言家查验目标"""
        if self.role != Role.SEER:
            return None
        checked = set(self.belief.checked_players.keys())
        alive = [p for p in game_state.get_alive_players() if p.player_id != self.agent_id]
        unchecked = [p for p in alive if p.player_id not in checked]
        if unchecked:
            return self.rng.choice([p.player_id for p in unchecked])
        if alive:
            return self.rng.choice([p.player_id for p in alive])
        return None

    # ─── 女巫方法 ───────────────────────────────────────────────

    def choose_antidote(self, game_state: GameState) -> bool:
        """女巫决定是否使用解药"""
        if self.role != Role.WITCH:
            return False
        witch = game_state.players.get(self.agent_id)
        if witch is None or not witch.antidote_available:
            return False
        if game_state.night_kill_target is None:
            return False
        if game_state.round == 1 and game_state.night_kill_target == self.agent_id:
            return True
        return self.rng.random() < 0.3

    def choose_poison_target(self, game_state: GameState) -> Optional[str]:
        """女巫选择毒药目标"""
        if self.role != Role.WITCH:
            return None
        witch = game_state.players.get(self.agent_id)
        if witch is None or not witch.poison_available:
            return None
        alive = [p for p in game_state.get_alive_players() if p.player_id != self.agent_id]
        if not alive:
            return None
        suspect = self.belief.most_suspicious(exclude={self.agent_id})
        if suspect and suspect in [p.player_id for p in alive]:
            return suspect
        return self.rng.choice([p.player_id for p in alive])

    # ─── 辅助方法 ─────────────────────────────────────────────────

    def _get_wolf_teammates(self, game_state: GameState) -> set[str]:
        """获取狼队友的 player_id 列表"""
        teammates = set()
        for p in game_state.get_alive_players():
            if p.role == Role.WEREWOLF and p.player_id != self.agent_id:
                teammates.add(p.player_id)
        return teammates

    # ─── 投票策略方法 ─────────────────────────────────────────────

    def _vote_as_wolf(self, game_state: GameState) -> str:
        """狼人投票策略：选择非队友目标，伪装成村民投票"""
        alive = game_state.get_alive_player_ids()
        teammates = self._get_wolf_teammates(game_state)
        candidates = [p for p in alive if p != self.agent_id and p not in teammates]
        if not candidates:
            candidates = [p for p in alive if p != self.agent_id]
        if not candidates:
            return self._fallback_vote(game_state)
        suspect = self.belief.most_suspicious(exclude={self.agent_id, *teammates})
        target = suspect if suspect and suspect in candidates else self.rng.choice(candidates)
        return self.validate_vote_target(game_state, target)

    def _vote_as_seer(self, game_state: GameState) -> str:
        """预言家投票策略：优先投查验出的狼人，否则投最可疑的"""
        alive = game_state.get_alive_player_ids()
        # 如果查验出了狼人，投票给那个狼人
        for pid, faction in self.belief.checked_players.items():
            if faction == "wolf" and pid in alive and pid != self.agent_id:
                return self.validate_vote_target(game_state, pid)
        # 否则投最可疑的玩家
        suspect = self.belief.most_suspicious(exclude={self.agent_id})
        target = suspect if suspect else self._fallback_vote(game_state)
        return self.validate_vote_target(game_state, target)

    def _vote_as_good(self, game_state: GameState) -> str:
        """好人阵营投票策略：投最可疑的存活玩家"""
        alive = game_state.get_alive_player_ids()
        suspect = self.belief.most_suspicious(exclude={self.agent_id})
        if suspect and suspect in alive and suspect != self.agent_id:
            return self.validate_vote_target(game_state, suspect)
        candidates = [p for p in alive if p != self.agent_id]
        if candidates:
            return self.validate_vote_target(game_state, self.rng.choice(candidates))
        return self._fallback_vote(game_state)
