import React, { useState, useEffect, useCallback } from 'react';
import {
  FileText,
  UserX,
  PlusCircle,
  RotateCcw,
  Clock,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  ArrowRight,
  ShieldAlert,
  Loader2,
  Calendar,
  MessageSquare,
  PackageCheck,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { resignationApi } from '../../api/resignation';
import { employeeApi } from '../../api/employees';
import { ResignationRequest, Employee, ResignationStatus } from '../../types';
import { StatusBadge } from '../../components/common/StatusBadge';
import { SubmitResignationModal } from '../../components/resignation/SubmitResignationModal';
import { ReviewResignationModal } from '../../components/resignation/ReviewResignationModal';
import { formatApiError } from '../../api/client';

export const ResignationPage: React.FC = () => {
  const { user, hasRole, hasPermission } = useAuth();

  const isHrAdmin = hasRole(['HR_ADMIN', 'SUPER_ADMIN']) || hasPermission('hr.resignation.manage');
  const isManager = hasRole('MANAGER') || hasPermission('hr.resignation.review');
  const canReview = isHrAdmin || isManager;

  const [activeTab, setActiveTab] = useState<'my' | 'approvals'>('my');

  // Employee's own resignation state
  const [myResignation, setMyResignation] = useState<ResignationRequest | null>(null);
  const [isLoadingMy, setIsLoadingMy] = useState<boolean>(true);
  const [isWithdrawing, setIsWithdrawing] = useState<boolean>(false);
  const [myError, setMyError] = useState<string | null>(null);

  // Management / Approvals state
  const [approvalsList, setApprovalsList] = useState<ResignationRequest[]>([]);
  const [employeesMap, setEmployeesMap] = useState<Record<number, Employee>>({});
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [isLoadingApprovals, setIsLoadingApprovals] = useState<boolean>(false);
  const [approvalsError, setApprovalsError] = useState<string | null>(null);

  // Modals state
  const [isSubmitModalOpen, setIsSubmitModalOpen] = useState<boolean>(false);
  const [selectedForReview, setSelectedForReview] = useState<ResignationRequest | null>(null);
  const [showWithdrawConfirm, setShowWithdrawConfirm] = useState<boolean>(false);

  // Fetch caller's resignation
  const fetchMyResignation = useCallback(async () => {
    setIsLoadingMy(true);
    setMyError(null);
    try {
      const data = await resignationApi.getMyResignation();
      setMyResignation(data);
    } catch (err: any) {
      // 404 means no active resignation, which is a normal state
      if (err?.response?.status === 404) {
        setMyResignation(null);
      } else {
        setMyError(formatApiError(err));
      }
    } finally {
      setIsLoadingMy(false);
    }
  }, []);

  // Fetch subordinate / company resignations
  const fetchApprovalsList = useCallback(async () => {
    if (!canReview) return;
    setIsLoadingApprovals(true);
    setApprovalsError(null);
    try {
      const params = statusFilter !== 'ALL' ? { status: statusFilter } : undefined;
      const list = await resignationApi.listResignations(params);
      setApprovalsList(list);

      // Resolve employee names
      try {
        const empResponse = await employeeApi.listEmployees({ limit: 100 });
        const map: Record<number, Employee> = {};
        empResponse.items.forEach((emp: Employee) => {
          map[emp.id] = emp;
        });
        setEmployeesMap(map);
      } catch {
        // Non-blocking if employee listing fails
      }
    } catch (err) {
      setApprovalsError(formatApiError(err));
    } finally {
      setIsLoadingApprovals(false);
    }
  }, [canReview, statusFilter]);

  useEffect(() => {
    fetchMyResignation();
  }, [fetchMyResignation]);

  useEffect(() => {
    if (activeTab === 'approvals') {
      fetchApprovalsList();
    }
  }, [activeTab, fetchApprovalsList]);

  // Handle employee withdrawal
  const handleWithdraw = async () => {
    if (!myResignation) return;
    setIsWithdrawing(true);
    try {
      await resignationApi.withdrawResignation(myResignation.id);
      setShowWithdrawConfirm(false);
      await fetchMyResignation();
    } catch (err) {
      setMyError(formatApiError(err));
    } finally {
      setIsWithdrawing(false);
    }
  };

  const getStepStatus = (
    stepName: 'SUBMITTED' | 'UNDER_REVIEW' | 'APPROVED' | 'COMPLETED',
    currentStatus?: ResignationStatus
  ): 'completed' | 'active' | 'upcoming' => {
    if (!currentStatus) return 'upcoming';
    const order: Record<string, number> = {
      SUBMITTED: 1,
      UNDER_REVIEW: 2,
      APPROVED: 3,
      COMPLETED: 4,
    };
    const currentOrder = order[currentStatus] || 0;
    const stepOrder = order[stepName] || 0;

    if (currentOrder > stepOrder) return 'completed';
    if (currentOrder === stepOrder) return 'active';
    return 'upcoming';
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <UserX className="h-7 w-7 text-rose-600" />
            Resignation Management
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Manage formal company resignations, manager handovers, and separation formalities.
          </p>
        </div>

        {activeTab === 'my' && !myResignation && (
          <button
            onClick={() => setIsSubmitModalOpen(true)}
            className="inline-flex items-center rounded-lg bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-rose-700 transition-colors"
          >
            <PlusCircle className="mr-2 h-4 w-4" />
            Submit Resignation
          </button>
        )}
      </div>

      {/* Tabs */}
      {canReview && (
        <div className="border-b border-slate-200">
          <nav className="-mb-px flex space-x-8">
            <button
              onClick={() => setActiveTab('my')}
              className={`py-3 px-1 border-b-2 font-medium text-sm flex items-center space-x-2 transition-colors ${
                activeTab === 'my'
                  ? 'border-rose-600 text-rose-600'
                  : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
              }`}
            >
              <FileText className="h-4 w-4" />
              <span>My Resignation</span>
            </button>
            <button
              onClick={() => setActiveTab('approvals')}
              className={`py-3 px-1 border-b-2 font-medium text-sm flex items-center space-x-2 transition-colors ${
                activeTab === 'approvals'
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
              }`}
            >
              <ShieldAlert className="h-4 w-4" />
              <span>Review Requests & Separations</span>
              {approvalsList.filter((r) => r.status === 'SUBMITTED' || r.status === 'UNDER_REVIEW')
                .length > 0 && (
                <span className="ml-1.5 rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-semibold text-rose-700">
                  {
                    approvalsList.filter(
                      (r) => r.status === 'SUBMITTED' || r.status === 'UNDER_REVIEW'
                    ).length
                  }
                </span>
              )}
            </button>
          </nav>
        </div>
      )}

      {/* Tab Content: My Resignation */}
      {activeTab === 'my' && (
        <div className="space-y-6">
          {isLoadingMy ? (
            <div className="flex h-64 items-center justify-center rounded-xl border border-slate-200 bg-white">
              <Loader2 className="h-8 w-8 animate-spin text-rose-600" />
            </div>
          ) : myError ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700 flex items-center space-x-2">
              <AlertCircle className="h-5 w-5 text-rose-600 flex-shrink-0" />
              <span>{myError}</span>
            </div>
          ) : !myResignation ? (
            /* Empty State */
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-slate-100 text-slate-400 mb-4">
                <FileText className="h-7 w-7" />
              </div>
              <h3 className="text-base font-semibold text-slate-900">No Resignation on Record</h3>
              <p className="mt-1 text-sm text-slate-500 max-w-sm mx-auto">
                You are currently in active employment status and have not submitted any resignation request.
              </p>
              <button
                onClick={() => setIsSubmitModalOpen(true)}
                className="mt-6 inline-flex items-center rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-rose-700 transition-colors"
              >
                <PlusCircle className="mr-2 h-4 w-4" />
                Submit Resignation
              </button>
            </div>
          ) : (
            /* Active / Past Resignation Details */
            <div className="space-y-6">
              {/* Stepper Progress Bar */}
              {['SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'COMPLETED'].includes(
                myResignation.status
              ) && (
                <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-6">
                    Separation Lifecycle Progress
                  </h3>
                  <div className="grid grid-cols-4 gap-4">
                    {[
                      { key: 'SUBMITTED', label: '1. Submitted', desc: 'Awaiting manager feedback' },
                      { key: 'UNDER_REVIEW', label: '2. Under Review', desc: 'Manager reviewed, with HR' },
                      { key: 'APPROVED', label: '3. Approved', desc: 'Clearance initiated' },
                      { key: 'COMPLETED', label: '4. Completed', desc: 'Separation finalized' },
                    ].map((step, idx) => {
                      const status = getStepStatus(
                        step.key as any,
                        myResignation.status as ResignationStatus
                      );
                      return (
                        <div key={idx} className="relative">
                          <div
                            className={`flex h-9 w-9 items-center justify-center rounded-full border-2 text-xs font-bold transition-colors ${
                              status === 'completed'
                                ? 'border-emerald-600 bg-emerald-600 text-white'
                                : status === 'active'
                                ? 'border-indigo-600 bg-indigo-50 text-indigo-700'
                                : 'border-slate-200 bg-slate-50 text-slate-400'
                            }`}
                          >
                            {status === 'completed' ? (
                              <CheckCircle2 className="h-5 w-5" />
                            ) : (
                              idx + 1
                            )}
                          </div>
                          <div className="mt-2.5">
                            <span
                              className={`text-xs font-semibold block ${
                                status === 'active'
                                  ? 'text-indigo-600'
                                  : status === 'completed'
                                  ? 'text-emerald-700'
                                  : 'text-slate-400'
                              }`}
                            >
                              {step.label}
                            </span>
                            <span className="text-[11px] text-slate-400 hidden sm:block">
                              {step.desc}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Terminal State Banners */}
              {myResignation.status === 'WITHDRAWN' && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <RotateCcw className="h-6 w-6 text-slate-500" />
                    <div>
                      <h4 className="text-sm font-semibold text-slate-800">
                        Resignation Was Withdrawn
                      </h4>
                      <p className="text-xs text-slate-500">
                        Your previous resignation request was withdrawn. You remain an active employee.
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setIsSubmitModalOpen(true)}
                    className="inline-flex items-center rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    Re-submit Resignation
                  </button>
                </div>
              )}

              {myResignation.status === 'REJECTED' && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-5 flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    <AlertCircle className="h-6 w-6 text-rose-600" />
                    <div>
                      <h4 className="text-sm font-semibold text-rose-900">
                        Resignation Was Rejected
                      </h4>
                      <p className="text-xs text-rose-700">
                        {myResignation.hr_feedback ||
                          'Your resignation request was not approved by HR administration.'}
                      </p>
                    </div>
                  </div>
                  <button
                    onClick={() => setIsSubmitModalOpen(true)}
                    className="inline-flex items-center rounded-lg bg-rose-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
                  >
                    Submit New Request
                  </button>
                </div>
              )}

              {/* Key Details Card */}
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-100 pb-4 mb-4">
                  <div className="flex items-center space-x-3">
                    <span className="text-sm font-semibold text-slate-900">
                      Request Details #{myResignation.id}
                    </span>
                    <StatusBadge status={myResignation.status} />
                  </div>

                  {/* Withdraw Action (if Submitted or Under Review) */}
                  {(myResignation.status === 'SUBMITTED' ||
                    myResignation.status === 'UNDER_REVIEW') && (
                    <button
                      onClick={() => setShowWithdrawConfirm(true)}
                      disabled={isWithdrawing}
                      className="inline-flex items-center rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 transition-colors"
                    >
                      <RotateCcw className="mr-1.5 h-3.5 w-3.5" />
                      Withdraw Resignation
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-sm">
                  <div>
                    <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
                      Resignation Date
                    </span>
                    <span className="mt-1 font-semibold text-slate-800 flex items-center gap-1.5">
                      <Calendar className="h-4 w-4 text-slate-400" />
                      {myResignation.resignation_date}
                    </span>
                  </div>

                  <div>
                    <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
                      Proposed Last Day
                    </span>
                    <span className="mt-1 font-semibold text-slate-800 flex items-center gap-1.5">
                      <Calendar className="h-4 w-4 text-slate-400" />
                      {myResignation.proposed_last_working_day}
                    </span>
                  </div>

                  <div>
                    <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">
                      Confirmed Last Day
                    </span>
                    <span className="mt-1 font-semibold flex items-center gap-1.5">
                      <Calendar className="h-4 w-4 text-slate-400" />
                      {myResignation.confirmed_last_working_day ? (
                        <span className="text-emerald-700">
                          {myResignation.confirmed_last_working_day}
                        </span>
                      ) : (
                        <span className="text-amber-600 italic">Pending Confirmation</span>
                      )}
                    </span>
                  </div>
                </div>

                {myResignation.reason && (
                  <div className="mt-6 pt-4 border-t border-slate-100">
                    <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-1">
                      Reason Stated
                    </span>
                    <p className="text-sm text-slate-700 bg-slate-50 p-3 rounded-lg border border-slate-100">
                      {myResignation.reason}
                    </p>
                  </div>
                )}
              </div>

              {/* Feedback Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                {/* Manager Feedback */}
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center space-x-2 text-slate-800 font-semibold text-xs uppercase tracking-wider mb-2">
                    <MessageSquare className="h-4 w-4 text-indigo-600" />
                    <span>Manager Feedback</span>
                  </div>
                  {myResignation.manager_feedback ? (
                    <p className="text-xs text-slate-700 leading-relaxed bg-indigo-50/50 p-3 rounded-lg border border-indigo-100">
                      {myResignation.manager_feedback}
                    </p>
                  ) : (
                    <p className="text-xs text-slate-400 italic">
                      Awaiting manager review and comments.
                    </p>
                  )}
                </div>

                {/* HR Feedback */}
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center space-x-2 text-slate-800 font-semibold text-xs uppercase tracking-wider mb-2">
                    <ShieldAlert className="h-4 w-4 text-rose-600" />
                    <span>HR Administration Feedback</span>
                  </div>
                  {myResignation.hr_feedback ? (
                    <p className="text-xs text-slate-700 leading-relaxed bg-slate-50 p-3 rounded-lg border border-slate-100">
                      {myResignation.hr_feedback}
                    </p>
                  ) : (
                    <p className="text-xs text-slate-400 italic">
                      No HR feedback recorded yet.
                    </p>
                  )}
                </div>
              </div>

              {/* Offboarding Clearance Checklist */}
              <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex items-center space-x-2 text-slate-800 font-semibold text-xs uppercase tracking-wider mb-4">
                  <PackageCheck className="h-4 w-4 text-emerald-600" />
                  <span>Offboarding Clearance Checklist</span>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="flex items-center justify-between p-3.5 rounded-lg border border-slate-100 bg-slate-50">
                    <span className="text-xs font-medium text-slate-700">Exit Interview</span>
                    {myResignation.exit_interview_completed ? (
                      <span className="inline-flex items-center text-xs font-semibold text-emerald-700">
                        <CheckCircle2 className="h-4 w-4 mr-1" />
                        Completed
                      </span>
                    ) : (
                      <span className="inline-flex items-center text-xs font-semibold text-amber-600">
                        <Clock className="h-4 w-4 mr-1" />
                        Pending
                      </span>
                    )}
                  </div>

                  <div className="flex items-center justify-between p-3.5 rounded-lg border border-slate-100 bg-slate-50">
                    <span className="text-xs font-medium text-slate-700">
                      Company Assets & Equipment Returned
                    </span>
                    {myResignation.company_assets_returned ? (
                      <span className="inline-flex items-center text-xs font-semibold text-emerald-700">
                        <CheckCircle2 className="h-4 w-4 mr-1" />
                        Returned
                      </span>
                    ) : (
                      <span className="inline-flex items-center text-xs font-semibold text-amber-600">
                        <Clock className="h-4 w-4 mr-1" />
                        Pending
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab Content: Review Requests (Manager & HR Admin) */}
      {activeTab === 'approvals' && canReview && (
        <div className="space-y-4">
          {/* Status Filter Bar */}
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center space-x-1.5 overflow-x-auto pb-1">
              {[
                { key: 'ALL', label: 'All Requests' },
                { key: 'SUBMITTED', label: 'Submitted' },
                { key: 'UNDER_REVIEW', label: 'Under Review' },
                { key: 'APPROVED', label: 'Approved' },
                { key: 'COMPLETED', label: 'Completed' },
                { key: 'REJECTED', label: 'Rejected' },
                { key: 'WITHDRAWN', label: 'Withdrawn' },
              ].map((filter) => (
                <button
                  key={filter.key}
                  onClick={() => setStatusFilter(filter.key)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                    statusFilter === filter.key
                      ? 'bg-slate-900 text-white'
                      : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {filter.label}
                </button>
              ))}
            </div>

            <button
              onClick={() => fetchApprovalsList()}
              disabled={isLoadingApprovals}
              className="inline-flex items-center rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 transition-colors"
            >
              <RotateCcw
                className={`h-3.5 w-3.5 mr-1.5 ${isLoadingApprovals ? 'animate-spin' : ''}`}
              />
              Refresh
            </button>
          </div>

          {/* Table Container */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            {isLoadingApprovals ? (
              <div className="flex h-64 items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-indigo-600" />
              </div>
            ) : approvalsError ? (
              <div className="p-6 text-center text-xs text-rose-600">{approvalsError}</div>
            ) : approvalsList.length === 0 ? (
              <div className="p-12 text-center">
                <HelpCircle className="mx-auto h-10 w-10 text-slate-300 mb-2" />
                <p className="text-sm font-semibold text-slate-700">No resignation requests found</p>
                <p className="text-xs text-slate-400 mt-1">
                  There are no resignations matching the current filter.
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                  <thead className="bg-slate-50 text-slate-500 font-semibold uppercase tracking-wider">
                    <tr>
                      <th className="py-3 px-4">Ref</th>
                      <th className="py-3 px-4">Employee</th>
                      <th className="py-3 px-4">Resignation Date</th>
                      <th className="py-3 px-4">Proposed LWD</th>
                      <th className="py-3 px-4">Confirmed LWD</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Clearance</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-slate-700">
                    {approvalsList.map((req) => {
                      const emp = employeesMap[req.employee_id];
                      return (
                        <tr key={req.id} className="hover:bg-slate-50/70 transition-colors">
                          <td className="py-3.5 px-4 font-mono font-medium text-slate-900">
                            #{req.id}
                          </td>
                          <td className="py-3.5 px-4">
                            <div className="font-semibold text-slate-900">
                              {emp ? `${emp.first_name} ${emp.last_name}` : `Employee #${req.employee_id}`}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              {emp?.employee_code || emp?.work_email || `ID: ${req.employee_id}`}
                            </div>
                          </td>
                          <td className="py-3.5 px-4 text-slate-600">{req.resignation_date}</td>
                          <td className="py-3.5 px-4 font-medium text-slate-900">
                            {req.proposed_last_working_day}
                          </td>
                          <td className="py-3.5 px-4">
                            {req.confirmed_last_working_day ? (
                              <span className="font-semibold text-emerald-700">
                                {req.confirmed_last_working_day}
                              </span>
                            ) : (
                              <span className="text-slate-400 italic">Not confirmed</span>
                            )}
                          </td>
                          <td className="py-3.5 px-4">
                            <StatusBadge status={req.status} size="sm" />
                          </td>
                          <td className="py-3.5 px-4">
                            <div className="space-y-0.5 text-[11px]">
                              <div>
                                Interview:{' '}
                                <span
                                  className={
                                    req.exit_interview_completed
                                      ? 'text-emerald-700 font-semibold'
                                      : 'text-slate-400'
                                  }
                                >
                                  {req.exit_interview_completed ? 'Yes' : 'No'}
                                </span>
                              </div>
                              <div>
                                Assets:{' '}
                                <span
                                  className={
                                    req.company_assets_returned
                                      ? 'text-emerald-700 font-semibold'
                                      : 'text-slate-400'
                                  }
                                >
                                  {req.company_assets_returned ? 'Yes' : 'No'}
                                </span>
                              </div>
                            </div>
                          </td>
                          <td className="py-3.5 px-4 text-right">
                            <button
                              onClick={() => setSelectedForReview(req)}
                              className="inline-flex items-center rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition-colors"
                            >
                              Review
                              <ArrowRight className="ml-1 h-3.5 w-3.5" />
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Submit Resignation Modal */}
      <SubmitResignationModal
        isOpen={isSubmitModalOpen}
        onClose={() => setIsSubmitModalOpen(false)}
        onSuccess={() => fetchMyResignation()}
      />

      {/* Review Resignation Modal */}
      <ReviewResignationModal
        isOpen={!!selectedForReview}
        onClose={() => setSelectedForReview(null)}
        onSuccess={() => {
          fetchApprovalsList();
          fetchMyResignation();
        }}
        resignation={selectedForReview}
        employeeName={
          selectedForReview && employeesMap[selectedForReview.employee_id]
            ? `${employeesMap[selectedForReview.employee_id].first_name} ${
                employeesMap[selectedForReview.employee_id].last_name
              }`
            : undefined
        }
        employeeCode={
          selectedForReview && employeesMap[selectedForReview.employee_id]
            ? employeesMap[selectedForReview.employee_id].employee_code
            : undefined
        }
        isHrAdmin={isHrAdmin}
        isManager={isManager}
      />

      {/* Withdraw Confirmation Dialog */}
      {showWithdrawConfirm && (
        <div className="fixed inset-0 z-50 overflow-y-auto">
          <div className="flex min-h-screen items-center justify-center p-4 text-center sm:p-0">
            <div
              className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm transition-opacity"
              onClick={() => setShowWithdrawConfirm(false)}
            />
            <div className="relative transform overflow-hidden rounded-xl bg-white p-6 text-left shadow-2xl transition-all sm:my-8 sm:w-full sm:max-w-md border border-slate-200">
              <div className="flex items-center space-x-3 mb-4">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-rose-100 text-rose-600">
                  <RotateCcw className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-semibold text-slate-900">Withdraw Resignation</h3>
                  <p className="text-xs text-slate-500">Cancel your resignation request</p>
                </div>
              </div>
              <p className="text-xs text-slate-600 mb-6 leading-relaxed">
                Are you sure you want to withdraw your resignation request? Your separation process
                will be cancelled and your employment status will remain active.
              </p>
              <div className="flex justify-end space-x-3">
                <button
                  type="button"
                  onClick={() => setShowWithdrawConfirm(false)}
                  disabled={isWithdrawing}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Keep Resignation
                </button>
                <button
                  type="button"
                  onClick={handleWithdraw}
                  disabled={isWithdrawing}
                  className="inline-flex items-center rounded-lg bg-rose-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-rose-700 disabled:opacity-50"
                >
                  {isWithdrawing ? (
                    <>
                      <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                      Withdrawing...
                    </>
                  ) : (
                    'Confirm Withdrawal'
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ResignationPage;
