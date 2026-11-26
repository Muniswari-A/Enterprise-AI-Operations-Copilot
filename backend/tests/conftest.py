import os
import sys
from pathlib import Path
import pytest
from sqlalchemy.orm import Session
from alembic import command
from alembic.config import Config

# Ensure backend directory is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.database.session import create_db_engine, set_sqlite_pragma


@pytest.fixture(scope="session")
def backend_path() -> Path:
    return backend_dir


@pytest.fixture(scope="function")
def temp_db_file(tmp_path) -> Path:
    """Fixture providing a temporary SQLite database file path."""
    db_file = tmp_path / "test_copilot.db"
    return db_file


@pytest.fixture(scope="function")
def test_db_url(temp_db_file) -> str:
    """Database URL pointing to the temporary SQLite file."""
    # Convert Windows backslashes to forward slashes for SQLite URL
    normalized_path = str(temp_db_file).replace("\\", "/")
    return f"sqlite:///{normalized_path}"


@pytest.fixture(scope="function")
def alembic_cfg(backend_path, test_db_url) -> Config:
    """Alembic configuration object configured for the temporary test database."""
    ini_path = backend_path / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", test_db_url)
    cfg.set_main_option("script_location", str(backend_path / "migrations"))
    return cfg


@pytest.fixture(scope="function")
def migrated_db(alembic_cfg, test_db_url):
    """Applies all Alembic migrations to the temporary SQLite database."""
    command.upgrade(alembic_cfg, "head")
    engine = create_db_engine(database_url=test_db_url)
    yield engine
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(migrated_db) -> Session:
    """Provides a transactional database session on the migrated temporary database."""
    session = Session(bind=migrated_db)
    try:
        yield session
    finally:
        session.close()
