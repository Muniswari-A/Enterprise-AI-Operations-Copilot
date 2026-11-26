# Database Relationships: Enterprise AI Operations Copilot

## 1. Entity-Relationship Architecture

The Enterprise AI Operations Copilot data model balances access control (RBAC), user authentication, and organizational hierarchy.

```mermaid
erDiagram
    users ||--o{ user_roles : "has"
    roles ||--o{ user_roles : "assigned to"
    roles ||--o{ role_permissions : "grants"
    permissions ||--o{ role_permissions : "granted to"
    users ||--o| employees : "identifies"
    departments ||--o{ employees : "employs"
    employees ||--o{ employees : "manages"

    users {
        int id PK
        string email UK
        string hashed_password
        boolean is_active
        boolean is_verified
        datetime created_at
        datetime updated_at
    }

    roles {
        int id PK
        string name UK
        string description
    }

    permissions {
        int id PK
        string name UK
        string description
    }

    departments {
        int id PK
        string name UK
        string description
        boolean is_active
    }

    employees {
        int id PK
        string employee_code UK
        int user_id FK,UK
        string full_name
        string phone
        int department_id FK
        string designation
        int reporting_manager_id FK
        date joining_date
        string employment_status
        datetime created_at
        datetime updated_at
    }

    user_roles {
        int user_id PK,FK
        int role_id PK,FK
    }

    role_permissions {
        int role_id PK,FK
        int permission_id PK,FK
    }
```

---

## 2. Detailed Relationship Specifications

### 2.1 User to Role (Many-to-Many)
- **Business Rule**: A user may have multiple roles (e.g., `PlatformAdmin` and `SecOpsSpecialist`), and a role can be assigned to multiple users.
- **Junction Table**: `user_roles` (`user_id`, `role_id`).
- **ORM Implementation**:
  ```python
  # User model
  roles: Mapped[List["Role"]] = relationship(
      "Role",
      secondary="user_roles",
      back_populates="users"
  )

  # Role model
  users: Mapped[List["User"]] = relationship(
      "User",
      secondary="user_roles",
      back_populates="roles"
  )
  ```
- **Integrity**: Deleting either a User or a Role cascades to remove their entry from `user_roles` without deleting the associated entity on the other side.

### 2.2 Role to Permission (Many-to-Many)
- **Business Rule**: A role aggregates granular permissions (e.g., `ai:workflow:trigger`, `ops:pod:restart`), and a permission can be shared across multiple roles.
- **Junction Table**: `role_permissions` (`role_id`, `permission_id`).
- **ORM Implementation**:
  ```python
  # Role model
  permissions: Mapped[List["Permission"]] = relationship(
      "Permission",
      secondary="role_permissions",
      back_populates="roles"
  )

  # Permission model
  roles: Mapped[List["Role"]] = relationship(
      "Role",
      secondary="role_permissions",
      back_populates="permissions"
  )
  ```

### 2.3 User to Employee (One-to-One)
- **Business Rule**: Every enterprise employee corresponds to exactly one user login identity. A user account represents the credentials, while the employee profile represents enterprise metadata (designation, department, code, manager).
- **Foreign Key**: `employees.user_id` -> `users.id` with `UNIQUE` and `ondelete="CASCADE"`.
- **ORM Implementation**:
  ```python
  # User model
  employee: Mapped[Optional["Employee"]] = relationship(
      "Employee",
      back_populates="user",
      uselist=False,
      cascade="all, delete-orphan"
  )

  # Employee model
  user: Mapped["User"] = relationship("User", back_populates="employee")
  ```

### 2.4 Department to Employee (One-to-Many)
- **Business Rule**: A department consists of multiple employees. An employee belongs to at most one department at any time.
- **Foreign Key**: `employees.department_id` -> `departments.id` with `ondelete="SET NULL"`.
- **ORM Implementation**:
  ```python
  # Department model
  employees: Mapped[List["Employee"]] = relationship(
      "Employee",
      back_populates="department"
  )

  # Employee model
  department: Mapped[Optional["Department"]] = relationship(
      "Department",
      back_populates="employees"
  )
  ```
- **Integrity**: If a department is decommissioned or renamed, employees are retained with `department_id = NULL`.

### 2.5 Employee Reporting Hierarchy (Self-Referential One-to-Many)
- **Business Rule**: An employee may report to another employee (their reporting manager). A manager can supervise multiple subordinates. Top-level leadership (e.g., CEO, VP) have `reporting_manager_id = NULL`.
- **Foreign Key**: `employees.reporting_manager_id` -> `employees.id` with `ondelete="SET NULL"`.
- **ORM Implementation**:
  ```python
  reporting_manager: Mapped[Optional["Employee"]] = relationship(
      "Employee",
      remote_side=[id],
      back_populates="subordinates"
  )
  subordinates: Mapped[List["Employee"]] = relationship(
      "Employee",
      back_populates="reporting_manager"
  )
  ```

---

## 3. Querying Patterns with SQLAlchemy 2.0

### Eager Loading Relationships
To prevent N+1 query performance degradation in enterprise workloads, use `selectinload` or `joinedload`:

```python
from sqlalchemy import select
from sqlalchemy.orm import selectinload

# Fetch user with their roles and nested permissions in optimized queries
stmt = (
    select(User)
    .where(User.email == "operator@enterprise.com")
    .options(
        selectinload(User.roles).selectinload(Role.permissions),
        selectinload(User.employee).selectinload(Employee.department)
    )
)
user = db.scalar(stmt)
```

### Navigating the Reporting Tree
```python
# Fetch an employee along with their direct reports and department
stmt = (
    select(Employee)
    .where(Employee.employee_code == "EMP-001")
    .options(
        selectinload(Employee.subordinates),
        selectinload(Employee.department)
    )
)
manager = db.scalar(stmt)
for direct_report in manager.subordinates:
    print(direct_report.full_name, direct_report.designation)
```
