import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import { employeeApi } from '../api/employees';
import { Employee } from '../types';
import { formatApiError } from '../api/client';
import { StatusBadge } from '../components/common/StatusBadge';
import { LoadingSpinner } from '../components/common/LoadingSpinner';
import {
  User,
  Mail,
  Phone,
  Briefcase,
  Building2,
  Calendar,
  Shield,
  UserCheck,
  CheckCircle2,
  AlertCircle,
  Hash,
  Users,
  Key,
} from 'lucide-react';

export const Profile: React.FC = () => {
  const { user } = useAuth();
  const [employee, setEmployee] = useState<Employee | null>(user?.employee || null);
  const [reportingManager, setReportingManager] = useState<Employee | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const loadProfile = async () => {
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const empData = await employeeApi.getMyProfile();
        setEmployee(empData);

        // If reporting manager ID is present, attempt to load manager details safely
        if (empData.reporting_manager_id) {
          try {
            const mgr = await employeeApi.getEmployeeById(empData.reporting_manager_id);
            setReportingManager(mgr);
          } catch {
            // Row-level security safely blocks unauthorized direct access to other employee records
            setReportingManager(null);
          }
        }
      } catch (err) {
        // If /employees/me 404 (e.g. user without employee link yet), fallback to user.employee from auth
        if (user?.employee) {
          setEmployee(user.employee);
        } else {
          setErrorMessage(formatApiError(err));
        }
      } finally {
        setIsLoading(false);
      }
    };

    loadProfile();
  }, [user]);

  const getInitials = (name?: string | null, email?: string): string => {
    if (name && name.trim()) {
      const parts = name.trim().split(' ');
      if (parts.length >= 2) {
        return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
      }
      return name.slice(0, 2).toUpperCase();
    }
    if (email) {
      return email.slice(0, 2).toUpperCase();
    }
    return 'CO';
  };

  if (isLoading) {
    return <LoadingSpinner label="Loading employee profile..." size="lg" className="min-h-[400px]" />;
  }

  const primaryRole = user?.roles?.[0] || 'EMPLOYEE';
  const displayEmail = employee?.work_email || user?.email;
  const initials = getInitials(employee?.full_name, user?.email);

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-8">
      {errorMessage && !employee && (
        <div className="flex items-center space-x-2.5 p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-xs">
          <AlertCircle className="w-5 h-5 text-rose-500 shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* 1. HERO PROFILE CARD */}
      <div className="bg-white rounded-2xl border border-slate-200/90 shadow-sm overflow-hidden">
        {/* Cover Header Pattern */}
        <div className="h-32 bg-gradient-to-r from-slate-900 via-indigo-900 to-brand-900 relative">
          <div className="absolute top-4 right-4 flex items-center space-x-2">
            <span className="px-3 py-1 rounded-full text-xs font-semibold bg-white/10 text-white backdrop-blur-md border border-white/20">
              {primaryRole}
            </span>
            <StatusBadge status={employee?.employment_status || 'ACTIVE'} />
          </div>
        </div>

        {/* Profile Identity Bar */}
        <div className="px-6 sm:px-8 pb-6 pt-0 relative flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4 -mt-12 sm:-mt-14">
          <div className="flex flex-col sm:flex-row items-center sm:items-end space-y-3 sm:space-y-0 sm:space-x-5 text-center sm:text-left">
            <div className="w-24 h-24 rounded-2xl bg-white p-1 shadow-lg ring-4 ring-slate-100 flex-shrink-0">
              <div className="w-full h-full rounded-xl bg-gradient-to-br from-indigo-500 to-brand-600 flex items-center justify-center text-white font-extrabold text-2xl tracking-wider">
                {initials}
              </div>
            </div>

            <div className="space-y-1">
              <div className="flex items-center justify-center sm:justify-start space-x-2">
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
                  {employee?.full_name || user?.email.split('@')[0]}
                </h1>
                {user?.is_verified && (
                  <span title="Verified Enterprise Account">
                    <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                  </span>
                )}
              </div>
              <p className="text-sm font-medium text-slate-600">
                {employee?.designation || 'Corporate Member'}
                {employee?.department?.name && (
                  <span className="text-slate-400"> • {employee.department.name}</span>
                )}
              </p>
              <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2 pt-1">
                {employee?.employee_code && (
                  <span className="inline-flex items-center text-xs font-mono text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-md border border-slate-200">
                    <Hash className="w-3 h-3 mr-1 text-slate-400" />
                    {employee.employee_code}
                  </span>
                )}
                <span className="inline-flex items-center text-xs text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-md border border-slate-200">
                  <Mail className="w-3 h-3 mr-1 text-slate-400" />
                  {displayEmail}
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* 2. PROFILE DETAILS 2-COLUMN GRID */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Column 1: Organization & Employment Details */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-slate-100">
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100">
              <Briefcase className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Employment Information</h2>
              <p className="text-xs text-slate-500">Corporate placement and job metadata</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Employee Code</span>
              <span className="font-semibold text-slate-800 font-mono">
                {employee?.employee_code || 'Unassigned'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Department</span>
              <div className="text-right">
                <span className="font-semibold text-indigo-700 block">
                  {employee?.department?.name || 'Unassigned'}
                </span>
                {employee?.department?.code && (
                  <span className="text-[10px] text-slate-400 font-mono">
                    Code: {employee.department.code}
                  </span>
                )}
              </div>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Designation</span>
              <span className="font-semibold text-slate-800">
                {employee?.designation || 'Not specified'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Employment Type</span>
              <span className="font-semibold text-slate-800">
                {employee?.employment_type?.replace('_', ' ') || 'FULL TIME'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Joining Date</span>
              <span className="font-semibold text-slate-800">
                {employee?.joining_date
                  ? new Date(employee.joining_date).toLocaleDateString('en-US', {
                      month: 'long',
                      day: 'numeric',
                      year: 'numeric',
                    })
                  : 'On Record'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Employment Status</span>
              <StatusBadge status={employee?.employment_status || 'ACTIVE'} size="sm" />
            </div>
          </div>
        </div>

        {/* Column 2: Personal & Contact Information */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-slate-100">
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center border border-emerald-100">
              <UserCheck className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Personal & Account Details</h2>
              <p className="text-xs text-slate-500">Identity and verified contact records</p>
            </div>
          </div>

          <div className="divide-y divide-slate-100 text-xs">
            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Full Name</span>
              <span className="font-semibold text-slate-800">
                {employee?.full_name || user?.email.split('@')[0]}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Login Email</span>
              <span className="font-semibold text-slate-800">{user?.email}</span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Work Email</span>
              <span className="font-semibold text-slate-800">
                {employee?.work_email || user?.email}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Contact Phone</span>
              <span className="font-semibold text-slate-800">
                {employee?.phone || 'Not configured'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Account Verification</span>
              <span className="inline-flex items-center font-semibold text-emerald-600">
                <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                {user?.is_verified ? 'Verified Identity' : 'Pending Verification'}
              </span>
            </div>

            <div className="py-2.5 flex justify-between items-center">
              <span className="text-slate-500 font-medium">Member Since</span>
              <span className="font-semibold text-slate-800">
                {user?.created_at
                  ? new Date(user.created_at).toLocaleDateString('en-US', {
                      month: 'long',
                      day: 'numeric',
                      year: 'numeric',
                    })
                  : 'N/A'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* 3. REPORTING HIERARCHY & SECURITY ROLES (2-COLUMN GRID) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Reporting Manager Structure */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-slate-100">
            <div className="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center border border-purple-100">
              <Users className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Organizational Hierarchy</h2>
              <p className="text-xs text-slate-500">Reporting chain of command</p>
            </div>
          </div>

          {employee?.reporting_manager_id ? (
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400 block">
                Direct Reporting Manager
              </span>
              <div className="flex items-center space-x-3">
                <div className="w-10 h-10 rounded-xl bg-purple-100 text-purple-700 font-bold flex items-center justify-center text-sm border border-purple-200">
                  {reportingManager
                    ? getInitials(reportingManager.full_name)
                    : `M${employee.reporting_manager_id}`}
                </div>
                <div>
                  <h4 className="text-sm font-bold text-slate-800">
                    {reportingManager?.full_name || `Manager ID #${employee.reporting_manager_id}`}
                  </h4>
                  <p className="text-xs text-slate-500">
                    {reportingManager?.designation || 'Reporting Supervisor'}
                    {reportingManager?.department?.name && ` • ${reportingManager.department.name}`}
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-slate-50/60 border border-dashed border-slate-200 text-center text-xs text-slate-500">
              No direct reporting manager assigned (Reporting directly to Executive Leadership).
            </div>
          )}
        </div>

        {/* Security Roles & Authority Matrix */}
        <div className="bg-white rounded-2xl border border-slate-200/90 p-6 shadow-sm space-y-4">
          <div className="flex items-center space-x-2.5 pb-3 border-b border-slate-100">
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center border border-blue-100">
              <Shield className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Security Privileges & Roles</h2>
              <p className="text-xs text-slate-500">FastAPI backend-enforced permissions</p>
            </div>
          </div>

          <div className="space-y-3">
            <div>
              <span className="text-xs font-semibold text-slate-700 block mb-1.5">
                Assigned Security Roles
              </span>
              <div className="flex flex-wrap gap-2">
                {user?.roles?.map((role) => (
                  <span
                    key={role}
                    className="inline-flex items-center px-3 py-1 rounded-lg text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 shadow-sm"
                  >
                    <Shield className="w-3 h-3 mr-1.5 text-indigo-500" />
                    {role}
                  </span>
                ))}
              </div>
            </div>

            <div className="pt-2 border-t border-slate-100">
              <div className="flex items-center justify-between text-xs text-slate-600 mb-2">
                <span className="font-semibold">Granted Capabilities</span>
                <span className="font-mono text-slate-500">
                  {user?.permissions?.length || 0} permissions active
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-36 overflow-y-auto pr-1">
                {user?.permissions?.slice(0, 15).map((perm) => (
                  <span
                    key={perm}
                    className="px-2 py-0.5 rounded text-[10px] font-mono bg-slate-100 text-slate-600 border border-slate-200/60"
                  >
                    {perm}
                  </span>
                ))}
                {(user?.permissions?.length || 0) > 15 && (
                  <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-500">
                    +{(user?.permissions?.length || 0) - 15} more
                  </span>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
