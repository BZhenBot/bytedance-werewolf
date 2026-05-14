"""Chroma 向量记忆存储 — 基于 ChromaDB 的语义检索"""

from pathlib import Path
from typing import Optional

import chromadb
from chromadb.config import Settings


class ChromaStore:
    """封装 ChromaDB 向量存储，为记忆条目提供语义检索能力"""

    def __init__(self, persist_dir: str):
        self._persist_dir = str(persist_dir)
        Path(self._persist_dir).mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=self._persist_dir,
            settings=Settings(anonymized_telemetry=False),
        )

        self._reflections = self._client.get_or_create_collection(
            name="reflections",
            metadata={"description": "Agent 自我反思向量索引"},
        )
        self._patterns = self._client.get_or_create_collection(
            name="patterns",
            metadata={"description": "行为模式向量索引"},
        )

    def upsert_reflections(self, reflections: list[dict]) -> None:
        """索引 SelfReflection 条目"""
        if not reflections:
            return

        ids = []
        documents = []
        metadatas = []
        for r in reflections:
            rid = f"{r.get('agent_id', 'unknown')}_{r.get('game_id', 'unknown')}"
            ids.append(rid)
            documents.append(r.get("reflection", ""))
            metadatas.append({
                "agent_id": r.get("agent_id", ""),
                "game_id": str(r.get("game_id", "")),
                "role": r.get("role", ""),
                "won": r.get("won", False),
                "timestamp": r.get("timestamp", ""),
            })

        self._reflections.upsert(ids=ids, documents=documents, metadatas=metadatas)

    def upsert_patterns(self, patterns: list[dict]) -> None:
        """索引 PatternEntry 条目"""
        if not patterns:
            return

        ids = []
        documents = []
        metadatas = []
        for i, p in enumerate(patterns):
            pid = f"pattern_{i}_{p.get('category', 'unknown')}"
            ids.append(pid)
            documents.append(p.get("pattern", ""))
            metadatas.append({
                "category": p.get("category", ""),
                "confidence": p.get("confidence", 0.0),
                "evidence_games": ",".join(str(g) for g in p.get("evidence_games", [])),
            })

        self._patterns.upsert(ids=ids, documents=documents, metadatas=metadatas)

    def search(self, query: str, collection: str = "reflections", n_results: int = 10) -> list[dict]:
        """语义搜索指定集合"""
        col = self._reflections if collection == "reflections" else self._patterns

        try:
            results = col.query(query_texts=[query], n_results=n_results)
        except Exception:
            return []

        entries = []
        if results and results.get("ids") and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                entry = {
                    "id": doc_id,
                    "document": results["documents"][0][i] if results.get("documents") else "",
                    "score": results["distances"][0][i] if results.get("distances") else 0.0,
                }
                if results.get("metadatas") and results["metadatas"][0]:
                    entry.update(results["metadatas"][0][i] or {})
                entries.append(entry)

        return entries

    def search_all(self, query: str, n_results: int = 10) -> dict[str, list[dict]]:
        """同时搜索 reflection 和 pattern 两个集合"""
        return {
            "reflections": self.search(query, "reflections", n_results),
            "patterns": self.search(query, "patterns", n_results),
        }

    def clear(self) -> None:
        """清空所有集合"""
        try:
            self._client.delete_collection("reflections")
            self._client.delete_collection("patterns")
        except Exception:
            pass
        self._reflections = self._client.get_or_create_collection("reflections")
        self._patterns = self._client.get_or_create_collection("patterns")
