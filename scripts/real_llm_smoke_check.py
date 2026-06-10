#!/usr/bin/env python3
"""真实 LLM 冒烟检查：创建对局并触发一次真实行动。"""

import json
import sys
from typing import Any, Dict

import httpx


BASE_URL = "http://127.0.0.1:8010"


def api(method: str, path: str, **kwargs: Any) -> Dict[str, Any]:
    response = httpx.request(method, f"{BASE_URL}{path}", timeout=120, **kwargs)
    response.raise_for_status()
    return response.json()


def main() -> int:
    backend_meta = api("GET", "/api/health")
    if not backend_meta.get("llm_api_key_configured"):
        print(
            json.dumps(
                {
                    "error": "后端未配置真实 LLM API Key，当前会降级为 FakeLLM",
                    "backend_meta": backend_meta,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 3

    created = api("POST", "/api/games", json={"player_count": 12})
    game_id = created["game_id"]
    debug_state = api("GET", f"/api/games/{game_id}?view_mode=debug")
    players = debug_state.get("players", {})
    wolf_id = next(
        (pid for pid, info in players.items() if info.get("role") == "werewolf"),
        None,
    )
    if not wolf_id:
        print(json.dumps({"error": "未找到狼人玩家"}, ensure_ascii=False, indent=2))
        return 2

    act_result = api("POST", f"/api/games/{game_id}/ai/act?player_id={wolf_id}")
    public_state = api("GET", f"/api/games/{game_id}/public-state")
    debug_after = api("GET", f"/api/games/{game_id}?view_mode=debug")

    print(
        json.dumps(
            {
                "game_id": game_id,
                "wolf_id": wolf_id,
                "act_result": act_result,
                "llm_api_key_configured": backend_meta.get("llm_api_key_configured"),
                "public_phase": public_state.get("phase"),
                "public_winner": public_state.get("winner"),
                "debug_round": debug_after.get("round"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
