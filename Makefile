.PHONY: install dev backend frontend test build clean

# ============================================================
# 狼人杀 Multi-Agent Arena — 本地开发命令
# ============================================================

# 安装所有依赖
install:
	@echo "==> 安装后端依赖..."
	cd backend && pip3 install -r requirements.txt
	@echo "==> 安装前端依赖..."
	cd frontend && npm install
	@echo "==> 依赖安装完成"

# 同时启动前后端（提示分开启动）
dev:
	@echo "==> 请分别在两个终端中运行以下命令："
	@echo "    终端1: make backend"
	@echo "    终端2: make frontend"
	@echo ""
	@echo "==> 或者使用 tmux/screen 管理多窗口"

# 启动后端开发服务
backend:
	cd backend && python3 -m src.api.app

# 启动前端开发服务
frontend:
	cd frontend && npm start

# 运行后端测试
test:
	cd backend && python3 -m pytest tests/ -v

# 前端构建
build:
	cd frontend && npm run build

# 清理构建产物
clean:
	rm -rf frontend/build
	rm -rf backend/logs/*.json
	find backend -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find backend -type f -name '*.pyc' -delete 2>/dev/null || true
	@echo "==> 清理完成"
