# Employee & Department Management Documentation

## 1. Overview

The Employee and Department Management module (Phase 3) provides secure, production-grade organizational structure management and employee profile operations for the **Enterprise AI Operations Copilot**.

This subsystem enforces strict Role-Based Access Control (RBAC), row-level data isolation, and Insecure Direct Object Reference (IDOR) prevention across all organizational workflows.

---

## 2. Architecture & Data Models

### 2.1 Database Schema Extensions

#### Department (`departments`)
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | `INTEGER` | Primary Key |
| `name` | `VARCHAR(150)` | Unique, Indexed, Not Null |
| `code` | `VARCHAR(50)` | Unique, Indexed, Department business code (e.g., `ENG`, `HR`, `FIN`) |
| `description` | `VARCHAR(255)` | Optional descriptive text |
| `head_id` | `INTEGER` | Foreign Key to `employees.id` (`ON DELETE SET NULL`) |
| `is_active` | `BOOLEAN` | Active status flag (default `TRUE`) |
| `created_at` | `DATETIME(TZ)` | Server default timestamp |
| `updated_at` | `DATETIME(TZ)` | Automatic update timestamp |

#### Employee (`employees`)
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | `INTEGER` | Primary Key |
| `employee_code` | `VARCHAR(50)` | Unique, Indexed, Business identifier (e.g. `EMP-1001`) |
| `user_id` | `INTEGER` | Unique, Foreign Key to `users.id` (`ON DELETE CASCADE`, 1:1 relationship) |
| `first_name` | `VARCHAR(100)` | Given name |
| `last_name` | `VARCHAR(100)` | Family name |
| `full_name` | `VARCHAR(150)` | Indexed, Composite or business name |
| `work_email` | `VARCHAR(255)` | Indexed, Official enterprise communication email |
| `phone` | `VARCHAR(50)` | Contact phone number |
| `department_id` | `INTEGER` | Foreign Key to `departments.id` (`ON DELETE SET NULL`) |
| `designation` | `VARCHAR(100)` | Job title (e.g., "Principal AI Architect") |
| `reporting_manager_id` | `INTEGER` | Foreign Key to `employees.id` (`ON DELETE SET NULL`, self-referential hierarchy) |
| `employment_type` | `VARCHAR(50)` | `FULL_TIME`, `PART_TIME`, `CONTRACT`, `INTERN` |
| `joining_date` | `DATE` | Official date of joining |
| `employment_status` | `VARCHAR(50)` | `ACTIVE`, `INACTIVE`, `SUSPENDED`, `ON_LEAVE` |
| `created_at` | `DATETIME(TZ)` | Server default timestamp |
| `updated_at` | `DATETIME(TZ)` | Automatic update timestamp |

---

## 3. RBAC Matrix & Row-Level Authorization

All operations derive caller identity securely from the validated JWT token in `deps.py`. Front-end supplied user IDs are never trusted for identity derivation.

| Role | Department Operations | Employee Operations | Scope / Constraints |
|---|---|---|---|
| **SUPER_ADMIN** | Full (CRUD, Deactivate) | Full (CRUD, Deactivate) | Global visibility across all records |
| **HR_ADMIN** | Full (CRUD, Deactivate) | Full (CRUD, Deactivate) | Global visibility across all records |
| **MANAGER** | Read (`GET /departments/`) | Read (`GET /employees/{id}`) | Scoped strictly to self and direct/indirect subordinates. Cannot modify HR fields. |
| **EMPLOYEE** | Read (`GET /departments/`) | Read (`GET /employees/me`, `GET /employees/{id}`) | Scoped strictly to own employee record. Can only update personal contact details (`phone`, `first_name`, `last_name`). |
| **FINANCE** | Read (`GET /departments/`) | Read (`GET /employees/`) | Operational read access for expense and payroll integration |
| **IT_SUPPORT** | Read (`GET /departments/`) | Read (`GET /employees/`) | Operational read access for hardware/software ticket resolution |

### Row-Level Security & Field-Level Sanitization Rules:
1. **IDOR Prevention:** A standard employee presenting a valid JWT who attempts to fetch `GET /api/v1/employees/{other_id}` receives `HTTP 403 Forbidden` (`"Access denied: Cannot access other employee profiles."`).
2. **Manager Hierarchy Scoping:** A manager who queries an employee profile outside their reporting tree receives `HTTP 403 Forbidden` (`"Access denied: Manager can only access subordinate employee profiles."`).
3. **Finance Field Sanitization:** Finance roles have operational read access to payroll/accounting fields, but personal phone numbers are strictly redacted (`phone: null`) across all individual and list views.
4. **IT Support Field Sanitization:** IT Support roles have operational read access to equipment/contact fields, but contractual and tenure attributes are strictly redacted (`joining_date: null`, `employment_type: null`) across all individual and list views.
5. **Circular Reporting Prevention:** The service layer detects and rejects direct and multi-level reporting cycles (e.g. self-reporting, A -> B -> A, or A -> B -> C -> A) with `HTTP 400 Bad Request`.
6. **Departmental Data Isolation:** Normal employees cannot query employee rosters of other departments (`HTTP 403 Forbidden`).
7. **Inactive Department Protection:** Details and rosters of inactive/dissolved departments are restricted to HR Administrators and Super Administrators (`HTTP 403 Forbidden`).
8. **Restricted Field Protection:** An employee attempting to modify `department_id`, `designation`, `reporting_manager_id`, `employment_status`, or `employment_type` receives `HTTP 403 Forbidden`.
9. **Safe Department Deactivation:** Deactivating a department with active assigned employees is strictly prohibited (`HTTP 400 Bad Request`) until all employees are reassigned or transitioned.
10. **Soft Deactivation:** Employee deactivation updates `employment_status = "INACTIVE"`. Historical records, audit trails, and reporting relations are preserved without hard-deleting database rows.
11. **Dual-Layer RBAC Enforcement:** Authorization checks are enforced at both the FastAPI dependency layer and independently within the Service layer methods for defense-in-depth.

---

## 4. API Endpoint Specifications

### 4.1 Department Endpoints

#### `POST /api/v1/departments/`
- **Access:** `HR_ADMIN`, `SUPER_ADMIN`
- **Request Example:**
```json
{
  "name": "Artificial Intelligence Research",
  "code": "AI-RES",
  "description": "Core LLM, RAG and Agent research group",
  "head_id": 1,
  "is_active": true
}
```
- **Response Example (`201 Created`):**
```json
{
  "id": 4,
  "name": "Artificial Intelligence Research",
  "code": "AI-RES",
  "description": "Core LLM, RAG and Agent research group",
  "head_id": 1,
  "is_active": true,
  "created_at": "2026-11-17T13:20:00Z",
  "updated_at": "2026-11-17T13:20:00Z"
}
```

#### `GET /api/v1/departments/`
- **Access:** Authenticated users (`get_current_active_user`)
- **Query Parameters:** `skip=0`, `limit=100`, `is_active=true`
- **Response:** List of department objects.

#### `GET /api/v1/departments/{department_id}`
- **Access:** Authenticated users
- **Response:** Department object (`404` if not found).

#### `PUT /api/v1/departments/{department_id}`
- **Access:** `HR_ADMIN`, `SUPER_ADMIN`
- **Body:** `DepartmentUpdate` (partial fields supported).

#### `PATCH /api/v1/departments/{department_id}/status`
- **Access:** `HR_ADMIN`, `SUPER_ADMIN`
- **Body:** `{"is_active": false}`
- **Validation:** Blocks deactivation if active assigned employees exist (`HTTP 400`).

#### `GET /api/v1/departments/{department_id}/employees`
- **Access:** Authenticated users (results filtered based on caller's RBAC scope).

---

### 4.2 Employee Endpoints

#### `POST /api/v1/employees/`
- **Access:** `HR_ADMIN`, `SUPER_ADMIN`
- **Request Example:**
```json
{
  "employee_code": "EMP-2045",
  "user_id": 12,
  "first_name": "Gordon",
  "last_name": "Freeman",
  "department_id": 1,
  "designation": "Staff Research Engineer",
  "reporting_manager_id": 3,
  "employment_type": "FULL_TIME",
  "joining_date": "2025-03-01",
  "employment_status": "ACTIVE"
}
```
- **Response Example (`201 Created`):**
```json
{
  "id": 15,
  "employee_code": "EMP-2045",
  "user_id": 12,
  "first_name": "Gordon",
  "last_name": "Freeman",
  "full_name": "Gordon Freeman",
  "work_email": "gordon@enterprise.com",
  "phone": null,
  "department_id": 1,
  "designation": "Staff Research Engineer",
  "reporting_manager_id": 3,
  "employment_type": "FULL_TIME",
  "joining_date": "2025-03-01",
  "employment_status": "ACTIVE",
  "created_at": "2026-11-17T13:21:00Z",
  "updated_at": "2026-11-17T13:21:00Z",
  "department": {
    "id": 1,
    "name": "Platform Engineering",
    "code": "PLAT",
    "description": "Core Infrastructure",
    "head_id": null,
    "is_active": true
  }
}
```

#### `GET /api/v1/employees/me`
- **Access:** Any authenticated active employee (`Bearer <JWT>`)
- **Description:** Returns the profile of the employee linked to the caller's JWT user ID.

#### `GET /api/v1/employees/`
- **Access:** Authenticated users (data filtered by role hierarchy)
- **Query Parameters:** `skip`, `limit`, `search` (name, email, code), `department_id`, `employment_status`, `designation`.
- **Response Example:**
```json
{
  "items": [ ... ],
  "total": 42,
  "skip": 0,
  "limit": 50
}
```

#### `GET /api/v1/employees/{employee_id}`
- **Access:** Row-level RBAC enforced (Admin/HR: any; Manager: hierarchy/self; Employee: self only).

#### `PUT /api/v1/employees/{employee_id}`
- **Access:** 
  - `HR_ADMIN`, `SUPER_ADMIN`: all fields.
  - `EMPLOYEE`: only `first_name`, `last_name`, and `phone`.

#### `PATCH /api/v1/employees/{employee_id}/status`
- **Access:** `HR_ADMIN`, `SUPER_ADMIN`
- **Body:** `{"employment_status": "INACTIVE"}`
- **Description:** Soft deactivation preserving historical data.
