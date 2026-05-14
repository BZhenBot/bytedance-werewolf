"""LLM API 客户端 — 协议定义与 Mock 实现"""

import random
from typing import Protocol


class LLMClient(Protocol):
    """LLM 客户端协议，所有 LLM 实现需满足此接口"""

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.7) -> str:
        """发送消息列表，返回模型回复文本"""
        ...


class MockLLMClient:
    """Mock LLM 客户端 — 基于角色和决策类型返回确定性中文回复

    用于开发测试，不依赖外部 API。通过内置模板生成符合游戏规则的有效回复。
    """

    def __init__(self, seed: int = None):
        self.rng = random.Random(seed) if seed is not None else random.Random()

    def chat(self, messages: list[dict[str, str]], temperature: float = 0.7) -> str:
        """从消息中提取决策类型，返回对应的确定性回复"""
        content = ""
        for m in messages:
            if m["role"] == "user":
                content = m["content"]
                break

        decision_type = self._detect_decision_type(content)

        handlers = {
            "kill_target": self._handle_kill_target,
            "vote": self._handle_vote,
            "speech": self._handle_speech,
            "suspect": self._handle_suspect,
            "seer_check": self._handle_seer_check,
            "antidote": self._handle_antidote,
            "poison_target": self._handle_poison_target,
        }

        handler = handlers.get(decision_type, self._handle_unknown)
        return handler(content)

    def _detect_decision_type(self, content: str) -> str:
        """从提示词内容中检测决策类型"""
        keywords = {
            "kill_target": ["击杀", "狼人", "kill_target", "夜晚行动", "刀人"],
            "vote": ["投票", "放逐", "vote", "公投"],
            "speech": ["发言", "speech", "白天讨论"],
            "suspect": ["怀疑", "suspect"],
            "seer_check": ["查验", "预言", "seer_check"],
            "antidote": ["解药", "antidote"],
            "poison_target": ["毒药", "poison_target"],
        }

        scores = {}
        for dtype, kws in keywords.items():
            scores[dtype] = sum(1 for kw in kws if kw in content)

        if not scores or max(scores.values()) == 0:
            return "speech"

        return max(scores, key=scores.get)

    def _extract_player_ids(self, content: str) -> list[str]:
        """从提示词中提取玩家 ID 列表"""
        ids = []
        for i in range(6):
            pid = f"player_{i}"
            if pid in content:
                ids.append(pid)
        return ids if ids else [f"player_{i}" for i in range(6)]

    def _extract_role(self, content: str) -> str:
        """从提示词中提取当前角色"""
        for role in ["werewolf", "seer", "witch", "villager"]:
            if role in content.lower():
                return role
        return "villager"

    def _handle_kill_target(self, content: str) -> str:
        players = self._extract_player_ids(content)
        role = self._extract_role(content)
        teammates = self._extract_wolf_teammates(content)
        candidates = [p for p in players if p not in teammates]
        if not candidates:
            candidates = [p for p in players if p not in teammates]
        target = self.rng.choice(candidates) if candidates else "player_0"
        return f"<target>{target}</target>"

    def _handle_vote(self, content: str) -> str:
        players = self._extract_player_ids(content)
        target = self.rng.choice(players) if players else "player_1"
        return f"<target>{target}</target>"

    def _handle_speech(self, content: str) -> str:
        role = self._extract_role(content)
        players = self._extract_player_ids(content)
        p1 = players[0] if len(players) > 0 else "player_1"
        p2 = players[1] if len(players) > 1 else "player_2"
        p3 = players[2] if len(players) > 2 else "player_3"

        # 10% 概率说"没什么要说的"
        if self.rng.random() < 0.10:
            return self.rng.choice([
                "我没什么要补充的，大家继续讨论吧。",
                "我同意前面的观点，今天就这样吧。",
                "暂时没有新的想法，我听大家的。",
                "前面的分析已经很到位了，我没什么要说的。",
            ])

        templates = {
            "werewolf": [
                f"我认为我们应该冷静分析每个人的发言。{p1}的逻辑中有一些值得探讨的地方。",
                f"我同意之前的一些观点，但我觉得{p2}的行为模式更值得关注。",
                f"作为一个普通玩家，我发现{p1}在关键问题上的态度有些微妙。",
                f"让我们重新梳理一下。{p2}的发言和投票之间存在矛盾，这很可疑。",
                f"我注意到{p3}一直在试图引导讨论方向，而{p1}则相对被动。",
                f"大家有没有想过，如果{p2}不是好人，那他的动机就很值得推敲了。",
                f"我觉得我们需要更仔细地审视{p1}的每一句话。经验的直觉告诉我他不简单。",
                f"说实话我自己也有点困惑，但{p2}的表现让我觉得不能轻易相信他。",
                f"我建议大家不要过早下结论，但也要对{p3}保持警惕。",
                f"综合来看，{p1}和{p2}中至少有一个有问题，我更倾向于{p1}。",
                f"有人开始怀疑我了？没关系，清者自清。我建议关注{p1}更有效。",
                f"我们不能再分散精力了。今天就集中在{p2}身上吧。",
                f"时间不多了。我的判断是{p1}最可疑，大家做个决定吧。",
            ],
            "seer": [
                f"根据我的查验结果，{p1}的身份已经明确了。请大家认真考虑这个信息。",
                f"我仔细分析了局势，{p2}的行为和我的查验结果高度吻合。",
                f"作为预言家，我建议大家集中票数投给{p1}，他的身份已经暴露了。",
                f"我明白有人可能质疑我，但{p2}的身份我的查验已经确认。信与不信在你们。",
                f"我的查验指向{p1}。如果还有其他预言家请站出来对质。",
                f"我冒着风险报出查验结果，就是不想让大家输在信息差上。{p2}的问题是确定的。",
                f"请女巫保护好我，我下一轮会有更多查验信息。{p1}今天必须出局。",
                f"你们可以不相信我是预言家，但请不要忽视{p1}是狼人这个事实。",
                f"我知道有人会质疑我的身份，但我的查验不会说谎。{p2}就是狼人。",
                f"今天务必投票给{p1}。如果我错了，明天我被投票出局也无怨。",
                f"我相信女巫会有正确的判断。请好人阵营团结起来，{p2}必须出局。",
            ],
            "witch": [
                f"我一直在暗中观察，{p1}的行为模式确实有些异常。",
                f"作为普通玩家，我认为{p2}的发言逻辑有些值得商榷的地方。",
                f"我们需要更负责任地使用手中的每一张票。{p1}值得重点怀疑。",
                f"我知道一些大家可能不知道的信息。{p2}的情况让我非常在意。",
                f"请大家相信我，{p1}的问题比表面上看起来更严重。",
                f"有些信息我现在不方便透露，但{p2}确实值得被重点关注。",
                f"我有信心{p1}的身份有问题。等时机成熟我会解释。",
                f"好吧，我是女巫。我一直在观察，{p2}的行为已经让我无法沉默了。",
                f"作为女巫，我用我的信誉担保{p1}有问题。请相信我这一轮。",
                f"到了关键时候了，我是女巫。我的判断是{p2}必须被放逐。",
            ],
            "villager": [
                f"我是普通村民。我觉得{p1}的发言有些可疑，建议大家多留意。",
                f"我仔细听了大家的发言，{p2}的逻辑存在明显漏洞，值得警惕。",
                f"没有特殊信息，但我注意到{p3}的投票行为有些异常。",
                f"我倾向于相信那些发言逻辑清晰的玩家。{p1}的表现让我不太放心。",
                f"作为村民，我主要靠观察。{p2}一直在回避直接的问题。",
                f"我建议大家关注一下{p3}，他的发言中有一些自相矛盾的地方。",
                f"综合这几轮的情况，{p1}的行为最符合狼人的特征。",
                f"既然没有更多信息，我倾向于投票给{p2}，他的嫌疑最大。",
                f"我们应该团结起来集中力量。{p1}就是突破口。",
                f"我相信大家的判断。但我个人的观察是{p2}值得怀疑。",
                f"没有完美的策略，但{p3}的问题已经足够明显了。我支持投票给他。",
            ],
        }
        choices = templates.get(role, templates["villager"])
        return self.rng.choice(choices)

    def _handle_suspect(self, content: str) -> str:
        players = self._extract_player_ids(content)
        target = self.rng.choice(players) if players else "player_2"
        return f"<target>{target}</target>"

    def _handle_seer_check(self, content: str) -> str:
        players = self._extract_player_ids(content)
        target = self.rng.choice(players) if players else "player_3"
        return f"<target>{target}</target>"

    def _handle_antidote(self, content: str) -> str:
        return self.rng.choice(["<antidope>true</antidope>", "<antidope>false</antidope>"])

    def _handle_poison_target(self, content: str) -> str:
        players = self._extract_player_ids(content)
        if self.rng.random() < 0.5:
            return "<poison_target>none</poison_target>"
        target = self.rng.choice(players) if players else "player_1"
        return f"<poison_target>{target}</poison_target>"

    def _handle_unknown(self, content: str) -> str:
        return "无法确定行动。"

    def _extract_wolf_teammates(self, content: str) -> list[str]:
        """尝试从提示词中提取狼队友"""
        teammates = []
        for pid in [f"player_{i}" for i in range(6)]:
            if f"队友{pid}" in content or f"狼队友 {pid}" in content:
                teammates.append(pid)
        return teammates
