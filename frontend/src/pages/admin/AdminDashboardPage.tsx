import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Package,
  CheckCircle2,
  XCircle,
  PlusCircle,
  Edit3,
  Clock,
  Hammer,
  Wrench,
  Layers,
  ChevronRight,
  AlertTriangle,
  RefreshCw,
} from 'lucide-react';
import { adminApi } from '../../services/api';
import { AdminOverviewStats } from '../../types';
import { StatCard } from '../../components/common/StatCard';
import { StatusBadge } from '../../components/common/StatusBadge';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { getProductImageUrl } from '../../utils/productUtils';

export const AdminDashboardPage: React.FC = () => {
  const [overview, setOverview] = useState<AdminOverviewStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await adminApi.getOverview();
      setOverview(res.data);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load catalog overview.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  if (loading) return <LoadingSpinner text="Loading catalog overview..." />;

  if (error || !overview) {
    return (
      <div className="bg-metal-900 border border-red-800/60 rounded-xl p-6 text-left space-y-3">
        <div className="flex items-center gap-2 text-red-400 font-bold text-sm">
          <AlertTriangle className="w-5 h-5" />
          <span>Unable to load overview</span>
        </div>
        <p className="text-xs text-gray-300">{error}</p>
        <button
          type="button"
          onClick={loadOverview}
          className="inline-flex items-center gap-1.5 px-4 py-2 bg-brand-red hover:bg-red-700 text-white text-xs font-bold uppercase rounded-lg"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  const serviceMeta: Record<string, { icon: any; accent: string }> = {
    WOOD_WORKS: { icon: Hammer, accent: 'text-amber-400 bg-amber-500/10 border-amber-500/20' },
    METAL_WORKS: { icon: Wrench, accent: 'text-blue-400 bg-blue-500/10 border-blue-500/20' },
    HYBRID_METAL_WOOD: { icon: Layers, accent: 'text-brand-red bg-brand-red/10 border-brand-red/20' },
  };

  return (
    <div className="space-y-8 text-left">
      {/* Top Action Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-metal-900 border border-metal-800 rounded-xl p-5 shadow-lg">
        <div>
          <h2 className="text-base sm:text-lg font-bold text-white uppercase tracking-wider">
            Workshop Product Catalog Overview
          </h2>
          <p className="text-xs text-gray-400 mt-0.5">
            Changes made here sync immediately with the live Hara Workshop website.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Link
            to="/admin/products"
            className="px-4 py-2 bg-metal-800 hover:bg-metal-700 text-gray-200 text-xs font-semibold rounded-lg border border-metal-700 transition"
          >
            Browse All Products
          </Link>
          <Link
            to="/admin/products/new"
            className="inline-flex items-center gap-1.5 px-4 py-2 bg-brand-red hover:bg-red-700 text-white text-xs font-bold uppercase tracking-wider rounded-lg shadow transition"
          >
            <PlusCircle className="w-4 h-4" />
            <span>Add Product</span>
          </Link>
        </div>
      </div>

      {/* Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <StatCard
          title="TOTAL PRODUCTS"
          value={overview.total_products}
          subtitle="All catalog items in database"
          icon={Package}
        />
        <StatCard
          title="AVAILABLE PRODUCTS"
          value={overview.available_products}
          subtitle="Published & open for orders"
          icon={CheckCircle2}
        />
        <StatCard
          title="UNAVAILABLE PRODUCTS"
          value={overview.unavailable_products}
          subtitle="Hidden or out of stock"
          icon={XCircle}
        />
        <StatCard
          title="CATEGORIES"
          value={overview.products_by_category.length}
          subtitle="Active product classifications"
          icon={Layers}
        />
      </div>

      {/* Products by Service Pillar & Category Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* 3 Workshop Divisions */}
        <div className="lg:col-span-5 bg-metal-900 border border-metal-800 rounded-xl p-6 space-y-4 shadow-xl">
          <div className="border-b border-metal-800 pb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white uppercase tracking-wider">
                Products by Workshop Division
              </h3>
              <p className="text-xs text-gray-400 mt-0.5">Wood, Metal &amp; Hybrid distribution</p>
            </div>
          </div>

          <div className="space-y-3">
            {overview.products_by_service.map((svc) => {
              const meta = serviceMeta[svc.service_category] || serviceMeta.WOOD_WORKS;
              const IconComp = meta.icon;
              const pct = overview.total_products > 0 ? Math.round((svc.total / overview.total_products) * 100) : 0;

              return (
                <Link
                  key={svc.service_category}
                  to={`/admin/products?service_category=${svc.service_category}`}
                  className="block p-4 rounded-xl bg-metal-950/80 border border-metal-800 hover:border-brand-red/50 transition group"
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2.5">
                      <span className={`p-2 rounded-lg border ${meta.accent}`}>
                        <IconComp className="w-4 h-4" />
                      </span>
                      <div>
                        <span className="text-xs font-bold text-white group-hover:text-brand-red transition-colors block">
                          {svc.label}
                        </span>
                        <span className="text-[11px] text-gray-400">
                          {svc.available} available • {svc.unavailable} unavailable
                        </span>
                      </div>
                    </div>
                    <span className="text-lg font-black font-mono text-white">{svc.total}</span>
                  </div>
                  <div className="w-full h-1.5 bg-metal-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-brand-red rounded-full transition-all"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>

        {/* Products by Category */}
        <div className="lg:col-span-7 bg-metal-900 border border-metal-800 rounded-xl p-6 space-y-4 shadow-xl">
          <div className="border-b border-metal-800 pb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white uppercase tracking-wider">
                Products by Category
              </h3>
              <p className="text-xs text-gray-400 mt-0.5">Click a category to filter the product catalog</p>
            </div>
            <Link
              to="/admin/products"
              className="text-xs text-brand-red font-semibold hover:underline flex items-center gap-1"
            >
              <span>All Products</span>
              <ChevronRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 max-h-[320px] overflow-y-auto pr-1">
            {overview.products_by_category.map((cat) => (
              <Link
                key={cat.id}
                to={`/admin/products?category=${cat.id}`}
                className="p-3 rounded-xl bg-metal-950/70 border border-metal-800 hover:border-brand-red/50 transition flex items-center justify-between gap-2 group"
              >
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-white group-hover:text-brand-red truncate">
                    {cat.name}
                  </p>
                  <span className="text-[10px] text-gray-400">
                    {cat.available} avail.
                  </span>
                </div>
                <span className="px-2 py-0.5 rounded-md bg-metal-800 text-xs font-mono font-bold text-white flex-shrink-0">
                  {cat.total}
                </span>
              </Link>
            ))}
            {overview.products_by_category.length === 0 && (
              <p className="text-xs text-gray-500 col-span-full py-6 text-center">
                No product categories found.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Recently Updated Products */}
      <div className="bg-metal-900 border border-metal-800 rounded-xl p-6 space-y-4 shadow-xl">
        <div className="flex items-center justify-between border-b border-metal-800 pb-3">
          <div className="flex items-center space-x-2">
            <Clock className="w-4 h-4 text-brand-red" />
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              Recently Updated Products
            </h3>
          </div>
          <Link
            to="/admin/products"
            className="text-xs text-brand-red font-semibold hover:underline flex items-center gap-1"
          >
            <span>Manage Catalog</span>
            <ChevronRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-gray-300">
            <thead className="bg-metal-950 text-[10px] uppercase font-bold text-metal-400 tracking-wider border-b border-metal-800">
              <tr>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Price</th>
                <th className="px-4 py-3">Availability</th>
                <th className="px-4 py-3">Last Updated</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-metal-800">
              {overview.recently_updated_products.map((prod) => {
                const thumb = getProductImageUrl(prod);
                const isAvail = prod.is_active && prod.stock_status !== 'OUT_OF_STOCK';

                return (
                  <tr key={prod.id} className="hover:bg-metal-850/60 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <img
                          src={thumb}
                          alt={prod.name}
                          className="w-10 h-10 rounded-lg object-cover bg-metal-950 border border-metal-800 flex-shrink-0"
                          onError={(e) => {
                            (e.target as HTMLImageElement).src = '/hara-official-logo.png';
                          }}
                        />
                        <div className="min-w-0">
                          <p className="font-semibold text-white truncate max-w-[220px]">{prod.name}</p>
                          <span className="text-[10px] font-mono text-gray-400">{prod.sku}</span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-gray-300">
                      <span className="block text-white font-medium">{prod.category_name || prod.subcategory || 'General'}</span>
                      <span className="text-[10px] text-gray-400">{prod.service_category_display}</span>
                    </td>
                    <td className="px-4 py-3 font-mono font-bold text-white">
                      {Number(prod.starting_price) > 0
                        ? `${Number(prod.starting_price).toLocaleString()} ETB`
                        : 'By Quote'}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <StatusBadge status={prod.stock_status} />
                        {!isAvail && !prod.is_active && (
                          <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase bg-metal-800 text-gray-400 border border-metal-700">
                            Hidden
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-gray-400 text-[11px]">
                      {new Date(prod.updated_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/admin/products/${prod.id}/edit`}
                        className="inline-flex items-center gap-1 px-3 py-1.5 bg-metal-800 hover:bg-metal-700 text-white rounded-lg text-[11px] font-semibold border border-metal-700 transition"
                      >
                        <Edit3 className="w-3 h-3 text-brand-red" />
                        <span>Edit</span>
                      </Link>
                    </td>
                  </tr>
                );
              })}
              {overview.recently_updated_products.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-gray-500">
                    No products found in the catalog yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
