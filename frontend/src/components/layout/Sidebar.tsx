import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import {
  LayoutDashboard,
  Users,
  Building2,
  CalendarDays,
  CheckSquare,
  Clock,
  UserX,
  Mail,
  Bell,
  Shield,
  UserCheck,
  TrendingUp,
} from 'lucide-react';

interface NavItem {
  name: string;
  to: string;
  icon: React.ElementType;
  requiredRole?: string[];
  requiredPermission?: string[];
}

export const Sidebar: React.FC = () => {
  const { hasRole, hasPermission } = useAuth();

  const navigationItems: NavItem[] = [
    {
      name: 'Dashboard',
      to: '/',
      icon: LayoutDashboard,
    },
    {
      name: 'Operational Insights',
      to: '/insights',
      icon: TrendingUp,
    },
    {
      name: 'My Profile',
      to: '/profile',
      icon: UserCheck,
    },
    {
      name: 'Leave Management',
      to: '/leaves',
      icon: CalendarDays,
      requiredPermission: ['hr.leave.read'],
    },
    {
      name: 'Manager Approvals',
      to: '/approvals',
      icon: CheckSquare,
      requiredRole: ['MANAGER', 'HR_ADMIN', 'SUPER_ADMIN'],
    },
    {
      name: 'Attendance & Balance',
      to: '/attendance',
      icon: Clock,
      requiredPermission: ['hr.attendance.read'],
    },
    {
      name: 'Resignation',
      to: '/resignation',
      icon: UserX,
      requiredPermission: ['hr.resignation.submit', 'hr.resignation.review', 'hr.resignation.manage'],
    },
    {
      name: 'Email & Drafts',
      to: '/emails',
      icon: Mail,
      requiredPermission: ['communication.emails.draft'],
    },
    {
      name: 'Notifications',
      to: '/notifications',
      icon: Bell,
    },
    {
      name: 'Employees',
      to: '/employees',
      icon: Users,
      requiredPermission: ['employees.read'],
    },
    {
      name: 'Departments',
      to: '/departments',
      icon: Building2,
      requiredPermission: ['departments.read'],
    },
    {
      name: 'Audit Trail',
      to: '/admin/audit-logs',
      icon: Shield,
      requiredRole: ['HR_ADMIN', 'SUPER_ADMIN'],
    },
  ];

  // Filter items based on active user's roles and permissions
  const filteredNavItems = navigationItems.filter((item) => {
    if (item.requiredRole && !hasRole(item.requiredRole)) {
      return false;
    }
    if (item.requiredPermission && !hasPermission(item.requiredPermission)) {
      return false;
    }
    return true;
  });

  return (
    <aside className="w-64 bg-slate-900 text-slate-300 flex flex-col flex-shrink-0 min-h-[calc(100vh-4rem)] border-r border-slate-800">
      <div className="p-4">
        <div className="text-[11px] font-bold tracking-wider text-slate-400 uppercase px-3 py-2">
          Enterprise Operations
        </div>
        <nav className="space-y-1 mt-1">
          {filteredNavItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.name}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center px-3 py-2.5 rounded-lg text-xs font-semibold transition-all ${
                    isActive
                      ? 'bg-brand-600 text-white shadow-sm shadow-brand-500/30'
                      : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 mr-3 flex-shrink-0" />
                <span className="truncate">{item.name}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto p-4 border-t border-slate-800/80 text-[11px] text-slate-400 text-center">
        Enterprise AI Operations Copilot
        <div className="text-[10px] text-slate-500 mt-0.5">Phase 6 • Frontend Architecture</div>
      </div>
    </aside>
  );
};
