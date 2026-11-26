import tempfile
import os
import sys
from pathlib import Path
from alembic.config import Config
from alembic import command
from sqlalchemy import inspect, create_engine

# Ensure backend is in sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

def audit_migration_lifecycle():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp_dir:
        db_file = Path(temp_dir) / "audit_migration.db"
        normalized_path = str(db_file).replace("\\", "/")
        db_url = f"sqlite:///{normalized_path}"

        ini_path = backend_dir / "alembic.ini"
        cfg = Config(str(ini_path))
        cfg.set_main_option("script_location", str(backend_dir / "migrations"))
        cfg.set_main_option("sqlalchemy.url", db_url)

        print("[1/3] Applying migration upgrade head from clean temporary database...")
        command.upgrade(cfg, "head")

        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = sorted(inspector.get_table_names())
        print(f"       Tables created: {tables}")
        expected = ["alembic_version", "departments", "employees", "permissions", "refresh_tokens", "role_permissions", "roles", "user_roles", "users"]
        assert all(t in tables for t in expected), f"Missing tables! Found: {tables}"

        print("[2/3] Performing downgrade to base...")
        command.downgrade(cfg, "base")
        inspector_down = inspect(engine)
        tables_down = inspector_down.get_table_names()
        print(f"       Tables after downgrade: {tables_down}")
        assert "users" not in tables_down and "employees" not in tables_down

        print("[3/3] Re-applying migration upgrade to head...")
        command.upgrade(cfg, "head")
        inspector_reup = inspect(engine)
        tables_reup = sorted(inspector_reup.get_table_names())
        print(f"       Tables after re-upgrade: {tables_reup}")
        assert all(t in tables_reup for t in expected)

        engine.dispose()
        print("Independent Migration Lifecycle Verification: SUCCESS")

if __name__ == "__main__":
    audit_migration_lifecycle()
