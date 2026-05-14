"""游戏记录 JSON 文件存储"""

import json
import os
from pathlib import Path
from typing import Optional


class GameRepo:
    """单局游戏记录写入 outputs/games/ 目录"""

    def __init__(self, output_dir: str = None):
        if output_dir is None:
            output_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
                "outputs",
                "games",
            )
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save(self, game_state: dict, game_id: str = None) -> str:
        """保存游戏完整记录为 JSON 文件，返回文件路径"""
        if game_id is None:
            game_id = game_state.get("game_id", "unknown")
        filepath = self.output_dir / f"{game_id}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(game_state, f, ensure_ascii=False, indent=2)
        return str(filepath)

    def load(self, game_id: str) -> Optional[dict]:
        """加载指定对局的 JSON 记录"""
        filepath = self.output_dir / f"{game_id}.json"
        if not filepath.exists():
            return None
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)

    def exists(self, game_id: str) -> bool:
        return (self.output_dir / f"{game_id}.json").exists()
