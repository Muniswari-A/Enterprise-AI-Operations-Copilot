from datetime import date
from typing import TYPE_CHECKING, Optional, List
from sqlalchemy import Integer, String, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.department import Department


class Employee(Base, TimestampMixin):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False
    )
    first_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    full_name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    work_email: Mapped[Optional[str]] = mapped_column(String(255), index=True, nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    department_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("departments.id", ondelete="SET NULL"),
        index=True,
        nullable=True
    )
    designation: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    reporting_manager_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("employees.id", ondelete="SET NULL"),
        index=True,
        nullable=True
    )
    employment_type: Mapped[str] = mapped_column(String(50), default="FULL_TIME", nullable=False)
    joining_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    employment_status: Mapped[str] = mapped_column(String(50), default="ACTIVE", nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="employee")
    department: Mapped[Optional["Department"]] = relationship(
        "Department",
        back_populates="employees",
        foreign_keys=[department_id]
    )
    reporting_manager: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        remote_side=[id],
        foreign_keys=[reporting_manager_id],
        back_populates="subordinates"
    )
    subordinates: Mapped[List["Employee"]] = relationship(
        "Employee",
        foreign_keys=[reporting_manager_id],
        back_populates="reporting_manager"
    )
