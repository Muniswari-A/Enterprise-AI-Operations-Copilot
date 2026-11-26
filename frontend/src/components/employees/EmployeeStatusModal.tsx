import React, { useState } from 'react';
import { X, ShieldAlert, AlertTriangle } from 'lucide-react';
import { Employee } from '../../types';
import { employeeApi } from '../../api/employees';
import { formatApiError } from '../../api/client';
import { StatusBadge } from '../common/StatusBadge';

interface EmployeeStatusModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (updated: Employee) => void;
  employee: Employee | null;
}

export const EmployeeStatusModal: React.FC<EmployeeStatusModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  employee,
}) => {
  const [targetStatus, setTargetStatus] = useState<string>('INACTIVE');
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen || !employee) return null;

  const handleUpdate = async () => {
    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const updated = await employeeApi.updateEmployeeStatus(employee.id, {
        employment_status: targetStatus,
      });
      onSuccess(updated);
      onClose();
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-amber-50 border border-amber-100 text-amber-600 flex items-center justify-center font-bold">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-800">Change Employment Status</h3>
              <p className="text-xs text-slate-500">{employee.full_name} ({employee.employee_code})</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {errorMessage && (
            <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium leading-relaxed">
              {errorMessage}
            </div>
          )}

          <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-600 font-medium">Current Status:</span>
            <StatusBadge status={employee.employment_status} size="sm" />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Select New Employment Status
            </label>
            <select
              value={targetStatus}
              onChange={(e) => setTargetStatus(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="ACTIVE">ACTIVE - Operational standard access</option>
              <option value="INACTIVE">INACTIVE - Suspends employee operations</option>
              <option value="SUSPENDED">SUSPENDED - Temporary administrative hold</option>
              <option value="TERMINATED">TERMINATED - Permanent cessation of role</option>
            </select>
          </div>

          <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200/80 text-amber-800 text-[11px] flex items-start space-x-2">
            <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0 text-amber-600" />
            <p className="leading-relaxed">
              Updating employment status modifies operational access and leave balances. Records
              are safely preserved in the database for audit integrity and will not be deleted.
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center justify-end space-x-3 px-6 py-4 border-t border-slate-100 bg-slate-50/30">
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            className="px-4 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleUpdate}
            disabled={isSubmitting || targetStatus === employee.employment_status}
            className="px-4 py-2 text-xs font-semibold text-white bg-brand-600 hover:bg-brand-700 active:bg-brand-800 rounded-xl transition-all shadow-sm shadow-brand-500/20 disabled:opacity-50"
          >
            {isSubmitting ? 'Updating...' : 'Confirm Status Change'}
          </button>
        </div>
      </div>
    </div>
  );
};
