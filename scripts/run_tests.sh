#!/usr/bin/env bash
# 运行全部测试
set -e
cd "$(dirname "$0")/../backend"
python -m pytest ../tests/ -v
