import React, { useState, useEffect } from 'react';
import { X, Calendar, AlertCircle, FileText, Loader2, Info } from 'lucide-react';
import { resignationApi } from '../../api/resignation';
import { formatApiError } from '../../api/client';

interface SubmitResignationModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export const SubmitResignationModal: React.FC<SubmitResignationModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [proposedLastWorkingDay, setProposedLastWorkingDay] = useState<string>('');
  const [reason, setReason] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const todayStr = new Date().toISOString().split('T')[0];

  useEffect(() => {
    if (isOpen) {
      setErrorMessage(null);
      setReason('');
      // Default proposed LWD to 30 days from today (standard notice period)
      const defaultDate = new Date();
      defaultDate.setDate(defaultDate.getDate() + 30);
      setProposedLastWorkingDay(defaultDate.toISOString().split('T')[0]);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!proposedLastWorkingDay) {
      setErrorMessage('Please select your proposed last working day.');
      return;
    }

    if (proposedLastWorkingDay < todayStr) {
      setErrorMessage('Proposed last working day cannot be in the past.');
      return;
    }

    try {
      setIsSubmitting(true);
      await resignationApi.submitResignation({
        proposed_last_working_day: proposedLastWorkingDay,
        reason: reason.trim() || undefined,
      });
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

        <div className="relative transform overflow-hidden rounded-xl bg-white text-left shadow-2xl transition-all sm:my-8 sm:w-full sm:max-w-lg border border-slate-200">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 bg-slate-50">
            <div className="flex items-center space-x-2">
              <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-rose-100 text-rose-600">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Submit Resignation Request
                </h3>
                <p className="text-xs text-slate-500">Initiate formal company separation process</p>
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
            {/* Notice Alert */}
            <div className="rounded-lg bg-amber-50 p-3.5 border border-amber-200 flex items-start space-x-3">
              <Info className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
              <div className="text-xs text-amber-800 leading-relaxed">
                Submitting this request will formally notify your reporting manager and HR.
                Your standard notice period begins today. You can discuss and adjust the final working
                day during manager and HR review.
              </div>
            </div>

            {/* Error Message */}
            {errorMessage && (
              <div className="rounded-lg bg-rose-50 p-3 border border-rose-200 flex items-start space-x-2.5">
                <AlertCircle className="h-4 w-4 text-rose-600 mt-0.5 flex-shrink-0" />
                <span className="text-xs text-rose-700 leading-tight">{errorMessage}</span>
              </div>
            )}

            {/* Proposed Last Working Day */}
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700 mb-1.5">
                Proposed Last Working Day <span className="text-rose-500">*</span>
              </label>
              <div className="relative">
                <input
                  type="date"
                  min={todayStr}
                  value={proposedLastWorkingDay}
                  onChange={(e) => setProposedLastWorkingDay(e.target.value)}
                  required
                  className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
                />
                <Calendar className="pointer-events-none absolute right-3.5 top-2.5 h-4 w-4 text-slate-400" />
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Must be today or a future date. Final date will be confirmed by HR.
              </p>
            </div>

            {/* Reason */}
            <div>
              <div className="flex justify-between items-center mb-1.5">
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-700">
                  Reason for Leaving (Optional)
                </label>
                <span className="text-[11px] text-slate-400">{reason.length}/1000</span>
              </div>
              <textarea
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                maxLength={1000}
                rows={4}
                placeholder="Briefly describe your reason for resignation (career change, personal, etc.)..."
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 transition-colors"
              />
            </div>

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
                disabled={isSubmitting}
                className="inline-flex items-center rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-rose-700 focus:outline-none focus:ring-2 focus:ring-rose-500 focus:ring-offset-2 disabled:opacity-50 transition-colors"
              >
                {isSubmitting ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Submitting...
                  </>
                ) : (
                  'Submit Resignation'
                )}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default SubmitResignationModal;
