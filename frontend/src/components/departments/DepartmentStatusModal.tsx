import React, { useState } from 'react';
import { X, Building2, AlertTriangle } from 'lucide-react';
import { Department } from '../../types';
import { departmentApi } from '../../api/departments';
import { formatApiError } from '../../api/client';
import { StatusBadge } from '../common/StatusBadge';

interface DepartmentStatusModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (updated: Department) => void;
  department: Department | null;
}

export const DepartmentStatusModal: React.FC<DepartmentStatusModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  department,
}) => {
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  if (!isOpen || !department) return null;

  const targetIsActive = !department.is_active;

  const handleToggle = async () => {
    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const updated = await departmentApi.updateDepartmentStatus(department.id, {
        is_active: targetIsActive,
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
            <div className="w-9 h-9 rounded-xl bg-brand-50 border border-brand-100 text-brand-600 flex items-center justify-center font-bold">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-800">
                {targetIsActive ? 'Activate Department' : 'Deactivate Department'}
              </h3>
              <p className="text-xs text-slate-500">{department.name} ({department.code})</p>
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
            <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs font-medium leading-relaxed">
              {errorMessage}
            </div>
          )}

          <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/80">
            <span className="text-xs text-slate-600 font-medium">Current Status:</span>
            <StatusBadge status={department.is_active ? 'ACTIVE' : 'INACTIVE'} size="sm" />
          </div>

          <div className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200/80 text-amber-800 text-xs flex items-start space-x-2.5">
            <AlertTriangle className="w-4 h-4 mt-0.5 flex-shrink-0 text-amber-600" />
            <div className="leading-relaxed">
              {targetIsActive ? (
                <p>
                  Activating <strong>{department.name}</strong> will allow new employees to be
                  assigned to this department.
                </p>
              ) : (
                <p>
                  Deactivating <strong>{department.name}</strong> prevents assigning new employees
                  to it. Note that the backend strictly rejects deactivation if any active employees
                  remain assigned to this department.
                </p>
              )}
            </div>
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
            onClick={handleToggle}
            disabled={isSubmitting}
            className={`px-4 py-2 text-xs font-semibold text-white rounded-xl transition-all shadow-sm disabled:opacity-50 ${
              targetIsActive
                ? 'bg-emerald-600 hover:bg-emerald-700 shadow-emerald-500/20'
                : 'bg-rose-600 hover:bg-rose-700 shadow-rose-500/20'
            }`}
          >
            {isSubmitting
              ? 'Processing...'
              : targetIsActive
              ? 'Confirm Activation'
              : 'Confirm Deactivation'}
          </button>
        </div>
      </div>
    </div>
  );
};
