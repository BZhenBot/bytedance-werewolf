#!/usr/bin/env bash
# 开发环境初始化脚本
set -e

echo "=== 狼人杀多智能体 Demo 初始化 ==="

# 安装后端依赖
echo "[1/3] 安装 Python 依赖..."
cd "$(dirname "$0")/../backend"
pip install -r requirements.txt

# 复制环境变量
echo "[2/3] 配置环境变量..."
if [ ! -f ../.env ]; then
    cp ../.env.example ../.env
    echo "  .env 已创建，请编辑填入 API Key"
else
    echo "  .env 已存在，跳过"
fi

# 创建数据目录
echo "[3/3] 创建输出目录..."
mkdir -p ../outputs/{games,profiles,chroma}

echo "=== 初始化完成 ==="
echo "下一步: 编辑 .env 填入 LLM_API_KEY"
echo "然后: cd backend && python main.py"
