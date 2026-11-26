import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import {
  Building2,
  Search,
  Plus,
  Eye,
  Edit2,
  Power,
  Users,
  AlertCircle,
  Filter,
} from 'lucide-react';
import { Department, Employee } from '../../types';
import { departmentApi } from '../../api/departments';
import { employeeApi } from '../../api/employees';
import { useAuth } from '../../context/AuthContext';
import { StatusBadge } from '../../components/common/StatusBadge';
import { EmptyState } from '../../components/common/EmptyState';
import { CardSkeleton } from '../../components/common/LoadingSpinner';
import { DepartmentFormModal } from '../../components/departments/DepartmentFormModal';
import { DepartmentStatusModal } from '../../components/departments/DepartmentStatusModal';
import { formatApiError } from '../../api/client';

export const DepartmentList: React.FC = () => {
  const { hasRole } = useAuth();
  const canManage = hasRole(['SUPER_ADMIN', 'HR_ADMIN']);

  const [departments, setDepartments] = useState<Department[]>([]);
  const [headEmployees, setHeadEmployees] = useState<Record<number, Employee>>({});
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Filters: Search by name/code (client-side), Active filter (backend)
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [activeFilter, setActiveFilter] = useState<string>('ALL');

  // Modals
  const [isFormModalOpen, setIsFormModalOpen] = useState<boolean>(false);
  const [departmentToEdit, setDepartmentToEdit] = useState<Department | null>(null);
  const [isStatusModalOpen, setIsStatusModalOpen] = useState<boolean>(false);
  const [departmentToToggle, setDepartmentToToggle] = useState<Department | null>(null);

  const fetchDepartments = useCallback(async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const is_active =
        activeFilter === 'ACTIVE' ? true : activeFilter === 'INACTIVE' ? false : undefined;

      const data = await departmentApi.listDepartments({ is_active });
      setDepartments(data);

      // Pre-fetch designated department head names where head_id is present
      const headIds = Array.from(
        new Set(data.map((d) => d.head_id).filter((id): id is number => typeof id === 'number'))
      );

      if (headIds.length > 0) {
        try {
          const empsRes = await employeeApi.listEmployees({ limit: 100 });
          const map: Record<number, Employee> = {};
          empsRes.items.forEach((emp) => {
            map[emp.id] = emp;
          });
          setHeadEmployees(map);
        } catch {
          // Non-critical if head employee map cannot be loaded
        }
      }
    } catch (err) {
      setErrorMessage(formatApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [activeFilter]);

  useEffect(() => {
    fetchDepartments();
  }, [fetchDepartments]);

  // Client-side search by name or code (as verified, backend list_departments doesn't take search param)
  const filteredDepartments = useMemo(() => {
    if (!searchTerm.trim()) return departments;
    const term = searchTerm.toLowerCase().trim();
    return departments.filter(
      (d) => d.name.toLowerCase().includes(term) || (d.code && d.code.toLowerCase().includes(term))
    );
  }, [departments, searchTerm]);

  const handleOpenAddModal = () => {
    setDepartmentToEdit(null);
    setIsFormModalOpen(true);
  };

  const handleOpenEditModal = (dept: Department) => {
    setDepartmentToEdit(dept);
    setIsFormModalOpen(true);
  };

  const handleOpenStatusModal = (dept: Department) => {
    setDepartmentToToggle(dept);
    setIsStatusModalOpen(true);
  };

  const handleSaved = () => {
    fetchDepartments();
  };

  return (
    <div className="space-y-6">
      {/* Top Banner & Header */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-6 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs font-semibold text-brand-600 mb-1">
            <Building2 className="w-4 h-4" />
            <span>Organizational Architecture</span>
          </div>
          <h1 className="text-2xl font-bold text-slate-800">Department Management</h1>
          <p className="text-xs text-slate-500 mt-1">
            Oversee corporate operational units, division leadership, and structural assignments.
          </p>
        </div>

        {canManage && (
          <button
            onClick={handleOpenAddModal}
            className="inline-flex items-center px-4 py-2 text-xs font-semibold rounded-xl bg-brand-600 text-white hover:bg-brand-700 active:bg-brand-800 transition-all shadow-sm shadow-brand-500/20"
          >
            <Plus className="w-4 h-4 mr-1.5" />
            Add Department
          </button>
        )}
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            placeholder="Search departments by name or code..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
          />
        </div>

        <div className="flex items-center space-x-2 w-full sm:w-auto">
          <div className="relative flex-1 sm:flex-initial">
            <Filter className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <select
              value={activeFilter}
              onChange={(e) => setActiveFilter(e.target.value)}
              className="w-full sm:w-44 pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white"
            >
              <option value="ALL">All Departments</option>
              <option value="ACTIVE">Active Only</option>
              <option value="INACTIVE">Inactive Only</option>
            </select>
          </div>
        </div>
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-rose-700 text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0" />
          <div className="flex-1 font-medium leading-relaxed">{errorMessage}</div>
        </div>
      )}

      {/* Department Cards Grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          <CardSkeleton rows={4} />
        </div>
      ) : filteredDepartments.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-8 shadow-sm">
          <EmptyState
            icon={Building2}
            title="No departments found"
            description="No department matched your search or status filter."
            actionText={canManage ? 'Add New Department' : undefined}
            onAction={canManage ? handleOpenAddModal : undefined}
          />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredDepartments.map((dept) => {
            const head = dept.head_id ? headEmployees[dept.head_id] : null;
            return (
              <div
                key={dept.id}
                className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-shadow flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div>
                      <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded-md bg-brand-50 text-brand-700 border border-brand-200 uppercase tracking-wide">
                        {dept.code}
                      </span>
                      <h3 className="text-base font-bold text-slate-800 mt-2 line-clamp-1">
                        {dept.name}
                      </h3>
                    </div>
                    <StatusBadge status={dept.is_active ? 'ACTIVE' : 'INACTIVE'} size="sm" />
                  </div>

                  <p className="text-xs text-slate-500 mb-4 line-clamp-2 min-h-[32px]">
                    {dept.description || 'No formal description defined for this department.'}
                  </p>

                  <div className="pt-3 border-t border-slate-100 space-y-1.5 text-xs text-slate-600">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-400">Department Head:</span>
                      <span className="font-medium text-slate-800">
                        {head ? head.full_name : dept.head_id ? `Head #${dept.head_id}` : 'Unassigned'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Card Actions */}
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                  <Link
                    to={`/departments/${dept.id}`}
                    className="inline-flex items-center text-brand-600 hover:text-brand-700 font-semibold transition-colors"
                  >
                    <Eye className="w-3.5 h-3.5 mr-1" />
                    View Details & Members
                  </Link>

                  {canManage && (
                    <div className="flex items-center space-x-1">
                      <button
                        onClick={() => handleOpenEditModal(dept)}
                        title="Edit Department"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50 transition-colors"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleOpenStatusModal(dept)}
                        title={dept.is_active ? 'Deactivate' : 'Activate'}
                        className={`p-1.5 rounded-lg transition-colors ${
                          dept.is_active
                            ? 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'
                            : 'text-slate-400 hover:text-emerald-600 hover:bg-emerald-50'
                        }`}
                      >
                        <Power className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Modals */}
      <DepartmentFormModal
        isOpen={isFormModalOpen}
        onClose={() => setIsFormModalOpen(false)}
        onSuccess={handleSaved}
        departmentToEdit={departmentToEdit}
      />

      <DepartmentStatusModal
        isOpen={isStatusModalOpen}
        onClose={() => setIsStatusModalOpen(false)}
        onSuccess={handleSaved}
        department={departmentToToggle}
      />
    </div>
  );
};
