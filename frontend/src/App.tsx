import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ProtectedRoute } from './components/auth/ProtectedRoute';
import { DashboardLayout } from './components/layout/DashboardLayout';
import { Login } from './pages/Login';
import { Dashboard } from './pages/Dashboard';
import { Profile } from './pages/Profile';
import { EmployeeList } from './pages/employees/EmployeeList';
import { EmployeeDetails } from './pages/employees/EmployeeDetails';
import { DepartmentList } from './pages/departments/DepartmentList';
import { DepartmentDetails } from './pages/departments/DepartmentDetails';
import { LeaveManagement } from './pages/leaves/LeaveManagement';
import { ManagerApprovals } from './pages/leaves/ManagerApprovals';
import { AttendanceBalance } from './pages/leaves/AttendanceBalance';
import { ResignationPage } from './pages/resignation/ResignationPage';
import { OperationalInsights } from './pages/OperationalInsights';
import { EmailDrafterPage } from './pages/EmailDrafterPage';
import { NotificationsPage } from './pages/NotificationsPage';
import { AuditLogsPage } from './pages/admin/AuditLogsPage';

// Placeholder view for screens scheduled in upcoming steps
const ScreenPlaceholder: React.FC<{ title: string; step: number; description: string }> = ({
  title,
  step,
  description,
}) => (
  <div className="bg-white rounded-2xl border border-slate-200/80 p-8 text-center max-w-xl mx-auto my-12 shadow-sm">
    <div className="w-12 h-12 rounded-xl bg-brand-50 border border-brand-100 text-brand-600 flex items-center justify-center mx-auto mb-4 font-bold text-sm">
      Step {step}
    </div>
    <h2 className="text-xl font-bold text-slate-800 mb-2">{title}</h2>
    <p className="text-slate-600 text-sm mb-4">{description}</p>
    <div className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">
      Foundation verified • Ready for Step {step} implementation
    </div>
  </div>
);

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Authentication Route */}
          <Route path="/login" element={<Login />} />

          {/* Protected Application Shell */}
          <Route element={<ProtectedRoute />}>
            <Route element={<DashboardLayout />}>
              <Route index element={<Dashboard />} />
              <Route path="profile" element={<Profile />} />
              <Route path="employees" element={<EmployeeList />} />
              <Route path="employees/:id" element={<EmployeeDetails />} />
              <Route path="departments" element={<DepartmentList />} />
              <Route path="departments/:id" element={<DepartmentDetails />} />
              <Route path="leaves" element={<LeaveManagement />} />
              <Route path="approvals" element={<ManagerApprovals />} />
              <Route path="attendance" element={<AttendanceBalance />} />
              <Route path="resignation" element={<ResignationPage />} />
              <Route path="insights" element={<OperationalInsights />} />
              <Route path="emails" element={<EmailDrafterPage />} />
              <Route path="notifications" element={<NotificationsPage />} />
              <Route path="admin/audit-logs" element={<AuditLogsPage />} />
            </Route>
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
