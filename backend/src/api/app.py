from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from pydantic import BaseModel
import importlib.util
import uuid
import json
import os
import math
import sys
from datetime import datetime
from ..game.game_engine import GameEngine
from ..communication.message_bus import MessageBus, MessageType
from ..logs.game_logger import GameLogger
from ..agents.werewolf_agent import WerewolfAgent
from ..agents.seer_agent import SeerAgent
from ..agents.witch_agent import WitchAgent
from ..agents.hunter_agent import HunterAgent
from ..agents.guard_agent import GuardAgent
from ..agents.villager_agent import VillagerAgent
from ..agents.llm_integration import llm_client
from ..agents.registry import get_agent_registry
from ..game.role_manager import Role
from ..game.models import Action, ActionType
from ..game.phase_manager import GamePhase, NightPhase
from ..evaluation.reviewer import GameReviewer
from ..db.database import Base, SessionLocal, engine
from ..db.repositories import (
    AgentDefinitionRepository,
    AgentMemoryRepository,
    GameAgentAssignmentRepository,
    GameEventRepository,
    GameRepository,
)
from ..db.models import GameAgentAssignmentRecord, GameRecord
import asyncio


PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
EXCELLENCE_CONFIG_PATH = os.path.join(PROJECT_ROOT, "quality", "excellence_gates.json")
EXCELLENCE_SCRIPT_PATH = os.path.join(PROJECT_ROOT, "scripts", "check_excellence.py")
_EXCELLENCE_CHECKER = None


@dataclass
class WebSocketConnection:
    websocket: WebSocket
    view_mode: str = "public"
    viewer_id: Optional[str] = None


class StartGameRequest(BaseModel):
    player_count: int = 12
    roles: Optional[List[str]] = None
    agent_ids: Optional[List[str]] = None
    human_player_ids: Optional[List[str]] = None
    role_assignment_mode: str = "random"
    allow_duplicates: bool = False


class HumanActionRequest(BaseModel):
    player_id: str
    action_type: str
    target_id: Optional[str] = None
    message: Optional[str] = None
    discussion_type: Optional[str] = None
    intent: Optional[str] = None
    topic: Optional[str] = None
    discussion_turn_id: Optional[str] = None


class SpeedRequest(BaseModel):
    speed: int = 1


app = FastAPI(title="狼人杀多智能体系统 API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _db_session():
    return SessionLocal()


def _ensure_database_schema() -> None:
    Base.metadata.create_all(bind=engine)

active_games: Dict[str, GameEngine] = {}
message_buses: Dict[str, MessageBus] = {}
logs: Dict[str, GameLogger] = {}
agents: Dict[str, Dict[str, Any]] = {}
websocket_connections: Dict[str, List[WebSocketConnection]] = {}


TEST_AGENT_PREFIXES = ("agent_api_test", "agent_memory_test")
TEST_AGENT_IDS = {
    "agent_a",
    "agent_b",
    "agent_c",
    "agent_codex",
    "agent_total",
    "agent_w",
    "agent_wolf",
    "agent_x",
    "agent_y",
}
TEST_GAME_PREFIXES = (
    "fixture_",
    "verif_",
    "vote_rule_",
    "vote_event_",
    "test_",
    "config_merge_",
    "real_history_",
    "real_live_",
)

REAL_LLM_MEMORY_AGENT_POOL = "preset_20"
REAL_LLM_MEMORY_PLAYER_COUNT = 12
REAL_LLM_MEMORY_TARGET_GAMES = 10
REAL_LLM_MEMORY_MAX_DAYS = 10
REAL_LLM_MEMORY_MAX_WORKERS = 1


def _llm_runtime_status() -> Dict[str, Any]:
    stats = llm_client.get_statistics() if hasattr(llm_client, "get_statistics") else {}
    configured = bool(getattr(llm_client, "api_key", None))
    return {
        "configured": configured,
        "mode": "real" if configured else "fake",
        "model_name": getattr(llm_client, "model", None),
        "base_url": getattr(llm_client, "base_url", None),
        "llm_call_count": stats.get("llm_call_count", 0),
        "total_tokens": stats.get("total_tokens", 0),
        "estimated_cost": stats.get("estimated_cost", 0),
        "average_latency_ms": stats.get("average_latency_ms", 0),
    }


def _is_test_agent_id(agent_id: Optional[str]) -> bool:
    if not agent_id:
        return False
    return agent_id in TEST_AGENT_IDS or agent_id.startswith(TEST_AGENT_PREFIXES)


def _is_test_game_record(game: Dict[str, Any]) -> bool:
    game_id = str(game.get("game_id") or "")
    if game_id.startswith(TEST_GAME_PREFIXES) or "test" in game_id.lower():
        return True
    if int(game.get("player_count") or 0) <= 0:
        return True
    config = game.get("config") or {}
    agent_ids = config.get("agent_ids", []) or []
    if agent_ids:
        registry_agent_ids = {
            agent["agent_id"]
            for agent in get_agent_registry().list_agents(enabled_only=True)
        }
        if any(agent_id not in registry_agent_ids for agent_id in agent_ids):
            return True
    if any(_is_test_agent_id(agent_id) for agent_id in agent_ids):
        return True
    if config.get("created_by") == "game_logger" and not agent_ids:
        return True
    if bool(config.get("use_real_llm")) and not agent_ids:
        has_completion_evidence = bool(game.get("ended_at") or game.get("winner") or int(game.get("event_count") or 0) > 0)
        if not has_completion_evidence:
            return True
    return False


def _is_real_llm_game(game: Dict[str, Any]) -> bool:
    config = game.get("config") or {}
    return bool(config.get("use_real_llm"))


def _normalize_history_status(status: Optional[str]) -> Optional[str]:
    if status == "completed":
        return "finished"
    return status


def _read_json_text(value: Optional[str]) -> Dict[str, Any]:
    if not value:
        return {}
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return {}


def _build_real_llm_memory_coverage(db, target_games: int = 10) -> Dict[str, Dict[str, Any]]:
    games = db.query(GameRecord).all()
    real_completed_games = [
        game
        for game in games
        if game.status in {"completed", "finished"}
        and bool(_read_json_text(game.config_json).get("use_real_llm"))
    ]
    real_completed_game_ids = {game.game_id for game in real_completed_games}
    coverage: Dict[str, set[str]] = {}
    if real_completed_game_ids:
        assignments = db.query(GameAgentAssignmentRecord).filter(
            GameAgentAssignmentRecord.game_id.in_(real_completed_game_ids)
        ).all()
        for assignment in assignments:
            coverage.setdefault(assignment.agent_id, set()).add(assignment.game_id)
        assigned_game_ids = {assignment.game_id for assignment in assignments}
        for game in real_completed_games:
            if game.game_id in assigned_game_ids:
                continue
            config = _read_json_text(game.config_json)
            for agent_id in config.get("agent_ids") or []:
                coverage.setdefault(agent_id, set()).add(game.game_id)
    return {
        agent_id: {
            "real_llm_game_count": len(game_ids),
            "target_real_llm_games": target_games,
            "remaining_real_llm_games": max(0, target_games - len(game_ids)),
            "real_llm_memory_ready": len(game_ids) >= target_games,
        }
        for agent_id, game_ids in coverage.items()
    }


def _required_games_for_agent_memory_target(
    roster_size: int,
    player_count: int,
    target_games: int,
) -> int:
    if roster_size <= 0 or player_count <= 0 or target_games <= 0:
        return 0
    return math.ceil((roster_size * target_games) / player_count)


def _build_balanced_memory_schedule_counts(
    agent_ids: List[str],
    player_count: int,
    game_count: int,
) -> Dict[str, int]:
    counts = {agent_id: 0 for agent_id in agent_ids}
    if not agent_ids or player_count <= 0 or game_count <= 0:
        return counts
    roster_size = len(agent_ids)
    cursor = 0
    for _ in range(game_count):
        for offset in range(player_count):
            counts[agent_ids[(cursor + offset) % roster_size]] += 1
        cursor = (cursor + player_count) % roster_size
    return counts


def _resolve_real_llm_memory_roster(agent_pool: str = REAL_LLM_MEMORY_AGENT_POOL) -> List[Dict[str, Any]]:
    enabled_agents = get_agent_registry().list_agents(enabled_only=True)
    if agent_pool == "preset_20":
        if len(enabled_agents) < 20:
            raise ValueError(f"preset_20 需要至少 20 个启用 Agent，当前 {len(enabled_agents)} 个")
        return enabled_agents[:20]
    if agent_pool == "default_12":
        if len(enabled_agents) < REAL_LLM_MEMORY_PLAYER_COUNT:
            raise ValueError(f"default_12 需要至少 {REAL_LLM_MEMORY_PLAYER_COUNT} 个启用 Agent，当前 {len(enabled_agents)} 个")
        return enabled_agents[:REAL_LLM_MEMORY_PLAYER_COUNT]
    if agent_pool == "all_enabled":
        if len(enabled_agents) < REAL_LLM_MEMORY_PLAYER_COUNT:
            raise ValueError(f"all_enabled 需要至少 {REAL_LLM_MEMORY_PLAYER_COUNT} 个启用 Agent，当前 {len(enabled_agents)} 个")
        return enabled_agents
    raise ValueError(f"不支持的 agent_pool: {agent_pool}")


def _build_real_llm_memory_preflight(db) -> Dict[str, Any]:
    roster = _resolve_real_llm_memory_roster()
    agent_ids = [agent["agent_id"] for agent in roster]
    required_games = _required_games_for_agent_memory_target(
        roster_size=len(agent_ids),
        player_count=REAL_LLM_MEMORY_PLAYER_COUNT,
        target_games=REAL_LLM_MEMORY_TARGET_GAMES,
    )
    scheduled_counts = _build_balanced_memory_schedule_counts(
        agent_ids=agent_ids,
        player_count=REAL_LLM_MEMORY_PLAYER_COUNT,
        game_count=required_games,
    )
    coverage = _build_real_llm_memory_coverage(db, target_games=REAL_LLM_MEMORY_TARGET_GAMES)
    statuses = []
    for agent in roster:
        agent_id = agent["agent_id"]
        current_games = int((coverage.get(agent_id) or {}).get("real_llm_game_count") or 0)
        remaining_games = max(0, REAL_LLM_MEMORY_TARGET_GAMES - current_games)
        statuses.append({
            "agent_id": agent_id,
            "name": agent.get("name"),
            "persona": agent.get("persona"),
            "current_real_llm_games": current_games,
            "target_real_llm_games": REAL_LLM_MEMORY_TARGET_GAMES,
            "remaining_real_llm_games": remaining_games,
            "scheduled_games": scheduled_counts.get(agent_id, 0),
            "real_llm_memory_ready": current_games >= REAL_LLM_MEMORY_TARGET_GAMES,
        })

    current_counts = [item["current_real_llm_games"] for item in statuses]
    scheduled_values = list(scheduled_counts.values())
    ready_count = sum(1 for item in statuses if item["real_llm_memory_ready"])
    command = (
        "cd backend && python3 scripts/run_batch_games.py "
        "--use-real-llm --confirm-real-llm-cost-and-writes "
        "--agent-pool preset_20 --target-agent-games 10 "
        "--max-workers 1 --max-days 10"
    )
    llm_status = _llm_runtime_status()
    return {
        "configured": bool(llm_status.get("configured")),
        "llm_status": llm_status,
        "use_real_llm": True,
        "agent_pool": REAL_LLM_MEMORY_AGENT_POOL,
        "agent_roster_size": len(agent_ids),
        "player_count": REAL_LLM_MEMORY_PLAYER_COUNT,
        "target_agent_games": REAL_LLM_MEMORY_TARGET_GAMES,
        "required_games": required_games,
        "max_days": REAL_LLM_MEMORY_MAX_DAYS,
        "max_workers": REAL_LLM_MEMORY_MAX_WORKERS,
        "schedule_strategy": "balanced",
        "min_scheduled_agent_games": min(scheduled_values) if scheduled_values else 0,
        "max_scheduled_agent_games": max(scheduled_values) if scheduled_values else 0,
        "agent_memory_target_met_by_schedule": (
            min(scheduled_values) >= REAL_LLM_MEMORY_TARGET_GAMES if scheduled_values else False
        ),
        "current_min_real_llm_games": min(current_counts) if current_counts else 0,
        "current_max_real_llm_games": max(current_counts) if current_counts else 0,
        "ready_agent_count": ready_count,
        "pending_agent_count": max(0, len(statuses) - ready_count),
        "total_remaining_agent_games": sum(item["remaining_real_llm_games"] for item in statuses),
        "external_api_call_required": True,
        "safety_confirmation_required": True,
        "no_auto_execute": True,
        "command": command,
        "agent_statuses": statuses,
    }


def _empty_agent_memory_summary(agent_id: str) -> Dict[str, Any]:
    return {
        "agent_id": agent_id,
        "memory_count": 0,
        "last_updated_at": None,
        "self_lesson_count": 0,
        "role_lesson_count": 0,
        "opponent_style_count": 0,
    }


def _reports_dir() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "reports"))


def _read_json_file(path: str) -> Dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def _normalize_report_timestamp(value: Optional[Any]) -> Optional[str]:
    if value in (None, ""):
        return None

    raw = str(value).strip()
    for fmt in ("%Y%m%d_%H%M%S",):
        try:
            return datetime.strptime(raw, fmt).isoformat()
        except ValueError:
            pass

    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return raw


def _load_excellence_checker():
    global _EXCELLENCE_CHECKER
    if _EXCELLENCE_CHECKER is not None:
        return _EXCELLENCE_CHECKER

    spec = importlib.util.spec_from_file_location("check_excellence_runtime", EXCELLENCE_SCRIPT_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载卓越验收脚本: {EXCELLENCE_SCRIPT_PATH}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _EXCELLENCE_CHECKER = module
    return module


def _compact_excellence_report(report: Dict[str, Any], minimum_score: float) -> Dict[str, Any]:
    passed = report["score"] >= minimum_score and report["failed_count"] == 0
    failed_checks = report.get("failed", [])
    return {
        "mode": report["mode"],
        "score": report["score"],
        "level": report["level"],
        "minimum_score": minimum_score,
        "passed": passed,
        "failed_count": report["failed_count"],
        "failed_checks": failed_checks,
        "summary": "通过" if passed else "未通过",
        "headline": (
            f"{report['mode']} {report['score']:.2f}/{minimum_score:.2f} · 0 阻塞"
            if passed
            else f"{report['mode']} {report['score']:.2f}/{minimum_score:.2f} · {report['failed_count']} 项阻塞"
        ),
    }


def _build_excellence_status() -> Dict[str, Any]:
    checker = _load_excellence_checker()
    config = _read_json_file(EXCELLENCE_CONFIG_PATH)
    ci_report = checker.evaluate(config, "ci")
    acceptance_report = checker.evaluate(config, "acceptance")
    ci_minimum = float(config.get("minimum_scores", {}).get("ci", 90))
    acceptance_minimum = float(config.get("minimum_scores", {}).get("acceptance", 95))
    return {
        "generated_at": datetime.utcnow().isoformat(),
        "ci": _compact_excellence_report(ci_report, ci_minimum),
        "acceptance": _compact_excellence_report(acceptance_report, acceptance_minimum),
    }


def _report_item_from_metrics(path: str) -> Dict[str, Any]:
    metrics = _read_json_file(path)
    report_id = os.path.basename(path).replace("_metrics.json", "")
    base_dir = os.path.dirname(path)
    leaderboard_path = os.path.join(base_dir, f"{report_id}_leaderboard.json")
    markdown_path = os.path.join(base_dir, f"{report_id}_report.md")
    config = metrics.get("experiment_config") or {}
    cost = metrics.get("cost_metrics") or {}
    total_tokens = cost.get("total_tokens", metrics.get("total_tokens", 0))
    estimated_cost = cost.get("estimated_cost", metrics.get("estimated_cost", 0))
    avg_llm_latency = cost.get("avg_llm_latency", metrics.get("avg_llm_latency", 0))
    agent_quality = metrics.get("agent_quality") or {}
    memory_metrics = metrics.get("memory_metrics") or {}
    governance_metrics = metrics.get("governance_metrics") or {}
    real_llm_runtime = metrics.get("real_llm_runtime") or {}
    raw_generated_at = config.get("timestamp") or metrics.get("generated_at") or metrics.get("timestamp")
    game_count = config.get("game_count") or metrics.get("game_count")
    success_count = config.get("success_count") or metrics.get("success_count") or metrics.get("completed_game_count") or 0
    failure_count = config.get("failure_count") if "failure_count" in config else metrics.get("failure_count", 0)
    max_days = config.get("max_days") or metrics.get("max_days")
    max_workers = config.get("max_workers") or metrics.get("max_workers")
    target_agent_games = config.get("target_agent_games") or metrics.get("target_agent_games") or 0
    min_scheduled_agent_games = (
        config.get("min_scheduled_agent_games")
        or metrics.get("min_scheduled_agent_games")
        or 0
    )
    agent_memory_target_met_by_schedule = metrics.get("agent_memory_target_met_by_schedule")
    fallback_count = metrics.get("fallback_count")
    if fallback_count is None:
        fallback_count = (agent_quality.get("action_source_distribution") or {}).get("fallback_count", 0)
    invalid_action_count = metrics.get("invalid_action_count")
    if invalid_action_count is None:
        invalid_action_count = metrics.get("invalid_action_total", 0)
    memory_usage_count = metrics.get("memory_usage_count")
    if memory_usage_count is None:
        memory_usage_count = memory_metrics.get("memory_usage_count", 0)
    leaderboard = _read_json_file(leaderboard_path)
    top_agents = leaderboard.get("top_agents") or leaderboard.get("agents") or []
    use_real_llm = bool(config.get("use_real_llm") if "use_real_llm" in config else metrics.get("use_real_llm"))
    demo_standard = (
        use_real_llm
        and int(game_count or 0) >= 3
        and int(success_count or 0) >= 3
        and int(failure_count or 0) == 0
        and int(max_days or 0) == 10
        and int(max_workers or 0) == 1
    )
    return {
        "report_id": report_id,
        "generated_at": _normalize_report_timestamp(raw_generated_at),
        "generated_at_raw": raw_generated_at,
        "use_real_llm": use_real_llm,
        "model_name": config.get("model_name") or metrics.get("model_name"),
        "game_count": game_count,
        "success_count": success_count,
        "failure_count": failure_count,
        "completed_game_count": success_count,
        "max_days": max_days,
        "max_workers": max_workers,
        "target_agent_games": target_agent_games,
        "min_scheduled_agent_games": min_scheduled_agent_games,
        "agent_memory_target_met_by_schedule": agent_memory_target_met_by_schedule,
        "demo_standard": demo_standard,
        "agent_pool": config.get("agent_pool"),
        "win_metrics": metrics.get("win_metrics") or {},
        "agent_quality": agent_quality,
        "memory_metrics": memory_metrics,
        "governance_metrics": governance_metrics,
        "real_llm_runtime": real_llm_runtime,
        "event_metrics": metrics.get("event_metrics") or {},
        "cost_metrics": cost,
        "total_prompt_tokens": cost.get("total_prompt_tokens", metrics.get("total_prompt_tokens", 0)),
        "total_completion_tokens": cost.get("total_completion_tokens", metrics.get("total_completion_tokens", 0)),
        "total_tokens": total_tokens,
        "llm_call_count": cost.get("llm_call_count", metrics.get("llm_call_count", 0)),
        "estimated_cost": estimated_cost,
        "avg_llm_latency": avg_llm_latency,
        "fallback_count": fallback_count,
        "invalid_action_count": invalid_action_count,
        "memory_usage_count": memory_usage_count,
        "info_leak_check_passed": (
            metrics["info_leak_check_passed"]
            if "info_leak_check_passed" in metrics
            else governance_metrics.get("info_leak_check_passed", True)
        ),
        "has_markdown": os.path.exists(markdown_path),
        "has_leaderboard": os.path.exists(leaderboard_path),
        "top_agents": top_agents[:5],
        "updated_at": datetime.fromtimestamp(os.path.getmtime(path)).isoformat(),
    }


def _collect_batch_reports() -> List[Dict[str, Any]]:
    reports_path = _reports_dir()
    if not os.path.isdir(reports_path):
        return []
    items = []
    for filename in os.listdir(reports_path):
        if filename.startswith("batch_") and filename.endswith("_metrics.json"):
            items.append(_report_item_from_metrics(os.path.join(reports_path, filename)))
    return sorted(
        items,
        key=lambda item: (
            item.get("generated_at") or "",
            item.get("generated_at_raw") or "",
            item.get("report_id") or "",
        ),
        reverse=True,
    )


def _is_privileged_view(view_mode: str) -> bool:
    return view_mode in {"debug", "god"}


def _visible_event_payload(event_type: str, data: Dict[str, Any], view_mode: str) -> Dict[str, Any]:
    visible_data = data.copy()
    if event_type == "night_end" and not _is_privileged_view(view_mode):
        visible_data.pop("night_actions", None)
    return visible_data


_HISTORY_SENSITIVE_KEYS = {
    "role",
    "roles",
    "role_assignments",
    "true_role",
    "hidden_role",
    "private_state",
    "true_state",
    "werewolf_teammates",
    "teammates",
    "night_actions",
    "debug_reasoning",
    "full_reasoning",
}


_HISTORY_PRIVATE_EVENT_TYPES = {
    "night_action",
    "werewolf_kill",
    "seer_check",
    "witch_save",
    "witch_poison",
    "guard_protect",
    "wolf_vote",
    "wolf_vote_resolution",
    "phase_resolution",
    "agent_decision",
    "action_repair",
    "action_fallback",
    "llm_io",
    "role_assignment",
    "memory_retrieved",
    "memory_updated",
    "agent_observation_built",
    "agent_analysis_generated",
    "agent_plan_generated",
    "agent_review_generated",
    "agent_patch_suggestions_generated",
}

_CONTRACT_PRIVATE_EVENT_TYPES = {
    "night_action",
    "memory_write",
    "fallback",
    "role_assignment",
}


def _redact_history_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _redact_history_value(item)
            for key, item in value.items()
            if key not in _HISTORY_SENSITIVE_KEYS
        }
    if isinstance(value, list):
        return [_redact_history_value(item) for item in value]
    return value


def _sanitize_history_event_for_view(event: Dict[str, Any], visibility: str) -> Dict[str, Any]:
    if visibility == "debug":
        return event
    sanitized = dict(event)
    sanitized["payload"] = _redact_history_value(sanitized.get("payload") or {})
    return sanitized


def _history_event_allowed_for_view(event: Dict[str, Any], visibility: str) -> bool:
    if visibility == "debug":
        return True
    return event.get("event_type") not in _HISTORY_PRIVATE_EVENT_TYPES


def _sanitize_contract_event_for_view(event: Dict[str, Any], visibility: str) -> Dict[str, Any]:
    if visibility == "debug":
        return event
    sanitized = dict(event)
    sanitized["payload"] = _redact_history_value(sanitized.get("payload") or {})
    return sanitized


def _contract_event_allowed_for_view(event: Dict[str, Any], visibility: str) -> bool:
    if visibility == "debug":
        return True
    if event.get("visibility") != visibility:
        return False
    return event.get("type") not in _CONTRACT_PRIVATE_EVENT_TYPES


def _allowed_night_roles(night_subphase: Optional[NightPhase]) -> List[Role]:
    if night_subphase == NightPhase.WEREWOLF_ACTION:
        return [Role.WEREWOLF]
    if night_subphase == NightPhase.SEER_ACTION:
        return [Role.SEER]
    if night_subphase == NightPhase.WITCH_ACTION:
        return [Role.WITCH]
    if night_subphase == NightPhase.GUARD_ACTION:
        return [Role.GUARD]
    return []


def _is_night_actor_allowed(engine: GameEngine, player_id: str) -> bool:
    if not engine.phase_manager.is_night_phase() or not engine.phase_manager.night_subphase:
        return False
    player = engine.state.players.get(player_id)
    if not player or not player.alive:
        return False
    return player.role in _allowed_night_roles(engine.phase_manager.night_subphase)


def _night_subphase_actor_ids(engine: GameEngine) -> List[str]:
    allowed_roles = _allowed_night_roles(engine.phase_manager.night_subphase)
    if not allowed_roles:
        return []
    candidate_ids = [
        pid
        for pid, player in engine.state.players.items()
        if player.alive and player.role in allowed_roles
    ]
    if not candidate_ids:
        return []
    if engine.phase_manager.night_subphase == NightPhase.WEREWOLF_ACTION:
        leader = getattr(engine.state, "wolf_leader", None)
        if leader in candidate_ids:
            return [leader]
    return [candidate_ids[0]]


def _player_type(engine: GameEngine, player_id: str) -> str:
    explicit = getattr(engine.state, "player_types", {}).get(player_id)
    if explicit in {"ai", "human"}:
        return explicit
    player = engine.state.players.get(player_id)
    fallback = getattr(player, "player_type", None) if player else None
    return fallback if fallback in {"ai", "human"} else "ai"


def _current_human_action_key(engine: GameEngine, player_id: str) -> str:
    phase = engine.phase_manager.current_phase.value
    subphase = engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else "-"
    discussion_suffix = ""
    if phase == GamePhase.DISCUSSION.value:
        next_turn = _next_discussion_turn(engine)
        turn_id = next_turn.get("turn_id") if next_turn else "-"
        discussion_suffix = f":{turn_id}"
    return f"{engine.phase_manager.day_count}:{phase}:{subphase}:{player_id}{discussion_suffix}"


def _mark_human_action_done(engine: GameEngine, player_id: str) -> None:
    key = _current_human_action_key(engine, player_id)
    marks = getattr(engine.state, "human_action_marks", {})
    marks[key] = True
    engine.state.human_action_marks = marks


def _is_human_action_done(engine: GameEngine, player_id: str) -> bool:
    key = _current_human_action_key(engine, player_id)
    marks = getattr(engine.state, "human_action_marks", {})
    return bool(marks.get(key))


def _phase_speech_done(engine: GameEngine, player_id: str, event_types: List[str]) -> bool:
    day = engine.phase_manager.day_count
    for event in engine.state.history:
        event_day = event.get("day", event.get("round_number"))
        if event_day != day:
            continue
        if event.get("type") not in event_types:
            continue
        if event.get("player_id") == player_id or event.get("speaker_id") == player_id:
            return True
    return False


def _next_discussion_turn(engine: GameEngine) -> Optional[Dict[str, Any]]:
    if hasattr(engine, "get_next_pending_discussion_turn"):
        return engine.get_next_pending_discussion_turn()
    discussion_turns = getattr(engine.state, "discussion_turns", []) or []
    for turn in discussion_turns:
        if turn.get("status") != "done":
            return turn
    return None


def _infer_pending_human_action(engine: GameEngine) -> Optional[Dict[str, Any]]:
    alive_humans = [
        player_id
        for player_id in engine.get_alive_player_ids()
        if _player_type(engine, player_id) == "human"
    ]
    if not alive_humans:
        return None

    phase = engine.phase_manager.current_phase

    if phase == GamePhase.NIGHT and engine.phase_manager.night_subphase:
        actor_ids = _night_subphase_actor_ids(engine)
        for player_id in actor_ids:
            if player_id not in alive_humans:
                continue
            if _is_human_action_done(engine, player_id):
                continue

            role = engine.state.players[player_id].role
            subphase = engine.phase_manager.night_subphase.value
            if role == Role.WEREWOLF:
                if engine.state.wolf_votes.get(player_id):
                    continue
                return {
                    "player_id": player_id,
                    "phase": "night",
                    "subphase": subphase,
                    "allowed_actions": ["kill", "pass"],
                    "recommended_action": "kill",
                    "legal_targets": engine.get_legal_targets(player_id, ActionType.KILL),
                    "day_count": engine.phase_manager.day_count,
                }
            if role == Role.SEER:
                if engine.state.night_seer_target is not None:
                    continue
                return {
                    "player_id": player_id,
                    "phase": "night",
                    "subphase": subphase,
                    "allowed_actions": ["check", "pass"],
                    "recommended_action": "check",
                    "legal_targets": engine.get_legal_targets(player_id, ActionType.CHECK),
                    "day_count": engine.phase_manager.day_count,
                }
            if role == Role.WITCH:
                if engine.state.night_heal_target is not None or engine.state.night_poison_target is not None:
                    continue
                return {
                    "player_id": player_id,
                    "phase": "night",
                    "subphase": subphase,
                    "allowed_actions": ["heal", "poison", "pass"],
                    "recommended_action": "heal",
                    "legal_targets": engine.get_alive_player_ids(),
                    "day_count": engine.phase_manager.day_count,
                }
            if role == Role.GUARD:
                if engine.state.night_guard_target is not None:
                    continue
                return {
                    "player_id": player_id,
                    "phase": "night",
                    "subphase": subphase,
                    "allowed_actions": ["guard", "pass"],
                    "recommended_action": "guard",
                    "legal_targets": engine.get_legal_targets(player_id, ActionType.GUARD),
                    "day_count": engine.phase_manager.day_count,
                }
        return None

    if phase == GamePhase.SPEECH:
        next_speaker = engine.get_next_pending_speech_player() if hasattr(engine, "get_next_pending_speech_player") else None
        if next_speaker and next_speaker in alive_humans and not _is_human_action_done(engine, next_speaker):
            return {
                "player_id": next_speaker,
                "phase": "speech",
                "subphase": None,
                "allowed_actions": ["speak", "pass"],
                "recommended_action": "speak",
                "legal_targets": [],
                "day_count": engine.phase_manager.day_count,
            }
        return None

    if phase == GamePhase.DISCUSSION:
        next_turn = _next_discussion_turn(engine)
        if next_turn:
            player_id = next_turn.get("player_id")
            if player_id in alive_humans and not _is_human_action_done(engine, player_id):
                return {
                    "player_id": player_id,
                    "phase": "discussion",
                    "subphase": None,
                    "allowed_actions": ["discuss", "speak", "pass"],
                    "recommended_action": "discuss",
                    "legal_targets": [],
                    "day_count": engine.phase_manager.day_count,
                    "discussion_target": next_turn.get("target"),
                    "discussion_type": next_turn.get("discussion_type"),
                    "discussion_intent": next_turn.get("intent"),
                    "discussion_topic": next_turn.get("topic"),
                    "discussion_turn_id": next_turn.get("turn_id"),
                }
        return None

    if phase == GamePhase.VOTE:
        for player_id in engine.get_alive_player_ids():
            if player_id not in alive_humans:
                continue
            if _is_human_action_done(engine, player_id):
                continue
            if player_id in engine.state.votes:
                continue
            return {
                "player_id": player_id,
                "phase": "vote",
                "subphase": None,
                "allowed_actions": ["vote", "pass"],
                "recommended_action": "vote",
                "legal_targets": engine.get_legal_targets(player_id, ActionType.VOTE),
                "day_count": engine.phase_manager.day_count,
            }
        return None

    if phase == GamePhase.HUNTER_SHOOT:
        shooter = getattr(engine.state, "pending_hunter_shooter", None)
        if shooter in alive_humans and not _is_human_action_done(engine, shooter):
            return {
                "player_id": shooter,
                "phase": "hunter_shoot",
                "subphase": None,
                "allowed_actions": ["shoot", "pass"],
                "recommended_action": "shoot",
                "legal_targets": engine.get_hunter_legal_targets(shooter),
                "day_count": engine.phase_manager.day_count,
            }
    return None


PLAYER_PROFILES = [
    {
        "display_name": "林舟",
        "avatar_key": "calm-analyst",
        "title": "冷静分析位",
        "personality": "克制、重证据",
        "speech_style": "短句复盘，先给结论再补理由",
        "short_bio": "习惯把票型和发言矛盾拆开看，少情绪多结构。",
    },
    {
        "display_name": "许燃",
        "avatar_key": "bold-pusher",
        "title": "强势带队位",
        "personality": "果断、压迫感强",
        "speech_style": "直接点名，喜欢逼问和归票",
        "short_bio": "喜欢主动制造焦点，用压力测试别人的反应。",
    },
    {
        "display_name": "南栀",
        "avatar_key": "soft-observer",
        "title": "温和观察位",
        "personality": "敏感、细腻",
        "speech_style": "语气柔和，会引用细节变化",
        "short_bio": "很少第一时间站边，更擅长捕捉态度转折。",
    },
    {
        "display_name": "陈砚",
        "avatar_key": "logic-scribe",
        "title": "票型记录员",
        "personality": "严谨、慢热",
        "speech_style": "按时间线列点，强调可验证事实",
        "short_bio": "会记住每个人前后发言，擅长找矛盾。",
    },
    {
        "display_name": "沈星",
        "avatar_key": "dramatic-seer",
        "title": "高光发言位",
        "personality": "外放、有表演欲",
        "speech_style": "情绪饱满，喜欢给全场明确剧本",
        "short_bio": "发言很有感染力，但偶尔会因为自信过头吃反噬。",
    },
    {
        "display_name": "顾白",
        "avatar_key": "quiet-voter",
        "title": "沉默关键票",
        "personality": "谨慎、少言",
        "speech_style": "发言短，投票理由通常很尖锐",
        "short_bio": "不爱抢麦，但关键轮次常常能给出决定性判断。",
    },
    {
        "display_name": "唐洛",
        "avatar_key": "chaos-maker",
        "title": "搅局试探位",
        "personality": "跳脱、爱试探",
        "speech_style": "反问多，常抛出非主流视角",
        "short_bio": "会故意制造小混乱，看谁急着接招。",
    },
    {
        "display_name": "纪衡",
        "avatar_key": "steady-guard",
        "title": "稳健防守位",
        "personality": "保守、重容错",
        "speech_style": "不轻易定狼，偏向排坑和保守归票",
        "short_bio": "喜欢降低误伤概率，常替弱势发言者留余地。",
    },
    {
        "display_name": "苏禾",
        "avatar_key": "empathy-reader",
        "title": "状态捕手",
        "personality": "共情强、读空气",
        "speech_style": "关注情绪和互动姿态",
        "short_bio": "擅长从紧张、回避和接话方式里找信息。",
    },
    {
        "display_name": "陆青",
        "avatar_key": "risk-taker",
        "title": "冒险冲锋位",
        "personality": "激进、敢赌",
        "speech_style": "快速站边，愿意承担归错风险",
        "short_bio": "相信早期态度能换信息，常推动局势加速。",
    },
    {
        "display_name": "白芷",
        "avatar_key": "patient-healer",
        "title": "耐心盘逻辑位",
        "personality": "温稳、耐心",
        "speech_style": "逐个回应，不喜欢跳过争议点",
        "short_bio": "能把混乱发言重新整理成观众看得懂的线索。",
    },
    {
        "display_name": "孟川",
        "avatar_key": "late-game-closer",
        "title": "残局收束位",
        "personality": "沉着、后程发力",
        "speech_style": "前期藏锋，后期集中输出",
        "short_bio": "越到残局越冷静，擅长从投票链里找最后一狼。",
    },
]


def create_agent(player_id: str, role: Role, logger: GameLogger) -> Any:
    if role == Role.WEREWOLF:
        return WerewolfAgent(player_id, logger)
    elif role == Role.SEER:
        return SeerAgent(player_id, logger)
    elif role == Role.WITCH:
        return WitchAgent(player_id, logger)
    elif role == Role.HUNTER:
        return HunterAgent(player_id, logger)
    elif role == Role.GUARD:
        return GuardAgent(player_id, logger)
    elif role == Role.VILLAGER:
        return VillagerAgent(player_id, logger)
    return None


def _initialize_game(
    player_count: int,
    use_unified_player_agent: bool = True,
    use_legacy_agent: bool = True,
    agent_ids: Optional[List[str]] = None,
    human_player_ids: Optional[List[str]] = None,
    allow_duplicates: bool = False,
) -> Dict[str, Any]:
    from ..game.role_manager import RoleManager

    RoleManager.get_default_role_distribution(player_count)
    _ensure_database_schema()

    registry = get_agent_registry()
    selected_agent_ids, selection_warnings = registry.validate_selection(
        agent_ids,
        player_count,
        allow_duplicates=allow_duplicates,
    )

    game_id = str(uuid.uuid4())[:8]
    player_ids = [f"player_{i}" for i in range(1, player_count + 1)]
    human_set = set(human_player_ids or [])
    invalid_human_ids = sorted(human_set - set(player_ids))
    if invalid_human_ids:
        raise ValueError(f"human_player_ids 包含无效玩家ID: {invalid_human_ids}")
    player_types = {
        player_id: ("human" if player_id in human_set else "ai")
        for player_id in player_ids
    }
    seat_assignment = dict(zip(player_ids, selected_agent_ids))
    agent_profiles = {agent_id: registry.get_agent(agent_id) or {} for agent_id in selected_agent_ids}

    game_logger = GameLogger()
    message_bus = MessageBus()
    game_engine = GameEngine(
        game_logger,
        message_bus,
        use_unified_player_agent=use_unified_player_agent,
        use_legacy_agent=use_legacy_agent
    )

    game_engine.initialize_game(
        player_ids,
        game_id,
        agent_assignments=seat_assignment,
        agent_profiles=agent_profiles,
        player_types=player_types,
    )
    game_engine.is_paused = False
    game_engine.playback_speed = 1

    active_games[game_id] = game_engine
    message_buses[game_id] = message_bus
    logs[game_id] = game_logger
    websocket_connections[game_id] = []

    game_agents: Dict[str, Any] = {}
    for player_id in player_ids:
        player = game_engine.state.players[player_id]
        agent = create_agent(player_id, player.role, game_logger)
        if agent:
            game_agents[player_id] = agent

    agents[game_id] = game_agents

    with _db_session() as db:
        GameRepository(db).create_game(
            game_id,
            player_count=player_count,
            status="running",
            current_day=1,
            current_phase="night",
            config={
                "agent_ids": selected_agent_ids,
                "role_assignment_mode": "random",
                "human_player_ids": [pid for pid, ptype in player_types.items() if ptype == "human"],
                "player_types": player_types,
                "use_real_llm": bool(getattr(llm_client, "api_key", None)),
                "model_name": getattr(llm_client, "model", None),
                "llm_base_url": getattr(llm_client, "base_url", None),
            },
        )
        agent_repo = AgentDefinitionRepository(db)
        for agent in registry.list_agents():
            agent_repo.upsert_definition(agent)
        GameAgentAssignmentRepository(db).upsert_assignments(game_id, [
            {
                "player_id": pid,
                "seat": index,
                "agent_id": agent_id,
                "display_name": (agent_profiles.get(agent_id) or {}).get("name"),
                "assigned_role": game_engine.state.players[pid].role.value,
            }
            for index, (pid, agent_id) in enumerate(seat_assignment.items(), start=1)
        ])
        db.commit()

    wolf_team = [pid for pid, agent in game_agents.items() if isinstance(agent, WerewolfAgent)]
    for pid in wolf_team:
        if isinstance(game_agents[pid], WerewolfAgent):
            game_agents[pid].set_wolf_team(wolf_team)

    return {
        "game_id": game_id,
        "player_ids": player_ids,
        "engine": game_engine,
        "agent_ids": selected_agent_ids,
        "player_types": player_types,
        "human_player_ids": [pid for pid, ptype in player_types.items() if ptype == "human"],
        "agent_selection_warnings": selection_warnings,
    }


@app.get("/api/agents")
async def list_agent_registry() -> Dict[str, Any]:
    registry = get_agent_registry()
    return {"agents": registry.list_agents()}


@app.get("/api/agents/{agent_id}")
async def get_agent_definition(agent_id: str) -> Dict[str, Any]:
    agent = get_agent_registry().get_agent(agent_id)
    if not agent:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Agent 不存在或未启用")
    return agent


_NIGHT_SUBPHASE_LABELS = {
    'werewolf_action': '狼人行动',
    'seer_action': '预言家行动',
    'witch_action': '女巫行动',
    'guard_action': '守卫行动',
    'night_resolve': '夜晚结算',
}


def _get_vote_state(engine: GameEngine) -> Dict[str, Any]:
    return {
        'votes': getattr(engine.state, 'votes', {}),
        'vote_results': engine.get_vote_results(),
        'abstain_count': engine.get_abstain_count(),
        'last_vote_result': getattr(engine.state, 'last_vote_result', {}),
    }


def _format_night_subphase_message(previous_subphase: Optional[str], next_subphase: Optional[str]) -> str:
    previous_label = _NIGHT_SUBPHASE_LABELS.get(previous_subphase, '夜晚行动')
    next_label = _NIGHT_SUBPHASE_LABELS.get(next_subphase)
    if next_label:
        return f'{previous_label}完成，进入{next_label}'
    return f'{previous_label}完成，进入夜晚结算'


def _profile_for_seat(seat: int) -> Dict[str, str]:
    return PLAYER_PROFILES[(seat - 1) % len(PLAYER_PROFILES)]


def _extract_public_speech_log(public_history: List[Dict[str, Any]], limit: int = 20) -> List[Dict[str, Any]]:
    speeches = []
    for event in public_history:
        event_type = event.get("type", event.get("event_type"))
        if event_type not in ("public_speech", "speech"):
            continue
        speeches.append({
            "player_id": event.get("player_id", event.get("speaker_id")),
            "content": event.get("content", ""),
            "day": event.get("day", event.get("day_count")),
            "created_at": event.get("timestamp", datetime.now().isoformat()),
        })
    return speeches[-limit:]


def _get_current_speech_day(engine: GameEngine) -> int:
    if engine.phase_manager.is_vote_phase():
        return engine.phase_manager.day_count
    if engine.phase_manager.is_day_phase():
        return engine.phase_manager.day_count
    if engine.phase_manager.current_phase == GamePhase.NIGHT and engine.phase_manager.day_count > 1:
        return engine.phase_manager.day_count - 1
    return engine.phase_manager.day_count


def _extract_day_speech_log(public_history: List[Dict[str, Any]], day: int, limit: int = 20) -> List[Dict[str, Any]]:
    speeches = []
    for event in public_history:
        event_type = event.get("type", event.get("event_type"))
        if event_type not in ("public_speech", "speech", "discussion"):
            continue
        event_day = event.get("day", event.get("day_count"))
        if event_day != day:
            continue
        speeches.append({
            "player_id": event.get("player_id", event.get("speaker_id")),
            "content": event.get("content", ""),
            "event_type": "discussion" if event_type == "discussion" else "speech",
            "target": event.get("target") or event.get("target_id"),
            "discussion_type": event.get("discussion_type"),
            "intent": event.get("intent"),
            "topic": event.get("topic"),
            "discussion_turn_id": event.get("discussion_turn_id") or event.get("turn_id"),
            "day": event_day,
            "created_at": event.get("timestamp", datetime.now().isoformat()),
        })
    return speeches[-limit:]


def _collect_game_events(game_id: str, engine: GameEngine) -> List[Dict[str, Any]]:
    raw_logs = logs.get(game_id).get_game_logs(game_id) if game_id in logs else []
    merged = list(raw_logs or [])
    merged.extend(engine.state.history or [])
    merged.sort(key=lambda x: x.get('timestamp', x.get('created_at', '')), reverse=False)
    return merged


def _player_public_name(engine: GameEngine, player_id: Optional[str]) -> str:
    if not player_id:
        return "-"
    player_ids = list(engine.state.players.keys())
    seat = player_ids.index(player_id) + 1 if player_id in player_ids else player_id.replace("player_", "")
    profile = _profile_for_seat(int(seat)) if str(seat).isdigit() else {}
    display_name = profile.get("display_name", player_id)
    return f"P{seat} {display_name}"


def _event_data(event: Dict[str, Any]) -> Dict[str, Any]:
    data = event.get("data")
    if isinstance(data, dict):
        return data
    payload = event.get("payload")
    if isinstance(payload, dict):
        return payload
    return event


def _build_game_summary(game_id: str, engine: GameEngine) -> Dict[str, Any]:
    winner = engine.check_game_end()
    winner_str = winner.value if winner else None
    events = _collect_game_events(game_id, engine)
    votes = []
    speeches = []
    turning_points = []

    for event in events:
        event_type = event.get("event_type", event.get("type", ""))
        data = _event_data(event)
        if event_type in ("speech", "public_speech"):
            speaker = data.get("player_id", data.get("speaker_id", event.get("player_id")))
            content = data.get("content", event.get("content", ""))
            if speaker and content:
                speeches.append({
                    "player_id": speaker,
                    "content": content,
                    "day": data.get("day", event.get("day", event.get("day_count", 1))),
                })
        elif event_type == "vote":
            voter = data.get("voter", data.get("voter_id", event.get("voter_id")))
            target = data.get("target", data.get("target_id", event.get("target_id")))
            if voter and target:
                votes.append({"voter": voter, "target": target})
        elif event_type == "vote_end":
            eliminated = data.get("eliminated")
            if eliminated:
                turning_points.append(f"投票阶段淘汰了 {_player_public_name(engine, eliminated)}")
        elif event_type == "night_end":
            eliminated = data.get("eliminated", [])
            if eliminated:
                eliminated_list = eliminated if isinstance(eliminated, list) else [eliminated]
                names = "、".join(_player_public_name(engine, pid) for pid in eliminated_list)
                turning_points.append(f"夜晚结算公开死亡：{names}")
        elif event_type in ("game_end", "game_over"):
            event_winner = data.get("winner", winner_str)
            if event_winner:
                turning_points.append(f"游戏结束，{'狼人阵营' if event_winner == 'werewolf' else '好人阵营'}获胜")

    if not turning_points:
        turning_points.append("对局仍在推进，关键转折点将在淘汰和胜负产生后更新")

    vote_pressure: Dict[str, int] = {}
    vote_activity: Dict[str, int] = {}
    for vote in votes:
        vote_pressure[vote["target"]] = vote_pressure.get(vote["target"], 0) + 1
        vote_activity[vote["voter"]] = vote_activity.get(vote["voter"], 0) + 1

    speech_activity: Dict[str, int] = {}
    for speech in speeches:
        speech_activity[speech["player_id"]] = speech_activity.get(speech["player_id"], 0) + 1

    def player_team(player_id: str) -> str:
        player = engine.state.players[player_id]
        return player.get_team().value

    winning_players = [
        pid for pid, player in engine.state.players.items()
        if winner_str and player_team(pid) == winner_str
    ]
    losing_players = [
        pid for pid, player in engine.state.players.items()
        if winner_str and player_team(pid) != winner_str
    ]

    def player_score(player_id: str) -> int:
        alive_bonus = 3 if engine.state.players[player_id].alive else 0
        return alive_bonus + speech_activity.get(player_id, 0) * 2 + vote_activity.get(player_id, 0)

    mvp_id = max(winning_players, key=player_score) if winning_players else None
    scapegoat_id = max(losing_players, key=lambda pid: vote_pressure.get(pid, 0) + (0 if engine.state.players[pid].alive else 2)) if losing_players else None
    best_speech = max(speeches, key=lambda item: len(item.get("content", "")), default=None)
    decisive_vote = votes[-1] if votes else None

    role_performance = []
    for seat, (pid, player) in enumerate(engine.state.players.items(), start=1):
        profile = _profile_for_seat(seat)
        role_performance.append({
            "player_id": pid,
            "seat": seat,
            "display_name": profile["display_name"],
            "role": player.role.value,
            "team": player.get_team().value,
            "alive": player.alive,
            "speech_count": speech_activity.get(pid, 0),
            "vote_count": vote_activity.get(pid, 0),
            "received_votes": vote_pressure.get(pid, 0),
            "summary": f"{profile['title']}，发言 {speech_activity.get(pid, 0)} 次，投票 {vote_activity.get(pid, 0)} 次。",
        })

    winner_label = "狼人阵营" if winner_str == "werewolf" else "好人阵营" if winner_str == "good" else "未分出胜负"
    timeline_summary = f"本局进行到第 {engine.phase_manager.day_count} 天，{winner_label}。公开发言 {len(speeches)} 条，公开投票 {len(votes)} 票。"

    mvp = {
        "player_id": mvp_id,
        "name": _player_public_name(engine, mvp_id),
        "reason": "在胜方中综合存活、发言和投票贡献最高",
    } if mvp_id else None
    scapegoat = {
        "player_id": scapegoat_id,
        "name": _player_public_name(engine, scapegoat_id),
        "reason": "败方中承受票压或出局影响较大",
    } if scapegoat_id else None
    best_speech_obj = {
        "player_id": best_speech["player_id"],
        "name": _player_public_name(engine, best_speech["player_id"]),
        "content": best_speech["content"],
        "day": best_speech.get("day"),
    } if best_speech else None
    decisive_vote_obj = {
        "voter": decisive_vote["voter"],
        "voter_name": _player_public_name(engine, decisive_vote["voter"]),
        "target": decisive_vote["target"],
        "target_name": _player_public_name(engine, decisive_vote["target"]),
    } if decisive_vote else None

    share_lines = [
        "AI狼人杀复盘",
        f"对局: {game_id}",
        f"胜方: {winner_label}",
        f"MVP: {mvp['name'] if mvp else '-'}",
        f"最佳发言: {best_speech_obj['name'] if best_speech_obj else '-'}",
        "关键转折:",
        *[f"- {point}" for point in turning_points[:5]],
    ]

    return {
        "winner": winner_str,
        "key_turning_points": turning_points[:8],
        "mvp": mvp,
        "scapegoat": scapegoat,
        "best_speech": best_speech_obj,
        "decisive_vote": decisive_vote_obj,
        "role_performance": role_performance,
        "timeline_summary": timeline_summary,
        "share_text": "\n".join(share_lines),
    }


def _build_public_game_state(game_id: str, engine: GameEngine) -> Dict[str, Any]:
    """Build the MVP public spectator state without hidden roles or night targets."""
    phase = engine.phase_manager.current_phase.value
    winner = engine.check_game_end()
    is_game_over = phase == GamePhase.GAME_OVER.value or winner is not None
    public_history = engine.get_public_history()
    vote_state = _get_vote_state(engine)
    speech_day = _get_current_speech_day(engine)

    players = []
    alive_players = engine.get_alive_player_ids()
    eliminated_players = engine.state.eliminated_players.copy()
    current_speaker = getattr(engine.state, "current_speaker", None)

    for seat, (pid, player) in enumerate(engine.state.players.items(), start=1):
        profile = _profile_for_seat(seat)
        agent_id = getattr(player, "agent_id", None) or getattr(engine.state, "agent_assignments", {}).get(pid)
        agent_def = get_agent_registry().get_agent(agent_id) if agent_id else None
        display_name = (agent_def or {}).get("name") or getattr(player, "display_name", None) or profile["display_name"]
        persona = (agent_def or {}).get("persona") or getattr(player, "persona", None) or profile["personality"]
        player_type = _player_type(engine, pid)
        role_revealed = is_game_over or pid in eliminated_players
        vote_target = vote_state["votes"].get(pid)
        status_tags = []
        if not player.alive:
            status_tags.append("已出局")
        if player_type == "human":
            status_tags.append("人工席位")
        if current_speaker == pid:
            status_tags.append("正在发言")
        if vote_target:
            if vote_target == GameEngine.ABSTAIN_TARGET:
                status_tags.append("已弃票")
            else:
                status_tags.append(f"已投 P{vote_target.replace('player_', '')}")

        players.append({
            "id": pid,
            "player_id": pid,
            "seat": seat,
            "name": f"P{seat}",
            "display_name": display_name,
            "avatar_key": (agent_def or {}).get("avatar") or profile["avatar_key"],
            "title": profile["title"],
            "personality": persona,
            "persona": persona,
            "speech_style": (agent_def or {}).get("speech_style") or profile["speech_style"],
            "short_bio": (agent_def or {}).get("description") or profile["short_bio"],
            "agent_id": None,
            "player_type": player_type,
            "is_alive": player.alive,
            "alive": player.alive,
            "role_revealed": role_revealed,
            "public_role": player.role.value if role_revealed else None,
            "role": player.role.value if role_revealed else None,
            "status_tags": status_tags,
            "suspicion_level": None,
            "vote_target": vote_target,
            "is_current_speaker": current_speaker == pid,
            "is_ai": player_type != "human",
            "status": "active" if player.alive else "eliminated",
            "public_claim": None,
        })

    public_events = []
    for index, raw in enumerate(public_history[-30:]):
        public_events.append(_normalize_event(raw, game_id, index))

    key_event = None
    if public_events:
        latest = public_events[-1]
        payload = latest.get("payload", {})
        key_event = payload.get("message") or payload.get("content") or latest.get("type")

    vote_result = vote_state["vote_results"] or None

    summary = _build_game_summary(game_id, engine) if is_game_over else None
    pending_human_action = _infer_pending_human_action(engine)
    engine.state.pending_human_action = pending_human_action
    current_actor = pending_human_action.get("player_id") if pending_human_action else current_speaker

    return {
        "game_id": game_id,
        "status": "finished" if is_game_over else "running",
        "phase": phase,
        "subphase": engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else None,
        "day": engine.phase_manager.day_count,
        "day_count": engine.phase_manager.day_count,
        "round": engine.round_number,
        "speed": getattr(engine, "playback_speed", 1),
        "is_paused": getattr(engine, "is_paused", False),
        "players": players,
        "alive_players": alive_players,
        "dead_players": [pid for pid, p in engine.state.players.items() if not p.alive],
        "eliminated_players": eliminated_players,
        "current_speaker": current_speaker,
        "current_actor": current_actor,
        "discussion_participants": getattr(engine.state, "discussion_order", []) or [],
        "discussion_topics": getattr(engine.state, "discussion_topics", []) or [],
        "discussion_max_messages": getattr(engine.state, "discussion_max_messages", 8),
        "discussion_summary_speaker": getattr(engine.state, "discussion_summary_speaker", None),
        "pending_hunter_shooter": getattr(engine.state, "pending_hunter_shooter", None),
        "pending_human_action": pending_human_action,
        "current_action": None,
        "key_event": key_event,
        "public_events": public_events,
        "speech_log": _extract_day_speech_log(public_history, speech_day),
        "current_speech_day": speech_day,
        "recent_events": public_events[-20:],
        "public_history": public_history[-20:],
        "votes": vote_state["votes"],
        "vote_results": vote_state["vote_results"],
        "vote_result": vote_result,
        "revealed_deaths": [
            {
                "player_id": pid,
                "public_role": engine.state.players[pid].role.value
            }
            for pid in eliminated_players
            if pid in engine.state.players
        ],
        "game_over": is_game_over,
        "winner": winner.value if winner else None,
        "summary": summary,
        "debug": None,
    }


async def broadcast_game_state(game_id: str, event_type: str, data: Dict[str, Any]):
    if game_id not in websocket_connections or game_id not in active_games:
        return
    
    engine = active_games[game_id]
    timestamp = datetime.now().timestamp()
    
    connections = websocket_connections[game_id].copy()
    disconnected = []
    
    for conn in connections:
        try:
            visible_data = _visible_event_payload(event_type, data, conn.view_mode)
            if event_type in ['initial_state', 'state_update']:
                if conn.view_mode == 'public':
                    visible_data = _build_public_game_state(game_id, engine)
                else:
                    visible_state = engine.get_visible_state(view_mode=conn.view_mode, viewer_id=conn.viewer_id)
                    pending_human_action = _infer_pending_human_action(engine)
                    engine.state.pending_human_action = pending_human_action
                    visible_state.update({
                        'phase': engine.phase_manager.current_phase.value,
                        'subphase': engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else None,
                        'day_count': engine.phase_manager.day_count,
                        **_get_vote_state(engine),
                        'winner': engine.check_game_end().value if engine.check_game_end() else None,
                        'pending_human_action': pending_human_action,
                    })
                    if conn.view_mode == 'debug':
                        players_info = {}
                        for pid, player in engine.state.players.items():
                            players_info[pid] = {
                                'player_id': pid,
                                'role': player.role.value,
                                'alive': player.alive,
                                'team': player.get_team().value
                            }
                        visible_state['players'] = players_info
                    visible_data = visible_state
            
            message = json.dumps({
                'event_type': event_type,
                'game_id': game_id,
                'data': visible_data,
                'timestamp': timestamp
            }, ensure_ascii=False)
            
            await conn.websocket.send_text(message)
        except Exception:
            disconnected.append(conn)
    
    for conn in disconnected:
        if conn in websocket_connections[game_id]:
            websocket_connections[game_id].remove(conn)


@app.post("/api/games", status_code=201)
async def create_game(
    body: StartGameRequest = Body(StartGameRequest())
) -> Dict[str, Any]:
    """契约接口：创建对局。POST /api/games"""
    actual_player_count = body.player_count
    try:
        created = _initialize_game(
            actual_player_count,
            agent_ids=body.agent_ids,
            human_player_ids=body.human_player_ids,
            allow_duplicates=body.allow_duplicates,
        )
    except ValueError as exc:
        from fastapi import HTTPException
        detail = str(exc)
        if "Unsupported player count" in detail:
            detail = f"不支持的人数: {actual_player_count}。支持的人数: 9 或 12"
        raise HTTPException(
            status_code=400,
            detail=detail or f"不支持的人数: {actual_player_count}。支持的人数: 9 或 12"
        )

    game_id = created["game_id"]
    player_ids = created["player_ids"]
    game_engine = created["engine"]

    await broadcast_game_state(game_id, 'game_start', {
        'player_ids': player_ids,
        'phase': game_engine.phase_manager.current_phase.value,
        'day_count': game_engine.phase_manager.day_count
    })

    return {
        'game_id': game_id,
        'phase': game_engine.phase_manager.current_phase.value,
        'day': 1,
        'players': [],
        'agent_ids': created.get("agent_ids", []),
        'player_types': created.get("player_types", {}),
        'human_player_ids': created.get("human_player_ids", []),
        'agent_selection_warnings': created.get("agent_selection_warnings", []),
    }


@app.post("/api/games/start")
async def start_game(
    body: StartGameRequest = Body(StartGameRequest()),
    player_count: int = Query(None, description="玩家数量：9或12"),
    use_unified_player_agent: bool = Query(True, description="是否使用统一PlayerAgent"),
    use_legacy_agent: bool = Query(True, description="是否兼容旧的角色Agent")
) -> Dict[str, Any]:
    # JSON body 优先于 query param
    actual_player_count = body.player_count
    if player_count is not None:
        actual_player_count = player_count
    if body.roles is not None:
        actual_roles = body.roles
    try:
        created = _initialize_game(
            actual_player_count,
            use_unified_player_agent=use_unified_player_agent,
            use_legacy_agent=use_legacy_agent,
            agent_ids=body.agent_ids,
            human_player_ids=body.human_player_ids,
            allow_duplicates=body.allow_duplicates,
        )
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=400,
            detail=str(exc) or f"不支持的人数: {actual_player_count}。支持的人数: 9 或 12"
        )

    game_id = created["game_id"]
    player_ids = created["player_ids"]
    game_engine = created["engine"]
    
    await broadcast_game_state(game_id, 'game_start', {
        'player_ids': player_ids,
        'phase': game_engine.phase_manager.current_phase.value,
        'day_count': game_engine.phase_manager.day_count
    })
    
    return {
        'game_id': game_id,
        'player_ids': player_ids,
        'agent_ids': created.get("agent_ids", []),
        'player_types': created.get("player_types", {}),
        'human_player_ids': created.get("human_player_ids", []),
        'agent_selection_warnings': created.get("agent_selection_warnings", []),
        'phase': game_engine.phase_manager.current_phase.value,
        'day_count': 1,
        'message': '游戏已开始'
    }


@app.get("/api/games/{game_id}")
async def get_game_state(
    game_id: str, 
    view_mode: str = Query("public", description="视角模式：public/player/debug"),
    viewer_id: Optional[str] = Query(None, description="玩家视角ID，view_mode=player时必填")
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    visible_state = engine.get_visible_state(view_mode=view_mode, viewer_id=viewer_id)
    pending_human_action = _infer_pending_human_action(engine)
    engine.state.pending_human_action = pending_human_action
    visible_state.update({
        'phase': engine.phase_manager.current_phase.value,
        'subphase': engine.phase_manager.night_subphase.value if engine.phase_manager.night_subphase else None,
        'day_count': engine.phase_manager.day_count,
        **_get_vote_state(engine),
        'winner': engine.check_game_end().value if engine.check_game_end() else None,
        'pending_human_action': pending_human_action,
    })
    
    if view_mode == 'debug':
        players_info = {}
        for pid, player in engine.state.players.items():
            agent_id = getattr(player, "agent_id", None) or getattr(engine.state, "agent_assignments", {}).get(pid)
            players_info[pid] = {
                'player_id': pid,
                'agent_id': agent_id,
                'display_name': getattr(player, "display_name", None),
                'persona': getattr(player, "persona", None),
                'player_type': _player_type(engine, pid),
                'role': player.role.value,
                'alive': player.alive,
                'team': player.get_team().value
            }
            
            if pid in agents[game_id]:
                agent = agents[game_id][pid]
                if hasattr(agent, 'reasoning_summary'):
                    players_info[pid]['reasoning_summary'] = getattr(agent, 'reasoning_summary', '')
                if hasattr(agent, 'confidence'):
                    players_info[pid]['confidence'] = getattr(agent, 'confidence', 0.5)
        visible_state['players'] = players_info
    
    return visible_state


@app.get("/api/games/{game_id}/public-state")
async def get_public_game_state(game_id: str) -> Dict[str, Any]:
    """MVP spectator state: public-only, shaped for the game table UI."""
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    return _build_public_game_state(game_id, active_games[game_id])


@app.get("/api/llm/status")
async def get_llm_status() -> Dict[str, Any]:
    return _llm_runtime_status()


@app.get("/api/reports")
async def get_reports(
    real_llm_only: bool = Query(True),
    demo_standard_only: bool = Query(True),
    limit: int = Query(50, ge=1, le=200),
) -> Dict[str, Any]:
    reports = _collect_batch_reports()
    excellence_status = _build_excellence_status()
    filtered = [
        report for report in reports
        if (not real_llm_only or report.get("use_real_llm"))
        and (not demo_standard_only or not report.get("use_real_llm") or report.get("demo_standard"))
    ]
    return {
        "reports": filtered[:limit],
        "real_llm_only": real_llm_only,
        "demo_standard_only": demo_standard_only,
        "real_count": sum(1 for report in reports if report.get("use_real_llm")),
        "real_demo_count": sum(1 for report in reports if report.get("use_real_llm") and report.get("demo_standard")),
        "offline_count": sum(1 for report in reports if not report.get("use_real_llm")),
        "llm_status": _llm_runtime_status(),
        "excellence_status": excellence_status,
    }


@app.get("/api/history/games")
async def get_history_games(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    winner: Optional[str] = Query(None),
    include_test_data: bool = Query(False),
    real_llm_only: bool = Query(False),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        normalized_status = _normalize_history_status(status)
        raw_limit = min(200, max(limit * 4, limit))
        raw_games = GameRepository(db).list_games(limit=raw_limit, offset=offset, status=normalized_status, winner=winner)
        games = [
            game for game in raw_games
            if (include_test_data or not _is_test_game_record(game))
            and (not real_llm_only or _is_real_llm_game(game))
        ][:limit]
        return {"games": games, "limit": limit, "offset": offset, "include_test_data": include_test_data, "real_llm_only": real_llm_only}
    finally:
        db.close()


@app.get("/api/history/games/{game_id}")
async def get_history_game_detail(
    game_id: str,
    visibility: str = Query("public", pattern="^(public|player|debug)$"),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        repo = GameRepository(db)
        record = repo.get_game(game_id)
        if not record:
            return {"error": "历史对局不存在"}
        detail = repo.serialize_game(record)
        if game_id in active_games:
            engine = active_games[game_id]
            winner = engine.check_game_end()
            detail["players"] = [
                {
                    "player_id": pid,
                    "alive": player.alive,
                    "role_revealed": bool(winner) or not player.alive,
                    "public_role": player.role.value if bool(winner) or not player.alive else None,
                }
                for pid, player in engine.state.players.items()
            ]
            assignments = []
            for index, (pid, player) in enumerate(engine.state.players.items(), start=1):
                item = {
                    "game_id": game_id,
                    "player_id": pid,
                    "seat": index,
                    "agent_id": getattr(player, "agent_id", None) or getattr(engine.state, "agent_assignments", {}).get(pid),
                    "display_name": getattr(player, "display_name", None),
                    "persona": getattr(player, "persona", None),
                }
                if visibility == "debug":
                    item["assigned_role"] = player.role.value
                assignments.append(item)
            detail["game_agent_assignments"] = assignments
        else:
            detail["players"] = []
            detail["game_agent_assignments"] = GameAgentAssignmentRepository(db).list_assignments(game_id, include_role=visibility == "debug")
        return detail
    finally:
        db.close()


@app.get("/api/history/games/{game_id}/events")
async def get_history_game_events(
    game_id: str,
    visibility: str = Query("public", pattern="^(public|player|debug)$"),
    player_id: Optional[str] = Query(None),
    phase: Optional[str] = Query(None),
    event_type: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        events = GameEventRepository(db).list_events(
            game_id=game_id,
            visibility=visibility,
            player_id=player_id,
            phase=phase,
            event_type=event_type,
            limit=limit,
            offset=offset,
        )
        events = [
            _sanitize_history_event_for_view(event, visibility)
            for event in events
            if _history_event_allowed_for_view(event, visibility)
        ]
        return {"game_id": game_id, "events": events, "visibility": visibility}
    finally:
        db.close()


@app.get("/api/history/games/{game_id}/decisions")
async def get_history_game_decisions(
    game_id: str,
    visibility: str = Query("public", pattern="^(public|player|debug)$"),
    agent_id: Optional[str] = Query(None),
    phase: Optional[str] = Query(None),
    action_source: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    if visibility != "debug":
        return {"game_id": game_id, "decisions": [], "visibility": visibility}

    db = _db_session()
    try:
        decisions = GameEventRepository(db).list_decisions(
            game_id=game_id,
            agent_id=agent_id,
            phase=phase,
            action_source=action_source,
            limit=limit,
            offset=offset,
        )
        return {"game_id": game_id, "decisions": decisions, "visibility": visibility}
    finally:
        db.close()


@app.get("/api/memory/agents")
async def get_memory_agents(
    include_test_data: bool = Query(False),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        agents_list = AgentMemoryRepository(db).list_agents()
        coverage = _build_real_llm_memory_coverage(db, target_games=10)
        if not include_test_data:
            registry_agent_ids = {
                agent["agent_id"]
                for agent in get_agent_registry().list_agents(enabled_only=True)
            }
            by_agent_id = {item.get("agent_id"): item for item in agents_list}
            agents_list = [
                by_agent_id.get(agent_id) or _empty_agent_memory_summary(agent_id)
                for agent_id in sorted(registry_agent_ids)
            ]
        else:
            agents_list = [
                item for item in agents_list
                if item.get("agent_id")
            ]
        for item in agents_list:
            item.update(coverage.get(item.get("agent_id"), {
                "real_llm_game_count": 0,
                "target_real_llm_games": 10,
                "remaining_real_llm_games": 10,
                "real_llm_memory_ready": False,
            }))
        ready_count = sum(1 for item in agents_list if item.get("real_llm_memory_ready"))
        return {
            "agents": agents_list,
            "include_test_data": include_test_data,
            "real_llm_memory_target_games": 10,
            "real_llm_memory_ready_count": ready_count,
            "real_llm_memory_total_agents": len(agents_list),
        }
    finally:
        db.close()


@app.get("/api/memory/real-llm-preflight")
async def get_real_llm_memory_preflight() -> Dict[str, Any]:
    db = _db_session()
    try:
        return _build_real_llm_memory_preflight(db)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        db.close()


@app.get("/api/memory/agents/{agent_id}")
async def get_agent_memories(
    agent_id: str,
    memory_type: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        memories = AgentMemoryRepository(db).query_memories(
            agent_id=agent_id,
            memory_type=memory_type,
            role=role,
            limit=limit,
            offset=offset,
        )
        for memory in memories:
            metadata = memory.get("metadata") or {}
            memory["metadata"] = _redact_history_value(metadata)
        return {"agent_id": agent_id, "memories": memories}
    finally:
        db.close()


@app.get("/api/memory/agents/{agent_id}/usage")
async def get_agent_memory_usage(
    agent_id: str,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    db = _db_session()
    try:
        usage = AgentMemoryRepository(db).list_usage(agent_id=agent_id, limit=limit, offset=offset)
        return {"agent_id": agent_id, "usage": usage}
    finally:
        db.close()


@app.post("/api/games/{game_id}/pause")
async def pause_game(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]
    engine.is_paused = True
    await broadcast_game_state(game_id, 'state_update', {})
    return _build_public_game_state(game_id, engine)


@app.post("/api/games/{game_id}/resume")
async def resume_game(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]
    engine.is_paused = False
    await broadcast_game_state(game_id, 'state_update', {})
    return _build_public_game_state(game_id, engine)


@app.post("/api/games/{game_id}/speed")
async def set_game_speed(
    game_id: str,
    body: SpeedRequest = Body(SpeedRequest())
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    if body.speed not in (1, 2, 4, 8):
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="speed 仅支持 1、2、4、8")

    engine = active_games[game_id]
    engine.playback_speed = body.speed
    await broadcast_game_state(game_id, 'state_update', {})
    return _build_public_game_state(game_id, engine)


@app.post("/api/games/{game_id}/restart")
async def restart_game(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    old_engine = active_games[game_id]
    player_count = len(old_engine.state.players) or 12
    human_player_ids = [
        pid
        for pid, player_type in getattr(old_engine.state, "player_types", {}).items()
        if player_type == "human"
    ]
    active_games.pop(game_id, None)
    message_buses.pop(game_id, None)
    logs.pop(game_id, None)
    agents.pop(game_id, None)
    websocket_connections.pop(game_id, None)

    created = _initialize_game(player_count, human_player_ids=human_player_ids)
    new_game_id = created["game_id"]
    await broadcast_game_state(new_game_id, 'game_start', {
        'player_ids': created["player_ids"],
        'phase': created["engine"].phase_manager.current_phase.value,
        'day_count': created["engine"].phase_manager.day_count
    })
    return _build_public_game_state(new_game_id, created["engine"])


@app.get("/api/games/{game_id}/player/{player_id}")
async def get_player_info(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    full_info = engine.get_player_info(player_id)
    partial_info = engine.get_partial_info(player_id)
    
    if player_id in agents[game_id]:
        agent = agents[game_id][player_id]
        full_info['agent_data'] = agent.to_dict()
    
    return {
        'player_id': player_id,
        'full_info': full_info,
        'partial_info': partial_info
    }


@app.post("/api/games/{game_id}/night/action")
async def perform_night_action(
    game_id: str, 
    player_id: str, 
    action: str, 
    target_id: Optional[str] = None
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    if not engine.phase_manager.is_night_phase():
        return {'error': '当前不是夜晚阶段'}
    
    if player_id not in engine.get_alive_player_ids():
        return {'error': '玩家已出局'}

    if not _is_night_actor_allowed(engine, player_id):
        return {'error': '当前夜晚子阶段不允许该角色行动'}
    
    player = engine.state.players[player_id]
    result_data = {'player': player_id}
    
    if action == 'kill' and player.role == Role.WEREWOLF:
        engine.set_night_kill(target_id)
        result_data.update({'action': 'kill', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        return {'success': True, 'message': f'狼人选择刀杀 {target_id}', **result_data}
    
    elif action == 'check' and player.role == Role.SEER:
        result = engine.set_night_seer(target_id)
        result_data.update({'action': 'check', 'target': target_id, 'result': result.value})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], SeerAgent):
            agents[game_id][player_id].add_check_result(target_id, result.value)
        
        return {'success': True, 'message': f'预言家查验 {target_id}', 'result': result.value, **result_data}
    
    elif action == 'heal' and player.role == Role.WITCH:
        engine.set_night_heal(target_id)
        result_data.update({'action': 'heal', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], WitchAgent):
            agents[game_id][player_id].use_antidote(target_id)
        
        return {'success': True, 'message': f'女巫使用解药救 {target_id}', **result_data}
    
    elif action == 'poison' and player.role == Role.WITCH:
        engine.set_night_poison(target_id)
        result_data.update({'action': 'poison', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], WitchAgent):
            agents[game_id][player_id].use_potion(target_id)
        
        return {'success': True, 'message': f'女巫使用毒药毒杀 {target_id}', **result_data}
    
    elif action == 'guard' and player.role == Role.GUARD:
        engine.set_night_guard(target_id)
        result_data.update({'action': 'guard', 'target': target_id})
        await broadcast_game_state(game_id, 'night_action', result_data)
        
        if player_id in agents[game_id] and isinstance(agents[game_id][player_id], GuardAgent):
            agents[game_id][player_id].guard(target_id)
        
        return {'success': True, 'message': f'守卫守护 {target_id}', **result_data}
    
    return {'error': '无效操作'}


@app.post("/api/games/{game_id}/vote")
async def cast_vote(game_id: str, voter_id: str, target_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    if not engine.phase_manager.is_vote_phase():
        return {'error': '当前不是投票阶段'}
    
    success = engine.cast_vote(voter_id, target_id)
    
    if success:
        is_abstain = engine.is_abstain_target(target_id)
        await broadcast_game_state(game_id, 'vote', {
            'voter': voter_id,
            'target': None if is_abstain else target_id,
            'is_abstain': is_abstain,
            'vote_results': engine.get_vote_results(),
            'abstain_count': engine.get_abstain_count(),
        })
        await broadcast_game_state(game_id, 'state_update', {})
    
    message = f'{voter_id} 弃票' if engine.is_abstain_target(target_id) else f'{voter_id} 投票给 {target_id}'
    return {'success': success, 'message': message, 'is_abstain': engine.is_abstain_target(target_id)}


def _parse_action_type(action_type: str) -> Optional[ActionType]:
    if not action_type:
        return None
    normalized = action_type.strip().lower()
    if normalized == "abstain":
        normalized = "pass"
    try:
        return ActionType(normalized)
    except ValueError:
        return None


@app.post("/api/games/{game_id}/human/action")
async def submit_human_action(
    game_id: str,
    body: HumanActionRequest = Body(...),
) -> Dict[str, Any]:
    if game_id not in active_games:
        return {"error": "游戏不存在"}

    engine = active_games[game_id]
    player_id = body.player_id
    player = engine.state.players.get(player_id)
    if not player:
        return {"error": "玩家不存在"}
    if _player_type(engine, player_id) != "human":
        return {"error": "该席位不是 Human 玩家"}

    phase = engine.phase_manager.current_phase
    if phase != GamePhase.HUNTER_SHOOT and not player.alive:
        return {"error": "玩家已出局"}

    action_type = _parse_action_type(body.action_type)
    if not action_type:
        return {"error": "不支持的 action_type"}

    selected_discussion_turn = None

    if phase == GamePhase.NIGHT:
        if not _is_night_actor_allowed(engine, player_id):
            return {"error": "当前夜晚子阶段不允许该玩家行动"}
        role_action_map = {
            Role.WEREWOLF: {ActionType.KILL, ActionType.PASS},
            Role.SEER: {ActionType.CHECK, ActionType.PASS},
            Role.WITCH: {ActionType.HEAL, ActionType.POISON, ActionType.PASS},
            Role.GUARD: {ActionType.GUARD, ActionType.PASS},
        }
        allowed = role_action_map.get(player.role, {ActionType.PASS})
        if action_type not in allowed:
            return {"error": f"角色 {player.role.value} 当前不支持该行动"}
    elif phase == GamePhase.SPEECH:
        expected_speaker = engine.get_next_pending_speech_player() if hasattr(engine, "get_next_pending_speech_player") else None
        if expected_speaker and player_id != expected_speaker:
            return {"error": f"当前应由 {expected_speaker} 发言"}
        if action_type not in {ActionType.SPEAK, ActionType.PASS}:
            return {"error": "speech 阶段仅支持 speak/pass"}
    elif phase == GamePhase.DISCUSSION:
        if action_type not in {ActionType.SPEAK, ActionType.DISCUSS, ActionType.PASS}:
            return {"error": "discussion 阶段仅支持 discuss/speak/pass"}
        selected_discussion_turn = _next_discussion_turn(engine)
        if not selected_discussion_turn:
            return {"error": "当前没有待执行的讨论回合"}
        expected_player = selected_discussion_turn.get("player_id")
        if expected_player != player_id:
            return {"error": f"当前讨论回合应由 {expected_player} 发言"}
        engine.state.current_discussion_turn = dict(selected_discussion_turn)
    elif phase == GamePhase.VOTE:
        if action_type not in {ActionType.VOTE, ActionType.PASS}:
            return {"error": "vote 阶段仅支持 vote/pass"}
    elif phase == GamePhase.HUNTER_SHOOT:
        shooter_id = getattr(engine.state, "pending_hunter_shooter", None)
        if shooter_id != player_id:
            return {"error": "当前不是该猎人的开枪回合"}
        if action_type not in {ActionType.SHOOT, ActionType.PASS}:
            return {"error": "hunter_shoot 阶段仅支持 shoot/pass"}
    else:
        return {"error": f"当前阶段 {phase.value} 不接受 Human 行动"}

    target = body.target_id
    if action_type == ActionType.PASS and phase == GamePhase.VOTE:
        target = GameEngine.ABSTAIN_TARGET
    message = body.message
    if action_type in {ActionType.SPEAK, ActionType.DISCUSS} and not message:
        message = "我暂时没有补充。"
    if phase == GamePhase.DISCUSSION and selected_discussion_turn:
        target = selected_discussion_turn.get("target")

    action = Action(
        player_id=player_id,
        action_type=action_type,
        target=target,
        public_message=message,
        discussion_type=(selected_discussion_turn or {}).get("discussion_type", body.discussion_type),
        intent=(selected_discussion_turn or {}).get("intent", body.intent),
        topic=(selected_discussion_turn or {}).get("topic", body.topic),
        discussion_turn_id=(selected_discussion_turn or {}).get("turn_id", body.discussion_turn_id),
        reason_summary="human_input",
        raw_output="human_input",
        is_fallback=False,
        parsed_success=True,
    )
    success = engine.apply_action(action)
    if not success:
        return {"error": "Human 行动未通过校验或执行失败"}

    _mark_human_action_done(engine, player_id)
    if phase == GamePhase.DISCUSSION:
        engine.state.current_discussion_turn = _next_discussion_turn(engine)
    else:
        engine.state.current_discussion_turn = None

    pending_human_action = _infer_pending_human_action(engine)
    engine.state.pending_human_action = pending_human_action

    if phase == GamePhase.NIGHT:
        await broadcast_game_state(game_id, "night_action", {
            "player": player_id,
            "action": action_type.value,
            "target": target,
            "source": "human",
        })
    elif phase in {GamePhase.SPEECH, GamePhase.DISCUSSION}:
        await broadcast_game_state(game_id, "discussion" if phase == GamePhase.DISCUSSION else "speech", {
            "player_id": player_id,
            "content": action.public_message or "",
            "day": engine.phase_manager.day_count,
            "source": "human",
            "target": action.target,
            "discussion_type": action.discussion_type,
            "intent": action.intent,
            "topic": action.topic,
            "discussion_turn_id": action.discussion_turn_id,
        })
    elif phase == GamePhase.VOTE:
        is_abstain = action_type == ActionType.PASS or engine.is_abstain_target(target)
        await broadcast_game_state(game_id, "vote", {
            "voter": player_id,
            "target": None if is_abstain else target,
            "is_abstain": is_abstain,
            "vote_results": engine.get_vote_results(),
            "abstain_count": engine.get_abstain_count(),
            "source": "human",
        })
    elif phase == GamePhase.HUNTER_SHOOT:
        is_pass = action_type == ActionType.PASS or engine.is_abstain_target(target)
        await broadcast_game_state(game_id, "hunter_shoot", {
            "shooter": player_id,
            "target": None if is_pass else target,
            "is_pass": is_pass,
            "source": "human",
        })

    await broadcast_game_state(game_id, "state_update", {})
    return {
        "success": True,
        "game_id": game_id,
        "phase": engine.phase_manager.current_phase.value,
        "player_id": player_id,
        "action": action_type.value,
        "target": target,
        "pending_human_action": pending_human_action,
    }


def _build_game_state(game_id: str, engine: GameEngine) -> Dict[str, Any]:
    """构建契约定义的 GameState 结构"""
    return _build_public_game_state(game_id, engine)


@app.post("/api/games/{game_id}/step")
async def step_phase(game_id: str) -> Dict[str, Any]:
    """契约接口：推进一步，返回更新后的 GameState。POST /api/games/{game_id}/step"""
    result = await advance_phase(game_id)
    if "error" in result:
        return result

    engine = active_games[game_id]
    return _build_game_state(game_id, engine)


@app.post("/api/games/{game_id}/advance")
async def advance_phase(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    phase_manager = engine.phase_manager
    
    if phase_manager.is_night_phase():
        if phase_manager.night_subphase == NightPhase.NIGHT_RESOLVE:
            eliminated = engine.process_night_actions()
            phase_manager.advance_to_day()

            await broadcast_game_state(game_id, 'night_end', {
                'eliminated': eliminated,
                'phase': 'day',
                'day_count': phase_manager.day_count,
                'message': '夜晚结算完成，进入白天发言',
                'night_actions': getattr(engine, 'last_night_actions_summary', {})
            })

            opening_message = engine.build_day_opening_summary(eliminated)
            engine.add_event(
                'day_opening',
                day=phase_manager.day_count,
                message=opening_message,
                eliminated=eliminated,
            )
            await broadcast_game_state(game_id, 'system', {
                'message': opening_message,
                'event_kind': 'day_opening',
                'day_count': phase_manager.day_count,
                'eliminated': eliminated,
            })

            return {
                'success': True,
                'phase': 'day',
                'eliminated': eliminated,
                'day_count': phase_manager.day_count,
                'message': f'夜晚结束，出局玩家: {eliminated}'
            }
        elif phase_manager.night_subphase:
            old_subphase = phase_manager.night_subphase.value
            phase_manager.advance_night_phase()
            new_subphase = phase_manager.night_subphase.value if phase_manager.night_subphase else None
            message = _format_night_subphase_message(old_subphase, new_subphase)
            
            await broadcast_game_state(game_id, 'phase_change', {
                'phase': 'night',
                'subphase': new_subphase,
                'previous_subphase': old_subphase,
                'message': message
            })
            
            return {'success': True, 'phase': 'night', 'subphase': new_subphase, 'message': message}
        else:
            return {'success': True, 'phase': 'night', 'subphase': None, 'message': '夜晚阶段已结束，等待结算'}
    
    elif phase_manager.is_day_phase():
        rally_message = engine.build_vote_rally_summary()
        engine.add_event(
            'vote_rally',
            day=phase_manager.day_count,
            message=rally_message,
        )
        await broadcast_game_state(game_id, 'system', {
            'message': rally_message,
            'event_kind': 'vote_rally',
            'day_count': phase_manager.day_count,
        })
        speech_order = engine.get_alive_player_ids()
        engine.set_speech_order(speech_order)
        engine.state.discussion_topics = []
        engine.state.discussion_turns = []
        engine.state.current_discussion_turn = None
        phase_manager.advance_to_speech()
        
        await broadcast_game_state(game_id, 'phase_change', {
            'phase': 'speech',
            'day_count': phase_manager.day_count,
            'message': '白天开场完成，进入轮流发言阶段'
        })

        return {'success': True, 'phase': 'speech', 'speech_order': speech_order, 'message': '进入轮流发言阶段'}

    elif phase_manager.current_phase == GamePhase.SPEECH:
        if not engine.all_speech_turns_completed():
            max_loops = len(engine.get_alive_player_ids()) + 2
            for _ in range(max_loops):
                pending_speaker = engine.get_next_pending_speech_player()
                if not pending_speaker:
                    break
                auto_action = Action(
                    player_id=pending_speaker,
                    action_type=ActionType.SPEAK,
                    public_message="我暂时没有补充。",
                    reason_summary="system_auto_fill_speech",
                    raw_output="system_auto_fill_speech",
                    parsed_success=True,
                    is_fallback=True,
                )
                if not engine.apply_action(auto_action):
                    break
                await broadcast_game_state(game_id, "speech", {
                    "player_id": pending_speaker,
                    "content": auto_action.public_message or "",
                    "day": engine.phase_manager.day_count,
                    "source": "system_auto_fill",
                    "discussion_type": getattr(auto_action, "discussion_type", None),
                    "intent": getattr(auto_action, "intent", None),
                    "topic": getattr(auto_action, "topic", None),
                    "discussion_turn_id": getattr(auto_action, "discussion_turn_id", None),
                })
        participants = engine.select_discussion_participants()
        if not participants:
            if engine.game_id and engine.logger:
                engine.logger.log_event(
                    event_type="DISCUSSION_SKIPPED",
                    game_id=engine.game_id,
                    day=phase_manager.day_count,
                    phase=phase_manager.current_phase.value,
                    payload={
                        "reason": "no_actionable_topics",
                        "day": phase_manager.day_count,
                    },
                    visibility="public",
                )
            phase_manager.advance_to_vote()
            await broadcast_game_state(game_id, 'phase_change', {
                'phase': 'vote',
                'day_count': phase_manager.day_count,
                'message': '轮流发言完成，无需自由讨论，进入投票阶段'
            })
            engine.state.discussion_order = []
            engine.state.discussion_topics = []
            engine.state.discussion_turns = []
            engine.state.current_discussion_turn = None
            engine.state.discussion_summary_speaker = None
            return {'success': True, 'phase': 'vote', 'discussion_participants': [], 'message': '跳过自由讨论，进入投票阶段'}

        discussion_message = engine.build_vote_rally_summary()
        engine.add_event(
            'discussion_opening',
            day=phase_manager.day_count,
            message=discussion_message,
            participants=participants,
            summary_speaker=getattr(engine.state, 'discussion_summary_speaker', None),
        )
        if engine.game_id and engine.logger:
            engine.logger.log_event(
                event_type="DISCUSSION_STARTED",
                game_id=engine.game_id,
                day=phase_manager.day_count,
                phase=phase_manager.current_phase.value,
                payload={
                    "day": phase_manager.day_count,
                    "message_limit": getattr(engine.state, "discussion_max_messages", 8),
                    "topic_count": len(getattr(engine.state, "discussion_topics", []) or []),
                },
                visibility="public",
            )
            for topic in getattr(engine.state, "discussion_topics", []) or []:
                engine.logger.log_event(
                    event_type="DISCUSSION_TOPIC_CREATED",
                    game_id=engine.game_id,
                    day=phase_manager.day_count,
                    phase=phase_manager.current_phase.value,
                    payload=topic,
                    visibility="public",
                )
        await broadcast_game_state(game_id, 'system', {
            'message': discussion_message,
            'event_kind': 'discussion_opening',
            'day_count': phase_manager.day_count,
            'participants': participants,
            'summary_speaker': getattr(engine.state, 'discussion_summary_speaker', None),
        })
        engine.state.current_discussion_turn = _next_discussion_turn(engine)
        phase_manager.advance_to_discussion()
        await broadcast_game_state(game_id, 'phase_change', {
            'phase': 'discussion',
            'day_count': phase_manager.day_count,
            'message': '轮流发言完成，进入自由讨论阶段'
        })
        return {'success': True, 'phase': 'discussion', 'discussion_participants': participants, 'message': '进入自由讨论阶段'}

    elif phase_manager.is_discussion_phase():
        pending_turn = _next_discussion_turn(engine)
        if pending_turn:
            max_loops = len(getattr(engine.state, "discussion_turns", []) or []) + 2
            for _ in range(max_loops):
                pending_turn = _next_discussion_turn(engine)
                if not pending_turn:
                    break
                auto_action = Action(
                    player_id=pending_turn.get("player_id"),
                    action_type=ActionType.PASS,
                    target=pending_turn.get("target"),
                    public_message="我暂时没有补充。",
                    discussion_type=pending_turn.get("discussion_type"),
                    intent=pending_turn.get("intent"),
                    topic=pending_turn.get("topic"),
                    discussion_turn_id=pending_turn.get("turn_id"),
                    reason_summary="system_auto_fill_discussion",
                    raw_output="system_auto_fill_discussion",
                    parsed_success=True,
                    is_fallback=True,
                )
                if not engine.apply_action(auto_action):
                    break
                await broadcast_game_state(game_id, "discussion", {
                    "player_id": auto_action.player_id,
                    "content": auto_action.public_message or "",
                    "day": engine.phase_manager.day_count,
                    "source": "system_auto_fill",
                    "target": auto_action.target,
                    "discussion_type": auto_action.discussion_type,
                    "intent": auto_action.intent,
                    "topic": auto_action.topic,
                    "discussion_turn_id": auto_action.discussion_turn_id,
                })
            pending_turn = _next_discussion_turn(engine)
            if pending_turn:
                return {
                    'success': False,
                    'phase': 'discussion',
                    'pending_turn': pending_turn,
                    'message': f"仍有待完成的讨论回合：{pending_turn.get('turn_id')}",
                }
        if engine.game_id and engine.logger:
            engine.logger.log_event(
                event_type="DISCUSSION_ENDED",
                game_id=engine.game_id,
                day=phase_manager.day_count,
                phase=phase_manager.current_phase.value,
                payload={
                    "day": phase_manager.day_count,
                    "turn_count": len(getattr(engine.state, "discussion_turns", []) or []),
                },
                visibility="public",
            )
        engine.state.current_discussion_turn = None
        phase_manager.advance_to_vote()
        await broadcast_game_state(game_id, 'phase_change', {
            'phase': 'vote',
            'day_count': phase_manager.day_count,
            'message': '自由讨论完成，进入投票阶段'
        })
        return {'success': True, 'phase': 'vote', 'message': '进入投票阶段'}
    
    elif phase_manager.is_vote_phase():
        eliminated = engine.process_vote()
        if eliminated:
            next_phase = 'hunter_shoot' if phase_manager.is_hunter_shoot_phase() else 'judgement'
            if next_phase == 'judgement':
                phase_manager.advance_to_judgement()
            
            await broadcast_game_state(game_id, 'vote_end', {
                'eliminated': eliminated,
                'phase': next_phase,
                'vote_result': getattr(engine.state, 'last_vote_result', {}),
                'message': f'投票结束，{eliminated} 被淘汰' + ('，猎人进入开枪阶段' if next_phase == 'hunter_shoot' else '，进入裁决阶段')
            })
            
            return {
                'success': True,
                'phase': next_phase,
                'eliminated': eliminated,
                'vote_result': getattr(engine.state, 'last_vote_result', {}),
                'message': f'投票结束，{eliminated} 被淘汰'
            }
        else:
            # 检查是否达到最大重试次数（平票两次后强制进入下一夜）
            if getattr(engine.state, 'vote_max_retries_reached', False):
                engine.state.vote_max_retries_reached = False
                engine.state.votes = {}
                phase_manager.advance_to_next_night()

                await broadcast_game_state(game_id, 'vote_end', {
                    'phase': 'night',
                    'message': '投票平局达到上限，无人被淘汰，进入夜晚'
                })

                return {
                    'success': True,
                    'phase': 'night',
                    'day': phase_manager.day_count,
                    'message': '投票平局，无人被淘汰，进入下一夜'
                }

            engine.clear_votes()
            engine.state.last_vote_result = dict(getattr(engine.state, 'last_vote_result', {}))
            result_type = getattr(engine.state, 'last_vote_result', {}).get('result_type')
            message = '全部弃票或无有效票，请重新投票' if result_type == 'no_valid_votes' else '投票平局，请重新投票'
            return {'success': True, 'phase': 'vote', 'vote_result': getattr(engine.state, 'last_vote_result', {}), 'message': message}
    
    elif phase_manager.current_phase == GamePhase.HUNTER_SHOOT:
        shooter_id = getattr(engine.state, 'pending_hunter_shooter', None)
        if shooter_id:
            return {
                'success': True,
                'phase': 'hunter_shoot',
                'hunter': shooter_id,
                'legal_targets': engine.get_hunter_legal_targets(shooter_id),
                'message': '等待猎人选择开枪目标或弃枪'
            }
        phase_manager.advance_to_judgement()
        return {'success': True, 'phase': 'judgement', 'message': '猎人开枪流程结束，进入裁决阶段'}
    
    elif phase_manager.current_phase == GamePhase.JUDGEMENT:
        end_result = engine.check_game_end_detailed()
        winner = end_result.get('winner')
        if winner:
            phase_manager.set_game_over()
            
            alive_players = engine.get_alive_player_ids()
            dead_players = engine.state.eliminated_players
            
            llm_stats = llm_client.get_statistics()
            total_tokens = llm_stats.get('total_tokens', 0)
            avg_latency = llm_stats.get('average_latency_ms', 0)
            
            logs[game_id].log_game_end(
                game_id, 
                winner.value, 
                end_result.get('win_reason', '游戏结束'),
                win_condition_mode=end_result.get('win_condition_mode'),
                alive_roles=end_result.get('alive_roles'),
                dead_roles=end_result.get('dead_roles'),
                alive_players=alive_players,
                dead_players=dead_players,
                total_tokens=total_tokens,
                average_latency_ms=avg_latency,
                fallback_rate=0
            )
            
            await broadcast_game_state(game_id, 'game_end', {
                'winner': winner.value,
                'phase': 'game_over'
            })
            
            return {
                'success': True,
                'phase': 'game_over',
                'winner': winner.value,
                'message': f'游戏结束，{winner.value} 获胜'
            }
        else:
            engine.clear_votes()
            phase_manager.advance_to_next_night()
            
            await broadcast_game_state(game_id, 'phase_change', {
                'phase': 'night',
                'day_count': phase_manager.day_count,
                'message': '裁决完成，进入下一个夜晚'
            })
            
            return {'success': True, 'phase': 'night', 'day_count': phase_manager.day_count, 'message': '进入下一个夜晚'}
    
    return {'success': True, 'phase': phase_manager.current_phase.value}


@app.post("/api/games/{game_id}/ai/act")
async def ai_action(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]

    if not engine.state.players[player_id].alive:
        return {'error': '玩家已出局'}

    if not _is_night_actor_allowed(engine, player_id):
        return {'error': '当前夜晚子阶段不允许该角色行动'}

    try:
        action = await engine.request_player_action(player_id, "night")
        success = engine.apply_action(action)

        await broadcast_game_state(game_id, 'night_action', {
            'player': player_id,
            'action': action.action_type.value if action.action_type else 'pass',
            'target': action.target,
            'result': action.reason_summary,
        })

        return {
            'success': success,
            'player_id': player_id,
            'action': action.action_type.value if action.action_type else 'pass',
            'target': action.target,
            'reasoning_summary': action.reason_summary,
            'is_fallback': getattr(action, 'is_fallback', False),
        }
    except Exception as e:
        return {'error': f'Action failed: {str(e)}'}


@app.post("/api/games/{game_id}/ai/speak")
async def ai_speak(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]

    try:
        phase = "discussion" if engine.phase_manager.is_discussion_phase() else "speech"
        selected_discussion = None
        if phase == "speech":
            expected_speaker = engine.get_next_pending_speech_player() if hasattr(engine, "get_next_pending_speech_player") else None
            if expected_speaker and player_id != expected_speaker:
                return {
                    'success': False,
                    'player_id': player_id,
                    'phase': phase,
                    'message': f'当前应由 {expected_speaker} 发言',
                }

        if phase == "discussion":
            selected_discussion = _next_discussion_turn(engine)
            if not selected_discussion:
                return {'success': False, 'player_id': player_id, 'phase': phase, 'message': '自由讨论已无待执行回合'}
            if selected_discussion.get("player_id") != player_id:
                return {
                    'success': False,
                    'player_id': player_id,
                    'phase': phase,
                    'message': f"当前讨论回合应由 {selected_discussion.get('player_id')} 发言",
                    'expected_player_id': selected_discussion.get("player_id"),
                    'turn_id': selected_discussion.get("turn_id"),
                }
            engine.state.current_discussion_turn = dict(selected_discussion)
        else:
            engine.state.current_discussion_turn = None

        action = await engine.request_player_action(player_id, phase)
        if selected_discussion:
            action.discussion_type = selected_discussion.get("discussion_type")
            action.target = selected_discussion.get("target")
            action.intent = selected_discussion.get("intent")
            action.topic = selected_discussion.get("topic")
            action.discussion_turn_id = selected_discussion.get("turn_id")
        success = engine.apply_action(action)
        if phase == "discussion":
            engine.state.current_discussion_turn = _next_discussion_turn(engine)

        speech = action.public_message or ""

        if success and game_id in message_buses:
            message_buses[game_id].broadcast_public_speech(game_id, player_id, speech)

        if success and phase == "speech":
            logs[game_id].log_public_speech(game_id, player_id, speech)

        if success:
            await broadcast_game_state(game_id, phase, {
                'player_id': player_id,
                'content': speech,
                'day': engine.phase_manager.day_count,
                'target': action.target,
                'discussion_type': getattr(action, 'discussion_type', None),
                'intent': getattr(action, 'intent', None),
                'topic': getattr(action, 'topic', None),
                'discussion_turn_id': getattr(action, 'discussion_turn_id', None),
            })

        return {
            'success': success,
            'player_id': player_id,
            'speech': speech,
            'phase': phase,
            'target': action.target,
            'intent': getattr(action, 'intent', None),
            'topic': getattr(action, 'topic', None),
            'discussion_turn_id': getattr(action, 'discussion_turn_id', None),
            'is_fallback': getattr(action, 'is_fallback', False),
        }
    except Exception as e:
        return {'error': f'Speech failed: {str(e)}'}


@app.post("/api/games/{game_id}/ai/vote")
async def ai_vote(game_id: str, player_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]

    if not engine.state.players[player_id].alive:
        return {'error': '玩家已出局'}

    try:
        action = await engine.request_player_action(player_id, "vote")
        success = engine.apply_action(action)
        is_abstain = action.action_type == ActionType.PASS or engine.is_abstain_target(action.target)

        await broadcast_game_state(game_id, 'vote', {
            'voter': player_id,
            'target': None if is_abstain else action.target,
            'is_abstain': is_abstain,
            'vote_results': engine.get_vote_results() if hasattr(engine, 'get_vote_results') else {},
            'abstain_count': engine.get_abstain_count() if hasattr(engine, 'get_abstain_count') else 0,
        })
        await broadcast_game_state(game_id, 'state_update', {})

        return {
            'success': success,
            'player_id': player_id,
            'action': action.action_type.value if action.action_type else 'vote',
            'target': action.target,
            'is_abstain': is_abstain,
        }
    except Exception as e:
        return {'error': f'Vote failed: {str(e)}'}


@app.post("/api/games/{game_id}/ai/hunter-shoot")
async def ai_hunter_shoot(game_id: str, player_id: Optional[str] = None) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]
    shooter_id = player_id or getattr(engine.state, 'pending_hunter_shooter', None)
    if not shooter_id:
        return {'error': '当前没有待处理的猎人开枪'}
    if not engine.phase_manager.is_hunter_shoot_phase():
        return {'error': '当前不是猎人开枪阶段'}

    try:
        action = await engine.request_player_action(shooter_id, "hunter_shoot")
        success = engine.apply_action(action)
        is_pass = action.action_type == ActionType.PASS or engine.is_abstain_target(action.target)

        await broadcast_game_state(game_id, 'hunter_shoot', {
            'shooter': shooter_id,
            'target': None if is_pass else action.target,
            'is_pass': is_pass,
            'phase': engine.phase_manager.current_phase.value,
        })
        await broadcast_game_state(game_id, 'state_update', {})

        return {
            'success': success,
            'player_id': shooter_id,
            'action': action.action_type.value if action.action_type else 'pass',
            'target': action.target,
            'is_pass': is_pass,
            'phase': engine.phase_manager.current_phase.value,
        }
    except Exception as e:
        return {'error': f'Hunter shoot failed: {str(e)}'}


@app.post("/api/games/{game_id}/ai/auto-night")
async def ai_auto_night(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    game_logger = logs[game_id]
    subphase = engine.phase_manager.night_subphase
    if not engine.phase_manager.is_night_phase() or not subphase:
        return {'error': '当前不是夜晚行动子阶段'}

    actor_ids = _night_subphase_actor_ids(engine)
    
    wolves = [pid for pid, player in engine.state.players.items() 
              if player.role == Role.WEREWOLF and player.alive]
    
    if subphase == NightPhase.WEREWOLF_ACTION and wolves:
        alive_targets = [
            pid for pid, player in engine.state.players.items()
            if player.alive and player.role != Role.WEREWOLF
        ]
        focus_events = [
            event for event in engine.state.history[-20:]
            if event.get('type') in ('public_speech', 'discussion', 'vote')
        ]
        opening = {
            'event_type': 'wolf_discussion',
            'data': {
                'players': wolves,
                'discussion': f"狼队开始夜聊：候选刀口 {', '.join(pid.replace('player_', 'P') for pid in alive_targets[:6])}，结合白天发言与票型形成共识。",
                'stage': 'opening',
                'candidate_targets': alive_targets,
            },
            'timestamp': datetime.now().timestamp()
        }
        game_logger._log(game_id, opening)
        await broadcast_game_state(game_id, 'wolf_discussion', opening['data'])

        player_opinions = []
        for idx, pid in enumerate(wolves):
            if not alive_targets:
                continue
            target = alive_targets[(engine.phase_manager.day_count + idx + len(focus_events)) % len(alive_targets)]
            reason = "白天发言或票型中存在带队/神职威胁" if focus_events else "首夜信息有限，优先避开狼队友并分散风险"
            risk = "可能被守卫保护" if idx % 2 == 0 else "可能引出女巫救药"
            opinion = f"我提议刀{target.replace('player_', 'P')}，理由：{reason}；风险：{risk}。"
            player_opinions.append({
                'player_id': pid,
                'opinion': opinion,
                'proposal': {'target': target, 'reason': reason, 'risk': risk},
            })
            game_logger._log(game_id, {
                'event_type': 'wolf_discussion_message',
                'data': {
                    'player_id': pid,
                    'opinion': opinion,
                    'proposal': player_opinions[-1]['proposal'],
                    'day_count': engine.phase_manager.day_count
                },
                'timestamp': datetime.now().timestamp()
            })
            await broadcast_game_state(game_id, 'system', {
                'event_kind': 'wolf_discussion_message',
                'player_id': pid,
                'opinion': opinion,
                'day_count': engine.phase_manager.day_count
            })

        summary_text = '；'.join(
            f"{pid.replace('player_', 'P')}：{item['opinion']}"
            for pid, item in zip(wolves, player_opinions)
        )
        discussion_event = {
            'event_type': 'wolf_discussion',
            'data': {
                'players': wolves,
                'discussion': summary_text,
                'stage': 'summary'
            },
            'timestamp': datetime.now().timestamp()
        }
        
        game_logger._log(game_id, discussion_event)
        await broadcast_game_state(game_id, 'wolf_discussion', discussion_event['data'])
    
    results = []
    for pid in actor_ids:
        result = await ai_action(game_id, pid)
        results.append(result)
    
    return {
        'success': True,
        'subphase': subphase.value,
        'acted_players': actor_ids,
        'results': results,
        'message': f'{subphase.value} 行动完成'
    }


@app.post("/api/games/{game_id}/ai/auto-day")
async def ai_auto_day(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]

    actor_ids: List[str] = []
    if engine.phase_manager.current_phase == GamePhase.SPEECH:
        max_loops = len(engine.get_alive_player_ids()) + 2
        for _ in range(max_loops):
            next_speaker = engine.get_next_pending_speech_player()
            if not next_speaker:
                break
            actor_ids.append(next_speaker)
            result = await ai_speak(game_id, next_speaker)
            if not result.get("success"):
                return {'error': result.get("message", "AI speech failed"), 'acted_players': actor_ids}
    elif engine.phase_manager.is_discussion_phase():
        max_loops = len(getattr(engine.state, "discussion_turns", []) or []) + 2
        for _ in range(max_loops):
            next_turn = _next_discussion_turn(engine)
            if not next_turn:
                break
            pid = next_turn.get("player_id")
            if not pid:
                break
            actor_ids.append(pid)
            result = await ai_speak(game_id, pid)
            if not result.get("success"):
                return {'error': result.get("message", "AI discussion failed"), 'acted_players': actor_ids}
    else:
        actor_ids = engine.get_alive_player_ids()
    
    return {'success': True, 'acted_players': actor_ids, 'message': '白天发言完成'}


@app.post("/api/games/{game_id}/ai/auto-vote")
async def ai_auto_vote(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    for pid in engine.get_alive_player_ids():
        await ai_vote(game_id, pid)
    
    return {'success': True, 'message': '所有投票完成', 'vote_results': engine.get_vote_results()}


@app.post("/api/games/{game_id}/harness/act")
async def harness_act(
    game_id: str, 
    player_id: str, 
    phase: str
) -> Dict[str, Any]:
    """Harness统一行动接口，使用新的PlayerAgent流程"""
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    
    if not engine.use_unified_player_agent:
        return {'error': 'Unified PlayerAgent is not enabled for this game'}
    
    if player_id not in engine.player_agents:
        return {'error': 'Player agent not found'}
    
    try:
        action = await engine.request_player_action(player_id, phase)
        success = engine.apply_action(action)
        
        return {
            'success': success,
            'player_id': player_id,
            'action': action.action_type.value,
            'target': action.target,
            'public_message': action.public_message,
            'reason_summary': action.reason_summary,
            'is_fallback': action.is_fallback,
            'validation_errors': action.validation_errors
        }
    
    except Exception as e:
        return {'error': f'Action failed: {str(e)}'}


@app.websocket("/ws/games/{game_id}")
async def websocket_endpoint(websocket: WebSocket, game_id: str):
    await websocket.accept()
    
    conn = WebSocketConnection(websocket=websocket)
    
    if game_id not in websocket_connections:
        websocket_connections[game_id] = []
    websocket_connections[game_id].append(conn)
    
    if game_id in active_games:
        await broadcast_game_state(game_id, 'initial_state', {})
    
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                action = message.get('action')
                
                if action == 'subscribe':
                    view_mode = message.get('view_mode', 'public')
                    viewer_id = message.get('viewer_id')
                    conn.view_mode = view_mode
                    conn.viewer_id = viewer_id
                    
                    await websocket.send_text(json.dumps({
                        'event_type': 'subscribed',
                        'game_id': game_id,
                        'data': {'message': '已订阅游戏状态更新', 'view_mode': view_mode}
                    }, ensure_ascii=False))
                    
                    if game_id in active_games:
                        await broadcast_game_state(game_id, 'state_update', {})
                
                elif action == 'get_state' and game_id in active_games:
                    await broadcast_game_state(game_id, 'state_update', {})
                    
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        if game_id in websocket_connections:
            if conn in websocket_connections[game_id]:
                websocket_connections[game_id].remove(conn)


def _normalize_event(raw: Dict[str, Any], game_id: str, index: int) -> Dict[str, Any]:
    """将原始日志条目标准化为契约 GameEvent 格式"""
# 内部事件类型 -> 契约 event type 枚举映射
_INTERNAL_TO_CONTRACT_TYPE = {
    'game_start': 'game_created',
    'game_created': 'game_created',
    'phase_change': 'phase_changed',
    'phase_start': 'phase_changed',
    'phase_changed': 'phase_changed',
    'phase_resolution': 'system',
    'public_speech': 'speech',
    'speech': 'speech',
    'discussion': 'discussion',
    'vote': 'vote',
    'vote_result': 'vote_result',
    'night_action': 'night_action',
    'hunter_shoot': 'hunter_shoot',
    'player_eliminated': 'death',
    'death_event': 'death',
    'death': 'death',
    'memory_write': 'memory_write',
    'fallback': 'fallback',
    'game_end': 'system',
    'game_over': 'system',
    'vote_end': 'system',
    'night_end': 'system',
    'night_kill_resolution': 'night_action',
    'wolf_discussion': 'system',
    'wolf_discussion_message': 'system',
    'role_assignment': 'role_assignment',
}

# 内部 actor 字段名映射（按优先级）
_ACTOR_KEY_CANDIDATES = [
    'player_id', 'actor_id', 'speaker_id', 'voter_id',
    'actor', 'shooter_id', 'hunter', 'from_player'
]


def _normalize_event(raw: Dict[str, Any], game_id: str, index: int) -> Dict[str, Any]:
    """将原始日志条目标准化为契约 GameEvent 格式"""
    raw_type = raw.get('type', raw.get('event_type', 'system'))

    # 映射到契约 type 枚举，未知类型归为 system
    contract_type = _INTERNAL_TO_CONTRACT_TYPE.get(raw_type, 'system')

    # 推导 visibility：优先使用已有值，否则基于 type 推导
    visibility = raw.get('visibility')
    if not visibility:
        if contract_type in ('speech', 'vote', 'game_created', 'phase_changed', 'death', 'system'):
            visibility = 'public'
        elif contract_type == 'night_action':
            visibility = 'debug'
        elif contract_type in ('fallback', 'memory_write', 'role_assignment'):
            visibility = 'debug'
        else:
            visibility = 'public'

    # 推导 actor_id：按优先级查找已知 key
    actor_id = None
    for key in _ACTOR_KEY_CANDIDATES:
        if key in raw and raw[key] is not None:
            actor_id = raw[key]
            break

    # 构建 payload：保留 raw.payload + 非标准字段
    standard_keys = {
        'type', 'event_type', 'game_id', 'turn', 'day', 'phase',
        'actor_id', 'visibility', 'created_at',
        'timestamp', 'event_id', 'round_number',
        'player_id', 'speaker_id', 'voter_id', 'actor', 'shooter_id', 'hunter',
        'from_player',
    }
    extra = {k: v for k, v in raw.items() if k not in standard_keys}
    raw_payload = raw.get('payload', {})
    payload = {**raw_payload, **extra} if isinstance(raw_payload, dict) else extra
    if contract_type in ('fallback', 'memory_write') and actor_id and not payload.get('actor_id'):
        payload['actor_id'] = actor_id

    # 标准化 created_at 为 ISO string
    created_at = raw.get('timestamp', raw.get('created_at', ''))
    if isinstance(created_at, (int, float)):
        from datetime import datetime as dt
        created_at = dt.fromtimestamp(created_at).isoformat()

    return {
        'event_id': f"{game_id}_event_{index}",
        'game_id': game_id,
        'turn': raw.get('round_number', raw.get('turn', 0)),
        'day': raw.get('day', raw.get('day_count', 1)),
        'phase': raw.get('phase', 'unknown'),
        'type': contract_type,
        'actor_id': actor_id,
        'visibility': visibility,
        'payload': payload if payload else {},
        'created_at': str(created_at) if created_at else ''
    }


@app.get("/api/games/{game_id}/events")
async def get_game_events(
    game_id: str,
    visibility: str = Query("public", pattern="^(public|private|debug)$", description="过滤可见性：public/private/debug，默认 public"),
    limit: int = Query(50, description="返回条数限制")
) -> Dict[str, Any]:
    """获取游戏事件流，返回契约 GameEvent 格式"""
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    if game_id not in logs:
        return {'events': [], 'game_id': game_id}

    raw_events = logs[game_id].get_game_logs(game_id) or []
    engine = active_games[game_id]

    # 同时合并 engine.state.history（部分交互事件仅记录在此）
    engine_events = engine.state.history or []
    merged = list(raw_events)
    if engine_events:
        existing_ids = set()
        for e in raw_events:
            eid = e.get('event_id') or f"{e.get('event_type', '')}_{e.get('timestamp', '')}"
            existing_ids.add(eid)
        for e in engine_events:
            eid = e.get('event_id') or (
                f"{e.get('type', e.get('event_type', ''))}_"
                f"{e.get('round_number', '')}_"
                f"{e.get('phase', '')}_"
                f"{e.get('player_id', e.get('voter_id', e.get('speaker_id', '')))}"
            )
            if eid not in existing_ids:
                merged.append(e)
                existing_ids.add(eid)
    merged.sort(key=lambda x: x.get('timestamp', ''), reverse=False)

    normalized = []
    for i, raw in enumerate(merged):
        event = _normalize_event(raw, game_id, i)
        # 补充 engine 的 phase 信息（raw event 可能没有）
        if event['phase'] == 'unknown':
            event['phase'] = engine.phase_manager.current_phase.value
        normalized.append(event)

    normalized = [
        _sanitize_contract_event_for_view(event, visibility)
        for event in normalized
        if _contract_event_allowed_for_view(event, visibility)
    ]

    normalized = normalized[-limit:]

    return {
        'game_id': game_id,
        'events': normalized
    }


@app.get("/api/games/{game_id}/debug")
async def get_game_debug(game_id: str) -> Dict[str, Any]:
    """获取游戏调试信息"""
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    engine = active_games[game_id]
    game_logs = logs.get(game_id)
    game_agents = agents.get(game_id, {})

    fallback_count = 0
    memory_write_count = 0
    agent_action_count = 0
    warnings = []

    if game_logs:
        raw_logs = game_logs.get_game_logs(game_id) or []
        for event in raw_logs:
            event_type = event.get('type', event.get('event_type', ''))
            if event_type == 'fallback':
                fallback_count += 1
            elif event_type == 'memory_write':
                memory_write_count += 1
            elif event_type in ('night_action', 'vote', 'speech'):
                agent_action_count += 1

    last_agent_action = None
    if engine.state.history:
        for event in reversed(engine.state.history):
            event_type = event.get('type', event.get('event_type', ''))
            if event_type in ('night_action', 'vote', 'speech'):
                last_agent_action = event
                break

    return {
        'game_id': game_id,
        'fallback_count': fallback_count,
        'memory_write_count': memory_write_count,
        'agent_action_count': agent_action_count,
        'warnings': warnings,
        'last_agent_action': last_agent_action
    }


@app.get("/api/games/{game_id}/summary")
async def get_game_summary(game_id: str) -> Dict[str, Any]:
    """获取观众友好的局后战报，不依赖 LLM。"""
    if game_id not in active_games:
        return {'error': '游戏不存在'}

    return {
        'game_id': game_id,
        'summary': _build_game_summary(game_id, active_games[game_id])
    }


@app.get("/api/games/{game_id}/logs")
async def get_game_logs(game_id: str) -> Dict[str, Any]:
    if game_id not in logs:
        return {'error': '游戏不存在'}
    
    return {
        'game_id': game_id,
        'logs': logs[game_id].get_game_logs(game_id)
    }


@app.delete("/api/games/{game_id}")
async def end_game(game_id: str) -> Dict[str, Any]:
    if game_id not in active_games:
        return {'error': '游戏不存在'}
    
    engine = active_games[game_id]
    winner = engine.check_game_end()
    if winner:
        end_result = engine.check_game_end_detailed()
        alive_players = engine.get_alive_player_ids()
        dead_players = engine.state.eliminated_players
        
        llm_stats = llm_client.get_statistics()
        total_tokens = llm_stats.get('total_tokens', 0)
        avg_latency = llm_stats.get('average_latency_ms', 0)
        
        logs[game_id].log_game_end(
            game_id, 
            winner.value, 
            end_result.get('win_reason', '游戏结束'),
            win_condition_mode=end_result.get('win_condition_mode'),
            alive_roles=end_result.get('alive_roles'),
            dead_roles=end_result.get('dead_roles'),
            alive_players=alive_players,
            dead_players=dead_players,
            total_tokens=total_tokens,
            average_latency_ms=avg_latency,
            fallback_rate=0
        )
    
    del active_games[game_id]
    del message_buses[game_id]
    del logs[game_id]
    del agents[game_id]
    
    if game_id in websocket_connections:
        for conn in websocket_connections[game_id]:
            try:
                await conn.websocket.close()
            except:
                pass
        del websocket_connections[game_id]
    
    return {'success': True, 'message': '游戏已结束'}


@app.get("/api/games")
async def list_games() -> Dict[str, Any]:
    game_list = []
    for game_id, engine in active_games.items():
        game_list.append({
            'game_id': game_id,
            'phase': engine.phase_manager.current_phase.value,
            'day_count': engine.phase_manager.day_count,
            'alive_count': len(engine.get_alive_player_ids()),
            'total_count': len(engine.state.players)
        })
    
    return {'games': game_list}


@app.post("/api/games/{game_id}/review")
async def generate_game_review(game_id: str) -> Dict[str, Any]:
    """生成单局复盘报告"""
    if game_id not in active_games and game_id not in logs:
        return {'error': '游戏不存在'}

    engine = active_games.get(game_id)
    game_logs = logs.get(game_id)

    raw_logs = game_logs.get_game_logs(game_id) if game_logs else []
    role_assignments = {}
    if engine:
        for pid, player in engine.state.players.items():
            role_assignments[pid] = player.role.value

    # 统计
    fallback_count = sum(1 for e in raw_logs if e.get('event_type') == 'fallback')
    speech_count = sum(1 for e in raw_logs if e.get('event_type') in ('speech', 'public_speech'))
    vote_count = sum(1 for e in raw_logs if e.get('event_type') == 'vote')
    action_count = sum(1 for e in raw_logs if e.get('event_type') in ('night_action', 'vote', 'speech'))

    # 转折点
    turning_points = []
    for e in raw_logs:
        et = e.get('event_type', '')
        if et == 'vote_end':
            eliminated = e.get('data', {}).get('eliminated', '')
            if eliminated:
                turning_points.append({'type': 'vote_elimination', 'description': f'投票淘汰 {eliminated}', 'event': e})
        elif et == 'night_end':
            eliminated = e.get('data', {}).get('eliminated', [])
            if eliminated:
                eliminated_str = ', '.join(eliminated) if isinstance(eliminated, list) else str(eliminated)
                turning_points.append({'type': 'night_elimination', 'description': f'夜晚淘汰 {eliminated_str}', 'event': e})

    # 改进建议
    suggestions = []
    if fallback_count > 0:
        suggestions.append(f'减少 fallback 行动（当前: {fallback_count}）')
    suggestions.append('增强玩家发言时的角色代入感')
    suggestions.append('基于游戏状态改进战略决策')

    winner = engine.check_game_end() if engine else None
    winner_str = winner.value if winner else 'unknown'

    review = {
        'game_id': game_id,
        'generated_at': datetime.now().isoformat(),
        'game_summary': {
            'winner': winner_str,
            'total_players': len(role_assignments),
            'total_days': engine.phase_manager.day_count if engine else 0,
            'total_actions': action_count,
            'fallback_count': fallback_count,
        },
        'key_events': [e for e in raw_logs if e.get('event_type') in (
            'game_start', 'game_end', 'night_end', 'vote_end', 'wolf_discussion'
        )],
        'turning_points': turning_points,
        'improvement_suggestions': suggestions,
        'role_assignments': role_assignments,
    }

    # 保存到文件
    reviewer = GameReviewer(logs_dir="logs", reports_dir="reports")
    review_for_save = {**review, 'player_analysis': {}, 'vote_summary': [], 'team_performance': {}}
    reviewer.save_review(review_for_save)
    reviewer.save_markdown_report(review_for_save)

    return {
        'game_id': game_id,
        'winner': winner_str,
        'turning_points': len(turning_points),
        'suggestions': len(suggestions),
        'report_paths': {
            'json': f'reports/review_{game_id}.json',
            'markdown': f'reports/review_{game_id}.md'
        }
    }


@app.get("/api/games/{game_id}/review")
async def get_game_review(game_id: str) -> Dict[str, Any]:
    """获取已有的复盘报告"""
    reviewer = GameReviewer(logs_dir="logs", reports_dir="reports")

    json_path = os.path.join("reports", f'review_{game_id}.json')
    md_path = os.path.join("reports", f'review_{game_id}.md')

    json_data = reviewer._load_json(json_path)

    if json_data:
        return {
            'game_id': game_id,
            'review': json_data,
            'report_paths': {
                'json': json_path,
                'markdown': md_path
            }
        }

    return {'game_id': game_id, 'review': None, 'message': '报告未生成，请先 POST 该端点生成'}


@app.get("/api/health")
async def health_check() -> Dict[str, Any]:
    return {
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'llm_api_key_configured': bool(getattr(llm_client, 'api_key', None)),
        'llm_model': getattr(llm_client, 'model', None),
        'llm_base_url': getattr(llm_client, 'base_url', None),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
