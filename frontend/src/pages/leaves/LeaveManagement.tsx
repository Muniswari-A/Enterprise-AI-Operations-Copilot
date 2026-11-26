import React, { useState, useEffect, useCallback } from 'react';
import {
  CalendarDays,
  Plus,
  Filter,
  Clock,
  CheckCircle2,
  XCircle,
  AlertCircle,
  Calendar,
  X,
  RotateCcw,
} from 'lucide-react';
import { LeaveBalance, LeaveRequest } from '../../types';
import { hrApi } from '../../api/hr';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EmptyState } from '../../components/common/EmptyState';
import { CardSkeleton } from '../../components/common/LoadingSpinner';
import { ApplyLeaveModal } from '../../components/common/ApplyLeaveModal';
import { formatApiError } from '../../api/client';

export const LeaveManagement: React.FC = () => {
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [requests, setRequests] = useState<LeaveRequest[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Status Filter
  const [statusFilter, setStatusFilter] = useState<string>('ALL');

  // Modals
  const [isApplyModalOpen, setIsApplyModalOpen] = useState<boolean>(false);
  const [requestToCancel, setRequestToCancel] = useState<LeaveRequest | null>(null);
  const [isCancelling, setIsCancelling] = useState<boolean>(false);

  const fetchLeaveData = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const [balancesData, requestsData] = await Promise.all([
        hrApi.getMyLeaveBalances(),
        hrApi.getMyLeaveRequests(50),
      ]);
      setBalances(balancesData);
      setRequests(requestsData);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchLeaveData();
  }, [fetchLeaveData]);

  // Client filter by status
  const filteredRequests =
    statusFilter === 'ALL'
      ? requests
      : requests.filter((r) => r.status.toUpperCase() === statusFilter.toUpperCase());

  const handleCancelRequest = async () => {
    if (!requestToCancel) return;
    setIsCancelling(true);
    try {
      await hrApi.cancelLeaveRequest(requestToCancel.id);
      setRequestToCancel(null);
      fetchLeaveData();
    } catch (err) {
      alert(formatApiError(err));
    } finally {
      setIsCancelling(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-600 mb-1">
            <CalendarDays className="w-4 h-4" />
            <span>Time Off & Entitlements</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-800">Leave Management</h1>
          <p className="text-xs text-slate-500 mt-1">
            View allocated leave quotas, submit time-off requests, and monitor approval progress.
          </p>
        </div>

        <button
          onClick={() => setIsApplyModalOpen(true)}
          className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-xl bg-brand-600 text-white hover:bg-brand-700 active:bg-brand-800 transition-all shadow-sm shadow-brand-500/20"
        >
          <Plus className="w-4 h-4 mr-1.5" />
          Apply for Leave
        </button>
      </div>

      {/* Error Alert */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
        </div>
      )}

      {/* Leave Balance Quotas Summary */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold text-slate-800">Available Leave Quotas</h2>
        {isLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <CardSkeleton rows={3} />
            <CardSkeleton rows={3} />
            <CardSkeleton rows={3} />
          </div>
        ) : balances.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-200/80 p-6 text-center text-xs text-slate-500">
            No active leave balance allocations found for your account. Please contact HR.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {balances.map((b) => {
              const totalAllocated = b.allocated_days + b.carried_forward_days;
              const usedPercent = totalAllocated > 0 ? (b.used_days / totalAllocated) * 100 : 0;
              return (
                <div
                  key={b.id}
                  className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-800 text-sm">
                      {b.leave_type?.name || 'Leave Type'}
                    </span>
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded bg-brand-50 text-brand-700 border border-brand-200">
                      {b.leave_type?.code || 'LV'}
                    </span>
                  </div>

                  <div>
                    <div className="text-2xl font-black text-brand-700">
                      {b.available_days}{' '}
                      <span className="text-xs font-medium text-slate-500">days left</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      {b.used_days} used • {b.pending_days} pending
                    </div>
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-slate-100 rounded-full h-1.5 overflow-hidden">
                    <div
                      className="bg-brand-600 h-1.5 rounded-full transition-all duration-300"
                      style={{ width: `${Math.min(usedPercent, 100)}%` }}
                    />
                  </div>

                  <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1">
                    <span>Total: {totalAllocated} days</span>
                    <span>Year: {b.year}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Leave Requests History */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-bold text-slate-800">My Leave Request History</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Track status, dates, reviewer actions, and reasons for all submitted applications.
            </p>
          </div>

          {/* Filter */}
          <div className="flex items-center space-x-2">
            <Filter className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 rounded-xl border border-slate-200 text-xs text-slate-700 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="ALL">All Statuses</option>
              <option value="PENDING">Pending Review</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
          </div>
        </div>

        {isLoading ? (
          <div className="p-6">
            <CardSkeleton rows={4} />
          </div>
        ) : filteredRequests.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={CalendarDays}
              title="No leave requests found"
              description="You have not submitted any leave applications matching the selected criteria."
              actionText="Apply for Leave"
              onAction={() => setIsApplyModalOpen(true)}
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Leave Type</th>
                  <th className="py-3 px-4">Dates & Duration</th>
                  <th className="py-3 px-4">Reason</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Reviewer Notes</th>
                  <th className="py-3 px-4">Submitted At</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {filteredRequests.map((req) => (
                  <tr key={req.id} className="hover:bg-slate-50/80 transition-colors">
                    {/* Leave Type */}
                    <td className="py-3 px-4 font-semibold text-slate-900">
                      {req.leave_type?.name || 'General Leave'}
                      <div className="text-[10px] text-slate-400 font-mono">
                        {req.leave_type?.code || `ID #${req.leave_type_id}`}
                      </div>
                    </td>

                    {/* Dates */}
                    <td className="py-3 px-4">
                      <div className="flex items-center space-x-1.5 font-medium text-slate-800">
                        <Calendar className="w-3.5 h-3.5 text-slate-400" />
                        <span>
                          {req.start_date} to {req.end_date}
                        </span>
                      </div>
                      <span className="text-[11px] text-brand-600 font-bold">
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

                    {/* Rejection / Reviewer notes */}
                    <td className="py-3 px-4 text-slate-500 text-[11px] max-w-xs truncate">
                      {req.rejection_reason ? (
                        <span className="text-rose-600 font-medium">{req.rejection_reason}</span>
                      ) : req.status === 'APPROVED' ? (
                        <span className="text-emerald-600">Approved by manager</span>
                      ) : (
                        <span className="text-slate-400 italic">—</span>
                      )}
                    </td>

                    {/* Submitted At */}
                    <td className="py-3 px-4 text-slate-400 font-mono text-[11px]">
                      {req.created_at ? new Date(req.created_at).toLocaleDateString() : 'N/A'}
                    </td>

                    {/* Actions */}
                    <td className="py-3 px-4 text-right">
                      {req.status === 'PENDING' && (
                        <button
                          onClick={() => setRequestToCancel(req)}
                          className="inline-flex items-center px-2.5 py-1 rounded-lg text-rose-600 hover:text-rose-700 hover:bg-rose-50 border border-rose-200 text-[11px] font-semibold transition-colors"
                        >
                          <RotateCcw className="w-3 h-3 mr-1" />
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Apply Leave Modal */}
      <ApplyLeaveModal
        isOpen={isApplyModalOpen}
        onClose={() => setIsApplyModalOpen(false)}
        onSuccess={() => fetchLeaveData()}
        balances={balances}
      />

      {/* Cancel Request Confirmation Dialog */}
      {requestToCancel && (
        <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-150">
            <div className="p-6 space-y-4">
              <div className="w-10 h-10 rounded-xl bg-rose-50 border border-rose-100 text-rose-600 flex items-center justify-center font-bold">
                <RotateCcw className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-800">Cancel Leave Application</h3>
              <p className="text-xs text-slate-600 leading-relaxed">
                Are you sure you want to cancel your pending leave request for{' '}
                <strong>
                  {requestToCancel.start_date} to {requestToCancel.end_date}
                </strong>{' '}
                ({requestToCancel.days_count} days)? Your reserved balance will be immediately
                restored.
              </p>
            </div>
            <div className="flex items-center justify-end space-x-3 px-6 py-4 border-t border-slate-100 bg-slate-50/50">
              <button
                type="button"
                onClick={() => setRequestToCancel(null)}
                disabled={isCancelling}
                className="px-4 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors"
              >
                Keep Request
              </button>
              <button
                type="button"
                onClick={handleCancelRequest}
                disabled={isCancelling}
                className="px-4 py-2 text-xs font-semibold text-white bg-rose-600 hover:bg-rose-700 rounded-xl transition-all shadow-sm shadow-rose-500/20 disabled:opacity-50"
              >
                {isCancelling ? 'Cancelling...' : 'Confirm Cancellation'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
