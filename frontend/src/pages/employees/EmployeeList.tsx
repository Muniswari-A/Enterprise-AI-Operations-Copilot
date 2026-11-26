import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import {
  Users,
  Search,
  Filter,
  Plus,
  ChevronLeft,
  ChevronRight,
  Eye,
  Edit2,
  ShieldAlert,
  Building2,
  Briefcase,
  AlertCircle,
} from 'lucide-react';
import { Employee, Department } from '../../types';
import { employeeApi } from '../../api/employees';
import { departmentApi } from '../../api/departments';
import { useAuth } from '../../context/AuthContext';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EmptyState } from '../../components/common/EmptyState';
import { CardSkeleton } from '../../components/common/LoadingSpinner';
import { EmployeeFormModal } from '../../components/employees/EmployeeFormModal';
import { EmployeeStatusModal } from '../../components/employees/EmployeeStatusModal';
import { formatApiError } from '../../api/client';

export const EmployeeList: React.FC = () => {
  const { hasRole } = useAuth();
  const canManage = hasRole(['SUPER_ADMIN', 'HR_ADMIN']);

  // Data states
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Filters & Pagination
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedDept, setSelectedDept] = useState<string>('');
  const [selectedStatus, setSelectedStatus] = useState<string>('');
  const [selectedType, setSelectedType] = useState<string>('');
  const [currentPage, setCurrentPage] = useState<number>(1);
  const pageSize = 15;

  // Modal states
  const [isFormModalOpen, setIsFormModalOpen] = useState<boolean>(false);
  const [employeeToEdit, setEmployeeToEdit] = useState<Employee | null>(null);
  const [isStatusModalOpen, setIsStatusModalOpen] = useState<boolean>(false);
  const [employeeToChangeStatus, setEmployeeToChangeStatus] = useState<Employee | null>(null);

  // Load department list for filter
  useEffect(() => {
    departmentApi
      .listDepartments()
      .then(setDepartments)
      .catch((err) => console.error('Failed to load departments for filter:', err));
  }, []);

  // Fetch employees from backend
  const fetchEmployees = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const skip = (currentPage - 1) * pageSize;
      const res = await employeeApi.listEmployees({
        skip,
        limit: pageSize,
        search: searchTerm.trim() || undefined,
        department_id: selectedDept ? Number(selectedDept) : undefined,
        employment_status: selectedStatus || undefined,
      });

      setEmployees(res.items);
      setTotalCount(res.total);
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [currentPage, searchTerm, selectedDept, selectedStatus]);

  useEffect(() => {
    fetchEmployees();
  }, [fetchEmployees]);

  // Client-side filtering for employment_type since backend list_employees doesn't support type param
  const displayedEmployees = selectedType
    ? employees.filter((e) => (e.employment_type || '').toUpperCase() === selectedType.toUpperCase())
    : employees;

  const totalPages = Math.ceil(totalCount / pageSize) || 1;

  const handleOpenAddModal = () => {
    setEmployeeToEdit(null);
    setIsFormModalOpen(true);
  };

  const handleOpenEditModal = (emp: Employee) => {
    setEmployeeToEdit(emp);
    setIsFormModalOpen(true);
  };

  const handleOpenStatusModal = (emp: Employee) => {
    setEmployeeToChangeStatus(emp);
    setIsStatusModalOpen(true);
  };

  const handleEmployeeSaved = () => {
    fetchEmployees();
  };

  return (
    <div className="space-y-6">
      {/* Top Banner & Header */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-600 mb-1">
            <Users className="w-4 h-4" />
            <span>Human Capital Management</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-800">Employee Directory</h1>
          <p className="text-xs text-slate-500 mt-1">
            Manage organization members, assignments, reporting hierarchies, and active statuses.
          </p>
        </div>

        {canManage && (
          <button
            onClick={handleOpenAddModal}
            className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-xl bg-brand-600 text-white hover:bg-brand-700 active:bg-brand-800 transition-all shadow-sm shadow-brand-500/20"
          >
            <Plus className="w-4 h-4 mr-1.5" />
            Add Employee
          </button>
        )}
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {/* Search Input */}
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              type="text"
              placeholder="Search by code, name, or email..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
            />
          </div>

          {/* Department Filter */}
          <div className="relative">
            <Building2 className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <select
              value={selectedDept}
              onChange={(e) => {
                setSelectedDept(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="">All Departments</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.name} ({dept.code})
                </option>
              ))}
            </select>
          </div>

          {/* Status Filter */}
          <div className="relative">
            <Filter className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <select
              value={selectedStatus}
              onChange={(e) => {
                setSelectedStatus(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="">All Statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="PROBATION">Probation</option>
              <option value="INACTIVE">Inactive</option>
              <option value="SUSPENDED">Suspended</option>
              <option value="TERMINATED">Terminated</option>
            </select>
          </div>

          {/* Employment Type Filter (Client-side) */}
          <div className="relative">
            <Briefcase className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <select
              value={selectedType}
              onChange={(e) => setSelectedType(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="">All Employment Types</option>
              <option value="FULL_TIME">Full Time</option>
              <option value="PART_TIME">Part Time</option>
              <option value="CONTRACTOR">Contractor</option>
              <option value="INTERN">Intern</option>
            </select>
          </div>
        </div>

        {/* Total stats pill */}
        <div className="flex items-center justify-between text-xs text-slate-500 pt-1 border-t border-slate-100">
          <span>
            Showing <strong className="text-slate-800">{displayedEmployees.length}</strong> of{' '}
            <strong className="text-slate-800">{totalCount}</strong> recorded employees
          </span>
          {(searchTerm || selectedDept || selectedStatus || selectedType) && (
            <button
              onClick={() => {
                setSearchTerm('');
                setSelectedDept('');
                setSelectedStatus('');
                setSelectedType('');
                setCurrentPage(1);
              }}
              className="text-brand-600 hover:text-brand-700 font-semibold transition-colors"
            >
              Clear Filters
            </button>
          )}
        </div>
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
        </div>
      )}

      {/* Employee Data Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        {isLoading ? (
          <div className="p-6">
            <CardSkeleton rows={5} />
          </div>
        ) : displayedEmployees.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={Users}
              title="No employees found"
              description="No employee records matched your filter criteria or directory search."
              actionText={canManage ? 'Add New Employee' : undefined}
              onAction={canManage ? handleOpenAddModal : undefined}
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/60 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="py-3 px-4">Employee</th>
                  <th className="py-3 px-4">Work Email</th>
                  <th className="py-3 px-4">Department</th>
                  <th className="py-3 px-4">Designation</th>
                  <th className="py-3 px-4">Type</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Joining Date</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-xs text-slate-700">
                {displayedEmployees.map((emp) => {
                  const initial = (emp.full_name || emp.employee_code || '?').charAt(0).toUpperCase();
                  return (
                    <tr key={emp.id} className="hover:bg-slate-50/80 transition-colors">
                      {/* Name & Code */}
                      <td className="py-3 px-4">
                        <div className="flex items-center space-x-3">
                          <div className="w-8 h-8 rounded-full bg-brand-50 border border-brand-200 text-brand-700 font-bold flex items-center justify-center flex-shrink-0 text-xs">
                            {initial}
                          </div>
                          <div>
                            <Link
                              to={`/employees/${emp.id}`}
                              className="font-semibold text-slate-900 hover:text-brand-600 transition-colors line-clamp-1"
                            >
                              {emp.full_name}
                            </Link>
                            <span className="text-[11px] text-slate-400 font-mono">
                              {emp.employee_code}
                            </span>
                          </div>
                        </div>
                      </td>

                      {/* Email */}
                      <td className="py-3 px-4 font-mono text-slate-600">
                        {emp.work_email || (
                          <span className="text-slate-400 italic">None</span>
                        )}
                      </td>

                      {/* Department */}
                      <td className="py-3 px-4">
                        {emp.department ? (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium text-[11px]">
                            {emp.department.name}
                          </span>
                        ) : (
                          <span className="text-slate-400 italic">Unassigned</span>
                        )}
                      </td>

                      {/* Designation */}
                      <td className="py-3 px-4 text-slate-600">
                        {emp.designation || <span className="text-slate-400 italic">Not set</span>}
                      </td>

                      {/* Type */}
                      <td className="py-3 px-4 text-slate-600 text-[11px]">
                        {emp.employment_type ? (
                          emp.employment_type.replace('_', ' ')
                        ) : (
                          <span className="text-slate-400 italic">Restricted</span>
                        )}
                      </td>

                      {/* Status */}
                      <td className="py-3 px-4">
                        <StatusBadge status={emp.employment_status} size="sm" />
                      </td>

                      {/* Joining Date */}
                      <td className="py-3 px-4 text-slate-500 font-mono text-[11px]">
                        {emp.joining_date || (
                          <span className="text-slate-400 italic">Restricted</span>
                        )}
                      </td>

                      {/* Actions */}
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end space-x-1">
                          <Link
                            to={`/employees/${emp.id}`}
                            title="View Employee Profile"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                          >
                            <Eye className="w-4 h-4" />
                          </Link>

                          {canManage && (
                            <>
                              <button
                                onClick={() => handleOpenEditModal(emp)}
                                title="Edit Employee Details"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50 transition-colors"
                              >
                                <Edit2 className="w-4 h-4" />
                              </button>
                              <button
                                onClick={() => handleOpenStatusModal(emp)}
                                title="Change Status"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                              >
                                <ShieldAlert className="w-4 h-4" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination footer */}
        {!isLoading && totalCount > 0 && (
          <div className="flex items-center justify-between px-6 py-4 border-t border-slate-100 bg-slate-50/40 text-xs">
            <span className="text-slate-500">
              Page <strong className="text-slate-800">{currentPage}</strong> of{' '}
              <strong className="text-slate-800">{totalPages}</strong>
            </span>
            <div className="flex items-center space-x-2">
              <button
                onClick={() => setCurrentPage((p) => Math.max(p - 1, 1))}
                disabled={currentPage <= 1}
                className="px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:hover:bg-transparent transition-colors flex items-center space-x-1"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Previous</span>
              </button>
              <button
                onClick={() => setCurrentPage((p) => Math.min(p + 1, totalPages))}
                disabled={currentPage >= totalPages}
                className="px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:hover:bg-transparent transition-colors flex items-center space-x-1"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Modals */}
      <EmployeeFormModal
        isOpen={isFormModalOpen}
        onClose={() => setIsFormModalOpen(false)}
        onSuccess={handleEmployeeSaved}
        employeeToEdit={employeeToEdit}
      />

      <EmployeeStatusModal
        isOpen={isStatusModalOpen}
        onClose={() => setIsStatusModalOpen(false)}
        onSuccess={handleEmployeeSaved}
        employee={employeeToChangeStatus}
      />
    </div>
  );
};
