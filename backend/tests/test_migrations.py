from alembic import command
from sqlalchemy import inspect
from app.database.session import create_db_engine


def test_migration_table_creation(alembic_cfg, test_db_url):
    """Test that all tables are created through Alembic migrations and not create_all."""
    # Apply migration to head
    command.upgrade(alembic_cfg, "head")

    engine = create_db_engine(database_url=test_db_url)
    inspector = inspect(engine)
    table_names = inspector.get_table_names()

    expected_tables = {
        "departments",
        "employees",
        "permissions",
        "role_permissions",
        "roles",
        "user_roles",
        "users",
        "refresh_tokens",
        "leave_types",
        "leave_balances",
        "leave_requests",
        "leave_transactions",
        "attendance_records",
        "company_holidays",
        "resignation_requests",
        "hr_policies",
        "hr_audit_logs",
        "email_templates",
        "email_drafts",
        "notifications",
        "alembic_version",
    }
    assert expected_tables.issubset(set(table_names)), (
        f"Missing expected tables. Present: {table_names}"
    )

    # Verify no redundant primary key indexes exist
    user_indexes = [idx["name"] for idx in inspector.get_indexes("users")]
    assert "ix_users_id" not in user_indexes, "Primary key 'id' must not have a redundant index"
    assert "ix_users_email" in user_indexes, "Business identifier 'email' must have a unique index"
    engine.dispose()


def test_migration_downgrade_and_upgrade(alembic_cfg, test_db_url):
    """Test that migrations can be downgraded to base and re-applied cleanly."""
    command.upgrade(alembic_cfg, "head")

    # Downgrade back to base
    command.downgrade(alembic_cfg, "base")
    engine = create_db_engine(database_url=test_db_url)
    inspector = inspect(engine)
    tables_after_downgrade = inspector.get_table_names()
    assert "users" not in tables_after_downgrade
    assert "employees" not in tables_after_downgrade

    # Upgrade back to head
    command.upgrade(alembic_cfg, "head")
    inspector_reup = inspect(engine)
    tables_after_reup = inspector_reup.get_table_names()
    assert "users" in tables_after_reup
    assert "employees" in tables_after_reup
    engine.dispose()
