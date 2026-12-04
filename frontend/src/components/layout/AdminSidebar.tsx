import React from 'react';
import { NavLink, useNavigate, Link } from 'react-router-dom';
import {
  LayoutDashboard,
  Package,
  PlusCircle,
  LogOut,
  ExternalLink,
  ShieldCheck,
} from 'lucide-react';
import { useAuthStore } from '../../store/authStore';

interface AdminSidebarProps {
  onCloseMobile?: () => void;
}

export const AdminSidebar: React.FC<AdminSidebarProps> = ({ onCloseMobile }) => {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    onCloseMobile?.();
    navigate('/admin/login', { replace: true });
  };

  const navItems = [
    { name: 'Overview', path: '/admin/dashboard', icon: LayoutDashboard, exact: true },
    { name: 'Products', path: '/admin/products', icon: Package, exact: true },
    { name: 'Add Product', path: '/admin/products/new', icon: PlusCircle, exact: true },
  ];

  return (
    <aside className="w-64 bg-metal-950 border-r border-metal-800 flex flex-col h-full select-none">
      {/* Brand Header */}
      <div className="p-4 border-b border-metal-800 flex items-center space-x-3 bg-metal-900/50">
        <img
          src="/hara-logo-transparent.png"
          alt="Hara Logo"
          className="h-10 w-10 object-contain p-0.5 rounded-full bg-white border border-brand-red/80 shadow-sm"
        />
        <div>
          <h2 className="text-white font-bold text-sm tracking-wider uppercase leading-tight">
            HARA <span className="text-brand-red">WORKSHOP</span>
          </h2>
          <span className="text-[10px] text-brand-red font-semibold tracking-wider uppercase block">
            Manager Portal
          </span>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1.5 overflow-y-auto">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-metal-400 px-3 pb-1">
          Catalog Management
        </p>

        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.exact}
              onClick={onCloseMobile}
              className={({ isActive }) =>
                `flex items-center space-x-2.5 px-3 py-2.5 rounded-lg text-xs font-medium transition-all ${
                  isActive
                    ? 'bg-brand-red text-white shadow-sm font-semibold'
                    : 'text-gray-300 hover:bg-metal-800 hover:text-white'
                }`
              }
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              <span>{item.name}</span>
            </NavLink>
          );
        })}

        <div className="pt-4 mt-4 border-t border-metal-800/80 space-y-1">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-metal-400 px-3 pb-1">
            Public Storefront
          </p>
          <Link
            to="/products"
            target="_blank"
            rel="noopener noreferrer"
            onClick={onCloseMobile}
            className="flex items-center justify-between px-3 py-2.5 rounded-lg text-xs font-medium text-gray-300 hover:bg-metal-800 hover:text-white transition-all"
          >
            <span>View Public Catalog</span>
            <ExternalLink className="w-3.5 h-3.5 text-metal-400" />
          </Link>
        </div>
      </nav>

      {/* Footer Account & Logout */}
      <div className="p-3 border-t border-metal-800 bg-metal-900/70">
        <div className="flex items-center space-x-2.5 mb-2.5">
          <div className="w-8 h-8 rounded-full bg-brand-red/20 border border-brand-red/40 flex items-center justify-center text-white font-bold text-xs">
            {user?.first_name ? user.first_name[0].toUpperCase() : 'M'}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-bold text-white truncate">
              {user?.full_name || user?.email || 'Workshop Manager'}
            </p>
            <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[9px] font-semibold bg-brand-red/20 text-brand-red border border-brand-red/30 uppercase">
              <ShieldCheck className="w-2.5 h-2.5" />
              Manager
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex items-center space-x-2 text-xs font-semibold text-gray-300 hover:text-red-400 w-full py-2 px-2.5 rounded-lg hover:bg-metal-800 transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>Logout</span>
        </button>
      </div>
    </aside>
  );
};
