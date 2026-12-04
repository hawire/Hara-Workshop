import React, { useState } from 'react';
import { Outlet, Navigate, useLocation } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import { AdminSidebar } from '../components/layout/AdminSidebar';
import { DashboardHeader } from '../components/layout/DashboardHeader';
import { X } from 'lucide-react';

export const AdminLayout: React.FC = () => {
  const { isAuthenticated, user, isInitialized } = useAuthStore();
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();

  if (!isInitialized) {
    return (
      <div className="min-h-screen bg-metal-950 flex items-center justify-center text-white">
        <div className="flex flex-col items-center gap-3">
          <div className="animate-spin rounded-full h-10 w-10 border-2 border-metal-700 border-t-brand-red" />
          <span className="text-xs text-gray-400 tracking-wider uppercase">Verifying manager session...</span>
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/admin/login" state={{ from: location }} replace />;
  }

  if (user.role !== 'ADMIN' && !user.is_staff) {
    return <Navigate to="/admin/login" replace />;
  }

  const path = location.pathname;
  let pageTitle = 'Manager Overview';
  let pageSubtitle = 'HARA WORKSHOP • Product Catalog & Media Control';

  if (path.includes('/products/new')) {
    pageTitle = 'Add New Product';
    pageSubtitle = 'Create a new workshop product and upload photography';
  } else if (path.includes('/products/') && path.includes('/edit')) {
    pageTitle = 'Edit Product & Photographs';
    pageSubtitle = 'Update product specifications, availability, and Cloudinary gallery';
  } else if (path.includes('/products')) {
    pageTitle = 'Product Management';
    pageSubtitle = 'Search, filter, update availability, and manage product photographs';
  }

  return (
    <div className="min-h-screen bg-metal-950 flex flex-col md:flex-row text-gray-100">
      {/* Desktop Admin Sidebar */}
      <div className="hidden md:block flex-shrink-0 md:sticky md:top-0 md:h-screen">
        <AdminSidebar />
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 flex flex-col h-full">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 text-white bg-metal-800 p-1.5 rounded-lg z-20"
              aria-label="Close sidebar"
            >
              <X className="w-5 h-5" />
            </button>
            <AdminSidebar onCloseMobile={() => setMobileOpen(false)} />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <DashboardHeader
          title={pageTitle}
          subtitle={pageSubtitle}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 bg-metal-950">
          <div className="max-w-7xl mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
};
