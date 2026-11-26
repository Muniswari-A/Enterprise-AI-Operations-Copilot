import React, { useState, useEffect, useCallback } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Building2,
  Users,
  Edit2,
  Power,
  AlertCircle,
  Clock,
  Shield,
  Eye,
} from 'lucide-react';
import { Department, Employee } from '../../types';
import { departmentApi } from '../../api/departments';
import { employeeApi } from '../../api/employees';
import { useAuth } from '../../context/AuthContext';
import { StatusBadge } from '../../components/common/StatusBadge';
import { LoadingSpinner, CardSkeleton } from '../../components/common/LoadingSpinner';
import { EmptyState } from '../../components/common/EmptyState';
import { DepartmentFormModal } from '../../components/departments/DepartmentFormModal';
import { DepartmentStatusModal } from '../../components/departments/DepartmentStatusModal';
import { formatApiError } from '../../api/client';

export const DepartmentDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { hasRole } = useAuth();
  const canManage = hasRole(['SUPER_ADMIN', 'HR_ADMIN']);

  const [department, setDepartment] = useState<Department | null>(null);
  const [headEmployee, setHeadEmployee] = useState<Employee | null>(null);
  const [members, setMembers] = useState<Employee[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isLoadingMembers, setIsLoadingMembers] = useState<boolean>(true);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Modals
  const [isEditModalOpen, setIsEditModalOpen] = useState<boolean>(false);
  const [isStatusModalOpen, setIsStatusModalOpen] = useState<boolean>(false);

  const fetchDepartmentData = useCallback(async () => {
    if (!id || isNaN(Number(id))) {
      setErrorStatus(400);
      setErrorMessage('Invalid department identifier provided.');
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setErrorStatus(null);

    try {
      const deptData = await departmentApi.getDepartmentById(Number(id));
      setDepartment(deptData);

      // Load designated Department Head if present
      if (deptData.head_id) {
        try {
          const headData = await employeeApi.getEmployeeById(deptData.head_id);
          setHeadEmployee(headData);
        } catch {
          setHeadEmployee(null);
        }
      } else {
        setHeadEmployee(null);
      }
    } catch (err: unknown) {
      const formatted = formatApiError(err);
      setErrorMessage(formatted);
      if (typeof err === 'object' && err !== null && 'response' in err) {
        const axErr = err as { response?: { status?: number } };
        setErrorStatus(axErr.response?.status || 500);
      } else {
        setErrorStatus(500);
      }
    } finally {
      setIsLoading(false);
    }
  }, [id]);

  // Load department members
  const fetchMembers = useCallback(async () => {
    if (!id || isNaN(Number(id))) return;
    setIsLoadingMembers(true);
    try {
      const membersData = await departmentApi.getDepartmentEmployees(Number(id));
      setMembers(membersData);
    } catch (err) {
      console.error('Failed to load department employees:', err);
    } finally {
      setIsLoadingMembers(false);
    }
  }, [id]);

  useEffect(() => {
    fetchDepartmentData();
    fetchMembers();
  }, [fetchDepartmentData, fetchMembers]);

  if (isLoading) {
    return (
      <div className="min-h-[400px] flex items-center justify-center">
        <LoadingSpinner label="Loading department details..." size="lg" />
      </div>
    );
  }

  // Graceful Handling of 403 Forbidden or 404 Not Found
  if (errorStatus === 403 || errorStatus === 404 || !department) {
    return (
      <div className="max-w-xl mx-auto my-12 bg-white rounded-2xl border border-slate-200/80 p-8 text-center shadow-sm">
        <div className="w-12 h-12 rounded-xl bg-rose-50 border border-rose-100 text-rose-600 flex items-center justify-center mx-auto mb-4 font-bold">
          <AlertCircle className="w-6 h-6" />
        </div>
        <h2 className="text-lg font-bold text-slate-800 mb-2">
          {errorStatus === 403 ? 'Access Restricted' : 'Department Not Found'}
        </h2>
        <p className="text-xs text-slate-600 mb-6 leading-relaxed">
          {errorStatus === 403
            ? 'Access to inactive department records is restricted to authorized HR administrators.'
            : errorMessage || 'The requested department does not exist in the organizational records.'}
        </p>
        <button
          onClick={() => navigate('/departments')}
          className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-xl bg-slate-900 text-white hover:bg-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4 mr-1.5" />
          Back to Departments
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Back button & Action Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <Link
          to="/departments"
          className="inline-flex items-center text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4 mr-1.5" />
          Back to Department Directory
        </Link>

        {canManage && (
          <div className="flex items-center space-x-2">
            <button
              onClick={() => setIsEditModalOpen(true)}
              className="inline-flex items-center px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 transition-colors shadow-sm"
            >
              <Edit2 className="w-3.5 h-3.5 mr-1.5" />
              Edit Department
            </button>

            <button
              onClick={() => setIsStatusModalOpen(true)}
              className={`inline-flex items-center px-3.5 py-2 text-xs font-semibold rounded-xl border shadow-sm transition-colors ${
                department.is_active
                  ? 'border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100'
                  : 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
              }`}
            >
              <Power className="w-3.5 h-3.5 mr-1.5" />
              {department.is_active ? 'Deactivate Department' : 'Activate Department'}
            </button>
          </div>
        )}
      </div>

      {/* Department Overview Banner */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-center space-x-4">
            <div className="w-14 h-14 rounded-2xl bg-brand-50 border border-brand-200 text-brand-700 font-bold flex items-center justify-center flex-shrink-0 shadow-sm">
              <Building2 className="w-7 h-7" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h1 className="text-xl font-bold text-slate-900">{department.name}</h1>
                <StatusBadge status={department.is_active ? 'ACTIVE' : 'INACTIVE'} />
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                Department Code:{' '}
                <span className="font-mono text-brand-600 font-bold">{department.code}</span>
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-6 text-xs text-slate-500">
            <div>
              <span className="block text-slate-400">Total Members</span>
              <strong className="text-slate-800 text-sm">{members.length}</strong>
            </div>
            <div>
              <span className="block text-slate-400">Record ID</span>
              <strong className="font-mono text-slate-800">#{department.id}</strong>
            </div>
          </div>
        </div>

        {department.description && (
          <div className="mt-4 pt-4 border-t border-slate-100 text-xs text-slate-600 leading-relaxed">
            {department.description}
          </div>
        )}
      </div>

      {/* Department Head & Metadata Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Designated Head */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <Users className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Department Leadership</h2>
          </div>

          <div className="text-xs">
            {headEmployee ? (
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between">
                <div>
                  <div className="font-bold text-slate-900">{headEmployee.full_name}</div>
                  <div className="text-slate-500 text-[11px] mt-0.5 font-mono">
                    {headEmployee.employee_code} • {headEmployee.designation || 'Department Head'}
                  </div>
                </div>
                <Link
                  to={`/employees/${headEmployee.id}`}
                  className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 hover:text-brand-600 hover:border-brand-300 font-semibold text-[11px] transition-colors"
                >
                  View Profile
                </Link>
              </div>
            ) : department.head_id ? (
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-slate-600">
                Designated Head ID: <strong>#{department.head_id}</strong>
              </div>
            ) : (
              <p className="text-slate-500 italic">No department head currently designated.</p>
            )}
          </div>
        </div>

        {/* Timestamps & Audit */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-3">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <Shield className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Operational Records</h2>
          </div>

          <div className="space-y-2.5 text-xs text-slate-600">
            <div className="flex items-center justify-between py-1 border-b border-slate-50">
              <span className="text-slate-400">Created At</span>
              <span className="font-mono text-[11px]">
                {department.created_at ? new Date(department.created_at).toLocaleString() : 'N/A'}
              </span>
            </div>
            <div className="flex items-center justify-between py-1">
              <span className="text-slate-400">Last Updated</span>
              <span className="font-mono text-[11px]">
                {department.updated_at ? new Date(department.updated_at).toLocaleString() : 'N/A'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Department Assigned Employees Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Users className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">
              Assigned Department Members ({members.length})
            </h2>
          </div>
        </div>

        {isLoadingMembers ? (
          <div className="p-6">
            <CardSkeleton rows={3} />
          </div>
        ) : members.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={Users}
              title="No employees assigned"
              description="No active employees are currently assigned to this department."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Employee</th>
                  <th className="py-3 px-4">Work Email</th>
                  <th className="py-3 px-4">Designation</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Joining Date</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {members.map((member) => (
                  <tr key={member.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-3 px-4">
                      <Link
                        to={`/employees/${member.id}`}
                        className="font-semibold text-slate-900 hover:text-brand-600 transition-colors"
                      >
                        {member.full_name}
                      </Link>
                      <div className="font-mono text-[11px] text-slate-400">
                        {member.employee_code}
                      </div>
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-600">
                      {member.work_email || <span className="text-slate-400 italic">None</span>}
                    </td>
                    <td className="py-3 px-4 text-slate-600">
                      {member.designation || <span className="text-slate-400 italic">Not set</span>}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge status={member.employment_status} size="sm" />
                    </td>
                    <td className="py-3 px-4 font-mono text-[11px] text-slate-500">
                      {member.joining_date || <span className="text-slate-400 italic">Restricted</span>}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <Link
                        to={`/employees/${member.id}`}
                        title="View Employee Profile"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 transition-colors inline-flex items-center"
                      >
                        <Eye className="w-4 h-4" />
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modals */}
      <DepartmentFormModal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        onSuccess={() => {
          fetchDepartmentData();
          fetchMembers();
        }}
        departmentToEdit={department}
      />

      <DepartmentStatusModal
        isOpen={isStatusModalOpen}
        onClose={() => setIsStatusModalOpen(false)}
        onSuccess={() => {
          fetchDepartmentData();
          fetchMembers();
        }}
        department={department}
      />
    </div>
  );
};
