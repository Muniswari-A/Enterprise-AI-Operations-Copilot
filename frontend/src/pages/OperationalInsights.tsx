import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { insightsApi } from '../api/insights';
import { OperationalInsightsResponse } from '../types';
import { formatApiError } from '../api/client';
import {
  TrendingUp,
  Clock,
  CalendarDays,
  CheckSquare,
  Building2,
  AlertCircle,
  RefreshCw,
  ShieldAlert,
  Info,
  ArrowRight,
  User,
  Users,
} from 'lucide-react';

export const OperationalInsights: React.FC = () => {
  const [data, setData] = useState<OperationalInsightsResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const fetchInsights = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await insightsApi.getOperationalInsights();
      setData(res);
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchInsights();
  }, [fetchInsights]);

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200/80 pb-5">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Operational Insights
            </h1>
            {data && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wider ${
                  data.scope === 'ORGANIZATION'
                    ? 'bg-purple-100 text-purple-700 border border-purple-200'
                    : data.scope === 'MANAGER'
                    ? 'bg-blue-100 text-blue-700 border border-blue-200'
                    : 'bg-emerald-100 text-emerald-700 border border-emerald-200'
                }`}
              >
                {data.scope} SCOPE
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-slate-500">
            {data?.role_description || 'Real-time deterministic operations & workforce metrics directly from SQLite records.'}
          </p>
        </div>

        <button
          onClick={fetchInsights}
          disabled={isLoading}
          className="inline-flex items-center space-x-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Metrics</span>
        </button>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 flex items-center space-x-3">
          <AlertCircle className="h-5 w-5 text-red-500 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Loading Skeleton */}
      {isLoading && !data && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 animate-pulse">
          <div className="h-36 rounded-2xl bg-slate-100 border border-slate-200"></div>
          <div className="h-36 rounded-2xl bg-slate-100 border border-slate-200"></div>
          <div className="h-36 rounded-2xl bg-slate-100 border border-slate-200"></div>
        </div>
      )}

      {data && (
        <>
          {/* Metadata & Audit Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 border border-slate-200/80 px-4 py-3 text-xs text-slate-600">
            <div className="flex items-center space-x-2">
              <CalendarDays className="h-4 w-4 text-slate-400" />
              <span>
                <strong>Analyzed Window:</strong> {data.date_range}
              </span>
            </div>
            <div className="flex items-center space-x-2">
              <Clock className="h-4 w-4 text-slate-400" />
              <span>
                <strong>Computed At:</strong> {new Date(data.calculated_at).toLocaleString()}
              </span>
            </div>
          </div>

          {/* Top Level Metric Cards: Attendance Summary */}
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-3 flex items-center space-x-2">
              <Clock className="h-4 w-4 text-indigo-500" />
              <span>Attendance & Work Records</span>
            </h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-slate-500">Total Logs</span>
                <p className="mt-1 text-2xl font-bold text-slate-900">{data.attendance.total_records}</p>
                <span className="text-[11px] text-slate-400">Recorded sessions</span>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-emerald-600">Present</span>
                <p className="mt-1 text-2xl font-bold text-emerald-700">{data.attendance.present_count}</p>
                <span className="text-[11px] text-slate-400">Full working days</span>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-amber-600">Half-Day</span>
                <p className="mt-1 text-2xl font-bold text-amber-700">{data.attendance.half_day_count}</p>
                <span className="text-[11px] text-slate-400">Partial work logs</span>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-rose-600">Absent</span>
                <p className="mt-1 text-2xl font-bold text-rose-700">{data.attendance.absent_count}</p>
                <span className="text-[11px] text-slate-400">Absences logged</span>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-purple-600">Late Check-ins</span>
                <p className="mt-1 text-2xl font-bold text-purple-700">{data.attendance.late_arrivals_count}</p>
                <span className="text-[11px] text-slate-400">Past core start time</span>
              </div>
              <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
                <span className="text-xs font-medium text-indigo-600">Avg Hours / Day</span>
                <p className="mt-1 text-2xl font-bold text-indigo-700">{data.attendance.average_work_hours}h</p>
                <span className="text-[11px] text-slate-400">Total: {data.attendance.total_work_hours}h</span>
              </div>
            </div>
          </div>

          {/* Leave Utilization Summary */}
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-3 flex items-center space-x-2">
              <CalendarDays className="h-4 w-4 text-emerald-500" />
              <span>Leave Allocation & Utilization</span>
            </h2>
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-5">
              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm flex flex-col justify-between">
                <div>
                  <span className="text-xs font-medium text-slate-500">Utilization Rate</span>
                  <div className="mt-2 flex items-baseline space-x-2">
                    <p className="text-3xl font-extrabold text-slate-900">
                      {data.leave_utilization.utilization_rate_percentage}%
                    </p>
                    <span className="text-xs text-slate-400">of allocated quota</span>
                  </div>
                  <div className="mt-3 w-full bg-slate-100 rounded-full h-2 overflow-hidden">
                    <div
                      className="bg-emerald-500 h-2 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, data.leave_utilization.utilization_rate_percentage)}%` }}
                    ></div>
                  </div>
                </div>

                <div className="mt-6 pt-4 border-t border-slate-100 grid grid-cols-3 gap-2 text-center">
                  <div>
                    <span className="text-[11px] text-slate-400">Allocated</span>
                    <p className="text-sm font-bold text-slate-800">{data.leave_utilization.total_allocated_days}d</p>
                  </div>
                  <div>
                    <span className="text-[11px] text-slate-400">Used</span>
                    <p className="text-sm font-bold text-emerald-600">{data.leave_utilization.total_used_days}d</p>
                  </div>
                  <div>
                    <span className="text-[11px] text-slate-400">Available</span>
                    <p className="text-sm font-bold text-indigo-600">{data.leave_utilization.total_available_days}d</p>
                  </div>
                </div>
              </div>

              {/* Breakdown Table */}
              <div className="lg:col-span-3 rounded-2xl border border-slate-200/80 bg-white overflow-hidden shadow-sm">
                <div className="px-5 py-3.5 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Breakdown by Leave Type
                  </h3>
                  <span className="text-[11px] text-slate-400">
                    {data.leave_utilization.by_type.length} Types Configured
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50/75 text-slate-500 border-b border-slate-100 font-semibold">
                      <tr>
                        <th className="px-4 py-2.5">Leave Type</th>
                        <th className="px-4 py-2.5 text-right">Allocated</th>
                        <th className="px-4 py-2.5 text-right">Used</th>
                        <th className="px-4 py-2.5 text-right">Pending Review</th>
                        <th className="px-4 py-2.5 text-right">Remaining Balance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {data.leave_utilization.by_type.length === 0 ? (
                        <tr>
                          <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                            No leave balance records found in the database.
                          </td>
                        </tr>
                      ) : (
                        data.leave_utilization.by_type.map((t, idx) => (
                          <tr key={idx} className="hover:bg-slate-50/50 transition-colors">
                            <td className="px-4 py-3 font-medium text-slate-900">{t.leave_type}</td>
                            <td className="px-4 py-3 text-right">{t.allocated_days} days</td>
                            <td className="px-4 py-3 text-right text-emerald-600 font-semibold">{t.used_days} days</td>
                            <td className="px-4 py-3 text-right text-amber-600">{t.pending_days} days</td>
                            <td className="px-4 py-3 text-right text-indigo-700 font-bold">{t.available_days} days</td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          </div>

          {/* Pending Approvals Queue (Manager & HR Scope) */}
          {data.scope !== 'EMPLOYEE' && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center space-x-2">
                  <CheckSquare className="h-4 w-4 text-blue-500" />
                  <span>Pending Leave Approvals Queue ({data.pending_approvals_count})</span>
                </h2>
                <Link
                  to="/approvals"
                  className="text-xs font-semibold text-brand-600 hover:text-brand-700 inline-flex items-center space-x-1"
                >
                  <span>Go to Manager Approvals</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <div className="rounded-2xl border border-slate-200/80 bg-white overflow-hidden shadow-sm">
                {data.pending_approvals.length === 0 ? (
                  <div className="p-8 text-center text-slate-400 text-xs">
                    No pending approval requests in your reporting scope.
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50/75 text-slate-500 border-b border-slate-100 font-semibold">
                        <tr>
                          <th className="px-4 py-2.5">Employee</th>
                          <th className="px-4 py-2.5">Leave Type</th>
                          <th className="px-4 py-2.5">Dates</th>
                          <th className="px-4 py-2.5 text-right">Days</th>
                          <th className="px-4 py-2.5">Reason</th>
                          <th className="px-4 py-2.5 text-right">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-slate-700">
                        {data.pending_approvals.map((req) => (
                          <tr key={req.request_id} className="hover:bg-slate-50/50">
                            <td className="px-4 py-3">
                              <span className="font-semibold text-slate-900 block">{req.employee_name}</span>
                              <span className="text-[10px] text-slate-400 font-mono">{req.employee_code}</span>
                            </td>
                            <td className="px-4 py-3">{req.leave_type}</td>
                            <td className="px-4 py-3 font-mono text-[11px]">
                              {req.start_date} to {req.end_date}
                            </td>
                            <td className="px-4 py-3 text-right font-bold text-slate-800">{req.days_count}d</td>
                            <td className="px-4 py-3 text-slate-500 max-w-xs truncate">{req.reason || 'None provided'}</td>
                            <td className="px-4 py-3 text-right">
                              <Link
                                to="/approvals"
                                className="inline-flex items-center rounded-lg bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                              >
                                Review
                              </Link>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Department Operational Breakdown (Organization / HR Admin Scope Only) */}
          {data.department_summaries && (
            <div>
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-3 flex items-center space-x-2">
                <Building2 className="h-4 w-4 text-purple-500" />
                <span>Department Operational Breakdown</span>
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {data.department_summaries.map((dept) => (
                  <div
                    key={dept.department_id}
                    className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm hover:border-slate-300 transition-colors"
                  >
                    <div className="flex items-center justify-between mb-3">
                      <h3 className="font-bold text-slate-900 text-sm">{dept.department_name}</h3>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-mono font-bold text-slate-600">
                        {dept.department_code}
                      </span>
                    </div>

                    <div className="grid grid-cols-3 gap-2 text-center pt-3 border-t border-slate-100">
                      <div>
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Headcount</span>
                        <p className="text-lg font-bold text-slate-900">{dept.headcount}</p>
                      </div>
                      <div>
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Leave Days</span>
                        <p className="text-lg font-bold text-emerald-600">{dept.total_leave_days_used}d</p>
                      </div>
                      <div>
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Logs</span>
                        <p className="text-lg font-bold text-indigo-600">{dept.attendance_records_count}</p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Data Limitations & Integrity Disclaimer */}
          <div className="rounded-2xl border border-amber-200/70 bg-amber-50/50 p-4 text-xs text-amber-800 space-y-1.5">
            <div className="flex items-center space-x-2 font-bold text-amber-900">
              <Info className="h-4 w-4 text-amber-600" />
              <span>Data Integrity & Audit Verification Notice</span>
            </div>
            <ul className="list-disc list-inside space-y-1 text-amber-700">
              {data.data_limitations.map((lim, idx) => (
                <li key={idx}>{lim}</li>
              ))}
              <li>
                Metrics are computed deterministically via backend SQLite queries. No speculative productivity or attrition projections are generated.
              </li>
            </ul>
          </div>
        </>
      )}
    </div>
  );
};
