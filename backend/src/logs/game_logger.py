from typing import Dict, Optional, Any, List
from datetime import datetime
from ..game.role_manager import Role
from ..game.phase_manager import GamePhase, NightPhase
import json
import os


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
    
    def log_game_start(self, game_id: str, player_ids: list, role_assignments: Dict[str, Role]) -> None:
        entry = self._create_log_entry(
            'game_start',
            game_id=game_id,
            player_ids=player_ids,
            role_assignments={k: v.value for k, v in role_assignments.items()}
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)
    
    def log_game_end(self, game_id: str, winner: str, reason: str) -> None:
        entry = self._create_log_entry(
            'game_end',
            game_id=game_id,
            winner=winner,
            reason=reason
        )
        self._log(game_id, entry)
        self._write_log_file(game_id)
    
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
            elimination_type=elimination_type
        )
        self._log(game_id, entry)
    
    def log_night_action(self, game_id: str, action_type: str, target_id: str) -> None:
        entry = self._create_log_entry(
            'night_action',
            game_id=game_id,
            action_type=action_type,
            target_id=target_id
        )
        self._log(game_id, entry)
    
    def log_vote(self, game_id: str, voter_id: str, target_id: str) -> None:
        entry = self._create_log_entry(
            'vote',
            game_id=game_id,
            voter_id=voter_id,
            target_id=target_id
        )
        self._log(game_id, entry)
    
    def log_vote_tie(self, game_id: str, candidates: list) -> None:
        entry = self._create_log_entry(
            'vote_tie',
            game_id=game_id,
            candidates=candidates
        )
        self._log(game_id, entry)
    
    def log_hunter_shoot(self, game_id: str, shooter_id: str, target_id: str) -> None:
        entry = self._create_log_entry(
            'hunter_shoot',
            game_id=game_id,
            shooter_id=shooter_id,
            target_id=target_id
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
        entry = self._create_log_entry(
            event_type,
            game_id=game_id,
            player_id=player_id,
            phase=phase.value if phase else None,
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
