from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.models import Base

DATABASE_URL = f"sqlite:///{settings.database_path.replace('./', '')}" if settings.database_path.startswith("./") else f"sqlite:///{settings.database_path}"

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)

def get_session_factory():
    return SessionLocal

def _ensure_sqlite_schema_compatibility():
    if engine.url.get_backend_name() != "sqlite":
        return

    required_columns = {
        "status": "ALTER TABLE list_items ADD COLUMN status VARCHAR NOT NULL DEFAULT 'open'",
        "completed_at": "ALTER TABLE list_items ADD COLUMN completed_at VARCHAR",
    }

    with engine.begin() as connection:
        rows = connection.exec_driver_sql("PRAGMA table_info(list_items)").fetchall()
        existing_columns = {str(row[1]).lower() for row in rows}
        for column_name, alter_sql in required_columns.items():
            if column_name not in existing_columns:
                connection.exec_driver_sql(alter_sql)

def init_db():
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_schema_compatibility()

@contextmanager
def session_scope():
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
