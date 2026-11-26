# Database Design: Enterprise AI Operations Copilot

## 1. Executive Summary & Design Philosophy

The database foundation for the **Enterprise AI Operations Copilot** is designed following enterprise software architecture best practices:
- **Separation of Concerns**: Complete isolation between data persistence (`models`), transfer/validation contracts (`schemas`), data access abstractions (`repositories`), and business workflow logic (`services`).
- **SQLAlchemy 2.0+ Native Architecture**: Uses modern type-annotated declarations (`Mapped`, `mapped_column`, `relationship`, `DeclarativeBase`) providing strict type safety, autocomplete, and robust static analysis.
- **Dialect Agility (SQLite Dev -> PostgreSQL Prod)**: Default zero-friction SQLite configuration for local development and CI testing, architected with full compatibility for high-concurrency PostgreSQL in production environments.
- **Strict Data Integrity**: Explicit foreign key constraints, cascade rules, indexing on search and join columns, and foreign key pragma enforcement for SQLite.
- **Versioned Schema Migrations**: Managed exclusively via Alembic revisions with batch-mode DDL support, guaranteeing repeatable, deterministic database evolution.

---

## 2. Architectural Layers

The backend database layer is structured as follows:

```
backend/
├── alembic.ini                    # Alembic configuration for migrations
├── migrations/                    # Migration scripts and environment
│   ├── env.py                     # Dynamic database URL injection & batch DDL
│   ├── script.py.mako             # Revision template
│   └── versions/                  # Individual timestamped/hashed revisions
└── app/
    ├── core/
    │   └── config.py              # Pydantic Settings (DATABASE_URL, SQL_ECHO, etc.)
    ├── database/
    │   ├── base.py                # Base DeclarativeBase and TimestampMixin
    │   └── session.py             # Engine factory, sessionmaker, get_db dependency
    ├── models/                    # SQLAlchemy ORM models
    │   ├── associations.py        # user_roles and role_permissions junction tables
    │   ├── user.py                # User model
    │   ├── role.py                # Role model
    │   ├── permission.py          # Permission model
    │   ├── department.py          # Department model
    │   └── employee.py            # Employee model
    ├── schemas/                   # Pydantic validation schemas
    ├── repositories/              # Generic & entity-specific data access repositories
    └── services/                  # Business orchestration services
```

---

## 3. Database Connection & Session Management

### 3.1 Configuration (`app/core/config.py`)
Database settings are parsed via `pydantic-settings` from environment variables or a `.env` file:
- `DATABASE_URL`: Defaults to `sqlite:///./enterprise_ops.db`. Can be overridden with any standard PostgreSQL connection string (e.g. `postgresql+psycopg://user:pass@host:5432/dbname`).
- `SQL_ECHO`: Controls engine query logging for local debugging.

### 3.2 Engine & Foreign Key Constraints (`app/database/session.py`)
- **SQLite Foreign Keys**: SQLite disables foreign keys by default. We attach a SQLAlchemy event listener on `Engine` connect events:
  ```python
  @event.listens_for(Engine, "connect")
  def set_sqlite_pragma(dbapi_connection, connection_record):
      if isinstance(dbapi_connection, sqlite3.Connection):
          cursor = dbapi_connection.cursor()
          cursor.execute("PRAGMA foreign_keys=ON")
          cursor.close()
  ```
- **PostgreSQL Connection Pooling**: When connected to PostgreSQL, the engine enables `pool_pre_ping=True`, `pool_size=10`, and `max_overflow=20` to prevent stale socket connections and manage pool exhaustion.

### 3.3 Session Dependency (`get_db`)
FastAPI routes and application services inject database sessions using the standard dependency pattern:
```python
def get_db() -> Generator[Session, None, None]:
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

---

## 4. Tables and Schema Specifications

### 4.1 `users`
Represents core authentication and identity records.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Unique user identifier |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, `INDEX` | User's business email |
| `hashed_password` | `VARCHAR(255)` | `NOT NULL` | One-way password hash (Bcrypt/Argon2) |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT True` | Account active flag |
| `is_verified` | `BOOLEAN` | `NOT NULL`, `DEFAULT False` | Email verification flag |
| `created_at` | `DATETIME(tz=True)`| `NOT NULL`, `server_default=now()` | UTC creation timestamp |
| `updated_at` | `DATETIME(tz=True)`| `NOT NULL`, `server_default=now()`, `onupdate=now()` | UTC update timestamp |

### 4.2 `roles`
Role-Based Access Control (RBAC) definitions.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Unique role identifier |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, `INDEX` | System role name (e.g., `Admin`, `SecOps`) |
| `description` | `VARCHAR(255)` | `NULLABLE` | Human-readable role description |

### 4.3 `permissions`
Granular privilege entries assigned to roles.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Unique permission identifier |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, `INDEX` | Privilege code (e.g., `ai:agent:invoke`) |
| `description` | `VARCHAR(255)` | `NULLABLE` | Scope and capability description |

### 4.4 `departments`
Organizational units within the enterprise.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Unique department identifier |
| `name` | `VARCHAR(150)` | `NOT NULL`, `UNIQUE`, `INDEX` | Department name (e.g., `AI Operations`) |
| `description` | `VARCHAR(255)` | `NULLABLE` | Function of the department |
| `is_active` | `BOOLEAN` | `NOT NULL`, `DEFAULT True` | Department operational status |

### 4.5 `employees`
Enterprise personnel profiles tied to identity, organizational hierarchy, and reporting.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY` | Unique employee identifier |
| `employee_code` | `VARCHAR(50)` | `NOT NULL`, `UNIQUE`, `INDEX` | Official employee code (e.g., `EMP-1001`) |
| `user_id` | `INTEGER` | `NOT NULL`, `UNIQUE`, `INDEX`, `FK -> users.id (CASCADE)` | 1:1 link to User identity |
| `full_name` | `VARCHAR(150)` | `NOT NULL`, `INDEX` | Full legal name |
| `phone` | `VARCHAR(50)` | `NULLABLE` | Contact telephone number |
| `department_id`| `INTEGER` | `NULLABLE`, `INDEX`, `FK -> departments.id (SET NULL)` | Assigned department |
| `designation` | `VARCHAR(100)` | `NULLABLE` | Job title or designation |
| `reporting_manager_id` | `INTEGER` | `NULLABLE`, `INDEX`, `FK -> employees.id (SET NULL)` | Self-referential reporting manager |
| `joining_date` | `DATE` | `NULLABLE` | Date joined organization |
| `employment_status` | `VARCHAR(50)` | `NOT NULL`, `DEFAULT 'ACTIVE'` | Status (`ACTIVE`, `LEAVE`, `TERMINATED`) |
| `created_at` | `DATETIME(tz=True)`| `NOT NULL`, `server_default=now()` | UTC creation timestamp |
| `updated_at` | `DATETIME(tz=True)`| `NOT NULL`, `server_default=now()`, `onupdate=now()` | UTC update timestamp |

### 4.6 Association Tables (Junction Tables)

#### `user_roles`
Many-to-many relationship linking `users` and `roles`.
- `user_id`: `INTEGER`, `PRIMARY KEY`, `FK -> users.id (CASCADE)`
- `role_id`: `INTEGER`, `PRIMARY KEY`, `FK -> roles.id (CASCADE)`

#### `role_permissions`
Many-to-many relationship linking `roles` and `permissions`.
- `role_id`: `INTEGER`, `PRIMARY KEY`, `FK -> roles.id (CASCADE)`
- `permission_id`: `INTEGER`, `PRIMARY KEY`, `FK -> permissions.id (CASCADE)`

---

## 5. Constraint & Referential Integrity Decisions

1. **User Deletion Cascades to Employee and Roles**:
   - When a user record is removed, its `employee` profile and `user_roles` entries are deleted (`ON DELETE CASCADE`), ensuring no orphaned user references remain.
2. **Department Deletion Preserves Employees**:
   - Deleting a department sets `employees.department_id` to `NULL` (`ON DELETE SET NULL`), preventing catastrophic accidental loss of employee records upon organizational restructuring.
3. **Manager Deletion Preserves Direct Reports**:
   - If a manager's employee record is removed, `employees.reporting_manager_id` is updated to `NULL` (`ON DELETE SET NULL`), leaving the direct reports intact.
4. **Timezone Awareness**:
   - `created_at` and `updated_at` utilize `DateTime(timezone=True)` with server defaults `func.now()`. SQLite stores ISO UTC strings, while PostgreSQL maps directly to `TIMESTAMP WITH TIME ZONE`.

---

## 6. Migration Management Strategy

- **Canonical Configuration**: `backend/alembic.ini` is the single source of truth for migration scripts, version locations, and logging configuration. All migration commands should target this configuration.
- **Alembic in Batch Mode (`render_as_batch=True`)**: SQLite lacks support for many direct `ALTER TABLE` operations (such as dropping columns or adding constraints). Enabling batch mode ensures Alembic recreates tables safely in SQLite while generating standard DDL for PostgreSQL.
- **Production Migration Execution**:
  ```bash
  # Upgrade database to latest revision (from backend directory)
  cd backend && alembic upgrade head

  # Or from root workspace
  alembic -c backend/alembic.ini upgrade head

  # Check current revision status
  alembic -c backend/alembic.ini current

  # Revert migration if rollback is needed
  alembic -c backend/alembic.ini downgrade -1
  ```

---

## 7. PostgreSQL Compatibility Status

- **Architectural Readiness**: Models utilize portable SQLAlchemy column types (`DateTime(timezone=True)`, `String(length)`, `Boolean`, `Integer`), standard ANSI-SQL constraints (`UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY` with `ON DELETE`), and production-grade connection pool configurations (`pool_pre_ping=True`, `pool_size=10`, `max_overflow=20`).
- **Phase 1 Validation Scope**: Fully automated and validated on SQLite with `PRAGMA foreign_keys=ON`. Runtime validation against a live PostgreSQL cluster is scheduled for deployment staging in subsequent phases.
