# Enterprise AI Operations Copilot

A production-ready enterprise operations management and AI copilot platform built with FastAPI, SQLAlchemy 2.0, Pydantic, and Argon2id/JWT security.

---

## Architecture Overview

```
Enterprise-AI-Operations-Copilot/
├── backend/
│   ├── alembic.ini                   # Canonical Alembic configuration
│   ├── migrations/                   # Database version migrations
│   ├── tests/                        # Automated pytest suite (46 tests)
│   └── app/
│       ├── core/                     # Configuration, Argon2id security & RBAC seed
│       ├── database/                 # SQLAlchemy 2.0 Engine & session lifecycle
│       ├── models/                   # ORM models (User, Role, Permission, Employee, RefreshToken)
│       ├── schemas/                  # Pydantic validation schemas
│       ├── repositories/             # Data access abstractions (CRUD & rollback)
│       ├── services/                 # Business logic orchestration (Auth, User, Role)
│       ├── api/v1/                   # FastAPI routes (/api/v1/auth)
│       └── main.py                   # Application entrypoint
├── docs/                             # Engineering architecture documentation
│   ├── database_design.md            # Database foundation design & schemas
│   ├── database_relationships.md     # Entity relationships & eager loading patterns
│   ├── authentication_and_security.md# Phase 2 Auth & RBAC specifications
│   ├── employee_management.md        # Phase 3 Employee & Department specifications
│   └── hr_operations.md              # Phase 4 Enterprise HR Operations specifications
├── scripts/
│   └── bootstrap_admin.py            # Initial super admin bootstrap utility
├── .env.example                      # Configuration template
└── .gitignore                        # Git exclusion rules
```

---

## Getting Started

### 1. Prerequisites
- Python 3.12+
- Virtual environment (`.venv`)

### 2. Environment Configuration
Copy the template and adjust secrets:
```bash
cp .env.example .env
```

### 3. Database Migrations
Run all Alembic migrations to initialize or upgrade the database:
```bash
# From workspace root
.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head

# Verify zero schema drift
.venv/Scripts/python.exe -m alembic -c backend/alembic.ini check
```

### 4. Bootstrap Super Administrator
Bootstrap the initial administrator account without hardcoding credentials:
```bash
.venv/Scripts/python.exe scripts/bootstrap_admin.py --email admin@enterprise.com --password "SecureAdmin@2026"
```

### 5. Start the Development Server
```bash
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- API Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
- Health Check: [http://localhost:8000/health](http://localhost:8000/health)

---

## Core API Endpoints

### 1. Authentication & RBAC (`/api/v1/auth`)
| Method | Endpoint | Description | Access |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Register new user account (defaults to `EMPLOYEE`) | Public |
| `POST` | `/api/v1/auth/login` | Authenticate credentials and receive JWT access/refresh tokens | Public (Rate-limited) |
| `POST` | `/api/v1/auth/refresh` | Rotate refresh token with atomic race-condition protection | Public (with valid refresh token) |
| `POST` | `/api/v1/auth/logout` | Revoke active refresh token session | Public / Authenticated |
| `GET` | `/api/v1/auth/me` | Retrieve authenticated user profile, roles, and permissions | Authenticated (`Bearer <token>`) |

### 2. Department Management (`/api/v1/departments`)
| Method | Endpoint | Description | Access |
|---|---|---|---|
| `POST` | `/api/v1/departments/` | Create a new department with unique code and name | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/departments/` | List departments with pagination and active status filter | Authenticated |
| `GET` | `/api/v1/departments/{id}` | View department details | Authenticated |
| `PUT` | `/api/v1/departments/{id}` | Update department attributes | `HR_ADMIN`, `SUPER_ADMIN` |
| `PATCH` | `/api/v1/departments/{id}/status` | Activate/deactivate department (prevents unsafe deactivation if active employees remain) | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/departments/{id}/employees` | View employees assigned to department (scoped to role) | Authenticated |

### 3. Employee Management (`/api/v1/employees`)
| Method | Endpoint | Description | Access |
|---|---|---|---|
| `POST` | `/api/v1/employees/` | Onboard employee (validates 1:1 user link, unique code, department & manager) | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/employees/` | List employees with search (code, name, email) and filters (status, department, title) | Authenticated (Row-level scoped) |
| `GET` | `/api/v1/employees/me` | View authenticated caller's own employee profile | Authenticated |
| `GET` | `/api/v1/employees/{id}` | View employee profile by ID (enforces row-level isolation & IDOR prevention) | Authenticated (Row-level scoped) |
| `PUT` | `/api/v1/employees/{id}` | Update employee profile (employees restricted to personal contact details) | Authenticated (Scoped) |
| `PATCH` | `/api/v1/employees/{id}/status` | Soft deactivation (preserves historical records and relations) | `HR_ADMIN`, `SUPER_ADMIN` |

### 4. HR Operations Management (`/api/v1/hr`)
| Method | Endpoint | Description | Access |
|---|---|---|---|
| `POST` | `/api/v1/hr/leave-types` | Create configurable leave type (CL, SL, EL, etc.) | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/hr/leave-types` | List configured active leave types | Authenticated |
| `POST` | `/api/v1/hr/leave-balances/allocate` | Allocate leave quota & record initial ledger transaction | `HR_ADMIN`, `SUPER_ADMIN` |
| `POST` | `/api/v1/hr/leave-balances/{id}/adjust` | Manually adjust leave balance (+/-) with transaction audit | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/hr/leave-balances/my-balances` | Retrieve authenticated caller's leave balances | Authenticated |
| `POST` | `/api/v1/hr/leave-requests` | Apply for leave (enforces balance, date order & overlapping checks) | Authenticated |
| `GET` | `/api/v1/hr/leave-requests` | List leave requests (scoped to caller, subordinates, or all) | Authenticated (Scoped) |
| `PATCH` | `/api/v1/hr/leave-requests/{id}/action` | Action leave (APPROVE/REJECT by manager, CANCEL by employee) | Scoped (Manager/HR/Self) |
| `POST` | `/api/v1/hr/attendance/check-in` | Daily check-in (enforces single check-in per calendar date) | Authenticated |
| `POST` | `/api/v1/hr/attendance/check-out` | Daily check-out (computes decimal work hours & early departure) | Authenticated |
| `GET` | `/api/v1/hr/attendance` | Query attendance records with date and status filters | Authenticated (Scoped) |
| `POST` | `/api/v1/hr/holidays` | Schedule holiday for company or department | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/hr/holidays` | List company and department holidays for year | Authenticated |
| `POST` | `/api/v1/hr/resignations/submit` | Submit resignation (preserves active employee status) | Authenticated |
| `PATCH` | `/api/v1/hr/resignations/{id}/review` | Review resignation (Manager `UNDER_REVIEW`, HR `APPROVED`/`COMPLETED`) | Scoped (Manager/HR/Self) |
| `POST` | `/api/v1/hr/policies` | Create structured organizational HR policy | `HR_ADMIN`, `SUPER_ADMIN` |
| `GET` | `/api/v1/hr/policies` | List HR policies (active policies visible to employees) | Authenticated |

---

## Testing

Execute the comprehensive automated test suite (111 unit, integration, and security tests):
```bash
.venv/Scripts/python.exe -m pytest backend/tests -v
```
