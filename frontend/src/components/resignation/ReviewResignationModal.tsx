import React, { useState, useEffect } from 'react';
import {
  X,
  Calendar,
  AlertCircle,
  CheckCircle2,
  Loader2,
  FileCheck,
  ShieldAlert,
  AlertTriangle,
} from 'lucide-react';
import { resignationApi } from '../../api/resignation';
import { ResignationRequest, ResignationStatus, ResignationReviewRequest } from '../../types';
import { formatApiError } from '../../api/client';

interface ReviewResignationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  resignation: ResignationRequest | null;
  employeeName?: string;
  employeeCode?: string;
  isHrAdmin: boolean;
  isManager: boolean;
}

export const ReviewResignationModal: React.FC<ReviewResignationModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  resignation,
  employeeName,
  employeeCode,
  isHrAdmin,
}) => {
  const [targetStatus, setTargetStatus] = useState<ResignationStatus>('UNDER_REVIEW');
  const [managerFeedback, setManagerFeedback] = useState<string>('');
  const [hrFeedback, setHrFeedback] = useState<string>('');
  const [confirmedLastWorkingDay, setConfirmedLastWorkingDay] = useState<string>('');
  const [exitInterviewCompleted, setExitInterviewCompleted] = useState<boolean>(false);
  const [companyAssetsReturned, setCompanyAssetsReturned] = useState<boolean>(false);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen && resignation) {
      setErrorMessage(null);
      setManagerFeedback(resignation.manager_feedback || '');
      setHrFeedback(resignation.hr_feedback || '');
      setConfirmedLastWorkingDay(
        resignation.confirmed_last_working_day || resignation.proposed_last_working_day || ''
      );
      setExitInterviewCompleted(!!resignation.exit_interview_completed);
      setCompanyAssetsReturned(!!resignation.company_assets_returned);

      // Default target status based on role and current state
      if (!isHrAdmin) {
        setTargetStatus('UNDER_REVIEW');
      } else {
        if (resignation.status === 'SUBMITTED' || resignation.status === 'UNDER_REVIEW') {
          setTargetStatus('APPROVED');
        } else if (resignation.status === 'APPROVED') {
          setTargetStatus('COMPLETED');
        } else {
          setTargetStatus('UNDER_REVIEW');
        }
      }
    }
  }, [isOpen, resignation, isHrAdmin]);

  if (!isOpen || !resignation) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    // Validation
    if (!isHrAdmin && targetStatus !== 'UNDER_REVIEW') {
      setErrorMessage('Managers are authorized to review and move status to Under Review only.');
      return;
    }

    if (isHrAdmin && targetStatus === 'REJECTED' && !hrFeedback.trim()) {
      setErrorMessage('HR feedback is required when rejecting a resignation request.');
      return;
    }

    // Requirement: Validate offboarding checklist before allowing final completion
    if (targetStatus === 'COMPLETED') {
      if (!exitInterviewCompleted || !companyAssetsReturned) {
        setErrorMessage(
          'Both Exit Interview and Company Assets Return must be completed before finalizing separation.'
        );
        return;
      }
    }

    const payload: ResignationReviewRequest = {
      status: targetStatus,
    };

    if (!isHrAdmin) {
      payload.manager_feedback = managerFeedback.trim() || undefined;
    } else {
      if (managerFeedback.trim()) payload.manager_feedback = managerFeedback.trim();
      if (hrFeedback.trim()) payload.hr_feedback = hrFeedback.trim();
      if (confirmedLastWorkingDay) payload.confirmed_last_working_day = confirmedLastWorkingDay;
      payload.exit_interview_completed = exitInterviewCompleted;
      payload.company_assets_returned = companyAssetsReturned;
    }

    try {
      setIsSubmitting(true);
      await resignationApi.reviewResignation(resignation.id, payload);
      onSuccess();
      onClose();
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto">
      <div className="flex min-h-screen items-center justify-center p-4 text-center sm:p-0">
        <div
          className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm transition-opacity"
          onClick={onClose}
        />

        <div className="relative transform overflow-hidden rounded-xl bg-white text-left shadow-2xl transition-all sm:my-8 sm:w-full sm:max-w-xl border border-slate-200">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 bg-slate-50">
            <div className="flex items-center space-x-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-100 text-indigo-600">
                <FileCheck className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  {isHrAdmin ? 'HR Separation Review' : 'Manager Resignation Review'}
                </h3>
                <p className="text-xs text-slate-500">
                  Resignation #{resignation.id} • {employeeName || `Employee #${resignation.employee_id}`}{' '}
                  {employeeCode ? `(${employeeCode})` : ''}
                </p>
              </div>
            </div>
            <button
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 transition-colors"
            >
              <X className="h-5 w-5" />
            </button>
          </div>

          <form onSubmit={handleSubmit} className="px-6 py-5 space-y-4">
            {/* Overview Details */}
            <div className="rounded-lg bg-slate-50 p-3.5 border border-slate-200 grid grid-cols-2 gap-3 text-xs">
              <div>
                <span className="text-slate-500 block">Submitted Date:</span>
                <span className="font-semibold text-slate-800">{resignation.resignation_date}</span>
              </div>
              <div>
                <span className="text-slate-500 block">Proposed Last Day:</span>
                <span className="font-semibold text-slate-800">
                  {resignation.proposed_last_working_day}
                </span>
              </div>
              {resignation.reason && (
                <div className="col-span-2 mt-1 pt-2 border-t border-slate-200">
                  <span className="text-slate-500 block">Employee Reason:</span>
                  <span className="text-slate-700 italic">{resignation.reason}</span>
                </div>
              )}
            </div>

            {/* Error Message */}
            {errorMessage && (
              <div className="rounded-lg bg-rose-50 p-3 border border-rose-200 flex items-start space-x-2.5">
                <AlertCircle className="h-4 w-4 text-rose-600 mt-0.5 flex-shrink-0" />
                <span className="text-xs text-rose-700 leading-tight">{errorMessage}</span>
              </div>
            )}

            {/* Role Actions */}
            {isHrAdmin ? (
              <>
                {/* Status Selection for HR Admin */}
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700 mb-1.5">
                    Review Decision <span className="text-rose-500">*</span>
                  </label>
                  <select
                    value={targetStatus}
                    onChange={(e) => setTargetStatus(e.target.value as ResignationStatus)}
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors bg-white"
                  >
                    {resignation.status === 'SUBMITTED' && (
                      <option value="UNDER_REVIEW">Move to Under Review</option>
                    )}
                    <option value="APPROVED">Approve Resignation</option>
                    <option value="REJECTED">Reject Resignation</option>
                    {resignation.status === 'APPROVED' && (
                      <option value="COMPLETED">Finalize Separation (Complete)</option>
                    )}
                  </select>
                </div>

                {/* Confirmed Last Working Day (for Approved or Completed) */}
                {(targetStatus === 'APPROVED' || targetStatus === 'COMPLETED') && (
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700 mb-1.5">
                      Confirmed Last Working Day <span className="text-rose-500">*</span>
                    </label>
                    <div className="relative">
                      <input
                        type="date"
                        value={confirmedLastWorkingDay}
                        onChange={(e) => setConfirmedLastWorkingDay(e.target.value)}
                        required
                        className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                      />
                      <Calendar className="pointer-events-none absolute right-3.5 top-2.5 h-4 w-4 text-slate-400" />
                    </div>
                  </div>
                )}

                {/* Manager Feedback (Read / Edit for HR) */}
                <div>
                  <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700 mb-1">
                    Manager Feedback
                  </label>
                  <textarea
                    value={managerFeedback}
                    onChange={(e) => setManagerFeedback(e.target.value)}
                    rows={2}
                    placeholder="Feedback from reporting manager..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                  />
                </div>

                {/* HR Feedback */}
                <div>
                  <div className="flex justify-between items-center mb-1">
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700">
                      HR Feedback / Notes {targetStatus === 'REJECTED' && <span className="text-rose-500">*</span>}
                    </label>
                    <span className="text-[11px] text-slate-400">{hrFeedback.length}/1000</span>
                  </div>
                  <textarea
                    value={hrFeedback}
                    onChange={(e) => setHrFeedback(e.target.value)}
                    maxLength={1000}
                    rows={2}
                    placeholder={
                      targetStatus === 'REJECTED'
                        ? 'State the reason for rejection (mandatory)...'
                        : 'Official HR comments or handover instructions...'
                    }
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                  />
                </div>

                {/* Offboarding Clearance Checklist */}
                <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5 space-y-2.5">
                  <span className="block text-xs font-semibold uppercase tracking-wider text-slate-700">
                    Offboarding Checklist
                  </span>
                  <div className="space-y-2">
                    <label className="flex items-center space-x-2.5 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={exitInterviewCompleted}
                        onChange={(e) => setExitInterviewCompleted(e.target.checked)}
                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500 h-4 w-4"
                      />
                      <span>Exit Interview Conducted & Completed</span>
                    </label>
                    <label className="flex items-center space-x-2.5 text-xs text-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={companyAssetsReturned}
                        onChange={(e) => setCompanyAssetsReturned(e.target.checked)}
                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500 h-4 w-4"
                      />
                      <span>Company Assets, ID Badge & Equipment Returned</span>
                    </label>
                  </div>
                </div>

                {/* Warning for Completed State */}
                {targetStatus === 'COMPLETED' && (
                  <div className="rounded-lg bg-rose-50 p-3 border border-rose-200 flex items-start space-x-2.5">
                    <AlertTriangle className="h-4 w-4 text-rose-600 mt-0.5 flex-shrink-0" />
                    <div className="text-xs text-rose-800 leading-tight">
                      <strong>Irreversible Separation Action:</strong> Setting this resignation to
                      <strong> COMPLETED</strong> will permanently transition the employee&apos;s employment
                      status to <strong>RESIGNED</strong>.
                    </div>
                  </div>
                )}
              </>
            ) : (
              /* Manager Review Mode */
              <>
                <div className="rounded-lg bg-indigo-50 p-3 border border-indigo-200 flex items-start space-x-2.5">
                  <ShieldAlert className="h-4 w-4 text-indigo-600 mt-0.5 flex-shrink-0" />
                  <div className="text-xs text-indigo-800 leading-tight">
                    As Reporting Manager, you can review this resignation and provide transition feedback.
                    Submitting moves this request to <strong>Under Review</strong> for HR Administration.
                  </div>
                </div>

                <div>
                  <div className="flex justify-between items-center mb-1">
                    <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700">
                      Manager Handover Feedback <span className="text-rose-500">*</span>
                    </label>
                    <span className="text-[11px] text-slate-400">{managerFeedback.length}/1000</span>
                  </div>
                  <textarea
                    value={managerFeedback}
                    onChange={(e) => setManagerFeedback(e.target.value)}
                    maxLength={1000}
                    rows={4}
                    required
                    placeholder="Provide notes on knowledge transfer, replacement requisition, or handover schedule..."
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                  />
                </div>
              </>
            )}

            {/* Actions */}
            <div className="flex justify-end space-x-3 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={onClose}
                disabled={isSubmitting}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={
                  isSubmitting ||
                  (targetStatus === 'COMPLETED' &&
                    (!exitInterviewCompleted || !companyAssetsReturned))
                }
                className={`inline-flex items-center rounded-lg px-4 py-2 text-xs font-semibold text-white shadow-sm focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 transition-colors ${
                  targetStatus === 'REJECTED'
                    ? 'bg-rose-600 hover:bg-rose-700 focus:ring-rose-500'
                    : targetStatus === 'COMPLETED'
                    ? 'bg-emerald-600 hover:bg-emerald-700 focus:ring-emerald-500'
                    : 'bg-indigo-600 hover:bg-indigo-700 focus:ring-indigo-500'
                }`}
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Updating...
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="mr-1.5 h-4 w-4" />
                    {isHrAdmin
                      ? targetStatus === 'COMPLETED'
                        ? 'Finalize Separation (Complete)'
                        : `Confirm ${targetStatus}`
                      : 'Submit Manager Review'}
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default ReviewResignationModal;
