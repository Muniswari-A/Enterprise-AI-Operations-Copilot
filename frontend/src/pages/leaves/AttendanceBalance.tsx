import React, { useState, useEffect, useCallback } from 'react';
import {
  Clock,
  LogIn,
  LogOut,
  CalendarDays,
  ShieldCheck,
  AlertCircle,
  CheckCircle2,
  Calendar,
} from 'lucide-react';
import { AttendanceRecord, LeaveBalance } from '../../types';
import { hrApi } from '../../api/hr';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EmptyState } from '../../components/common/EmptyState';
import { CardSkeleton } from '../../components/common/LoadingSpinner';
import { formatApiError } from '../../api/client';

export const AttendanceBalance: React.FC = () => {
  const [attendanceLogs, setAttendanceLogs] = useState<AttendanceRecord[]>([]);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Clock in/out states
  const [isClocking, setIsClocking] = useState<boolean>(false);
  const [clockNotes, setClockNotes] = useState<string>('');

  const fetchAttendanceAndBalances = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [attData, balancesData] = await Promise.all([
        hrApi.getMyAttendance(15),
        hrApi.getMyLeaveBalances(),
      ]);
      setAttendanceLogs(attData);
      setBalances(balancesData);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAttendanceAndBalances();
  }, [fetchAttendanceAndBalances]);

  // Determine today's record
  const todayStr = new Date().toISOString().split('T')[0];
  const todayRecord = attendanceLogs.find((r) => r.date === todayStr);

  const handleCheckIn = async () => {
    setIsClocking(true);
    setErrorMessage(null);
    try {
      await hrApi.checkInAttendance(clockNotes);
      setClockNotes('');
      fetchAttendanceAndBalances();
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsClocking(false);
    }
  };

  const handleCheckOut = async () => {
    setIsClocking(true);
    setErrorMessage(null);
    try {
      await hrApi.checkOutAttendance(clockNotes);
      setClockNotes('');
      fetchAttendanceAndBalances();
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsClocking(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-600 mb-1">
            <Clock className="w-4 h-4" />
            <span>Attendance & Time Allocation</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-800">Attendance & Leave Ledger</h1>
          <p className="text-xs text-slate-500 mt-1">
            Record daily work hours, check attendance status, and audit leave balance allocations.
          </p>
        </div>
      </div>

      {/* Error Banner */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
        </div>
      )}

      {/* Grid: Quick Clock-In / Clock-Out Card + Today Snapshot */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Clock In / Out Action Card */}
        <div className="md:col-span-1 bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
              <Clock className="w-4 h-4 text-brand-600" />
              <h2 className="text-sm font-bold text-slate-800">Daily Punch Station</h2>
            </div>

            <div className="mt-4 space-y-3">
              <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs">
                <span className="text-slate-500">Date:</span>
                <span className="font-mono font-bold text-slate-800">{todayStr}</span>
              </div>

              <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs">
                <span className="text-slate-500">Today&apos;s Status:</span>
                {todayRecord ? (
                  <StatusBadge status={todayRecord.status} size="sm" />
                ) : (
                  <span className="text-slate-400 italic">Not Clocked In</span>
                )}
              </div>

              {todayRecord && (
                <div className="p-3 rounded-xl bg-brand-50 border border-brand-100 text-xs text-brand-800 space-y-1">
                  <div className="flex justify-between">
                    <span>In: {todayRecord.check_in?.split('T')[1]?.slice(0, 8) || 'N/A'}</span>
                    <span>Out: {todayRecord.check_out?.split('T')[1]?.slice(0, 8) || 'Active'}</span>
                  </div>
                  {todayRecord.work_hours && (
                    <div className="font-bold text-right pt-1 border-t border-brand-200/60">
                      Logged: {todayRecord.work_hours} hrs
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="space-y-2 pt-2">
            {!todayRecord ? (
              <button
                onClick={handleCheckIn}
                disabled={isClocking}
                className="w-full flex items-center justify-center space-x-2 py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs shadow-sm shadow-emerald-500/20 transition-all disabled:opacity-50"
              >
                <LogIn className="w-4 h-4" />
                <span>{isClocking ? 'Clocking in...' : 'Clock In Now'}</span>
              </button>
            ) : !todayRecord.check_out ? (
              <button
                onClick={handleCheckOut}
                disabled={isClocking}
                className="w-full flex items-center justify-center space-x-2 py-2.5 px-4 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs shadow-sm shadow-rose-500/20 transition-all disabled:opacity-50"
              >
                <LogOut className="w-4 h-4" />
                <span>{isClocking ? 'Clocking out...' : 'Clock Out Now'}</span>
              </button>
            ) : (
              <div className="p-3 rounded-xl bg-slate-100 text-center text-xs font-semibold text-slate-600">
                Completed for today
              </div>
            )}
          </div>
        </div>

        {/* Leave Ledger Cards (2 cols) */}
        <div className="md:col-span-2 bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <CalendarDays className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Entitlement & Balance Ledger</h2>
          </div>

          {isLoading ? (
            <CardSkeleton rows={3} />
          ) : balances.length === 0 ? (
            <div className="p-4 text-xs text-slate-400 italic">No balance records allocated.</div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {balances.map((b) => (
                <div
                  key={b.id}
                  className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2 text-xs"
                >
                  <div className="flex justify-between items-center">
                    <strong className="text-slate-800">{b.leave_type?.name}</strong>
                    <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-brand-100 text-brand-800 font-bold">
                      {b.leave_type?.code}
                    </span>
                  </div>
                  <div className="text-lg font-black text-brand-700">
                    {b.available_days} days available
                  </div>
                  <div className="text-[11px] text-slate-500 space-y-0.5">
                    <div>Allocated: {b.allocated_days} days</div>
                    <div>Carried Forward: {b.carried_forward_days} days</div>
                    <div>Used: {b.used_days} days | Pending: {b.pending_days} days</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Attendance History Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100">
          <h2 className="text-sm font-bold text-slate-800">Recent Attendance Logs</h2>
        </div>

        {isLoading ? (
          <div className="p-6">
            <CardSkeleton rows={4} />
          </div>
        ) : attendanceLogs.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={Clock}
              title="No attendance activity"
              description="No attendance clock-ins have been logged yet."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Clock In</th>
                  <th className="py-3 px-4">Clock Out</th>
                  <th className="py-3 px-4">Work Hours</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Audit Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {attendanceLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4 font-mono font-semibold text-slate-800">
                      {log.date}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-600">
                      {log.check_in ? log.check_in.split('T')[1]?.slice(0, 8) : '—'}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-600">
                      {log.check_out ? log.check_out.split('T')[1]?.slice(0, 8) : 'Active'}
                    </td>
                    <td className="py-3 px-4 font-mono">
                      {log.work_hours ? `${log.work_hours} hrs` : '—'}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge status={log.status} size="sm" />
                    </td>
                    <td className="py-3 px-4 text-slate-500 italic text-[11px]">
                      {log.notes || 'Normal punch'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
