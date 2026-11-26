import React, { useState, useEffect } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  User,
  Building2,
  Mail,
  Phone,
  Calendar,
  Briefcase,
  Shield,
  Edit2,
  ShieldAlert,
  AlertCircle,
  Clock,
  UserCheck,
} from 'lucide-react';
import { Employee } from '../../types';
import { employeeApi } from '../../api/employees';
import { useAuth } from '../../context/AuthContext';
import { StatusBadge } from '../../components/common/StatusBadge';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { EmployeeFormModal } from '../../components/employees/EmployeeFormModal';
import { EmployeeStatusModal } from '../../components/employees/EmployeeStatusModal';
import { formatApiError } from '../../api/client';

export const EmployeeDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user, hasRole } = useAuth();
  const canManage = hasRole(['SUPER_ADMIN', 'HR_ADMIN']);

  const [employee, setEmployee] = useState<Employee | null>(null);
  const [manager, setManager] = useState<Employee | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorStatus, setErrorStatus] = useState<number | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Modals
  const [isEditModalOpen, setIsEditModalOpen] = useState<boolean>(false);
  const [isStatusModalOpen, setIsStatusModalOpen] = useState<boolean>(false);

  const fetchEmployeeDetails = async () => {
    if (!id || isNaN(Number(id))) {
      setErrorStatus(400);
      setErrorMessage('Invalid employee identifier provided.');
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    setErrorStatus(null);

    try {
      const data = await employeeApi.getEmployeeById(Number(id));
      setEmployee(data);

      // Attempt to load reporting manager's name if reporting_manager_id exists
      if (data.reporting_manager_id) {
        try {
          const mgrData = await employeeApi.getEmployeeById(data.reporting_manager_id);
          setManager(mgrData);
        } catch {
          // Non-critical if user doesn't have permissions to view manager's direct profile
          setManager(null);
        }
      } else {
        setManager(null);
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
  };

  useEffect(() => {
    fetchEmployeeDetails();
  }, [id]);

  if (isLoading) {
    return (
      <div className="min-h-[400px] flex items-center justify-center">
        <LoadingSpinner label="Loading employee profile..." size="lg" />
      </div>
    );
  }

  // Graceful Handling of 403 Forbidden or 404 Not Found
  if (errorStatus === 403 || errorStatus === 404 || !employee) {
    return (
      <div className="max-w-xl mx-auto my-12 bg-white rounded-2xl border border-slate-200/80 p-8 text-center shadow-sm">
        <div className="w-12 h-12 rounded-xl bg-rose-50 border border-rose-100 text-rose-600 flex items-center justify-center mx-auto mb-4 font-bold">
          <AlertCircle className="w-6 h-6" />
        </div>
        <h2 className="text-lg font-bold text-slate-800 mb-2">
          {errorStatus === 403 ? 'Access Restricted' : 'Employee Not Found'}
        </h2>
        <p className="text-xs text-slate-600 mb-6 leading-relaxed">
          {errorStatus === 403
            ? 'You do not have authorization to view this employee profile. Personal records are restricted to HR administrators and designated direct line managers.'
            : errorMessage || 'The requested employee profile does not exist in the system directory.'}
        </p>
        <button
          onClick={() => navigate('/employees')}
          className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-xl bg-slate-900 text-white hover:bg-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4 mr-1.5" />
          Back to Directory
        </button>
      </div>
    );
  }

  // Check if current user is viewing their own profile (they may edit self permitted fields)
  const isSelf = user?.employee?.id === employee.id;
  const canEdit = canManage || isSelf;

  const initial = (employee.full_name || employee.employee_code || '?').charAt(0).toUpperCase();

  return (
    <div className="space-y-6">
      {/* Back button & Actions Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <Link
          to="/employees"
          className="inline-flex items-center text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors"
        >
          <ArrowLeft className="w-4 h-4 mr-1.5" />
          Back to Employee Directory
        </Link>

        <div className="flex items-center space-x-2">
          {canEdit && (
            <button
              onClick={() => setIsEditModalOpen(true)}
              className="inline-flex items-center px-3.5 py-2 text-xs font-semibold rounded-xl border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 transition-colors shadow-sm"
            >
              <Edit2 className="w-3.5 h-3.5 mr-1.5" />
              Edit Profile
            </button>
          )}

          {canManage && (
            <button
              onClick={() => setIsStatusModalOpen(true)}
              className="inline-flex items-center px-3.5 py-2 text-xs font-semibold rounded-xl border border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100 transition-colors shadow-sm"
            >
              <ShieldAlert className="w-3.5 h-3.5 mr-1.5" />
              Change Status
            </button>
          )}
        </div>
      </div>

      {/* Profile Header Card */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm">
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
          <div className="flex items-center space-x-4">
            <div className="w-16 h-16 rounded-2xl bg-brand-50 border border-brand-200 text-brand-700 font-bold flex items-center justify-center text-2xl flex-shrink-0 shadow-sm">
              {initial}
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h1 className="text-xl font-bold text-slate-900">{employee.full_name}</h1>
                <StatusBadge status={employee.employment_status} />
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                {employee.designation || 'Staff Member'} •{' '}
                <span className="font-mono text-slate-600 font-medium">{employee.employee_code}</span>
              </p>
              {employee.department && (
                <div className="flex items-center space-x-1.5 mt-2 text-xs text-brand-600 font-medium">
                  <Building2 className="w-3.5 h-3.5" />
                  <span>
                    {employee.department.name} ({employee.department.code})
                  </span>
                </div>
              )}
            </div>
          </div>

          <div className="text-left md:text-right text-xs text-slate-400">
            <div>User Account Linkage: <strong className="text-slate-700 font-mono">#{employee.user_id}</strong></div>
            <div className="mt-1">Record ID: <strong className="text-slate-700 font-mono">#{employee.id}</strong></div>
          </div>
        </div>
      </div>

      {/* Detailed Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Card 1: Personal & Contact Information */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <User className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Personal & Contact Details</h2>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <span className="text-slate-400 block mb-0.5">Full Name</span>
              <span className="font-semibold text-slate-800">{employee.full_name}</span>
            </div>

            <div>
              <span className="text-slate-400 block mb-0.5">Work Email</span>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <Mail className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono">{employee.work_email || 'Not Provided'}</span>
              </div>
            </div>

            <div>
              <span className="text-slate-400 block mb-0.5">Direct Phone</span>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <Phone className="w-3.5 h-3.5 text-slate-400" />
                <span>
                  {employee.phone ? (
                    employee.phone
                  ) : (
                    <span className="text-slate-400 italic">Restricted / Not Available</span>
                  )}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Card 2: Corporate Placement */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <Briefcase className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Corporate Placement</h2>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <span className="text-slate-400 block mb-0.5">Department</span>
              <span className="font-semibold text-slate-800">
                {employee.department ? employee.department.name : 'Unassigned'}
              </span>
            </div>

            <div>
              <span className="text-slate-400 block mb-0.5">Designation / Title</span>
              <span className="font-semibold text-slate-800">
                {employee.designation || 'Staff Member'}
              </span>
            </div>

            <div>
              <span className="text-slate-400 block mb-0.5">Employment Type</span>
              <span className="font-semibold text-slate-800">
                {employee.employment_type ? (
                  employee.employment_type.replace('_', ' ')
                ) : (
                  <span className="text-slate-400 italic">Restricted</span>
                )}
              </span>
            </div>

            <div>
              <span className="text-slate-400 block mb-0.5">Official Joining Date</span>
              <div className="flex items-center space-x-1.5 text-slate-700">
                <Calendar className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-mono">
                  {employee.joining_date || (
                    <span className="text-slate-400 italic">Restricted</span>
                  )}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Card 3: Reporting Manager Hierarchy */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <UserCheck className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">Reporting Hierarchy</h2>
          </div>

          <div className="text-xs">
            {employee.reporting_manager_id ? (
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200/80 flex items-center justify-between">
                <div>
                  <div className="font-bold text-slate-800">
                    {manager ? manager.full_name : `Manager #${employee.reporting_manager_id}`}
                  </div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {manager?.designation || 'Direct Line Manager'}
                  </div>
                </div>
                {manager && (
                  <Link
                    to={`/employees/${manager.id}`}
                    className="px-3 py-1.5 rounded-lg bg-white border border-slate-200 text-slate-700 hover:text-brand-600 hover:border-brand-300 font-semibold text-[11px] transition-colors"
                  >
                    View Manager
                  </Link>
                )}
              </div>
            ) : (
              <p className="text-slate-500 italic">
                No reporting manager assigned (Top-level corporate placement).
              </p>
            )}
          </div>
        </div>

        {/* Card 4: System Audit Timestamps */}
        <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2 pb-3 border-b border-slate-100">
            <Shield className="w-4 h-4 text-brand-600" />
            <h2 className="text-sm font-bold text-slate-800">System Record Audit</h2>
          </div>

          <div className="space-y-3 text-xs text-slate-600">
            <div className="flex items-center justify-between py-1 border-b border-slate-50">
              <span className="text-slate-400">Created At</span>
              <span className="font-mono text-[11px] text-slate-700">
                {employee.created_at ? new Date(employee.created_at).toLocaleString() : 'N/A'}
              </span>
            </div>

            <div className="flex items-center justify-between py-1 border-b border-slate-50">
              <span className="text-slate-400">Last Updated</span>
              <span className="font-mono text-[11px] text-slate-700">
                {employee.updated_at ? new Date(employee.updated_at).toLocaleString() : 'N/A'}
              </span>
            </div>

            <div className="flex items-center justify-between py-1">
              <span className="text-slate-400">Current Status</span>
              <StatusBadge status={employee.employment_status} size="sm" />
            </div>
          </div>
        </div>
      </div>

      {/* Modals */}
      <EmployeeFormModal
        isOpen={isEditModalOpen}
        onClose={() => setIsEditModalOpen(false)}
        onSuccess={() => fetchEmployeeDetails()}
        employeeToEdit={employee}
      />

      <EmployeeStatusModal
        isOpen={isStatusModalOpen}
        onClose={() => setIsStatusModalOpen(false)}
        onSuccess={() => fetchEmployeeDetails()}
        employee={employee}
      />
    </div>
  );
};
