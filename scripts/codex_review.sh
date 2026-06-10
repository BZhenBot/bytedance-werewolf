#!/usr/bin/env bash
set -euo pipefail

STAGE="${1:?Usage: scripts/codex_review.sh <stage-number>}"

PROMPT_FILE="docs/reports/codex-review-prompt-stage-${STAGE}.md"
OUTPUT_FILE="docs/reports/codex-review-stage-${STAGE}.md"

if ! command -v codex >/dev/null 2>&1; then
  echo "ERROR: codex CLI not found. Install or configure Codex CLI first." | tee "$OUTPUT_FILE"
  exit 1
fi

if [ ! -f "$PROMPT_FILE" ]; then
  echo "ERROR: prompt file not found: $PROMPT_FILE" | tee "$OUTPUT_FILE"
  exit 1
fi

codex exec "$(cat "$PROMPT_FILE")" | tee "$OUTPUT_FILE"
