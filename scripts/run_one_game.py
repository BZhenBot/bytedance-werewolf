#!/usr/bin/env python3
"""运行一局完整狼人杀游戏（随机策略，不调用 LLM）"""

import random
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from game.engine import GameEngine
from game.models import Role, Faction, GamePhase, assign_roles, PLAYER_IDS
from storage.game_repo import GameRepo


def random_strategy(engine: GameEngine):
    """随机策略驱动游戏直至结束"""
    state = engine.state
    rng = random.Random()

    while state.phase != GamePhase.GAME_OVER:
        phase = state.phase

        if phase == GamePhase.NIGHT_WOLF:
            alive_wolves = state.get_alive_wolves()
            if alive_wolves:
                non_wolf_targets = [
                    p for p in state.get_alive_players() if p.role != Role.WEREWOLF
                ]
                if non_wolf_targets:
                    target = rng.choice([p.player_id for p in non_wolf_targets])
                    engine.wolf_kill(target_id=target, wolf_id=alive_wolves[0].player_id)
            engine.advance_to_seer()

        elif phase == GamePhase.NIGHT_SEER:
            seers = [p for p in state.get_alive_players() if p.role == Role.SEER]
            if seers:
                unchecked = [
                    p for p in state.get_alive_players()
                    if p.player_id != seers[0].player_id
                ]
                if unchecked:
                    engine.seer_check(rng.choice([p.player_id for p in unchecked]))
            engine.advance_to_witch()

        elif phase == GamePhase.NIGHT_WITCH:
            witches = [p for p in state.get_alive_players() if p.role == Role.WITCH]
            if witches:
                witch = witches[0]
                use_antidote = False
                poison_target = None

                # 解药决策
                if witch.antidote_available and state.night_kill_target is not None:
                    # 首夜必定自救，非首夜 50% 概率使用
                    if state.round == 1 and state.night_kill_target == witch.player_id:
                        use_antidote = True
                    else:
                        use_antidote = rng.random() < 0.5

                # 毒药决策（20% 概率使用，不对自己用）
                if witch.poison_available:
                    if rng.random() < 0.2:
                        valid_poison_targets = [
                            p for p in state.get_alive_players()
                            if p.player_id != witch.player_id
                        ]
                        if valid_poison_targets:
                            poison_target = rng.choice(
                                [p.player_id for p in valid_poison_targets]
                            )

                engine.witch_act(use_antidote=use_antidote, poison_target=poison_target)
            else:
                engine.witch_act(use_antidote=False, poison_target=None)

            engine.resolve_night()
            if state.phase != GamePhase.GAME_OVER:
                engine.start_day()

        elif phase == GamePhase.DAY_SPEECH:
            # 遍历所有发言人
            while engine.get_current_speaker() is not None:
                speaker = engine.get_current_speaker()
                # 记录发言（随机策略下发言内容为空，仅记录事件）
                engine.state.add_event("speech", {
                    "player_id": speaker,
                    "content": f"[{speaker}] 发言内容（随机策略）",
                })
                engine.advance_speaker()
                # 如果 advance 后进入投票阶段，退出发言循环
                if state.phase == GamePhase.DAY_VOTE:
                    break

        elif phase == GamePhase.DAY_VOTE:
            alive_ids = state.get_alive_player_ids()
            # 所有存活玩家投票
            for voter_id in alive_ids:
                candidates = [pid for pid in alive_ids if pid != voter_id]
                if candidates:
                    target = rng.choice(candidates)
                    engine.submit_vote(voter_id, target)

            if engine.all_votes_submitted():
                engine.tally_votes()
                # 如果是平票重投，继续循环；否则已进入 GAME_OVER 或 NIGHT_WOLF

        else:
            break


def main():
    seed = random.randint(0, 99999)
    print(f"Seed: {seed}")
    rng = random.Random(seed)

    # 创建引擎
    engine = GameEngine(game_id="game_001")

    # 分配角色
    roles = assign_roles(seed=rng.randint(0, 99999))
    engine.setup(roles=roles)
    print("角色分配:", {k: v.value for k, v in roles.items()})

    # 第一夜
    engine.start_night()
    engine.state.add_event("game_start", {"player_count": 6})

    # 运行随机策略
    random_strategy(engine)

    # 输出结果
    state = engine.state
    print(f"\n游戏结束！")
    print(f"胜者: {state.winner}")
    print(f"总轮数: {state.round}")
    print(f"淘汰顺序:")
    for elim in state.eliminated_players:
        print(f"  R{elim['round']} {elim['phase']}: {elim['player_id']}({elim['role']}) - {elim['reason']}")

    # 保存 JSON
    repo = GameRepo()
    path = repo.save(state.to_dict())
    print(f"\n游戏日志已保存: {path}")

    # 更新记忆系统
    from memory.store import MemoryStore

    store = MemoryStore.load()
    store.update_after_game(state.to_dict())
    paths = store.save()
    print(f"\n记忆已更新:")
    for key, filepath in paths.items():
        print(f"  {key}: {filepath}")


if __name__ == "__main__":
    main()
