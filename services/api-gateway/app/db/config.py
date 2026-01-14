import os

def get_db_url() -> str:
    # deterministic local default; override via env in pilot/prod
    return os.getenv(
        "AUTOPILOT_DB_URL",
        "postgresql+psycopg://autopilot:autopilot_dev_pw@127.0.0.1:55432/autopilot",
    )
