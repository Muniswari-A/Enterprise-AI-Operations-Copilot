import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { hrApi } from '../api/hr';
import { LeaveBalance, LeaveRequest, AttendanceRecord } from '../types';
import { formatApiError } from '../api/client';
import { StatusBadge } from '../components/common/StatusBadge';
import { EmptyState } from '../components/common/EmptyState';
import { CardSkeleton } from '../components/common/LoadingSpinner';
import { ApplyLeaveModal } from '../components/common/ApplyLeaveModal';
import {
  CalendarDays,
  Clock,
  Shield,
  PlusCircle,
  User,
  ArrowRight,
  RefreshCw,
  AlertCircle,
  LogIn,
  LogOut,
  Calendar,
  Building2,
  CheckCircle2,
} from 'lucide-react';

export const Dashboard: React.FC = () => {
  const { user } = useAuth();
  const employee = user?.employee;

  // HR State
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [recentRequests, setRecentRequests] = useState<LeaveRequest[]>([]);
  const [recentAttendance, setRecentAttendance] = useState<AttendanceRecord[]>([]);

  // Loading & Error States
  const [isLoadingBalances, setIsLoadingBalances] = useState<boolean>(true);
  const [isLoadingRequests, setIsLoadingRequests] = useState<boolean>(true);
  const [isLoadingAttendance, setIsLoadingAttendance] = useState<boolean>(true);
  const [balanceError, setBalanceError] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [attendanceError, setAttendanceError] = useState<string | null>(null);

  // Attendance Clock-in/out Action State
  const [isClocking, setIsClocking] = useState<boolean>(false);
  const [clockActionMessage, setClockActionMessage] = useState<string | null>(null);

  // Apply Leave Modal State
  const [isApplyModalOpen, setIsApplyModalOpen] = useState<boolean>(false);

  // Fetch Leave Balances
  const fetchBalances = useCallback(async () => {
    if (!employee) {
      setIsLoadingBalances(false);
      return;
    }
    setIsLoadingBalances(true);
    setBalanceError(null);
    try {
      const data = await hrApi.getMyLeaveBalances();
      setBalances(data);
    } catch (err) {
      setBalanceError(formatApiError(err));
    } finally {
      setIsLoadingBalances(false);
    }
  }, [employee]);

  // Fetch Recent Leave Requests
  const fetchRecentRequests = useCallback(async () => {
    if (!employee) {
      setIsLoadingRequests(false);
      return;
    }
    setIsLoadingRequests(true);
    setRequestError(null);
    try {
      const data = await hrApi.getMyLeaveRequests(5);
      setRecentRequests(data);
    } catch (err) {
      setRequestError(formatApiError(err));
    } finally {
      setIsLoadingRequests(false);
    }
  }, [employee]);

  // Fetch Attendance Snapshot
  const fetchAttendance = useCallback(async () => {
    if (!employee) {
      setIsLoadingAttendance(false);
      return;
    }
    setIsLoadingAttendance(true);
    setAttendanceError(null);
    try {
      const data = await hrApi.getMyAttendance(5);
      setRecentAttendance(data);
    } catch (err) {
      setAttendanceError(formatApiError(err));
    } finally {
      setIsLoadingAttendance(false);
    }
  }, [employee]);

  // Initial Load
  useEffect(() => {
    fetchBalances();
    fetchRecentRequests();
    fetchAttendance();
  }, [fetchBalances, fetchRecentRequests, fetchAttendance]);

  // Calculate Total Available Days across all leave categories
  const totalAvailableDays = balances.reduce((sum, b) => sum + (b.available_days || 0), 0);
  const totalAllocatedDays = balances.reduce((sum, b) => sum + (b.allocated_days || 0), 0);
  const totalUsedDays = balances.reduce((sum, b) => sum + (b.used_days || 0), 0);
  const totalPendingDays = balances.reduce((sum, b) => sum + (b.pending_days || 0), 0);

  // Check Today's Attendance Record
  const todayStr = new Date().toISOString().split('T')[0];
  const todayRecord = recentAttendance.find((r) => r.date === todayStr);

  // Handle Attendance Check-In
  const handleCheckIn = async () => {
    setIsClocking(true);
    setClockActionMessage(null);
    try {
      await hrApi.checkInAttendance();
      setClockActionMessage('Check-in recorded successfully.');
      await fetchAttendance();
    } catch (err) {
      setClockActionMessage(formatApiError(err));
    } finally {
      setIsClocking(false);
    }
  };

  // Handle Attendance Check-Out
  const handleCheckOut = async () => {
    setIsClocking(true);
    setClockActionMessage(null);
    try {
      await hrApi.checkOutAttendance();
      setClockActionMessage('Check-out recorded successfully.');
      await fetchAttendance();
    } catch (err) {
      setClockActionMessage(formatApiError(err));
    } finally {
      setIsClocking(false);
    }
  };

  const formattedToday = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  return (
    <div className="space-y-6">
      {/* 1. WELCOME & ACTION BANNER */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-brand-900 rounded-2xl p-6 sm:p-8 text-white shadow-xl shadow-slate-900/10 border border-slate-800">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="flex items-center space-x-2 text-indigo-300 text-xs font-semibold tracking-wider uppercase">
              <Calendar className="w-3.5 h-3.5" />
              <span>{formattedToday}</span>
              <span>•</span>
              <span className="text-emerald-400 flex items-center">
                <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                Live Session
              </span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
              Welcome back, {employee?.full_name || user?.email.split('@')[0]}
            </h1>
            <p className="text-indigo-200 text-sm max-w-xl">
              {employee?.designation
                ? `${employee.designation} • ${employee.department?.name || 'Unassigned Department'}`
                : 'Enterprise Operational Copilot Dashboard'}
            </p>
          </div>

          {/* Quick Actions in Banner */}
          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => setIsApplyModalOpen(true)}
              className="inline-flex items-center px-4 py-2.5 rounded-xl font-semibold text-xs bg-white text-slate-900 hover:bg-slate-100 shadow-md transition-all active:scale-95"
            >
              <PlusCircle className="w-4 h-4 mr-2 text-brand-600" />
              Apply for Leave
            </button>
            <Link
              to="/profile"
              className="inline-flex items-center px-4 py-2.5 rounded-xl font-semibold text-xs bg-white/10 hover:bg-white/20 text-white border border-white/20 backdrop-blur-md transition-all active:scale-95"
            >
              <User className="w-4 h-4 mr-2 text-indigo-200" />
              View Full Profile
            </Link>
          </div>
        </div>

        {/* Roles & Identifiers Strip */}
        <div className="mt-6 pt-4 border-t border-white/10 flex flex-wrap items-center gap-2">
          <span className="text-xs text-indigo-300 font-medium">Active Credentials:</span>
          {user?.roles?.map((role) => (
            <span
              key={role}
              className="inline-flex items-center px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-white/10 text-indigo-100 border border-white/10"
            >
              <Shield className="w-3 h-3 mr-1 text-indigo-300" />
              {role}
            </span>
          ))}
          {employee?.employee_code && (
            <span className="inline-flex items-center px-2.5 py-1 rounded-lg text-[11px] font-semibold bg-brand-500/20 text-brand-200 border border-brand-400/30">
              Code: {employee.employee_code}
            </span>
          )}
        </div>
      </div>

      {/* 2. SUMMARY METRICS CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        {/* Metric 1: Leave Balance Summary */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
              Available Leave
            </span>
            <div className="w-9 h-9 rounded-xl bg-indigo-50 border border-indigo-100 text-indigo-600 flex items-center justify-center">
              <CalendarDays className="w-4 h-4" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-2xl font-extrabold text-slate-900">{totalAvailableDays}</span>
            <span className="text-xs text-slate-500 font-medium">days available</span>
          </div>
          <div className="mt-3 flex items-center justify-between text-xs text-slate-500 pt-3 border-t border-slate-100">
            <span>Used: <strong className="text-slate-800">{totalUsedDays}</strong></span>
            <span>Pending: <strong className="text-amber-600">{totalPendingDays}</strong></span>
            <span>Total: <strong className="text-slate-800">{totalAllocatedDays}</strong></span>
          </div>
        </div>

        {/* Metric 2: Today's Attendance Clock-in/out */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
              Today's Attendance
            </span>
            <div className="w-9 h-9 rounded-xl bg-emerald-50 border border-emerald-100 text-emerald-600 flex items-center justify-center">
              <Clock className="w-4 h-4" />
            </div>
          </div>
          <div>
            {todayRecord ? (
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-sm font-bold text-slate-900 block">
                    {todayRecord.check_out ? 'Clocked Out' : 'Clocked In'}
                  </span>
                  <span className="text-xs text-slate-500">
                    {todayRecord.check_in
                      ? `In: ${new Date(todayRecord.check_in).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
                      : 'Logged'}
                    {todayRecord.work_hours ? ` (${todayRecord.work_hours} hrs)` : ''}
                  </span>
                </div>
                {!todayRecord.check_out && (
                  <button
                    onClick={handleCheckOut}
                    disabled={isClocking}
                    className="inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-semibold bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200 transition-colors"
                  >
                    <LogOut className="w-3.5 h-3.5 mr-1" />
                    Check Out
                  </button>
                )}
              </div>
            ) : (
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-sm font-bold text-slate-700 block">Not Checked In</span>
                  <span className="text-xs text-slate-500">Record attendance</span>
                </div>
                <button
                  onClick={handleCheckIn}
                  disabled={isClocking}
                  className="inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-700 shadow-sm transition-colors"
                >
                  <LogIn className="w-3.5 h-3.5 mr-1" />
                  Check In
                </button>
              </div>
            )}
          </div>
          {clockActionMessage && (
            <p className="text-[11px] text-brand-600 font-medium mt-2 pt-2 border-t border-slate-100 truncate">
              {clockActionMessage}
            </p>
          )}
        </div>

        {/* Metric 3: Department & Designation */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
              Department
            </span>
            <div className="w-9 h-9 rounded-xl bg-purple-50 border border-purple-100 text-purple-600 flex items-center justify-center">
              <Building2 className="w-4 h-4" />
            </div>
          </div>
          <div>
            <span className="text-sm font-bold text-slate-900 block truncate">
              {employee?.department?.name || 'Unassigned'}
            </span>
            <span className="text-xs text-slate-500 block truncate">
              {employee?.designation || 'Corporate Member'}
            </span>
          </div>
          <div className="mt-3 text-xs text-slate-500 pt-3 border-t border-slate-100 flex items-center justify-between">
            <span>Status:</span>
            <StatusBadge status={employee?.employment_status || 'ACTIVE'} size="sm" />
          </div>
        </div>

        {/* Metric 4: Account Security & RBAC */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:border-slate-300 transition-colors">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
              Access Scope
            </span>
            <div className="w-9 h-9 rounded-xl bg-blue-50 border border-blue-100 text-blue-600 flex items-center justify-center">
              <Shield className="w-4 h-4" />
            </div>
          </div>
          <div className="flex items-baseline space-x-2">
            <span className="text-2xl font-extrabold text-slate-900">
              {user?.permissions?.length || 0}
            </span>
            <span className="text-xs text-slate-500 font-medium">active permissions</span>
          </div>
          <div className="mt-3 text-xs text-slate-500 pt-3 border-t border-slate-100 flex items-center justify-between">
            <span>Roles Assigned:</span>
            <span className="font-semibold text-slate-800">{user?.roles?.length || 0}</span>
          </div>
        </div>
      </div>

      {/* 3. LEAVE BALANCES BREAKDOWN SECTION */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 gap-3">
          <div>
            <h2 className="text-base font-bold text-slate-900">Leave Balance Summary</h2>
            <p className="text-xs text-slate-500">
              Annual allocated leave allowances and remaining balances for {new Date().getFullYear()}
            </p>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={fetchBalances}
              disabled={isLoadingBalances}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              title="Refresh balances"
            >
              <RefreshCw className={`w-4 h-4 ${isLoadingBalances ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={() => setIsApplyModalOpen(true)}
              className="inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-semibold bg-brand-50 text-brand-700 hover:bg-brand-100 border border-brand-200 transition-colors"
            >
              <PlusCircle className="w-3.5 h-3.5 mr-1.5" />
              Apply Leave
            </button>
          </div>
        </div>

        {balanceError && (
          <div className="mt-4 flex items-center space-x-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
            <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
            <span>Failed to load leave balances: {balanceError}</span>
          </div>
        )}

        <div className="mt-5">
          {isLoadingBalances ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              <CardSkeleton rows={3} />
              <CardSkeleton rows={3} />
              <CardSkeleton rows={3} />
            </div>
          ) : balances.length > 0 ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {balances.map((balance) => {
                const available = balance.available_days || 0;
                const allocated = (balance.allocated_days || 0) + (balance.carried_forward_days || 0);
                const used = balance.used_days || 0;
                const pending = balance.pending_days || 0;
                const percentageUsed = allocated > 0 ? Math.min(100, Math.round((used / allocated) * 100)) : 0;

                return (
                  <div
                    key={balance.id}
                    className="p-4 rounded-xl border border-slate-200/90 bg-slate-50/40 hover:bg-white hover:border-indigo-200 hover:shadow-md transition-all"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <h3 className="text-sm font-bold text-slate-800">
                        {balance.leave_type?.name || `Leave Type #${balance.leave_type_id}`}
                      </h3>
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200 font-mono">
                        {balance.leave_type?.code || 'LEAVE'}
                      </span>
                    </div>

                    <div className="my-3 flex items-baseline justify-between">
                      <span className="text-2xl font-extrabold text-brand-700">{available}</span>
                      <span className="text-xs text-slate-500">days available</span>
                    </div>

                    {/* Progress Bar */}
                    <div className="w-full bg-slate-200 rounded-full h-1.5 overflow-hidden mb-3">
                      <div
                        className="bg-brand-600 h-1.5 rounded-full transition-all"
                        style={{ width: `${percentageUsed}%` }}
                      />
                    </div>

                    <div className="grid grid-cols-3 gap-1 pt-2 border-t border-slate-200/60 text-[11px] text-slate-500 text-center">
                      <div>
                        <span className="block text-slate-400">Allocated</span>
                        <strong className="text-slate-700">{allocated}</strong>
                      </div>
                      <div>
                        <span className="block text-slate-400">Used</span>
                        <strong className="text-slate-700">{used}</strong>
                      </div>
                      <div>
                        <span className="block text-slate-400">Pending</span>
                        <strong className={pending > 0 ? 'text-amber-600' : 'text-slate-700'}>
                          {pending}
                        </strong>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <EmptyState
              icon={CalendarDays}
              title="No Leave Balances Allocated"
              description="Your account currently has no active leave balances allocated for this calendar year. Please contact HR Operations."
              actionText="Apply for Leave"
              onAction={() => setIsApplyModalOpen(true)}
            />
          )}
        </div>
      </div>

      {/* 4. RECENT LEAVE REQUESTS & ATTENDANCE SNAPSHOT (2-COLUMN GRID) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Column 1: Recent Leave Requests */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h2 className="text-base font-bold text-slate-900">Recent Leave Requests</h2>
                <p className="text-xs text-slate-500">Your latest submitted leave applications</p>
              </div>
              <button
                onClick={fetchRecentRequests}
                disabled={isLoadingRequests}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
                title="Refresh requests"
              >
                <RefreshCw className={`w-4 h-4 ${isLoadingRequests ? 'animate-spin' : ''}`} />
              </button>
            </div>

            {requestError && (
              <div className="mt-4 flex items-center space-x-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
                <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                <span>Failed to load requests: {requestError}</span>
              </div>
            )}

            <div className="mt-4">
              {isLoadingRequests ? (
                <div className="space-y-3">
                  <CardSkeleton rows={2} />
                  <CardSkeleton rows={2} />
                </div>
              ) : recentRequests.length > 0 ? (
                <div className="divide-y divide-slate-100 overflow-hidden">
                  {recentRequests.map((req) => (
                    <div
                      key={req.id}
                      className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 hover:bg-slate-50/60 px-2 rounded-lg transition-colors"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center space-x-2">
                          <span className="text-sm font-semibold text-slate-800">
                            {req.leave_type?.name || `Leave #${req.leave_type_id}`}
                          </span>
                          <span className="text-xs text-slate-400">•</span>
                          <span className="text-xs font-medium text-slate-600">
                            {req.days_count} day(s)
                          </span>
                        </div>
                        <p className="text-xs text-slate-500">
                          {req.start_date} to {req.end_date}
                          {req.reason && <span className="text-slate-400"> — {req.reason}</span>}
                        </p>
                        {req.rejection_reason && (
                          <p className="text-[11px] text-rose-600 font-medium">
                            Remarks: {req.rejection_reason}
                          </p>
                        )}
                      </div>
                      <div className="shrink-0 self-start sm:self-center">
                        <StatusBadge status={req.status} size="sm" />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={Calendar}
                  title="No Leave Requests"
                  description="You have not submitted any leave requests yet."
                  actionText="Apply Now"
                  onAction={() => setIsApplyModalOpen(true)}
                />
              )}
            </div>
          </div>

          {recentRequests.length > 0 && (
            <div className="pt-4 border-t border-slate-100 mt-4">
              <Link
                to="/leaves"
                className="inline-flex items-center text-xs font-semibold text-brand-600 hover:text-brand-700"
              >
                View all leave history <ArrowRight className="w-3.5 h-3.5 ml-1" />
              </Link>
            </div>
          )}
        </div>

        {/* Column 2: Attendance Activity Log */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h2 className="text-base font-bold text-slate-900">Attendance Log</h2>
                <p className="text-xs text-slate-500">Recent check-in and working hours records</p>
              </div>
              <button
                onClick={fetchAttendance}
                disabled={isLoadingAttendance}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
                title="Refresh attendance"
              >
                <RefreshCw className={`w-4 h-4 ${isLoadingAttendance ? 'animate-spin' : ''}`} />
              </button>
            </div>

            {attendanceError && (
              <div className="mt-4 flex items-center space-x-2 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
                <AlertCircle className="w-4 h-4 text-rose-500 shrink-0" />
                <span>Failed to load attendance: {attendanceError}</span>
              </div>
            )}

            <div className="mt-4">
              {isLoadingAttendance ? (
                <div className="space-y-3">
                  <CardSkeleton rows={2} />
                  <CardSkeleton rows={2} />
                </div>
              ) : recentAttendance.length > 0 ? (
                <div className="divide-y divide-slate-100 overflow-hidden">
                  {recentAttendance.map((record) => (
                    <div
                      key={record.id}
                      className="py-3.5 flex items-center justify-between hover:bg-slate-50/60 px-2 rounded-lg transition-colors"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center space-x-2">
                          <span className="text-sm font-semibold text-slate-800">{record.date}</span>
                          <span className="text-xs text-slate-400">•</span>
                          <span className="text-xs font-semibold text-slate-600">
                            {record.work_hours !== null && record.work_hours !== undefined
                              ? `${record.work_hours} hrs`
                              : 'In Progress'}
                          </span>
                        </div>
                        <p className="text-xs text-slate-500">
                          In: {record.check_in ? new Date(record.check_in).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—'}
                          {' • '}
                          Out: {record.check_out ? new Date(record.check_out).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Pending'}
                        </p>
                      </div>
                      <StatusBadge status={record.status} size="sm" />
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={Clock}
                  title="No Attendance Records"
                  description="No attendance logged for this week yet. Use the Check In button above to record today's attendance."
                />
              )}
            </div>
          </div>

          <div className="pt-4 border-t border-slate-100 mt-4 flex items-center justify-between text-xs text-slate-500">
            <span>Daily standard: 8 hours</span>
            <span className="font-medium text-brand-600">Auto-calculated</span>
          </div>
        </div>
      </div>

      {/* 5. APPLY LEAVE MODAL QUICK ACTION */}
      <ApplyLeaveModal
        isOpen={isApplyModalOpen}
        onClose={() => setIsApplyModalOpen(false)}
        onSuccess={() => {
          fetchBalances();
          fetchRecentRequests();
        }}
        balances={balances}
      />
    </div>
  );
};
