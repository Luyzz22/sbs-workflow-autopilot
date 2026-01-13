from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from .config import get_db_url

_engine: Engine | None = None

def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(get_db_url(), pool_pre_ping=True)
    return _engine

# module-level engine for callers
engine = get_engine()
