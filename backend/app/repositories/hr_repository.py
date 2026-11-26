from datetime import date, datetime
from typing import Optional, List, Set
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import Session, selectinload

from app.models.hr import (
    LeaveType,
    LeaveBalance,
    LeaveRequest,
    LeaveTransaction,
    AttendanceRecord,
    CompanyHoliday,
    ResignationRequest,
    HRPolicy,
    HRAuditLog,
)
from app.repositories.base import BaseRepository
from app.schemas.hr import (
    LeaveTypeCreate,
    LeaveTypeUpdate,
    LeaveBalanceCreate,
    CompanyHolidayCreate,
    CompanyHolidayUpdate,
    HRPolicyCreate,
    HRPolicyUpdate,
)


class LeaveTypeRepository(BaseRepository[LeaveType, LeaveTypeCreate, LeaveTypeUpdate]):
    def __init__(self):
        super().__init__(LeaveType)

    def get_by_code(self, db: Session, code: str) -> Optional[LeaveType]:
        stmt = select(LeaveType).where(LeaveType.code == code)
        return db.scalar(stmt)

    def get_by_name(self, db: Session, name: str) -> Optional[LeaveType]:
        stmt = select(LeaveType).where(LeaveType.name == name)
        return db.scalar(stmt)

    def list_active(self, db: Session, skip: int = 0, limit: int = 100) -> List[LeaveType]:
        stmt = select(LeaveType).where(LeaveType.is_active == True).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class LeaveBalanceRepository(BaseRepository[LeaveBalance, LeaveBalanceCreate, dict]):
    def __init__(self):
        super().__init__(LeaveBalance)

    def get_by_employee_and_type(
        self, db: Session, employee_id: int, leave_type_id: int, year: int
    ) -> Optional[LeaveBalance]:
        stmt = (
            select(LeaveBalance)
            .where(
                LeaveBalance.employee_id == employee_id,
                LeaveBalance.leave_type_id == leave_type_id,
                LeaveBalance.year == year,
            )
            .options(selectinload(LeaveBalance.leave_type))
        )
        return db.scalar(stmt)

    def list_for_employee(
        self, db: Session, employee_id: int, year: Optional[int] = None
    ) -> List[LeaveBalance]:
        stmt = (
            select(LeaveBalance)
            .where(LeaveBalance.employee_id == employee_id)
            .options(selectinload(LeaveBalance.leave_type))
        )
        if year is not None:
            stmt = stmt.where(LeaveBalance.year == year)
        return list(db.scalars(stmt).all())

    def list_all(
        self, db: Session, year: Optional[int] = None, skip: int = 0, limit: int = 100
    ) -> List[LeaveBalance]:
        stmt = select(LeaveBalance).options(selectinload(LeaveBalance.leave_type))
        if year is not None:
            stmt = stmt.where(LeaveBalance.year == year)
        return list(db.scalars(stmt.offset(skip).limit(limit)).all())


class LeaveRequestRepository(BaseRepository[LeaveRequest, dict, dict]):
    def __init__(self):
        super().__init__(LeaveRequest)

    def get_with_relations(self, db: Session, request_id: int) -> Optional[LeaveRequest]:
        stmt = (
            select(LeaveRequest)
            .where(LeaveRequest.id == request_id)
            .options(
                selectinload(LeaveRequest.leave_type),
                selectinload(LeaveRequest.employee),
            )
        )
        return db.scalar(stmt)

    def check_overlapping(
        self,
        db: Session,
        employee_id: int,
        start_date: date,
        end_date: date,
        exclude_id: Optional[int] = None,
    ) -> Optional[LeaveRequest]:
        stmt = select(LeaveRequest).where(
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status.in_(["PENDING", "APPROVED"]),
            and_(
                LeaveRequest.start_date <= end_date,
                LeaveRequest.end_date >= start_date,
            ),
        )
        if exclude_id is not None:
            stmt = stmt.where(LeaveRequest.id != exclude_id)
        return db.scalar(stmt)

    def list_requests(
        self,
        db: Session,
        employee_id: Optional[int] = None,
        status: Optional[str] = None,
        allowed_employee_ids: Optional[Set[int]] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[LeaveRequest]:
        stmt = select(LeaveRequest).options(
            selectinload(LeaveRequest.leave_type),
            selectinload(LeaveRequest.employee),
        )
        if employee_id is not None:
            stmt = stmt.where(LeaveRequest.employee_id == employee_id)
        elif allowed_employee_ids is not None:
            stmt = stmt.where(LeaveRequest.employee_id.in_(allowed_employee_ids))

        if status is not None and status.strip():
            stmt = stmt.where(LeaveRequest.status == status.strip().upper())

        stmt = stmt.order_by(LeaveRequest.start_date.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class LeaveTransactionRepository(BaseRepository[LeaveTransaction, dict, dict]):
    def __init__(self):
        super().__init__(LeaveTransaction)

    def list_for_employee(
        self, db: Session, employee_id: int, skip: int = 0, limit: int = 100
    ) -> List[LeaveTransaction]:
        stmt = (
            select(LeaveTransaction)
            .where(LeaveTransaction.employee_id == employee_id)
            .order_by(LeaveTransaction.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(db.scalars(stmt).all())


class AttendanceRepository(BaseRepository[AttendanceRecord, dict, dict]):
    def __init__(self):
        super().__init__(AttendanceRecord)

    def get_by_date(
        self, db: Session, employee_id: int, record_date: date
    ) -> Optional[AttendanceRecord]:
        stmt = select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.date == record_date,
        )
        return db.scalar(stmt)

    def list_records(
        self,
        db: Session,
        employee_id: Optional[int] = None,
        allowed_employee_ids: Optional[Set[int]] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AttendanceRecord]:
        stmt = select(AttendanceRecord)
        if employee_id is not None:
            stmt = stmt.where(AttendanceRecord.employee_id == employee_id)
        elif allowed_employee_ids is not None:
            stmt = stmt.where(AttendanceRecord.employee_id.in_(allowed_employee_ids))

        if start_date is not None:
            stmt = stmt.where(AttendanceRecord.date >= start_date)
        if end_date is not None:
            stmt = stmt.where(AttendanceRecord.date <= end_date)
        if status is not None and status.strip():
            stmt = stmt.where(AttendanceRecord.status == status.strip().upper())

        stmt = stmt.order_by(AttendanceRecord.date.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class CompanyHolidayRepository(BaseRepository[CompanyHoliday, CompanyHolidayCreate, CompanyHolidayUpdate]):
    def __init__(self):
        super().__init__(CompanyHoliday)

    def get_by_date_and_dept(
        self, db: Session, holiday_date: date, department_id: Optional[int] = None
    ) -> Optional[CompanyHoliday]:
        stmt = select(CompanyHoliday).where(
            CompanyHoliday.date == holiday_date,
            CompanyHoliday.department_id == department_id,
        )
        return db.scalar(stmt)

    def list_holidays(
        self,
        db: Session,
        year: Optional[int] = None,
        department_id: Optional[int] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[CompanyHoliday]:
        stmt = select(CompanyHoliday)
        if year is not None:
            stmt = stmt.where(CompanyHoliday.year == year)
        if department_id is not None:
            stmt = stmt.where(
                or_(CompanyHoliday.department_id == department_id, CompanyHoliday.department_id.is_(None))
            )
        if is_active is not None:
            stmt = stmt.where(CompanyHoliday.is_active == is_active)

        stmt = stmt.order_by(CompanyHoliday.date.asc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class ResignationRepository(BaseRepository[ResignationRequest, dict, dict]):
    def __init__(self):
        super().__init__(ResignationRequest)

    def get_by_employee_id(self, db: Session, employee_id: int) -> Optional[ResignationRequest]:
        stmt = select(ResignationRequest).where(ResignationRequest.employee_id == employee_id)
        return db.scalar(stmt)

    def list_requests(
        self,
        db: Session,
        status: Optional[str] = None,
        allowed_employee_ids: Optional[Set[int]] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[ResignationRequest]:
        stmt = select(ResignationRequest).options(selectinload(ResignationRequest.employee))
        if allowed_employee_ids is not None:
            stmt = stmt.where(ResignationRequest.employee_id.in_(allowed_employee_ids))
        if status is not None and status.strip():
            stmt = stmt.where(ResignationRequest.status == status.strip().upper())

        stmt = stmt.order_by(ResignationRequest.created_at.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class HRPolicyRepository(BaseRepository[HRPolicy, HRPolicyCreate, HRPolicyUpdate]):
    def __init__(self):
        super().__init__(HRPolicy)

    def get_by_code(self, db: Session, code: str) -> Optional[HRPolicy]:
        stmt = select(HRPolicy).where(HRPolicy.code == code)
        return db.scalar(stmt)

    def list_policies(
        self,
        db: Session,
        category: Optional[str] = None,
        is_active: Optional[bool] = None,
        effective_before: Optional[date] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[HRPolicy]:
        stmt = select(HRPolicy)
        if category is not None and category.strip():
            stmt = stmt.where(HRPolicy.category == category.strip())
        if is_active is not None:
            stmt = stmt.where(HRPolicy.is_active == is_active)
        if effective_before is not None:
            stmt = stmt.where(HRPolicy.effective_date <= effective_before)

        stmt = stmt.order_by(HRPolicy.effective_date.desc()).offset(skip).limit(limit)
        return list(db.scalars(stmt).all())


class HRAuditLogRepository(BaseRepository[HRAuditLog, dict, dict]):
    def __init__(self):
        super().__init__(HRAuditLog)

    def log(
        self,
        db: Session,
        entity_type: str,
        entity_id: int,
        action: str,
        actor_user_id: Optional[int],
        details: Optional[str] = None,
    ) -> HRAuditLog:
        audit_entry = HRAuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            actor_user_id=actor_user_id,
            details=details,
        )
        db.add(audit_entry)
        db.flush()
        return audit_entry

    def list_logs(
        self,
        db: Session,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
        action: Optional[str] = None,
        search: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> tuple[int, List[HRAuditLog]]:
        stmt = select(HRAuditLog)
        if entity_type:
            stmt = stmt.where(HRAuditLog.entity_type == entity_type)
        if entity_id is not None:
            stmt = stmt.where(HRAuditLog.entity_id == entity_id)
        if action:
            stmt = stmt.where(HRAuditLog.action == action)
        if search:
            search_term = f"%{search.strip()}%"
            stmt = stmt.where(
                (HRAuditLog.details.ilike(search_term))
                | (HRAuditLog.action.ilike(search_term))
                | (HRAuditLog.entity_type.ilike(search_term))
            )

        # Count total matches
        from sqlalchemy import func
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = db.scalar(count_stmt) or 0

        # Query paginated entries ordered newest first
        stmt = stmt.order_by(HRAuditLog.created_at.desc()).offset(skip).limit(limit)
        items = list(db.scalars(stmt).all())
        return total, items


leave_type_repository = LeaveTypeRepository()
leave_balance_repository = LeaveBalanceRepository()
leave_request_repository = LeaveRequestRepository()
leave_transaction_repository = LeaveTransactionRepository()
attendance_repository = AttendanceRepository()
holiday_repository = CompanyHolidayRepository()
resignation_repository = ResignationRepository()
policy_repository = HRPolicyRepository()
hr_audit_log_repository = HRAuditLogRepository()
