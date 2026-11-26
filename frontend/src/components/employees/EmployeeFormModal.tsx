import React, { useState, useEffect } from 'react';
import { X, UserPlus, Save, AlertCircle } from 'lucide-react';
import { Employee, EmployeeCreate, EmployeeUpdate, Department, UnlinkedUser } from '../../types';
import { departmentApi } from '../../api/departments';
import { employeeApi } from '../../api/employees';
import { formatApiError } from '../../api/client';

interface EmployeeFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (saved: Employee) => void;
  employeeToEdit?: Employee | null;
}

export const EmployeeFormModal: React.FC<EmployeeFormModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  employeeToEdit,
}) => {
  const isEdit = Boolean(employeeToEdit);

  const [departments, setDepartments] = useState<Department[]>([]);
  const [managers, setManagers] = useState<Employee[]>([]);
  const [unlinkedUsers, setUnlinkedUsers] = useState<UnlinkedUser[]>([]);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Form fields
  const [employeeCode, setEmployeeCode] = useState<string>('');
  const [userId, setUserId] = useState<string>('');
  const [firstName, setFirstName] = useState<string>('');
  const [lastName, setLastName] = useState<string>('');
  const [workEmail, setWorkEmail] = useState<string>('');
  const [phone, setPhone] = useState<string>('');
  const [departmentId, setDepartmentId] = useState<string>('');
  const [designation, setDesignation] = useState<string>('');
  const [reportingManagerId, setReportingManagerId] = useState<string>('');
  const [employmentType, setEmploymentType] = useState<string>('FULL_TIME');
  const [joiningDate, setJoiningDate] = useState<string>('');
  const [employmentStatus, setEmploymentStatus] = useState<string>('ACTIVE');

  // Load active departments and manager candidates
  useEffect(() => {
    if (!isOpen) return;

    setErrorMessage(null);

    const loadDropdownData = async () => {
      try {
        const [depts, empsRes, unlinkedRes] = await Promise.all([
          departmentApi.listDepartments({ is_active: true }),
          employeeApi.listEmployees({ employment_status: 'ACTIVE', limit: 100 }),
          employeeToEdit ? Promise.resolve([]) : employeeApi.getUnlinkedUsers(),
        ]);
        setDepartments(depts);
        setUnlinkedUsers(unlinkedRes);
        // Exclude the employee themselves from reporting manager dropdown if editing
        const candidateManagers = employeeToEdit
          ? empsRes.items.filter((e) => e.id !== employeeToEdit.id)
          : empsRes.items;
        setManagers(candidateManagers);
      } catch (err) {
        console.error('Failed to load form reference data:', err);
      }
    };

    loadDropdownData();
  }, [isOpen, employeeToEdit]);

  // Prepopulate form on edit
  useEffect(() => {
    if (employeeToEdit) {
      setEmployeeCode(employeeToEdit.employee_code || '');
      setUserId(String(employeeToEdit.user_id || ''));
      setFirstName(employeeToEdit.first_name || '');
      setLastName(employeeToEdit.last_name || '');
      setWorkEmail(employeeToEdit.work_email || '');
      setPhone(employeeToEdit.phone || '');
      setDepartmentId(employeeToEdit.department_id ? String(employeeToEdit.department_id) : '');
      setDesignation(employeeToEdit.designation || '');
      setReportingManagerId(
        employeeToEdit.reporting_manager_id ? String(employeeToEdit.reporting_manager_id) : ''
      );
      setEmploymentType(employeeToEdit.employment_type || 'FULL_TIME');
      setJoiningDate(employeeToEdit.joining_date || '');
      setEmploymentStatus(employeeToEdit.employment_status || 'ACTIVE');
    } else {
      setEmployeeCode('');
      setUserId('');
      setFirstName('');
      setLastName('');
      setWorkEmail('');
      setPhone('');
      setDepartmentId('');
      setDesignation('');
      setReportingManagerId('');
      setEmploymentType('FULL_TIME');
      setJoiningDate(new Date().toISOString().split('T')[0]);
      setEmploymentStatus('ACTIVE');
    }
  }, [employeeToEdit, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    // Validation
    if (!isEdit && !employeeCode.trim()) {
      setErrorMessage('Employee code is required.');
      return;
    }
    if (!isEdit && (!userId.trim() || isNaN(Number(userId)) || Number(userId) <= 0)) {
      setErrorMessage('A valid numeric User Account ID is required.');
      return;
    }
    if (!firstName.trim() && !lastName.trim()) {
      setErrorMessage('First name or last name is required.');
      return;
    }
    if (workEmail.trim() && !workEmail.includes('@')) {
      setErrorMessage('Please enter a valid work email address.');
      return;
    }

    setIsSubmitting(true);

    try {
      const full_name = `${firstName.trim()} ${lastName.trim()}`.trim();

      if (isEdit && employeeToEdit) {
        const updatePayload: EmployeeUpdate = {
          first_name: firstName.trim() || undefined,
          last_name: lastName.trim() || undefined,
          full_name: full_name || undefined,
          work_email: workEmail.trim() || undefined,
          phone: phone.trim() || undefined,
          department_id: departmentId ? Number(departmentId) : undefined,
          designation: designation.trim() || undefined,
          reporting_manager_id: reportingManagerId ? Number(reportingManagerId) : undefined,
          employment_type: employmentType || undefined,
          joining_date: joiningDate || undefined,
          employment_status: employmentStatus || undefined,
        };

        const updated = await employeeApi.updateEmployee(employeeToEdit.id, updatePayload);
        onSuccess(updated);
        onClose();
      } else {
        const createPayload: EmployeeCreate = {
          employee_code: employeeCode.trim().toUpperCase(),
          user_id: Number(userId),
          first_name: firstName.trim() || undefined,
          last_name: lastName.trim() || undefined,
          full_name: full_name || `Employee ${employeeCode.trim().toUpperCase()}`,
          work_email: workEmail.trim() || undefined,
          phone: phone.trim() || undefined,
          department_id: departmentId ? Number(departmentId) : undefined,
          designation: designation.trim() || undefined,
          reporting_manager_id: reportingManagerId ? Number(reportingManagerId) : undefined,
          employment_type: employmentType,
          joining_date: joiningDate || undefined,
          employment_status: employmentStatus,
        };

        const created = await employeeApi.createEmployee(createPayload);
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
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
          <div className="flex items-center space-x-3">
            <div className="w-9 h-9 rounded-xl bg-brand-50 border border-brand-100 text-brand-600 flex items-center justify-center font-bold">
              {isEdit ? <Save className="w-5 h-5" /> : <UserPlus className="w-5 h-5" />}
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-800">
                {isEdit ? `Edit Employee (${employeeToEdit?.employee_code})` : 'Add New Employee'}
              </h3>
              <p className="text-xs text-slate-500">
                {isEdit
                  ? 'Update employee profile and corporate placement.'
                  : 'Link a registered user account to a corporate employee record.'}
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

        {/* Error notification */}
        {errorMessage && (
          <div className="mx-6 mt-4 p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
            <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
            <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Employee Code */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Employee Code <span className="text-rose-500">*</span>
              </label>
              <input
                type="text"
                value={employeeCode}
                onChange={(e) => setEmployeeCode(e.target.value)}
                disabled={isEdit}
                placeholder="e.g. EMP-1042"
                required={!isEdit}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 disabled:bg-slate-100 disabled:text-slate-500 uppercase"
              />
            </div>

            {/* User Account Selection */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Linked User Account <span className="text-rose-500">*</span>
              </label>
              {isEdit ? (
                <input
                  type="text"
                  value={`Linked to User Account #${userId}`}
                  disabled
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-500 bg-slate-100"
                />
              ) : (
                <>
                  <select
                    value={userId}
                    onChange={(e) => {
                      setUserId(e.target.value);
                      const chosen = unlinkedUsers.find((u) => String(u.id) === e.target.value);
                      if (chosen && !workEmail) {
                        setWorkEmail(chosen.email);
                      }
                    }}
                    required
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
                  >
                    <option value="">Select an unlinked user account...</option>
                    {unlinkedUsers.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.email} (User #{u.id})
                      </option>
                    ))}
                  </select>
                  {unlinkedUsers.length === 0 && (
                    <p className="text-[11px] text-amber-600 mt-1">
                      No unlinked registered user accounts available. User must register first.
                    </p>
                  )}
                </>
              )}
            </div>

            {/* First Name */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                First Name <span className="text-rose-500">*</span>
              </label>
              <input
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
                placeholder="First name"
                required
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            {/* Last Name */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Last Name</label>
              <input
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
                placeholder="Last name"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            {/* Work Email */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email</label>
              <input
                type="email"
                value={workEmail}
                onChange={(e) => setWorkEmail(e.target.value)}
                placeholder="name@enterprise.com"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            {/* Phone */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+1 (555) 012-3456"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            {/* Department */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <select
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
              >
                <option value="">Select Department...</option>
                {departments.map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.name} ({dept.code})
                  </option>
                ))}
              </select>
            </div>

            {/* Designation */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Designation</label>
              <input
                type="text"
                value={designation}
                onChange={(e) => setDesignation(e.target.value)}
                placeholder="e.g. Senior Software Engineer"
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
              />
            </div>

            {/* Reporting Manager */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Reporting Manager
              </label>
              <select
                value={reportingManagerId}
                onChange={(e) => setReportingManagerId(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
              >
                <option value="">None (Top Level / Self)</option>
                {managers.map((mgr) => (
                  <option key={mgr.id} value={mgr.id}>
                    {mgr.full_name} ({mgr.employee_code} - {mgr.designation || 'Staff'})
                  </option>
                ))}
              </select>
            </div>

            {/* Employment Type */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Employment Type
              </label>
              <select
                value={employmentType}
                onChange={(e) => setEmploymentType(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
              >
                <option value="FULL_TIME">Full Time</option>
                <option value="PART_TIME">Part Time</option>
                <option value="CONTRACTOR">Contractor</option>
                <option value="INTERN">Intern</option>
              </select>
            </div>

            {/* Joining Date */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Joining Date</label>
              <input
                type="date"
                value={joiningDate}
                onChange={(e) => setJoiningDate(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
              />
            </div>

            {/* Employment Status */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Employment Status
              </label>
              <select
                value={employmentStatus}
                onChange={(e) => setEmploymentStatus(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
              >
                <option value="ACTIVE">Active</option>
                <option value="PROBATION">Probation</option>
                <option value="INACTIVE">Inactive</option>
                <option value="SUSPENDED">Suspended</option>
                <option value="TERMINATED">Terminated</option>
              </select>
            </div>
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
              {isSubmitting ? 'Saving...' : isEdit ? 'Update Employee' : 'Create Employee Profile'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
