# Authentication and Security Architecture: Enterprise AI Operations Copilot

## 1. Executive Summary & Security Philosophy

Phase 2 implements a zero-trust, enterprise-grade **Authentication and Role-Based Access Control (RBAC)** architecture for the **Enterprise AI Operations Copilot**.

Key security guarantees:
- **Argon2id Password Hashing**: State-of-the-art memory-hard password derivation following OWASP recommendations.
- **Short-Lived Access Tokens (Stateless)**: 30-minute JWT bearer tokens for high-throughput, low-latency API verification without database query bottlenecks.
- **Stateful Refresh Tokens with Rotation & Revocation**: 7-day refresh tokens tracked in the database, rotated on every refresh, and monitored for reuse theft.
- **Zero-Trust Privilege Escalation Prevention**: Registration defaults strictly to standard `EMPLOYEE` privileges; administrative roles cannot be self-assigned.
- **Multi-Tenant / Role-Based Granular Authorization**: Reusable FastAPI dependencies (`require_roles`, `require_permissions`) enforcing the principle of least privilege.
- **Data Protection**: Passwords and cryptographic keys are strictly excluded from schemas, API responses, logs, and version control.

---

## 2. Authentication Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                        Client (Browser / API)                          │
└───────────────┬───────────────────────┬───────────────────────▲────────┘
                │ 1. POST /login        │ 3. Request + Bearer   │ 4. HTTP 200
                │    (email, password)  │    Access Token       │    / HTTP 403
                ▼                       ▼                       │
┌───────────────────────────────────────────────────────────────┴────────┐
│                      FastAPI Authentication Gateway                    │
│                                                                        │
│  ┌───────────────────────┐            ┌─────────────────────────────┐  │
│  │   Auth API Routes     │            │      RBAC Dependencies      │  │
│  │  /api/v1/auth/login   │            │     - get_current_user      │  │
│  │  /api/v1/auth/refresh │            │     - require_roles         │  │
│  │  /api/v1/auth/logout  │            │     - require_permissions   │  │
│  └───────────┬───────────┘            └──────────────┬──────────────┘  │
└──────────────┼───────────────────────────────────────┼─────────────────┘
               ▼                                       ▼
┌──────────────────────────────┐        ┌────────────────────────────────┐
│         AuthService          │        │      SQLAlchemy 2.0 ORM        │
│  - Argon2id Verification     │        │  - users & refresh_tokens      │
│  - JWT Signature & Claims    │◄──────►│  - roles & permissions         │
│  - Refresh Token Rotation    │        │  - user_roles & role_perms     │
└──────────────────────────────┘        └────────────────────────────────┘
```

---

## 3. Password Security & Cryptography

### 3.1 Argon2id Parameters
Password hashing utilizes `argon2-cffi` configured with OWASP-recommended parameters:
- **Type**: `argon2.Type.ID` (Argon2id, hybrid memory-hard against GPU and side-channel attacks)
- **Time Cost (`t`)**: `2` iterations
- **Memory Cost (`m`)**: `65,536 KiB` (64 MiB)
- **Parallelism (`p`)**: `1` lane
- **Hash Length**: `32` bytes

### 3.2 Complexity Requirements
The `validate_password_complexity` validator enforces strict enterprise rules:
- Length: 8 to 128 characters.
- Must contain at least one uppercase ASCII letter (`[A-Z]`).
- Must contain at least one lowercase ASCII letter (`[a-z]`).
- Must contain at least one decimal digit (`[0-9]`).
- Must contain at least one special symbol (`[!@#$%^&*()_+\-=\[\]{}|;:,.<>?]`).

---

## 4. JWT Token Lifecycle & Rotation

### 4.1 Token Structure
Tokens are signed using HMAC-SHA256 (`HS256`) with a cryptographically secure secret (`JWT_SECRET_KEY`):

| Claim | Access Token | Refresh Token | Description |
|---|---|---|---|
| `sub` | User ID (`str`) | User ID (`str`) | Subject claim representing user identity |
| `type` | `"access"` | `"refresh"` | Explicit token type discriminator |
| `jti` | UUID string | UUID string | Unique token identifier |
| `exp` | UTC timestamp (+30 min) | UTC timestamp (+7 days) | Expiration timestamp |
| `iat` | UTC timestamp | UTC timestamp | Issued-at timestamp |
| `roles` | `["EMPLOYEE", ...]` | N/A | Cached user roles for rapid inspection |
| `email` | `user@enterprise.com`| N/A | User email address |

### 4.2 Refresh Token Rotation & Theft Detection
1. **Database Persistence**: Refresh tokens are stored in `refresh_tokens` with columns:
   - `jti`: UUID primary identifier.
   - `token_hash`: SHA-256 digest of the raw JWT string.
   - `is_revoked`: Boolean revocation flag.
   - `expires_at`: Expiration datetime.
2. **Rotation Policy**:
   - Each refresh token can only be used once.
   - When `/api/v1/auth/refresh` is called, the old token is marked `is_revoked = True` with `revoked_at = now()`.
   - A completely new access token and new refresh token pair are generated and returned.
3. **Theft / Reuse Detection**:
   - If an already revoked refresh token is presented, the system flags a **Session Compromise Alert**.
   - All active refresh tokens for the associated user account are immediately revoked (`revoke_all_for_user`), terminating all concurrent sessions.
4. **Logout**:
   - Calling `/api/v1/auth/logout` sets `is_revoked = True` for the provided refresh token session.

---

## 5. Role and Permission Matrix

The database foundation provides Role-Based Access Control (RBAC) linking `users` -> `roles` -> `permissions`.

| Permission | Description | `SUPER_ADMIN` | `HR_ADMIN` | `MANAGER` | `EMPLOYEE` | `FINANCE` | `IT_SUPPORT` |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `users.read` | View user accounts | ✓ | ✓ | - | - | - | - |
| `users.create` | Create new user accounts | ✓ | - | - | - | - | - |
| `users.update` | Modify user accounts | ✓ | - | - | - | - | - |
| `users.delete` | Deactivate/delete accounts | ✓ | - | - | - | - | - |
| `roles.read` | View security roles | ✓ | - | - | - | - | - |
| `roles.manage` | Modify roles/permissions | ✓ | - | - | - | - | - |
| `employees.read` | View employee directory | ✓ | ✓ | ✓ | ✓ | - | ✓ |
| `employees.manage` | Create/edit employee data | ✓ | ✓ | - | - | - | - |
| `hr.leave.read` | View leave requests | ✓ | ✓ | ✓ | ✓ | - | - |
| `hr.leave.create` | Submit leave requests | ✓ | - | - | ✓ | - | - |
| `hr.leave.approve` | Approve/reject leave | ✓ | ✓ | ✓ | - | - | - |
| `finance.expense.read` | View financial records | ✓ | - | - | - | ✓ | - |
| `finance.expense.approve` | Approve expenses | ✓ | - | - | - | ✓ | - |
| `it.tickets.manage` | Manage IT helpdesk | ✓ | - | - | - | - | ✓ |
| `reports.view` | Operational intelligence | ✓ | ✓ | ✓ | - | ✓ | - |

> [!NOTE]
> `SUPER_ADMIN` automatically satisfies all role and permission assertions without requiring manual assignment of new permissions.

---

## 6. Authentication API Endpoints

All authentication endpoints are registered under `/api/v1/auth`:

### `POST /api/v1/auth/register`
- **Purpose**: Self-service user registration.
- **Request Body**:
  ```json
  {
    "email": "employee@enterprise.com",
    "password": "SecurePassword@123"
  }
  ```
- **Access Control**: Public.
- **Role Assignment**: Defaults strictly to `EMPLOYEE`. Privileged roles cannot be self-assigned.
- **Response**: `201 Created` with success message.

### `POST /api/v1/auth/login`
- **Purpose**: Authenticate user and issue JWT token pair.
- **Request Body**:
  ```json
  {
    "email": "employee@enterprise.com",
    "password": "SecurePassword@123"
  }
  ```
- **Response**: `200 OK`
  ```json
  {
    "access_token": "eyJhbGciOi...",
    "refresh_token": "eyJhbGciOi...",
    "token_type": "bearer"
  }
  ```
- **Security**: Returns generic `401 Unauthorized` on credential mismatch to prevent account enumeration.

### `POST /api/v1/auth/refresh`
- **Purpose**: Rotate refresh token and issue fresh token pair.
- **Request Body**:
  ```json
  {
    "refresh_token": "eyJhbGciOi..."
  }
  ```
- **Response**: `200 OK` with new `access_token` and rotated `refresh_token`.

### `POST /api/v1/auth/logout`
- **Purpose**: Revoke active refresh token session.
- **Request Body**:
  ```json
  {
    "refresh_token": "eyJhbGciOi..."
  }
  ```
- **Response**: `200 OK` with confirmation message.

### `GET /api/v1/auth/me`
- **Purpose**: Retrieve authenticated profile, assigned roles, and permitted scopes.
- **Headers**: `Authorization: Bearer <access_token>`
- **Response**: `200 OK`
  ```json
  {
    "id": 1,
    "email": "employee@enterprise.com",
    "is_active": true,
    "is_verified": false,
    "roles": ["EMPLOYEE"],
    "permissions": ["employees.read", "hr.leave.create", "hr.leave.read"],
    "created_at": "2026-11-17T12:00:00Z",
    "employee": null
  }
  ```

---

## 7. Environment Variables

Documented in [.env.example](file:///c:/Users/Sanjana/.gemini/antigravity-ide/scratch/Enterprise-AI-Operations-Copilot/.env.example):

| Variable | Default Value | Description |
|---|---|---|
| `JWT_SECRET_KEY` | *(Dev default)* | 32+ byte cryptographic secret. Must be overridden in production. |
| `JWT_ALGORITHM` | `"HS256"` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | Access token lifespan in minutes. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifespan in days. |
| `BOOTSTRAP_ADMIN_EMAIL` | `"admin@enterprise.com"` | Super admin email for initial bootstrap script. |
| `BOOTSTRAP_ADMIN_PASSWORD` | `"ChangeMe@12345"` | Super admin password for initial bootstrap script. |

---

## 8. Initial Administrator Bootstrap

To securely initialize the first `SUPER_ADMIN` without hardcoded credentials:

### Method A: Command-Line Interface
```powershell
.venv\Scripts\python.exe scripts/bootstrap_admin.py --email admin@enterprise.com --password "SecureAdminPass@2026"
```

### Method B: Environment-Driven CLI
```powershell
$env:BOOTSTRAP_ADMIN_EMAIL="admin@enterprise.com"
$env:BOOTSTRAP_ADMIN_PASSWORD="SecureAdminPass@2026"
.venv\Scripts\python.exe scripts/bootstrap_admin.py
```

The bootstrap process:
1. Validates password complexity.
2. Idempotently creates all standard roles and permissions.
3. Creates the user record with Argon2id hash.
4. Assigns the `SUPER_ADMIN` role and verifies the account.

---

## 9. Running Authentication Tests

Execute the full automated test suite:

```powershell
.venv\Scripts\python.exe -m pytest backend/tests -v
```

Execute authentication and RBAC tests exclusively:

```powershell
.venv\Scripts\python.exe -m pytest backend/tests/test_auth_security.py backend/tests/test_auth_service_and_api.py backend/tests/test_rbac_authorization.py -v
```
