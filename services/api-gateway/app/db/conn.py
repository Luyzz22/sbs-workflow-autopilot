from contextlib import contextmanager
from sqlalchemy.engine import Connection
from .engine import get_engine

@contextmanager
def db_conn() -> Connection:
    conn = get_engine().connect()
    try:
        yield conn
    finally:
        conn.close()
