"""狼人杀多智能体长期记忆 Demo — FastAPI 应用入口"""

import sys
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.games import router as games_router
from app.api.agents import router as agents_router
from app.api.memory import router as memory_router
from app.api.metrics import router as metrics_router
from app.api.reports import router as reports_router
from app.api.experiments import router as experiments_router
from app.api.dashboard import router as dashboard_router
from ws import router as ws_router

app = FastAPI(title="Werewolf Multi-Agent Memory Demo")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(games_router)
app.include_router(agents_router)
app.include_router(memory_router)
app.include_router(metrics_router)
app.include_router(reports_router)
app.include_router(experiments_router)
app.include_router(dashboard_router)
app.include_router(ws_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
