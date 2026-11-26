from sqlalchemy import text
from app.database.session import get_db, create_db_engine


def test_database_connection(test_db_url):
    """Test connecting to the database engine and executing a basic query."""
    engine = create_db_engine(database_url=test_db_url)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar()
        assert result == 1
    engine.dispose()


def test_sqlite_foreign_key_pragma_enabled(test_db_url):
    """Test that SQLite foreign key constraints are enabled via event listener."""
    engine = create_db_engine(database_url=test_db_url)
    with engine.connect() as conn:
        fk_status = conn.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1, "SQLite foreign keys must be active (PRAGMA foreign_keys = 1)"
    engine.dispose()


def test_get_db_dependency():
    """Test that the get_db dependency yields a valid session and closes it."""
    gen = get_db()
    session = next(gen)
    assert session is not None
    assert session.is_active is True
    # Generator termination triggers finally: db.close()
    try:
        next(gen)
    except StopIteration:
        pass
