import React, { useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { Bell, LogOut, User as UserIcon, Shield, ChevronDown, CheckCircle2 } from 'lucide-react';
import { Link } from 'react-router-dom';

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const [showDropdown, setShowDropdown] = useState(false);

  const getInitials = (email: string, name?: string | null): string => {
    if (name) {
      return name
        .split(' ')
        .map((n) => n[0])
        .join('')
        .toUpperCase()
        .slice(0, 2);
    }
    return email.slice(0, 2).toUpperCase();
  };

  const primaryRole = user?.roles?.[0] || 'EMPLOYEE';

  return (
    <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-20">
      <div className="flex items-center space-x-3">
        <div className="flex items-center space-x-2">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-tr from-brand-700 to-indigo-500 flex items-center justify-center shadow-sm">
            <span className="text-white font-bold text-lg tracking-wider">AI</span>
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-900 leading-tight">Enterprise Ops Copilot</h1>
            <p className="text-[11px] text-slate-500 font-medium">Operations & Workflow Platform</p>
          </div>
        </div>
      </div>

      <div className="flex items-center space-x-4">
        {/* Notification Bell with Badge Placeholder */}
        <Link
          to="/notifications"
          className="relative p-2 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-full transition-colors"
          title="Notifications"
        >
          <Bell className="w-5 h-5" />
          <span className="absolute top-1 right-1 w-2.5 h-2.5 bg-brand-600 rounded-full ring-2 ring-white"></span>
        </Link>

        {/* User Profile Menu */}
        <div className="relative">
          <button
            onClick={() => setShowDropdown(!showDropdown)}
            className="flex items-center space-x-3 p-1.5 rounded-lg hover:bg-slate-50 transition-colors border border-transparent hover:border-slate-200"
          >
            <div className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 font-semibold text-xs flex items-center justify-center border border-indigo-200">
              {getInitials(user?.email || '', user?.employee?.full_name)}
            </div>
            <div className="hidden md:block text-left">
              <div className="text-xs font-semibold text-slate-800 flex items-center space-x-1">
                <span>{user?.employee?.full_name || user?.email}</span>
                {user?.is_verified && (
                  <span title="Verified Account" className="inline-flex items-center">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                  </span>
                )}
              </div>
              <div className="text-[10px] text-slate-500 font-medium uppercase tracking-wider">
                {primaryRole}
              </div>
            </div>
            <ChevronDown className="w-4 h-4 text-slate-400 hidden md:block" />
          </button>

          {showDropdown && (
            <div
              className="absolute right-0 mt-2 w-64 bg-white rounded-xl shadow-lg border border-slate-200 py-2 z-50 text-sm"
              onMouseLeave={() => setShowDropdown(false)}
            >
              <div className="px-4 py-3 border-b border-slate-100">
                <p className="font-semibold text-slate-800 text-sm">{user?.employee?.full_name || 'Enterprise User'}</p>
                <p className="text-xs text-slate-500 truncate">{user?.email}</p>
                <div className="mt-2 flex flex-wrap gap-1">
                  {user?.roles?.map((r) => (
                    <span
                      key={r}
                      className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-100"
                    >
                      <Shield className="w-2.5 h-2.5 mr-1" />
                      {r}
                    </span>
                  ))}
                </div>
              </div>

              <Link
                to="/profile"
                onClick={() => setShowDropdown(false)}
                className="flex items-center px-4 py-2.5 text-slate-700 hover:bg-slate-50 hover:text-brand-600 transition-colors"
              >
                <UserIcon className="w-4 h-4 mr-3 text-slate-400" />
                My Profile
              </Link>

              <button
                onClick={() => {
                  setShowDropdown(false);
                  logout();
                }}
                className="w-full flex items-center px-4 py-2.5 text-rose-600 hover:bg-rose-50 transition-colors text-left"
              >
                <LogOut className="w-4 h-4 mr-3 text-rose-500" />
                Sign Out
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};
