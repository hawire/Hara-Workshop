import React from 'react';
import { Menu, ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAuthStore } from '../../store/authStore';

interface DashboardHeaderProps {
  title: string;
  subtitle?: string;
  onOpenMobileMenu?: () => void;
}

export const DashboardHeader: React.FC<DashboardHeaderProps> = ({
  title,
  subtitle,
  onOpenMobileMenu,
}) => {
  const { user } = useAuthStore();

  return (
    <header className="bg-metal-900 border-b border-metal-800 sticky top-0 z-20 px-4 sm:px-6 lg:px-8 py-3.5 shadow-sm">
      <div className="flex items-center justify-between gap-4">
        {/* Left: Mobile trigger & Page Titles */}
        <div className="flex items-center space-x-3">
          {onOpenMobileMenu && (
            <button
              type="button"
              onClick={onOpenMobileMenu}
              className="md:hidden text-gray-400 hover:text-white p-1.5 rounded-md hover:bg-metal-800 focus:outline-none"
              aria-label="Open sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
          )}
          <div className="text-left">
            <h1 className="text-base sm:text-xl font-bold text-white tracking-wide leading-tight">
              {title}
            </h1>
            {subtitle && (
              <p className="text-xs text-gray-400 mt-0.5 hidden sm:block">{subtitle}</p>
            )}
          </div>
        </div>

        {/* Right: Live Site link & Manager badge */}
        <div className="flex items-center space-x-3">
          <Link
            to="/"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center space-x-1.5 text-xs text-gray-300 hover:text-white bg-metal-800 hover:bg-metal-700 px-3 py-1.5 rounded-lg border border-metal-700 transition-colors"
          >
            <span>Live Website</span>
            <ExternalLink className="w-3 h-3 text-metal-400" />
          </Link>

          <div className="hidden sm:flex items-center space-x-2 pl-3 border-l border-metal-800">
            <div className="w-8 h-8 rounded-full bg-brand-red flex items-center justify-center text-white font-bold text-xs border border-red-400/40 shadow-sm">
              {user?.first_name ? user.first_name[0].toUpperCase() : 'M'}
            </div>
            <div className="hidden md:block text-left">
              <p className="text-xs font-semibold text-white leading-tight">
                {user?.full_name || user?.email || 'Manager'}
              </p>
              <span className="text-[10px] text-metal-400">Authorized Manager</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
};
