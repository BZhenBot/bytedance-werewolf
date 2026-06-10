#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
ARTIFACT_DIR="$ROOT_DIR/deliverables/recording_artifacts"
mkdir -p "$ARTIFACT_DIR"

if [[ "${CONFIRM_REAL_LLM_DEMO:-}" != "yes" ]]; then
  cat <<'WARN'
⚠️ Dangerous Operation Detected
Operation Type: Real LLM demo execution
Impact Scope: Calls external LLM API, may generate provider charges, and writes local logs/reports/memory artifacts
Risk Assessment: API usage may cost money; generated runtime files may change local DB/log/report state

Please confirm by re-running with:
CONFIRM_REAL_LLM_DEMO=yes scripts/record_real_llm_demo.sh
WARN
  exit 1
fi

cd "$BACKEND_DIR"

echo "== Project =="
echo "$ROOT_DIR"
echo "GitHub: https://github.com/BZhenBot/bytedance-werewolf-develop"

echo
echo "== Real LLM config check =="
python3 - <<'PY'
import os
from pathlib import Path

env_path = Path(".env")
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())

api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
base_url = os.environ.get("LLM_BASE_URL") or os.environ.get("OPENAI_BASE_URL") or os.environ.get("DEEPSEEK_BASE_URL") or "(default)"
model = os.environ.get("LLM_MODEL") or os.environ.get("OPENAI_MODEL") or os.environ.get("DEEPSEEK_MODEL") or "(default)"

print("API Key:", "已配置" if api_key else "未配置")
print("Base URL:", base_url)
print("Model:", model)
if not api_key:
    raise SystemExit("未检测到真实 LLM API Key，停止执行。")
PY

timestamp="$(date +%Y%m%d_%H%M%S)"
log_file="$ARTIFACT_DIR/real_llm_demo_${timestamp}.log"

echo
echo "== Running real LLM single game =="
echo "Command: python3 scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608"
python3 scripts/run_single_game.py --use-real-llm --max-days 2 --seed 20260608 | tee "$log_file"

echo
echo "Demo log saved to: $log_file"
echo "Expected video filename: $ROOT_DIR/deliverables/真实LLM演示_多智能体狼人杀_Arena.mp4"
