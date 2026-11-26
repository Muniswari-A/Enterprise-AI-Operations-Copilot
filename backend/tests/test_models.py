from datetime import date
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.user import User
from app.models.role import Role
from app.models.permission import Permission
from app.models.department import Department
from app.models.employee import Employee


def test_user_creation(db_session):
    """Test creating a valid user with timestamps and default flags."""
    user = User(
        email="operator@enterprise.com",
        hashed_password="hashed_secure_pass_123",
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.id is not None
    assert user.email == "operator@enterprise.com"
    assert user.is_active is True
    assert user.is_verified is True
    assert user.created_at is not None
    assert user.updated_at is not None


def test_duplicate_email_prevention(db_session):
    """Test that creating a user with a duplicate email raises IntegrityError."""
    user1 = User(
        email="unique@enterprise.com",
        hashed_password="hash_password_1",
    )
    db_session.add(user1)
    db_session.commit()

    user2 = User(
        email="unique@enterprise.com",
        hashed_password="hash_password_2",
    )
    db_session.add(user2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_role_and_permission_creation(db_session):
    """Test creating roles and permissions independently."""
    perm = Permission(
        name="ai:models:execute",
        description="Permission to invoke LLM agents",
    )
    role = Role(
        name="Operations Engineer",
        description="Responsible for infrastructure and model execution",
    )
    db_session.add_all([perm, role])
    db_session.commit()
    db_session.refresh(perm)
    db_session.refresh(role)

    assert perm.id is not None
    assert perm.name == "ai:models:execute"
    assert role.id is not None
    assert role.name == "Operations Engineer"


def test_role_permission_relationship(db_session):
    """Test many-to-many relationship between Role and Permission."""
    perm1 = Permission(name="metrics:read", description="Read metrics")
    perm2 = Permission(name="metrics:write", description="Write metrics")
    role = Role(name="Observability Admin", description="Manages monitoring")

    role.permissions.extend([perm1, perm2])
    db_session.add(role)
    db_session.commit()
    db_session.refresh(role)

    assert len(role.permissions) == 2
    assert {p.name for p in role.permissions} == {"metrics:read", "metrics:write"}
    assert role in perm1.roles
    assert role in perm2.roles


def test_user_role_relationship(db_session):
    """Test many-to-many relationship between User and Role."""
    user = User(email="admin@enterprise.com", hashed_password="hashed_pass")
    role_admin = Role(name="System Administrator")
    role_ops = Role(name="SecOps Specialist")

    user.roles.extend([role_admin, role_ops])
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert len(user.roles) == 2
    assert {r.name for r in user.roles} == {"System Administrator", "SecOps Specialist"}
    assert user in role_admin.users


def test_department_creation(db_session):
    """Test creating a department."""
    dept = Department(
        name="AI Operations",
        description="Core AI & Copilot Infrastructure Team",
        is_active=True,
    )
    db_session.add(dept)
    db_session.commit()
    db_session.refresh(dept)

    assert dept.id is not None
    assert dept.name == "AI Operations"
    assert dept.is_active is True


def test_employee_creation_and_relationships(db_session):
    """Test creating an employee linked to a user, department, and manager."""
    # Create Manager User & Department
    mgr_user = User(email="manager@enterprise.com", hashed_password="hashed_pwd_mgr")
    dept = Department(name="Platform Engineering")
    db_session.add_all([mgr_user, dept])
    db_session.commit()

    manager = Employee(
        employee_code="EMP-001",
        user_id=mgr_user.id,
        full_name="Alex Vance",
        phone="+1234567890",
        department_id=dept.id,
        designation="Engineering Director",
        joining_date=date(2023, 1, 15),
        employment_status="ACTIVE",
    )
    db_session.add(manager)
    db_session.commit()
    db_session.refresh(manager)

    assert manager.id is not None
    assert manager.employee_code == "EMP-001"
    assert manager.department.name == "Platform Engineering"
    assert manager.user.email == "manager@enterprise.com"

    # Create Subordinate
    sub_user = User(email="engineer@enterprise.com", hashed_password="hashed_pwd_sub")
    db_session.add(sub_user)
    db_session.commit()

    subordinate = Employee(
        employee_code="EMP-002",
        user_id=sub_user.id,
        full_name="Gordon Freeman",
        department_id=dept.id,
        designation="AI Research Engineer",
        reporting_manager_id=manager.id,
        joining_date=date(2024, 3, 1),
    )
    db_session.add(subordinate)
    db_session.commit()
    db_session.refresh(subordinate)
    db_session.refresh(manager)

    # Verify self-referential reporting hierarchy
    assert subordinate.reporting_manager.id == manager.id
    assert subordinate.reporting_manager.full_name == "Alex Vance"
    assert len(manager.subordinates) == 1
    assert manager.subordinates[0].employee_code == "EMP-002"


def test_duplicate_employee_code_prevention(db_session):
    """Test that duplicate employee_code raises IntegrityError."""
    u1 = User(email="emp1@enterprise.com", hashed_password="hash1")
    u2 = User(email="emp2@enterprise.com", hashed_password="hash2")
    db_session.add_all([u1, u2])
    db_session.commit()

    e1 = Employee(
        employee_code="EMP-DUP-01",
        user_id=u1.id,
        full_name="First Employee",
    )
    db_session.add(e1)
    db_session.commit()

    e2 = Employee(
        employee_code="EMP-DUP-01",
        user_id=u2.id,
        full_name="Second Employee",
    )
    db_session.add(e2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_constraint_invalid_user_id(db_session):
    """Test that referencing a non-existent user_id fails foreign key constraint."""
    invalid_employee = Employee(
        employee_code="EMP-INVALID-USER",
        user_id=999999,  # Non-existent user
        full_name="Ghost Employee",
    )
    db_session.add(invalid_employee)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_constraint_invalid_department_id(db_session):
    """Test that referencing a non-existent department_id fails foreign key constraint."""
    user = User(email="dept_fk_test@enterprise.com", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    invalid_employee = Employee(
        employee_code="EMP-INVALID-DEPT",
        user_id=user.id,
        full_name="No Department Employee",
        department_id=999999,  # Non-existent department
    )
    db_session.add(invalid_employee)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_foreign_key_constraint_invalid_reporting_manager_id(db_session):
    """Test that referencing a non-existent reporting_manager_id fails foreign key constraint."""
    user = User(email="manager_fk_test@enterprise.com", hashed_password="pwd")
    db_session.add(user)
    db_session.commit()

    invalid_employee = Employee(
        employee_code="EMP-INVALID-MGR",
        user_id=user.id,
        full_name="Orphan Subordinate",
        reporting_manager_id=999999,  # Non-existent manager
    )
    db_session.add(invalid_employee)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_repository_rollback_on_integrity_error(db_session):
    """Test that BaseRepository catches IntegrityError, performs rollback, and does not poison session."""
    from app.repositories.user_repository import user_repository

    user_data = {"email": "repo_rollback@enterprise.com", "hashed_password": "pwd"}
    user_repository.create(db_session, obj_in=user_data)

    # Attempting duplicate create via repository must raise IntegrityError and rollback cleanly
    with pytest.raises(IntegrityError):
        user_repository.create(db_session, obj_in=user_data)

    # Session must remain fully functional and usable for subsequent queries without PendingRollbackError
    fetched = user_repository.get_by_email(db_session, "repo_rollback@enterprise.com")
    assert fetched is not None
    assert fetched.email == "repo_rollback@enterprise.com"
