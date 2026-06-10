from .database import Base, engine
from . import models  # noqa: F401
from .database import session_scope
from .repositories import AgentDefinitionRepository
from ..agents.registry import get_agent_registry


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with session_scope() as db:
        repo = AgentDefinitionRepository(db)
        for agent in get_agent_registry().list_agents():
            repo.upsert_definition(agent)


if __name__ == "__main__":
    init_db()
    print("数据库初始化完成")
