from typing import Dict, Optional, Any, List
from datetime import datetime, timezone
from ..game.role_manager import Role
from ..game.phase_manager import GamePhase, NightPhase
import json
import os
import logging

from ..db.repositories import (
    GameEventRepository,
    GameRepository,
    extract_event_fields,
    safe_db_write,
)


logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DateTimeEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, datetime):
            return o.isoformat()
        return super().default(o)


class GameLogger:
    def __init__(self, log_dir: str = "logs", log_full_prompt: bool = False):
        self.log_dir = log_dir
        self.logs: Dict[str, list] = {}
        self.log_full_prompt = log_full_prompt  # 是否记录完整Prompt，默认关闭以减少日志体积
        os.makedirs(log_dir, exist_ok=True)
    
    def _create_log_entry(self, event_type: str, **kwargs) -> Dict:
        return {
            'timestamp': datetime.now().isoformat(),
            'event_type': event_type,
            **kwargs
        }
    
    def _log(self, game_id: str, entry: Dict) -> None:
        if game_id not in self.logs:
            self.logs[game_id] = []
        self.logs[game_id].append(entry)
        self._persist_entry(game_id, entry)

    def _persist_entry(self, game_id: str, entry: Dict) -> None:
        if not game_id or game_id == "global":
            return

        def write(db):
            game_repo = GameRepository(db)
            event_repo = GameEventRepository(db)
            game = game_repo.get_game(game_id)
            if not game:
                game_repo.create_game(
                    game_id=game_id,
                    player_count=len(entry.get("player_ids", [])),
                    status="running",
                    current_day=entry.get("day") or entry.get("day_count") or 1,
                    current_phase=str(entry.get("phase") or "unknown"),
                    config={"created_by": "game_logger"},
                )

            fields = extract_event_fields(entry)
            event_repo.append_event(game_id=game_id, **fields)

            event_type = fields["event_type"]
            if event_type == "game_created":
                game = game_repo.get_game(game_id)
                if game:
                    game.player_count = len(entry.get("player_ids", [])) or game.player_count
                game_repo.update_game_status(
                    game_id=game_id,
                    status="running",
                    current_day=fields.get("day") or 1,
                    current_phase=fields.get("phase") or "night",
                )
            elif event_type == "phase_changed":
                game_repo.update_game_status(
                    game_id=game_id,
                    status="running",
                    current_day=fields.get("day"),
                    current_phase=fields.get("phase"),
                )
            elif event_type == "game_over":
                game_repo.update_game_status(
                    game_id=game_id,
                    status="finished",
                    winner=entry.get("winner"),
                    win_reason=entry.get("reason") or entry.get("win_reason"),
                    summary=entry,
                    ended_at=_utcnow(),
                )

        safe_db_write(write)
    
    def log_game_start(self, game_id: str, player_ids: list, role_assignments: Dict[str, Role]) -> None:
        entry = self._create_log_entry(
            'game_start',
            game_id=game_id,
            player_ids=player_ids,
            role_assignments={k: v.value for k, v in role_assignments.items()}
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)
    
    def log_game_end(self, game_id: str, winner: str, reason: str, 
                     win_condition_mode: str = None, alive_roles: Dict[str, int] = None, 
                     dead_roles: Dict[str, int] = None, 
                     alive_players: List[str] = None, dead_players: List[str] = None,
                     total_tokens: int = 0, average_latency_ms: float = 0, fallback_rate: float = 0,
                     **kwargs) -> None:
        entry = self._create_log_entry(
            'game_end',
            game_id=game_id,
            winner=winner,
            reason=reason,
            win_condition_mode=win_condition_mode or 'unknown',
            alive_roles=alive_roles or {},
            dead_roles=dead_roles or {},
            alive_players=alive_players or [],
            dead_players=dead_players or [],
            total_tokens=total_tokens,
            average_latency_ms=average_latency_ms,
            fallback_rate=fallback_rate,
            **kwargs
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)

        # 同时导出summary文件
        self.export_summary(game_id, winner, reason, win_condition_mode,
                           alive_roles, dead_roles, alive_players, dead_players,
                           total_tokens, average_latency_ms, fallback_rate,
                           agent_assignments=kwargs.get('agent_assignments'))
    
    def export_summary(self, game_id: str, winner: str, reason: str,
                       win_condition_mode: str = None, alive_roles: Dict[str, int] = None,
                       dead_roles: Dict[str, int] = None,
                       alive_players: List[str] = None, dead_players: List[str] = None,
                       total_tokens: int = 0, average_latency_ms: float = 0, fallback_rate: float = 0,
                       agent_assignments: Dict[str, str] = None) -> str:
        """
        导出游戏结束摘要文件
        :param game_id: 游戏ID
        :param winner: 获胜方
        :param reason: 胜利原因
        :param win_condition_mode: 胜利条件模式（slaughter_side/wolf_parity）
        :param alive_roles: 存活角色统计
        :param dead_roles: 死亡角色统计
        :param alive_players: 存活玩家ID列表
        :param dead_players: 死亡玩家ID列表
        :param total_tokens: 总Token消耗
        :param average_latency_ms: 平均延迟(ms)
        :param fallback_rate: fallback率
        :return: 输出文件路径
        """
        summary = {
            'game_id': game_id,
            'timestamp': datetime.now().isoformat(),
            'winner': winner,
            'win_reason': reason,
            'win_condition_mode': win_condition_mode or 'unknown',
            'alive_players': alive_players or [],
            'alive_roles': alive_roles or {},
            'dead_players': dead_players or [],
            'dead_roles': dead_roles or {},
            'total_tokens': total_tokens,
            'average_latency_ms': average_latency_ms,
            'fallback_rate': fallback_rate,
            'total_log_count': len(self.logs.get(game_id, [])),
            'agent_assignments': agent_assignments or {},
        }
        
        output_path = os.path.join(self.log_dir, f"{game_id}_summary.json")
        with open(output_path, 'w') as f:
            json.dump(summary, f, indent=2, cls=DateTimeEncoder)
        
        return output_path
    
    def log_role_assignment(self, game_id: str, player_id: str, role: Role) -> None:
        entry = self._create_log_entry(
            'role_assignment',
            game_id=game_id,
            player_id=player_id,
            role=role.value
        )
        self._log(game_id, entry)
    
    def log_phase_change(self, game_id: str, phase: GamePhase, night_subphase: Optional[NightPhase]) -> None:
        entry = self._create_log_entry(
            'phase_change',
            game_id=game_id,
            phase=phase.value,
            night_subphase=night_subphase.value if night_subphase else None
        )
        self._log(game_id, entry)
    
    def log_player_eliminated(self, game_id: str, player_id: str, elimination_type: str) -> None:
        entry = self._create_log_entry(
            'player_eliminated',
            game_id=game_id,
            player_id=player_id,
            elimination_type=elimination_type,
            death_cause=elimination_type
        )
        self._log(game_id, entry)
        
        # 同时记录death_event事件
        self.log_death_event(game_id, player_id, elimination_type)
    
    def log_death_event(self, game_id: str, player_id: str, death_type: str, killer_id: Optional[str] = None) -> None:
        """
        记录死亡事件
        :param game_id: 游戏ID
        :param player_id: 死亡玩家ID
        :param death_type: 死亡类型（night/kill/vote/hunter/poison）
        :param killer_id: 杀手ID（可选）
        """
        role = 'unknown'
        if game_id in self.logs:
            for entry in self.logs[game_id]:
                if entry.get('event_type') == 'role_assignment' and entry.get('player_id') == player_id:
                    role = entry.get('role', 'unknown')
                    break
        
        entry = self._create_log_entry(
            'death_event',
            game_id=game_id,
            player_id=player_id,
            death_type=death_type,
            killer_id=killer_id,
            role=role
        )
        self._log(game_id, entry)
    
    def log_phase_start(self, game_id: str, phase: GamePhase, night_subphase: Optional[NightPhase] = None) -> None:
        """
        记录阶段开始事件
        :param game_id: 游戏ID
        :param phase: 当前阶段
        :param night_subphase: 夜晚子阶段（可选）
        """
        entry = self._create_log_entry(
            'phase_start',
            game_id=game_id,
            phase=phase.value,
            night_subphase=night_subphase.value if night_subphase else None
        )
        self._log(game_id, entry)
    
    def log_action_resolved(self, game_id: str, player_id: str, action_type: str, target_id: Optional[str] = None, 
                           success: bool = True, reason: Optional[str] = None) -> None:
        """
        记录动作解决事件
        :param game_id: 游戏ID
        :param player_id: 执行动作的玩家ID
        :param action_type: 动作类型
        :param target_id: 目标玩家ID（可选）
        :param success: 是否成功
        :param reason: 失败原因（可选）
        """
        entry = self._create_log_entry(
            'action_resolved',
            game_id=game_id,
            player_id=player_id,
            action_type=action_type,
            target_id=target_id,
            success=success,
            reason=reason
        )
        self._log(game_id, entry)
    
    def log_phase_resolution(self, game_id: str, phase: GamePhase, eliminated: List[str] = None, 
                            vote_results: Optional[Dict[str, int]] = None, night_actions: Optional[Dict[str, Any]] = None) -> None:
        """
        记录阶段结算事件
        :param game_id: 游戏ID
        :param phase: 当前阶段
        :param eliminated: 本阶段被淘汰的玩家列表
        :param vote_results: 投票结果（可选）
        :param night_actions: 夜晚动作汇总（可选）
        """
        entry = self._create_log_entry(
            'phase_resolution',
            game_id=game_id,
            phase=phase.value,
            eliminated=eliminated or [],
            vote_results=vote_results,
            night_actions=night_actions
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)
    
    def log_night_action(self, game_id: str, action_type: str, target_id: str, actor: str = None, role: str = None, day: int = None, phase: str = None) -> None:
        entry = self._create_log_entry(
            'night_action',
            game_id=game_id,
            action_type=action_type,
            target_id=target_id,
            actor=actor,
            role=role,
            day=day,
            phase=phase
        )
        self._log(game_id, entry)
    
    def log_night_kill_resolution(self, game_id: str, day: int, wolf_votes: Dict[str, str],
                                   vote_counts: Dict[str, int] = None,
                                   resolution_rule: str = None, final_target: str = None,
                                   tie_break: Optional[str] = None) -> None:
        """
        记录狼人夜刀结算事件
        """
        entry = self._create_log_entry(
            'night_kill_resolution',
            game_id=game_id,
            day=day,
            wolf_votes=wolf_votes,
            vote_counts=vote_counts or {},
            resolution_rule=resolution_rule,
            final_target=final_target,
            tie_break=tie_break
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)
    
    def log_vote(self, game_id: str, voter_id: str, target_id: Optional[str], is_abstain: bool = False) -> None:
        entry = self._create_log_entry(
            'vote',
            game_id=game_id,
            voter_id=voter_id,
            target_id=target_id,
            is_abstain=is_abstain
        )
        self._log(game_id, entry)
    
    def log_vote_tie(self, game_id: str, candidates: list, vote_counts: Optional[Dict[str, int]] = None,
                     abstain_count: int = 0) -> None:
        entry = self._create_log_entry(
            'vote_tie',
            game_id=game_id,
            candidates=candidates,
            vote_counts=vote_counts or {},
            abstain_count=abstain_count
        )
        self._log(game_id, entry)

    def log_vote_result(self, game_id: str, vote_counts: Dict[str, int], abstain_count: int,
                        eliminated: Optional[str], result_type: str, top_candidates: Optional[List[str]] = None) -> None:
        entry = self._create_log_entry(
            'vote_result',
            game_id=game_id,
            vote_counts=vote_counts,
            abstain_count=abstain_count,
            eliminated=eliminated,
            result_type=result_type,
            top_candidates=top_candidates or []
        )
        self._log(game_id, entry)
    
    def log_hunter_shoot(self, game_id: str, shooter_id: str, target_id: Optional[str], is_pass: bool = False) -> None:
        entry = self._create_log_entry(
            'hunter_shoot',
            game_id=game_id,
            shooter_id=shooter_id,
            target_id=target_id,
            is_pass=is_pass
        )
        self._log(game_id, entry)
    
    def log_hunter_shoot_triggered(self, game_id: str, hunter: str, death_reason: str,
                                     has_shoot_ability: bool = True,
                                     legal_targets: List[str] = None,
                                     available_actions: List[str] = None) -> None:
        """
        记录猎人开枪触发事件
        """
        entry = self._create_log_entry(
            'hunter_shoot_triggered',
            game_id=game_id,
            hunter=hunter,
            death_reason=death_reason,
            has_shoot_ability=has_shoot_ability,
            legal_targets=legal_targets or [],
            available_actions=available_actions or ['shoot', 'pass']
        )
        self._log(game_id, entry)
    
    def log_public_speech(self, game_id: str, speaker_id: str, content: str) -> None:
        entry = self._create_log_entry(
            'public_speech',
            game_id=game_id,
            speaker_id=speaker_id,
            content=content
        )
        self._log(game_id, entry)
    
    def log_agent_decision(self, game_id: str, agent_id: str, role: str, decision: str, reasoning: str) -> None:
        entry = self._create_log_entry(
            'agent_decision',
            game_id=game_id,
            agent_id=agent_id,
            role=role,
            decision=decision,
            reasoning=reasoning
        )
        self._log(game_id, entry)
    
    def log_agent_speech(self, agent_id: str, role: str, content: str) -> None:
        entry = self._create_log_entry(
            'agent_speech',
            agent_id=agent_id,
            role=role,
            content=content
        )
        self._log('global', entry)
    
    def log_error(self, game_id: str, error_type: str, message: str, **kwargs) -> None:
        entry = self._create_log_entry(
            'error',
            game_id=game_id,
            error_type=error_type,
            message=message,
            **kwargs
        )
        self._log(game_id, entry)
    
    def _write_log_file(self, game_id: str) -> None:
        file_path = os.path.join(self.log_dir, f"{game_id}.json")
        with open(file_path, 'w') as f:
            json.dump(self.logs[game_id], f, indent=2, cls=DateTimeEncoder)
    
    def get_game_logs(self, game_id: str) -> list:
        return self.logs.get(game_id, [])
    
    def get_recent_logs(self, game_id: str, limit: int = 20) -> list:
        logs = self.logs.get(game_id, [])
        return logs[-limit:]
    
    def log_llm_io(self, llm_entry: Any) -> None:
        """记录LLM调用日志"""
        entry = self._create_log_entry(
            'llm_io',
            game_id=llm_entry.game_id,
            day=llm_entry.day,
            phase=llm_entry.phase,
            player_id=llm_entry.player_id,
            role=llm_entry.role.value,
            observation_summary=llm_entry.observation_summary,
            prompt_version=llm_entry.prompt_version,
            prompt=llm_entry.prompt if self.log_full_prompt else None,
            raw_output=llm_entry.raw_output,
            parsed_action=llm_entry.parsed_action.model_dump() if llm_entry.parsed_action else None,
            validation_result=llm_entry.validation_result,
            retry_count=llm_entry.retry_count,
            fallback_used=llm_entry.fallback_used,
            latency_ms=llm_entry.latency_ms
        )
        self._log(llm_entry.game_id, entry)
    
    def export_logs(self, game_id: str, output_path: Optional[str] = None) -> str:
        if output_path is None:
            output_path = os.path.join(self.log_dir, f"{game_id}_export.json")
        
        with open(output_path, 'w') as f:
            json.dump(self.logs.get(game_id, []), f, indent=2, cls=DateTimeEncoder)
        
        return output_path
    
    def log_event(
        self, 
        event_type: str, 
        game_id: Optional[str] = None, 
        player_id: Optional[str] = None, 
        phase: Optional[GamePhase] = None, 
        day: Optional[int] = None, 
        payload: Optional[Dict[str, Any]] = None, 
        visibility: str = "public", 
        recipients: Optional[List[str]] = None
    ) -> None:
        """
        统一事件日志记录方法
        
        event_type: phase_change, player_action, vote, death, night_resolve, game_end, llm_io, fallback_action, error
        """
        if isinstance(player_id, dict) and payload is None:
            legacy_game_id = event_type
            legacy_event_type = game_id
            payload = player_id
            event_type = legacy_event_type
            game_id = legacy_game_id
            player_id = payload.get("player_id") or payload.get("actor_id") or payload.get("wolf_id")

        phase_value = phase.value if hasattr(phase, "value") else phase

        entry = self._create_log_entry(
            event_type,
            game_id=game_id,
            player_id=player_id,
            phase=phase_value,
            day=day,
            payload=payload,
            visibility=visibility,
            recipients=recipients
        )
        
        if game_id:
            self._log(game_id, entry)
            self._write_log_file(game_id)
        else:
            self._log('global', entry)

    def clear_logs(self, game_id: str) -> None:
        if game_id in self.logs:
            del self.logs[game_id]
        file_path = os.path.join(self.log_dir, f"{game_id}.json")
        if os.path.exists(file_path):
            os.remove(file_path)
