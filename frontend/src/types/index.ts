export interface Department {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  head_id?: number | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DepartmentCreate {
  name: string;
  code: string;
  description?: string | null;
  head_id?: number | null;
  is_active?: boolean;
}

export interface DepartmentUpdate {
  name?: string;
  code?: string;
  description?: string | null;
  head_id?: number | null;
  is_active?: boolean;
}

export interface DepartmentStatusUpdate {
  is_active: boolean;
}

export interface UnlinkedUser {
  id: number;
  email: string;
  is_active: boolean;
  is_verified?: boolean;
  created_at?: string;
  roles?: Array<{ id: number; name: string }>;
}

export interface Employee {
  id: number;
  employee_code: string;
  user_id: number;
  first_name?: string | null;
  last_name?: string | null;
  full_name: string;
  work_email?: string | null;
  phone?: string | null;
  department_id?: number | null;
  designation?: string | null;
  reporting_manager_id?: number | null;
  employment_type?: string | null;
  joining_date?: string | null;
  employment_status: string;
  created_at: string;
  updated_at: string;
  department?: Department | null;
}

export interface EmployeeCreate {
  employee_code: string;
  user_id: number;
  first_name?: string | null;
  last_name?: string | null;
  full_name?: string | null;
  work_email?: string | null;
  phone?: string | null;
  department_id?: number | null;
  designation?: string | null;
  reporting_manager_id?: number | null;
  employment_type?: string;
  joining_date?: string | null;
  employment_status?: string;
}

export interface EmployeeUpdate {
  first_name?: string | null;
  last_name?: string | null;
  full_name?: string | null;
  work_email?: string | null;
  phone?: string | null;
  department_id?: number | null;
  designation?: string | null;
  reporting_manager_id?: number | null;
  employment_type?: string | null;
  joining_date?: string | null;
  employment_status?: string | null;
}

export interface EmployeeStatusUpdate {
  employment_status: string;
}

export interface EmployeePagination {
  items: Employee[];
  total: number;
  skip: number;
  limit: number;
}

export interface LeaveType {
  id: number;
  name: string;
  code: string;
  description?: string | null;
  default_days_per_year: number;
  is_carry_forward_allowed: boolean;
  max_carry_forward_days: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface LeaveBalance {
  id: number;
  employee_id: number;
  leave_type_id: number;
  year: number;
  allocated_days: number;
  carried_forward_days: number;
  used_days: number;
  pending_days: number;
  available_days: number;
  leave_type?: LeaveType | null;
  created_at: string;
  updated_at: string;
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  leave_type_id: number;
  start_date: string;
  end_date: string;
  days_count: number;
  reason?: string | null;
  status: 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED';
  action_by_user_id?: number | null;
  action_at?: string | null;
  rejection_reason?: string | null;
  leave_type?: LeaveType | null;
  employee?: Employee | null;
  created_at: string;
  updated_at: string;
}

export interface LeaveRequestAction {
  status: 'APPROVED' | 'REJECTED' | 'CANCELLED';
  rejection_reason?: string | null;
}

export interface LeaveRequestCreate {
  leave_type_id: number;
  start_date: string;
  end_date: string;
  reason?: string | null;
}

export interface AttendanceRecord {
  id: number;
  employee_id: number;
  date: string;
  check_in?: string | null;
  check_out?: string | null;
  work_hours?: number | null;
  status: string;
  is_late: boolean;
  is_early_departure: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserMeResponse {
  id: number;
  email: string;
  is_active: boolean;
  is_verified: boolean;
  roles: string[];
  permissions: string[];
  created_at: string;
  employee?: Employee | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface MessageResponse {
  message: string;
}

export interface ApiErrorDetail {
  detail: string | { loc: string[]; msg: string; type: string }[];
}

export interface PolicyCitation {
  policy_id: number;
  policy_title: string;
  policy_code: string;
  category: string;
  section: string;
  excerpt: string;
  relevance_score: number;
}


export type ResignationStatus =
  | 'SUBMITTED'
  | 'UNDER_REVIEW'
  | 'APPROVED'
  | 'REJECTED'
  | 'WITHDRAWN'
  | 'COMPLETED';

export interface ResignationSubmitRequest {
  proposed_last_working_day: string;
  reason?: string;
}

export interface ResignationReviewRequest {
  status: ResignationStatus;
  manager_feedback?: string;
  hr_feedback?: string;
  confirmed_last_working_day?: string;
  exit_interview_completed?: boolean;
  company_assets_returned?: boolean;
}

export interface ResignationRequest {
  id: number;
  employee_id: number;
  resignation_date: string;
  proposed_last_working_day: string;
  confirmed_last_working_day?: string | null;
  reason?: string | null;
  status: ResignationStatus;
  manager_feedback?: string | null;
  hr_feedback?: string | null;
  exit_interview_completed: boolean;
  company_assets_returned: boolean;
  action_by_user_id?: number | null;
  action_at?: string | null;
  created_at: string;
  updated_at: string;
}

// ==========================================
// Phase 7 - Step 4: Insights & Drafter Types
// ==========================================

export interface AttendanceInsightSummary {
  total_records: number;
  present_count: number;
  half_day_count: number;
  absent_count: number;
  late_arrivals_count: number;
  early_departures_count: number;
  total_work_hours: number;
  average_work_hours: number;
}

export interface LeaveTypeBreakdown {
  leave_type: string;
  allocated_days: number;
  used_days: number;
  pending_days: number;
  available_days: number;
}

export interface LeaveUtilizationSummary {
  total_allocated_days: number;
  total_used_days: number;
  total_pending_days: number;
  total_available_days: number;
  utilization_rate_percentage: number;
  by_type: LeaveTypeBreakdown[];
}

export interface PendingApprovalSummary {
  request_id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  leave_type: string;
  start_date: string;
  end_date: string;
  days_count: number;
  applied_at: string;
  reason?: string | null;
}

export interface DepartmentOperationalSummary {
  department_id: number;
  department_name: string;
  department_code: string;
  headcount: number;
  total_leave_days_used: number;
  attendance_records_count: number;
}

export interface OperationalInsightsResponse {
  scope: 'EMPLOYEE' | 'MANAGER' | 'ORGANIZATION';
  role_description: string;
  calculated_at: string;
  date_range: string;
  data_limitations: string[];
  attendance: AttendanceInsightSummary;
  leave_utilization: LeaveUtilizationSummary;
  pending_approvals: PendingApprovalSummary[];
  pending_approvals_count: number;
  department_summaries?: DepartmentOperationalSummary[] | null;
}

export interface EmailDraftGenerateRequest {
  draft_type: 'LEAVE_REQUEST' | 'APPROVAL_NOTIFICATION' | 'REJECTION_NOTIFICATION' | 'HR_ANNOUNCEMENT';
  leave_request_id?: number | null;
  policy_code?: string | null;
  announcement_topic?: string | null;
  recipient_email?: string | null;
  additional_context?: string | null;
}

export interface EmailDraftGenerateResponse {
  draft_type: string;
  subject: string;
  body: string;
  recipient_to: string;
  is_ai_draft: boolean;
  auto_sent: boolean;
  disclaimer: string;
  grounded_facts: Record<string, any>;
  model: string;
  provider: string;
  is_mock: boolean;
}


