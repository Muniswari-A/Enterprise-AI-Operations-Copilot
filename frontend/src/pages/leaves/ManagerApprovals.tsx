import React, { useState, useEffect, useCallback } from 'react';
import {
  CheckSquare,
  Filter,
  CheckCircle2,
  XCircle,
  Calendar,
  AlertCircle,
  Clock,
  User,
  MessageSquare,
  X,
} from 'lucide-react';
import { LeaveRequest, Employee } from '../../types';
import { hrApi } from '../../api/hr';
import { employeeApi } from '../../api/employees';
import { useAuth } from '../../context/AuthContext';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EmptyState } from '../../components/common/EmptyState';
import { CardSkeleton } from '../../components/common/LoadingSpinner';
import { formatApiError } from '../../api/client';

export const ManagerApprovals: React.FC = () => {
  const { user } = useAuth();

  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [employeesMap, setEmployeesMap] = useState<Record<number, Employee>>({});
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Status Filter (default PENDING)
  const [statusFilter, setStatusFilter] = useState<string>('PENDING');

  // Action Dialogs
  const [actionTarget, setActionTarget] = useState<LeaveRequest | null>(null);
  const [actionType, setActionType] = useState<'APPROVE' | 'REJECT' | null>(null);
  const [rejectionReason, setRejectionReason] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchApprovals = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const statusParam = statusFilter === 'ALL' ? undefined : statusFilter;
      const [requestsData, employeesData] = await Promise.all([
        hrApi.listLeaveRequests({ status: statusParam, limit: 100 }),
        employeeApi.listEmployees({ limit: 100 }),
      ]);

      setRequests(requestsData);

      const map: Record<number, Employee> = {};
      employeesData.items.forEach((e) => {
        map[e.id] = e;
      });
      setEmployeesMap(map);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    fetchApprovals();
  }, [fetchApprovals]);

  const handleOpenAction = (req: LeaveRequest, type: 'APPROVE' | 'REJECT') => {
    setActionTarget(req);
    setActionType(type);
    setRejectionReason('');
    setActionError(null);
  };

  const handleCloseAction = () => {
    setActionTarget(null);
    setActionType(null);
    setRejectionReason('');
    setActionError(null);
  };

  const handleSubmitAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actionTarget || !actionType) return;

    if (actionType === 'REJECT' && !rejectionReason.trim()) {
      setActionError('A rejection reason is mandatory when declining leave.');
      return;
    }

    setIsSubmitting(true);
    setActionError(null);

    try {
      await hrApi.actionLeaveRequest(actionTarget.id, {
        status: actionType === 'APPROVE' ? 'APPROVED' : 'REJECTED',
        rejection_reason: actionType === 'REJECT' ? rejectionReason.trim() : undefined,
      });

      handleCloseAction();
      fetchApprovals();
    } catch (err) {
      setActionError(formatApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-600 mb-1">
            <CheckSquare className="w-4 h-4" />
            <span>Supervisory Governance</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-800">Leave Approvals Dashboard</h1>
          <p className="text-xs text-slate-500 mt-1">
            Review, validate, and action incoming leave requests from reporting subordinates.
          </p>
        </div>

        {/* Status Filter */}
        <div className="flex items-center space-x-2">
          <Filter className="w-3.5 h-3.5 text-slate-400" />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
          >
            <option value="PENDING">Pending Review (Action Required)</option>
            <option value="APPROVED">Approved History</option>
            <option value="REJECTED">Rejected History</option>
            <option value="ALL">All Statuses</option>
          </select>
        </div>
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
        </div>
      )}

      {/* Approvals Table / Grid */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <span className="text-xs font-bold text-slate-800">
            {statusFilter === 'PENDING'
              ? `Awaiting Review (${requests.length})`
              : `Leave Requests (${requests.length})`}
          </span>
        </div>

        {isLoading ? (
          <div className="p-6">
            <CardSkeleton rows={5} />
          </div>
        ) : requests.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={CheckSquare}
              title="No leave requests requiring review"
              description="There are currently no subordinate leave applications matching this status."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Subordinate Employee</th>
                  <th className="py-3 px-4">Leave Category</th>
                  <th className="py-3 px-4">Requested Dates</th>
                  <th className="py-3 px-4">Days</th>
                  <th className="py-3 px-4">Employee Reason</th>
                  <th className="py-3 px-4">Current Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {requests.map((req) => {
                  const emp = employeesMap[req.employee_id];
                  const isPending = req.status === 'PENDING';

                  return (
                    <tr key={req.id} className="hover:bg-slate-50/80 transition-colors">
                      {/* Employee Info */}
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-2.5">
                          <div className="w-7 h-7 rounded-full bg-slate-100 border border-slate-200 text-slate-700 font-bold flex items-center justify-center text-xs">
                            <User className="w-3.5 h-3.5" />
                          </div>
                          <div>
                            <div className="font-bold text-slate-900">
                              {emp ? emp.full_name : `Employee #${req.employee_id}`}
                            </div>
                            <div className="text-[11px] text-slate-400 font-mono">
                              {emp?.employee_code || `ID #${req.employee_id}`} •{' '}
                              {emp?.department?.name || 'Staff'}
                            </div>
                          </div>
                        </div>
                      </td>

                      {/* Leave Type */}
                      <td className="py-3 px-4">
                        <span className="font-semibold text-slate-800">
                          {req.leave_type?.name || 'Leave'}
                        </span>
                        <div className="text-[10px] text-slate-400 font-mono">
                          {req.leave_type?.code || ''}
                        </div>
                      </td>

                      {/* Dates */}
                      <td className="py-3 px-4 font-mono text-slate-700">
                        {req.start_date} <span className="text-slate-400">to</span> {req.end_date}
                      </td>

                      {/* Days Count */}
                      <td className="py-3 px-4">
                        <span className="font-bold text-brand-600 bg-brand-50 px-2 py-0.5 rounded-md border border-brand-200 text-[11px]">
                          {req.days_count} day{req.days_count > 1 ? 's' : ''}
                        </span>
                      </td>

                      {/* Reason */}
                      <td className="py-3 px-4 text-slate-600 max-w-xs truncate">
                        {req.reason || <span className="text-slate-400 italic">None provided</span>}
                      </td>

                      {/* Status */}
                      <td className="py-3 px-4">
                        <StatusBadge status={req.status} size="sm" />
                      </td>

                      {/* Actions */}
                      <td className="py-3 px-4 text-right">
                        {isPending ? (
                          <div className="flex items-center justify-end space-x-1.5">
                            <button
                              onClick={() => handleOpenAction(req, 'APPROVE')}
                              className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white hover:bg-emerald-700 text-[11px] font-semibold transition-colors shadow-sm shadow-emerald-500/20"
                            >
                              Approve
                            </button>
                            <button
                              onClick={() => handleOpenAction(req, 'REJECT')}
                              className="px-2.5 py-1 rounded-lg bg-white border border-rose-200 text-rose-600 hover:bg-rose-50 text-[11px] font-semibold transition-colors shadow-sm"
                            >
                              Reject
                            </button>
                          </div>
                        ) : (
                          <span className="text-[11px] text-slate-400 italic">
                            Actioned ({req.status})
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Action Dialog (Approve / Reject) */}
      {actionTarget && actionType && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            {/* Header */}
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
              <div className="flex items-center space-x-3">
                <div
                  className={`w-9 h-9 rounded-xl flex items-center justify-center font-bold ${
                    actionType === 'APPROVE'
                      ? 'bg-emerald-50 border border-emerald-100 text-emerald-600'
                      : 'bg-rose-50 border border-rose-100 text-rose-600'
                  }`}
                >
                  {actionType === 'APPROVE' ? (
                    <CheckCircle2 className="w-5 h-5" />
                  ) : (
                    <XCircle className="w-5 h-5" />
                  )}
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-800">
                    {actionType === 'APPROVE' ? 'Approve Leave Request' : 'Reject Leave Request'}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {employeesMap[actionTarget.employee_id]?.full_name ||
                      `Employee #${actionTarget.employee_id}`}{' '}
                    • {actionTarget.days_count} days
                  </p>
                </div>
              </div>
              <button
                onClick={handleCloseAction}
                className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Error banner */}
            {actionError && (
              <div className="mx-6 mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
                <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
                <div className="flex-1 font-medium leading-relaxed">{actionError}</div>
              </div>
            )}

            {/* Form */}
            <form onSubmit={handleSubmitAction} className="p-6 space-y-4">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80 text-xs space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-slate-400">Duration:</span>
                  <span className="font-semibold text-slate-800">
                    {actionTarget.start_date} to {actionTarget.end_date} ({actionTarget.days_count}{' '}
                    days)
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Category:</span>
                  <span className="font-semibold text-slate-800">
                    {actionTarget.leave_type?.name}
                  </span>
                </div>
                <div className="pt-1 text-slate-600">
                  <span className="text-slate-400 block">Reason:</span>
                  <p className="italic">{actionTarget.reason || 'None provided'}</p>
                </div>
              </div>

              {actionType === 'REJECT' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Rejection Reason <span className="text-rose-500">*</span>
                  </label>
                  <textarea
                    value={rejectionReason}
                    onChange={(e) => setRejectionReason(e.target.value)}
                    required
                    rows={3}
                    placeholder="Provide a clear operational explanation for declining this request..."
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-rose-500/20 focus:border-rose-500 resize-none"
                  />
                </div>
              )}

              {actionType === 'APPROVE' && (
                <p className="text-xs text-slate-500 leading-relaxed">
                  Approving this request will mark it as approved and deduct{' '}
                  <strong>{actionTarget.days_count} days</strong> from the subordinate&apos;s
                  entitled leave balance.
                </p>
              )}

              {/* Actions */}
              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-slate-100">
                <button
                  type="button"
                  onClick={handleCloseAction}
                  disabled={isSubmitting}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className={`px-4 py-2 text-xs font-semibold text-white rounded-xl transition-all shadow-sm disabled:opacity-50 ${
                    actionType === 'APPROVE'
                      ? 'bg-emerald-600 hover:bg-emerald-700 shadow-emerald-500/20'
                      : 'bg-rose-600 hover:bg-rose-700 shadow-rose-500/20'
                  }`}
                >
                  {isSubmitting
                    ? 'Processing...'
                    : actionType === 'APPROVE'
                    ? 'Confirm Approval'
                    : 'Confirm Rejection'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
