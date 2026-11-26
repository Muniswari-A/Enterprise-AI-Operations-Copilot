# Enterprise HR Operations Management (Phase 4)

## 1. Overview & Architecture

The **Enterprise HR Operations Management** module provides automated, auditable, and rule-governed workflows for core organizational human resources operations. Built on top of the Phase 1 Database Foundation, Phase 2 Authentication & RBAC, and Phase 3 Employee/Department hierarchy, this phase establishes six core modules:

1. **Leave Management**: Application, overlapping checks, manager approval/rejection workflows, applicant cancellation, and self-approval prevention.
2. **Leave Balance & Transaction Ledger**: Configurable leave types (CL, SL, EL, etc.), annual allocations, manual adjustments with ledger transactions, and double-deduction prevention.
3. **Attendance Management**: Daily check-in/check-out with UTC timestamps, automatic decimal work-hour calculation, late arrival and early departure detection, and duplicate prevention.
4. **Company Holiday Management**: Company-wide and department-specific holiday schedules with unique date constraints and annual filtering.
5. **Resignation Management**: Resignation request lifecycle (`SUBMITTED` -> `UNDER_REVIEW` -> `APPROVED` -> `COMPLETED` / `WITHDRAWN`), manager reviews, HR approvals, exit checklist tracking, and safe status updates without premature account deactivation.
6. **HR Policy Management**: Structured organizational policy repository with versioning, category taxonomy, effective dates, and role-based visibility.

---

## 2. Module Specifications & Business Rules

### 2.1 Module 1: Leave Management
- **Self-Application Only**: Employees can apply for leave only for themselves.
- **Date Validation**: Start date must be less than or equal to end date (`start_date <= end_date`).
- **Overlapping Prevention**: Requests cannot overlap with existing `PENDING` or `APPROVED` leave requests for the same employee.
- **Balance Reservation**: Upon submission, requested days count is added to `pending_days` on the employee's `LeaveBalance`.
- **Self-Approval Blocked**: Employees cannot approve or reject their own leave requests (`HTTP 403 Forbidden`).
- **Dual Authorization**: Only authorized direct/indirect reporting managers or HR/Super Admins can action leave requests.
- **Balance Deduction Exactly Once**: Deductions occur strictly upon approval (`pending_days -= days`, `used_days += days`). Re-approving an already approved request is blocked to avoid duplicate deductions.
- **Rejection Reason Mandatory**: Rejection requires an explicit `rejection_reason`. Rejected requests release reserved `pending_days`.
- **Cancellation & Ledger Reversal**: An employee or HR Admin can cancel a pending or approved leave request. Cancelling an approved leave restores the used days to available balance and registers an audited `REVERSAL` transaction in the ledger.

### 2.2 Module 2: Leave Balance & Transaction Ledger
- **Configurable Leave Types**: Supports arbitrary leave types (e.g., Casual Leave `CL`, Sick Leave `SL`, Earned Leave `EL`, Maternity Leave `ML`) with default day quotas and carry-forward rules.
- **Annual Allocations**: `LeaveBalance` is keyed on `(employee_id, leave_type_id, year)` with a unique constraint preventing duplicate allocations for the same year.
- **Transaction-Based Ledger (`LeaveTransaction`)**: Every balance modification creates an immutable audit record:
  - `ALLOCATION`: Initial credit of allocated and carried forward days.
  - `DEDUCTION`: Leave request approval deducting days.
  - `REVERSAL`: Leave cancellation reversing previously deducted days.
  - `ADJUSTMENT`: Manual administrative credit or debit by HR Admin.
- **Negative Balance Prevention**: Adjustments cannot drop `allocated_days` or `available_days` below zero.
- **Dynamic Availability Calculation**:
  $$\text{available\_days} = (\text{allocated\_days} + \text{carried\_forward\_days}) - (\text{used\_days} + \text{pending\_days})$$

### 2.3 Module 3: Attendance Management
- **Single Daily Check-In**: Enforces one check-in per employee per calendar date via the unique constraint `uq_emp_attendance_date`.
- **No Check-Out Without Check-In**: Check-out before check-in is rejected (`HTTP 400 Bad Request`).
- **Duplicate Check-Out Prevention**: Once checked out for the day, subsequent check-out attempts are blocked.
- **UTC Timestamps & Decimal Work Hours**:
  $$\text{work\_hours} = \text{round}\left(\frac{\text{check\_out} - \text{check\_in}}{3600}, 2\right)$$
- **Automated Flags**:
  - `is_late`: Automatically flagged if check-in occurs after standard workday cutoff (09:30 UTC/local).
  - `is_early_departure`: Automatically flagged if check-out occurs prior to 17:00 UTC/local.
  - `status = HALF_DAY`: Automatically set if `work_hours < 4.0`.

### 2.4 Module 4: Company Holiday Management
- **Scope Agility**: Supports company-wide holidays (`department_id is NULL`) and department-specific holidays (`department_id = dept_id`).
- **Unique Constraint (`uq_holiday_date_dept`)**: Prevents duplicate holiday definitions on the same date for the same departmental scope.
- **Role Isolation**: Only HR Admin or Super Admin can create, modify, or delete holidays; all authenticated employees have read access.

### 2.5 Module 5: Resignation Management
- **Single Active Resignation Constraint**: Employees cannot submit multiple concurrent resignations while one is `SUBMITTED`, `UNDER_REVIEW`, or `APPROVED`.
- **No Premature Deactivation**: Submitting a resignation preserves the employee's active status (`ACTIVE`), preventing sudden lockout.
- **Manager Feedback**: Direct managers review resignations and update status to `UNDER_REVIEW` with handover notes.
- **HR Clearance & Finalization**: HR Admins confirm the final last working day (`confirmed_last_working_day`), track exit interviews (`exit_interview_completed`), and verify asset recovery (`company_assets_returned`).
- **Safe Completion**: Marking status as `COMPLETED` transitions employee `employment_status` to `RESIGNED` without purging historical records.
- **Voluntary Withdrawal**: Resigning employees can withdraw their request while still in `SUBMITTED` or `UNDER_REVIEW` status.

### 2.6 Module 6: HR Policy Management
- **Structured Knowledge Storage**: Policies are stored as structured database entities with unique codes (`POL-REMOTE-01`), version strings, categories, and full text content.
- **Effective Dating**: Explicit `effective_date` field for regulatory and operational compliance.
- **Active Visibility**: Inactive/draft policies are hidden from general employees (`HTTP 404`) while remaining editable by HR Admin and Super Admin.

---

## 3. Database Models & Schema Summary

```
                      +-------------------+
                      |     LeaveType     |
                      +-------------------+
                      | id (PK)           |
                      | code (UQ)         |
                      | name (UQ)         |
                      | default_days      |
                      | is_carry_forward  |
                      +---------+---------+
                                |
             +------------------+------------------+
             | 1:N                                 | 1:N
             v                                     v
+------------------------+              +------------------------+
|      LeaveBalance      |              |      LeaveRequest      |
+------------------------+              +------------------------+
| id (PK)                |              | id (PK)                |
| employee_id (FK)       |              | employee_id (FK)       |
| leave_type_id (FK)     |              | leave_type_id (FK)     |
| year                   |              | start_date             |
| allocated_days         |              | end_date               |
| carried_forward_days   |              | days_count             |
| used_days              |              | status                 |
| pending_days           |              | action_by_user_id (FK) |
| [UQ: emp, type, year]  |              +------------------------+
+-----------+------------+
            | 1:N
            v
+------------------------+
|    LeaveTransaction    |
+------------------------+
| id (PK)                |
| balance_id (FK)        |
| employee_id (FK)       |
| transaction_type       |
| days                   |
| previous_balance       |
| new_balance            |
| reference_id           |
+------------------------+
```

---

## 4. API Endpoints Reference

All Phase 4 endpoints are mounted under `/api/v1/hr`:

| Method | Endpoint | Required Role / Scope | Description |
|---|---|---|---|
| `POST` | `/api/v1/hr/leave-types` | HR_ADMIN, SUPER_ADMIN | Create configurable leave type |
| `GET` | `/api/v1/hr/leave-types` | Authenticated Users | List active/all leave types |
| `PUT` | `/api/v1/hr/leave-types/{id}` | HR_ADMIN, SUPER_ADMIN | Update leave type quotas or rules |
| `POST` | `/api/v1/hr/leave-balances/allocate` | HR_ADMIN, SUPER_ADMIN | Allocate annual leave balance & log transaction |
| `POST` | `/api/v1/hr/leave-balances/{id}/adjust` | HR_ADMIN, SUPER_ADMIN | Adjust balance (+/-) with audit remarks |
| `GET` | `/api/v1/hr/leave-balances/my-balances` | Employee Self | View caller's own leave balances |
| `GET` | `/api/v1/hr/leave-balances/employee/{id}` | Self, Manager (Subordinates), HR | View employee's balances |
| `POST` | `/api/v1/hr/leave-requests` | Employee Self | Submit new leave application |
| `GET` | `/api/v1/hr/leave-requests` | Role Scoped | List requests (Self, Team, or Company) |
| `GET` | `/api/v1/hr/leave-requests/{id}` | Role Scoped | Get leave request details |
| `PATCH` | `/api/v1/hr/leave-requests/{id}/action` | Manager / HR (Approve/Reject), Self/HR (Cancel) | Action leave request |
| `POST` | `/api/v1/hr/attendance/check-in` | Employee Self | Record daily attendance check-in |
| `POST` | `/api/v1/hr/attendance/check-out` | Employee Self | Record daily attendance check-out & compute hours |
| `GET` | `/api/v1/hr/attendance` | Role Scoped | List attendance records with date filters |
| `POST` | `/api/v1/hr/holidays` | HR_ADMIN, SUPER_ADMIN | Create company holiday |
| `GET` | `/api/v1/hr/holidays` | Authenticated Users | List holidays for year and department |
| `PUT` | `/api/v1/hr/holidays/{id}` | HR_ADMIN, SUPER_ADMIN | Update holiday details |
| `DELETE`| `/api/v1/hr/holidays/{id}` | HR_ADMIN, SUPER_ADMIN | Remove holiday from calendar |
| `POST` | `/api/v1/hr/resignations/submit` | Employee Self | Submit resignation with proposed LWD |
| `GET` | `/api/v1/hr/resignations/my-resignation` | Employee Self | View caller's resignation status |
| `GET` | `/api/v1/hr/resignations/employee/{id}` | Self, Manager, HR | View employee's resignation |
| `GET` | `/api/v1/hr/resignations` | Manager, HR_ADMIN, SUPER_ADMIN | List resignations across subordinates/company |
| `PATCH` | `/api/v1/hr/resignations/{id}/review` | Manager (Review), HR (Approve/Finalize), Self (Withdraw) | Review/finalize resignation request |
| `POST` | `/api/v1/hr/policies` | HR_ADMIN, SUPER_ADMIN | Create structured HR policy |
| `GET` | `/api/v1/hr/policies` | Authenticated Users (Active only), HR (All) | List organizational HR policies |
| `GET` | `/api/v1/hr/policies/{id}` | Authenticated Users (Active only), HR (All) | View HR policy details |
| `PUT` | `/api/v1/hr/policies/{id}` | HR_ADMIN, SUPER_ADMIN | Update policy version, content, or status |
