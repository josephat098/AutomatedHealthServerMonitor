import React, { useCallback, useEffect, useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import { Sidebar } from '../components/Sidebar';
import { Navbar } from '../components/Navbar';
import { AssistantDrawer } from '../components/AssistantDrawer';
import { useAssistant } from '../contexts/AssistantContext';

export const MainLayout: React.FC = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();
  const { closeDrawer } = useAssistant();
  const onAssistantPage = location.pathname === '/assistant';

  const closeSidebar = useCallback(() => {
    setSidebarOpen(false);
  }, []);

  const toggleSidebar = useCallback(() => {
    setSidebarOpen((prev) => {
      const next = !prev;
      if (next) closeDrawer();
      return next;
    });
  }, [closeDrawer]);

  // Close mobile sidebar automatically when navigating
  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  // Allow Escape key to minimize the mobile sidebar drawer
  useEffect(() => {
    if (!sidebarOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSidebarOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [sidebarOpen]);

  // Reset mobile drawer state when crossing into the desktop breakpoint
  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return;
    const mediaQuery = window.matchMedia('(min-width: 1024px)');
    const handleChange = (e: MediaQueryListEvent) => {
      if (e.matches) setSidebarOpen(false);
    };
    mediaQuery.addEventListener('change', handleChange);
    return () => mediaQuery.removeEventListener('change', handleChange);
  }, []);

  return (
    <div className="flex h-screen supports-[height:100dvh]:h-dvh bg-slate-50 dark:bg-slate-950 overflow-hidden text-slate-900 dark:text-slate-100 transition-colors duration-150">
      <Sidebar isOpen={sidebarOpen} onClose={closeSidebar} />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Navbar isSidebarOpen={sidebarOpen} onToggleSidebar={toggleSidebar} />
        <main
          className={`flex-1 overflow-y-auto overflow-x-hidden p-3 sm:p-5 lg:p-6 bg-slate-50 dark:bg-slate-950 transition-colors duration-150 ${
            onAssistantPage ? 'pb-4 lg:pb-6' : 'pb-20 sm:pb-24 lg:pb-6'
          }`}
        >
          <div className="max-w-7xl mx-auto space-y-4 sm:space-y-6">
            <Outlet />
          </div>
        </main>
      </div>
      <AssistantDrawer />
    </div>
  );
};
