#!/usr/bin/env python3
import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.agents.harness.persistent_memory import PersistentMemoryStore


def main() -> int:
    parser = argparse.ArgumentParser(description="导入 JSON PersistentMemory 到数据库")
    parser.add_argument("--memory-dir", default="data/memory", help="JSON memory 目录")
    args = parser.parse_args()

    store = PersistentMemoryStore(memory_dir=args.memory_dir, use_database=True)
    count = 0
    for filename in os.listdir(args.memory_dir) if os.path.isdir(args.memory_dir) else []:
        if not filename.endswith("_memory.json"):
            continue
        agent_id = filename.removesuffix("_memory.json")
        memory = store._load(agent_id)
        if memory:
            store.import_memory_to_db(memory)
            count += 1
    print(f"已导入 {count} 个 agent 的 JSON memory")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
