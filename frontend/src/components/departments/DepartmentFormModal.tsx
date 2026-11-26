import React, { useState, useEffect } from 'react';
import { X, Building2, Save, AlertCircle } from 'lucide-react';
import { Department, DepartmentCreate, DepartmentUpdate, Employee } from '../../types';
import { departmentApi } from '../../api/departments';
import { employeeApi } from '../../api/employees';
import { formatApiError } from '../../api/client';

interface DepartmentFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (saved: Department) => void;
  departmentToEdit?: Department | null;
}

export const DepartmentFormModal: React.FC<DepartmentFormModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  departmentToEdit,
}) => {
  const isEdit = Boolean(departmentToEdit);

  const [activeEmployees, setActiveEmployees] = useState<Employee[]>([]);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Form fields
  const [name, setName] = useState<string>('');
  const [code, setCode] = useState<string>('');
  const [description, setDescription] = useState<string>('');
  const [headId, setHeadId] = useState<string>('');
  const [isActive, setIsActive] = useState<boolean>(true);

  // Load active employees for Department Head selection
  useEffect(() => {
    if (!isOpen) return;

    setErrorMessage(null);
    employeeApi
      .listEmployees({ employment_status: 'ACTIVE', limit: 100 })
      .then((res) => setActiveEmployees(res.items))
      .catch((err) => console.error('Failed to load active employees for dept head:', err));
  }, [isOpen]);

  // Prepopulate form on edit
  useEffect(() => {
    if (departmentToEdit) {
      setName(departmentToEdit.name || '');
      setCode(departmentToEdit.code || '');
      setDescription(departmentToEdit.description || '');
      setHeadId(departmentToEdit.head_id ? String(departmentToEdit.head_id) : '');
      setIsActive(departmentToEdit.is_active);
    } else {
      setName('');
      setCode('');
      setDescription('');
      setHeadId('');
      setIsActive(true);
    }
  }, [departmentToEdit, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!name.trim()) {
      setErrorMessage('Department name is required.');
      return;
    }
    if (!code.trim()) {
      setErrorMessage('Department code is required.');
      return;
    }

    setIsSubmitting(true);

    try {
      if (isEdit && departmentToEdit) {
        const updatePayload: DepartmentUpdate = {
          name: name.trim(),
          code: code.trim().toUpperCase(),
          description: description.trim() || undefined,
          head_id: headId ? Number(headId) : undefined,
          is_active: isActive,
        };

        const updated = await departmentApi.updateDepartment(departmentToEdit.id, updatePayload);
        onSuccess(updated);
        onClose();
      } else {
        const createPayload: DepartmentCreate = {
          name: name.trim(),
          code: code.trim().toUpperCase(),
          description: description.trim() || undefined,
          head_id: headId ? Number(headId) : undefined,
          is_active: isActive,
        };

        const created = await departmentApi.createDepartment(createPayload);
        onSuccess(created);
        onClose();
      }
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-lg overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-brand-50 border border-brand-100 text-brand-600 flex items-center justify-center font-bold">
              {isEdit ? <Save className="w-5 h-5" /> : <Building2 className="w-5 h-5" />}
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-800">
                {isEdit ? `Edit Department (${departmentToEdit?.code})` : 'Create Department'}
              </h3>
              <p className="text-xs text-slate-500">
                {isEdit
                  ? 'Update operational unit metadata and department head.'
                  : 'Define a new departmental operational division.'}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Error alert */}
        {errorMessage && (
          <div className="mx-6 mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
            <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
            <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {/* Department Name */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Department Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Platform Engineering"
              required
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
            />
          </div>

          {/* Department Code */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Department Code <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="e.g. PLAT, ENG, HR, FIN"
              required
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 uppercase font-mono"
            />
          </div>

          {/* Description */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              placeholder="Scope, operational mandate, or responsibility of this department..."
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 resize-none"
            />
          </div>

          {/* Department Head */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Designated Department Head
            </label>
            <select
              value={headId}
              onChange={(e) => setHeadId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="">None / Unassigned</option>
              {activeEmployees.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.full_name} ({emp.employee_code} - {emp.designation || 'Staff'})
                </option>
              ))}
            </select>
          </div>

          {/* Active Status Checkbox */}
          <div className="flex items-center space-x-2 pt-1">
            <input
              type="checkbox"
              id="deptIsActive"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="rounded text-brand-600 focus:ring-brand-500 w-4 h-4 border-slate-300"
            />
            <label htmlFor="deptIsActive" className="text-xs font-medium text-slate-700">
              Department is active and operational
            </label>
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end space-x-3 pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="px-4 py-2 text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-4 py-2 text-xs font-semibold text-white bg-brand-600 hover:bg-brand-700 active:bg-brand-800 rounded-xl transition-all shadow-sm shadow-brand-500/20 disabled:opacity-50"
            >
              {isSubmitting ? 'Saving...' : isEdit ? 'Update Department' : 'Create Department'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
