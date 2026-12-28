import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../services/api';
import { OverviewStats } from '../types';
import { LogOut, User as UserIcon, Bell, Menu, X, ShieldCheck } from 'lucide-react';

interface NavbarProps {
  isSidebarOpen: boolean;
  onToggleSidebar: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ isSidebarOpen, onToggleSidebar }) => {
  const { user, logout } = useAuth();
  const [activeAlerts, setActiveAlerts] = useState<number>(0);
  const roleLabel = user?.role?.name ? user.role.name.replace('_', ' ').toUpperCase() : 'AUTHENTICATED';

  useEffect(() => {
    let mounted = true;
    const fetchCount = () => {
      api
        .get<OverviewStats>('/monitoring/overview')
        .then((res) => {
          if (mounted) setActiveAlerts(res.data.active_alerts || 0);
        })
        .catch(() => {});
    };
    fetchCount();
    const timer = setInterval(fetchCount, 20000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <header className="h-14 sm:h-16 bg-slate-900/60 backdrop-blur border-b border-slate-800 flex items-center justify-between gap-2 px-3 sm:px-6 z-10 flex-shrink-0">
      <div className="flex items-center gap-2.5 sm:gap-4 min-w-0">
        <button
          type="button"
          onClick={onToggleSidebar}
          className="lg:hidden p-2 -ml-1 text-slate-300 hover:text-white hover:bg-slate-800 rounded-lg transition flex-shrink-0"
          aria-label={isSidebarOpen ? 'Minimize sidebar' : 'Open navigation menu'}
          aria-expanded={isSidebarOpen}
          aria-controls="app-sidebar"
          title={isSidebarOpen ? 'Minimize sidebar' : 'Open navigation menu'}
        >
          {isSidebarOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>

        <div className="flex sm:hidden items-center gap-2 min-w-0">
          <div className="w-7 h-7 rounded-md bg-blue-600 flex items-center justify-center text-white flex-shrink-0">
            <ShieldCheck className="w-4 h-4" />
          </div>
          <span className="text-sm font-semibold text-slate-100 truncate">Server Monitor</span>
        </div>

        <span className="hidden sm:inline-flex text-xs uppercase tracking-wider font-semibold text-slate-400 bg-slate-800 px-2.5 py-1 rounded truncate">
          Central Health Console
        </span>
      </div>

      <div className="flex items-center gap-1.5 sm:gap-4 flex-shrink-0">
        <Link
          to="/alerts"
          className="relative p-2 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded-lg transition"
          title={activeAlerts > 0 ? `${activeAlerts} active alert(s)` : 'View Alerts'}
        >
          <Bell className="w-5 h-5" />
          {activeAlerts > 0 && (
            <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-600 text-white text-[10px] font-bold flex items-center justify-center">
              {activeAlerts > 99 ? '99+' : activeAlerts}
            </span>
          )}
        </Link>

        <div className="h-5 sm:h-6 w-px bg-slate-800" />

        <div className="flex items-center gap-1.5 sm:gap-3">
          <div className="w-8 h-8 rounded-full bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-300 flex-shrink-0">
            <UserIcon className="w-4 h-4" />
          </div>
          <div className="hidden md:block text-left">
            <p className="text-sm font-medium text-slate-200 leading-tight">
              {user?.username || 'Administrator'}
            </p>
            <p className="text-xs text-slate-500 leading-tight">{roleLabel}</p>
          </div>

          <button
            onClick={logout}
            className="p-2 text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 rounded-lg transition sm:ml-1"
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </header>
  );
};
