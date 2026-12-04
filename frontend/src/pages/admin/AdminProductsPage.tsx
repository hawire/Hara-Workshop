import React, { useEffect, useState, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  Package,
  PlusCircle,
  Search,
  Edit3,
  Trash2,
  Filter,
  CheckCircle2,
  AlertCircle,
  Eye,
  EyeOff,
  X,
} from 'lucide-react';
import { adminApi, extractResults } from '../../services/api';
import { Product, Category } from '../../types';
import { StatusBadge } from '../../components/common/StatusBadge';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { getProductImageUrl } from '../../utils/productUtils';

export const AdminProductsPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  const [search, setSearch] = useState('');
  const [serviceFilter, setServiceFilter] = useState(searchParams.get('service_category') || 'ALL');
  const [categoryFilter, setCategoryFilter] = useState(searchParams.get('category') || 'ALL');
  const [availabilityFilter, setAvailabilityFilter] = useState(searchParams.get('availability') || 'ALL');

  const [deleteTarget, setDeleteTarget] = useState<Product | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const showToast = (type: 'success' | 'error', text: string) => {
    setToast({ type, text });
    setTimeout(() => setToast(null), 4000);
  };

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [prodRes, catRes] = await Promise.all([
        adminApi.getProducts({ page_size: 500 }),
        adminApi.getCategories(),
      ]);
      setProducts(extractResults<Product>(prodRes.data));
      setCategories(extractResults<Category>(catRes.data));
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to load products catalog.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Sync URL filter changes if navigated from Overview
  useEffect(() => {
    const svc = searchParams.get('service_category');
    const cat = searchParams.get('category');
    const avail = searchParams.get('availability');
    if (svc) setServiceFilter(svc);
    if (cat) setCategoryFilter(cat);
    if (avail) setAvailabilityFilter(avail);
  }, [searchParams]);

  const filteredProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((p) => {
      if (q) {
        const matchesQ =
          p.name?.toLowerCase().includes(q) ||
          p.sku?.toLowerCase().includes(q) ||
          p.material?.toLowerCase().includes(q) ||
          p.category_name?.toLowerCase().includes(q) ||
          p.subcategory?.toLowerCase().includes(q);
        if (!matchesQ) return false;
      }

      if (serviceFilter !== 'ALL' && p.service_category !== serviceFilter) {
        return false;
      }

      if (categoryFilter !== 'ALL' && String(p.category || '') !== categoryFilter) {
        return false;
      }

      const isAvailable = Boolean(p.is_active && p.stock_status !== 'OUT_OF_STOCK');
      if (availabilityFilter === 'AVAILABLE' && !isAvailable) return false;
      if (availabilityFilter === 'UNAVAILABLE' && isAvailable) return false;
      if (availabilityFilter === 'IN_STOCK' && p.stock_status !== 'IN_STOCK') return false;
      if (availabilityFilter === 'MADE_TO_ORDER' && p.stock_status !== 'MADE_TO_ORDER') return false;
      if (availabilityFilter === 'OUT_OF_STOCK' && p.stock_status !== 'OUT_OF_STOCK') return false;

      return true;
    });
  }, [products, search, serviceFilter, categoryFilter, availabilityFilter]);

  const handleResetFilters = () => {
    setSearch('');
    setServiceFilter('ALL');
    setCategoryFilter('ALL');
    setAvailabilityFilter('ALL');
    setSearchParams({});
  };

  const handleToggleVisibility = async (product: Product) => {
    setTogglingId(product.id);
    try {
      const nextActive = !product.is_active;
      const res = await adminApi.updateProduct(product.id, { is_active: nextActive });
      setProducts((prev) => prev.map((p) => (p.id === product.id ? res.data : p)));
      showToast(
        'success',
        `"${product.name}" is now ${nextActive ? 'visible on the public website' : 'hidden from the public website'}.`
      );
    } catch (err: any) {
      showToast('error', err?.response?.data?.detail || 'Failed to update product availability.');
    } finally {
      setTogglingId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await adminApi.deleteProduct(deleteTarget.id);
      setProducts((prev) => prev.filter((p) => p.id !== deleteTarget.id));
      showToast('success', `Product "${deleteTarget.name}" deleted permanently.`);
      setDeleteTarget(null);
    } catch (err: any) {
      showToast('error', err?.response?.data?.detail || 'Failed to delete product.');
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingSpinner text="Loading products catalog..." />;

  return (
    <div className="space-y-6 text-left">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 px-4 py-3 rounded-xl border shadow-2xl flex items-center gap-2.5 text-xs font-semibold ${
            toast.type === 'success'
              ? 'bg-emerald-950/95 border-emerald-700 text-emerald-200'
              : 'bg-red-950/95 border-red-700 text-red-200'
          }`}
        >
          {toast.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0" />
          )}
          <span>{toast.text}</span>
        </div>
      )}

      {/* Header & Add CTA */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-metal-800 pb-4">
        <div>
          <h2 className="text-lg sm:text-xl font-bold text-white uppercase tracking-wider flex items-center gap-2">
            <Package className="w-5 h-5 text-brand-red" />
            <span>Workshop Products ({filteredProducts.length})</span>
          </h2>
          <p className="text-xs text-gray-400 mt-0.5">
            Update pricing, descriptions, stock availability, and product photographs in real time.
          </p>
        </div>

        <Link
          to="/admin/products/new"
          className="inline-flex items-center justify-center space-x-1.5 bg-brand-red hover:bg-red-700 text-white text-xs font-bold py-2.5 px-4 rounded-lg uppercase tracking-wider transition-colors shadow-lg shadow-red-900/20"
        >
          <PlusCircle className="w-4 h-4" />
          <span>Add Product</span>
        </Link>
      </div>

      {error && (
        <div className="p-4 bg-red-950/60 border border-red-800 rounded-xl text-xs text-red-300 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={loadData} className="underline font-bold">Retry</button>
        </div>
      )}

      {/* Search & Filter Controls */}
      <div className="bg-metal-900 border border-metal-800 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-center">
        {/* Search */}
        <div className="relative lg:col-span-4">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by product name, SKU, material..."
            className="w-full bg-metal-950 border border-metal-700 rounded-lg pl-9 pr-8 py-2 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
          />
          {search && (
            <button
              type="button"
              onClick={() => setSearch('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-white"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* Service Division Filter (Wood / Metal / Hybrid) */}
        <div className="lg:col-span-3 flex items-center gap-2 bg-metal-950 border border-metal-700 rounded-lg px-3 py-2">
          <Filter className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
          <select
            value={serviceFilter}
            onChange={(e) => setServiceFilter(e.target.value)}
            className="w-full bg-transparent text-xs text-white focus:outline-none cursor-pointer"
            aria-label="Filter by division"
          >
            <option value="ALL" className="bg-metal-950">All Divisions</option>
            <option value="WOOD_WORKS" className="bg-metal-950">Wood Works</option>
            <option value="METAL_WORKS" className="bg-metal-950">Metal Works</option>
            <option value="HYBRID_METAL_WOOD" className="bg-metal-950">Hybrid Metal + Wood</option>
          </select>
        </div>

        {/* Category Filter */}
        <div className="lg:col-span-3 bg-metal-950 border border-metal-700 rounded-lg px-3 py-2">
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="w-full bg-transparent text-xs text-white focus:outline-none cursor-pointer"
            aria-label="Filter by category"
          >
            <option value="ALL" className="bg-metal-950">All Categories</option>
            {categories.map((cat) => (
              <option key={cat.id} value={cat.id} className="bg-metal-950">
                {cat.name}
              </option>
            ))}
          </select>
        </div>

        {/* Availability Filter */}
        <div className="lg:col-span-2 bg-metal-950 border border-metal-700 rounded-lg px-3 py-2">
          <select
            value={availabilityFilter}
            onChange={(e) => setAvailabilityFilter(e.target.value)}
            className="w-full bg-transparent text-xs text-white focus:outline-none cursor-pointer"
            aria-label="Filter by availability"
          >
            <option value="ALL" className="bg-metal-950">All Availability</option>
            <option value="AVAILABLE" className="bg-metal-950">Available</option>
            <option value="UNAVAILABLE" className="bg-metal-950">Unavailable</option>
            <option value="IN_STOCK" className="bg-metal-950">In Stock</option>
            <option value="MADE_TO_ORDER" className="bg-metal-950">Made to Order</option>
            <option value="OUT_OF_STOCK" className="bg-metal-950">Out of Stock</option>
          </select>
        </div>
      </div>

      {/* Desktop Table */}
      <div className="hidden md:block bg-metal-900 border border-metal-800 rounded-xl overflow-hidden shadow-xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-gray-300">
            <thead className="bg-metal-950 text-[10px] uppercase font-bold text-metal-400 tracking-wider border-b border-metal-800">
              <tr>
                <th className="px-4 py-3">Thumbnail</th>
                <th className="px-4 py-3">Product Name</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Price</th>
                <th className="px-4 py-3">Availability</th>
                <th className="px-4 py-3">Last Updated</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-metal-800">
              {filteredProducts.map((p) => {
                const thumb = getProductImageUrl(p);
                const photoCount = p.images?.length || 0;

                return (
                  <tr key={p.id} className="hover:bg-metal-850/60 transition-colors">
                    <td className="px-4 py-3">
                      <div className="relative w-12 h-12 rounded-lg bg-metal-950 border border-metal-800 overflow-hidden">
                        <img
                          src={thumb}
                          alt={p.name}
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            (e.target as HTMLImageElement).src = '/hara-official-logo.png';
                          }}
                        />
                        {photoCount > 1 && (
                          <span className="absolute bottom-0.5 right-0.5 bg-black/80 text-white text-[9px] font-mono px-1 rounded">
                            {photoCount}
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-4 py-3">
                      <Link
                        to={`/admin/products/${p.id}/edit`}
                        className="font-semibold text-white hover:text-brand-red transition-colors block max-w-[260px] truncate"
                      >
                        {p.name}
                      </Link>
                      <span className="text-[10px] font-mono text-gray-400">{p.sku}</span>
                    </td>

                    <td className="px-4 py-3">
                      <span className="block font-medium text-white">
                        {p.category_name || p.subcategory || 'General'}
                      </span>
                      <span className="text-[10px] text-gray-400">
                        {p.service_category_display}
                      </span>
                    </td>

                    <td className="px-4 py-3 font-mono font-bold text-white">
                      {Number(p.starting_price) > 0
                        ? `${Number(p.starting_price).toLocaleString()} ETB`
                        : 'By Quote'}
                    </td>

                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={p.stock_status} />
                        <button
                          type="button"
                          disabled={togglingId === p.id}
                          onClick={() => handleToggleVisibility(p)}
                          title={p.is_active ? 'Visible on website (click to hide)' : 'Hidden from website (click to publish)'}
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-semibold border transition ${
                            p.is_active
                              ? 'bg-emerald-950/50 text-emerald-300 border-emerald-800/60 hover:bg-emerald-900/60'
                              : 'bg-metal-800 text-gray-400 border-metal-700 hover:text-white'
                          }`}
                        >
                          {p.is_active ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
                          <span>{p.is_active ? 'Visible' : 'Hidden'}</span>
                        </button>
                      </div>
                    </td>

                    <td className="px-4 py-3 text-gray-400 text-[11px]">
                      {new Date(p.updated_at).toLocaleDateString()}
                    </td>

                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/admin/products/${p.id}/edit`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-metal-800 hover:bg-metal-700 text-white text-[11px] font-semibold border border-metal-700 transition"
                        >
                          <Edit3 className="w-3.5 h-3.5 text-brand-red" />
                          <span>Edit</span>
                        </Link>
                        <button
                          type="button"
                          onClick={() => setDeleteTarget(p)}
                          className="p-1.5 rounded-lg bg-red-950/40 hover:bg-red-900/70 text-red-400 border border-red-900/40 transition"
                          title="Delete Product"
                          aria-label={`Delete ${p.name}`}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}

              {filteredProducts.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-12 text-center space-y-2">
                    <p className="text-gray-400 text-xs">No products match the current search or filters.</p>
                    <button
                      type="button"
                      onClick={handleResetFilters}
                      className="text-xs text-brand-red font-semibold hover:underline"
                    >
                      Reset Filters
                    </button>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Mobile Responsive Card Grid */}
      <div className="md:hidden grid grid-cols-1 sm:grid-cols-2 gap-4">
        {filteredProducts.map((p) => {
          const thumb = getProductImageUrl(p);
          return (
            <div key={p.id} className="bg-metal-900 border border-metal-800 rounded-xl p-4 space-y-3">
              <div className="flex items-start gap-3">
                <img
                  src={thumb}
                  alt={p.name}
                  className="w-16 h-16 rounded-lg object-cover bg-metal-950 border border-metal-800 flex-shrink-0"
                  onError={(e) => {
                    (e.target as HTMLImageElement).src = '/hara-official-logo.png';
                  }}
                />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-bold text-white truncate">{p.name}</p>
                  <span className="text-[10px] font-mono text-gray-400 block">{p.sku}</span>
                  <span className="text-[11px] text-gray-300 block mt-0.5">
                    {p.category_name || p.service_category_display}
                  </span>
                </div>
              </div>

              <div className="flex items-center justify-between text-xs pt-2 border-t border-metal-800">
                <span className="font-mono font-bold text-white">
                  {Number(p.starting_price) > 0
                    ? `${Number(p.starting_price).toLocaleString()} ETB`
                    : 'By Quote'}
                </span>
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={p.stock_status} />
                  {!p.is_active && (
                    <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-metal-800 text-gray-400">
                      Hidden
                    </span>
                  )}
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 pt-2 border-t border-metal-800">
                <span className="text-[10px] text-gray-500">
                  Updated {new Date(p.updated_at).toLocaleDateString()}
                </span>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/admin/products/${p.id}/edit`}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-metal-800 text-white text-xs font-semibold border border-metal-700"
                  >
                    <Edit3 className="w-3.5 h-3.5 text-brand-red" />
                    <span>Edit</span>
                  </Link>
                  <button
                    type="button"
                    onClick={() => setDeleteTarget(p)}
                    className="p-1.5 rounded-lg bg-red-950/50 text-red-400 border border-red-900/50"
                    aria-label={`Delete ${p.name}`}
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
        {filteredProducts.length === 0 && (
          <div className="col-span-full bg-metal-900 border border-metal-800 rounded-xl p-8 text-center space-y-2">
            <p className="text-xs text-gray-400">No products match the current filters.</p>
            <button onClick={handleResetFilters} className="text-xs text-brand-red font-semibold hover:underline">
              Reset Filters
            </button>
          </div>
        )}
      </div>

      {/* Delete Product Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-metal-900 border border-metal-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl text-left">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Trash2 className="w-4 h-4 text-brand-red" />
              <span>Delete Product Permanently?</span>
            </h3>
            <p className="text-xs text-gray-300 leading-relaxed">
              Are you sure you want to delete <strong className="text-white">{deleteTarget.name}</strong>{' '}
              (<code className="font-mono text-gray-400">{deleteTarget.sku}</code>)? This removes the product from
              the public catalog and deletes its associated Cloudinary photographs. Existing customer quote history is preserved.
            </p>
            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                disabled={deleting}
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 bg-metal-800 hover:bg-metal-700 text-gray-300 rounded-lg text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={handleConfirmDelete}
                className="px-4 py-2 bg-brand-red hover:bg-red-700 disabled:opacity-50 text-white rounded-lg text-xs font-bold uppercase tracking-wider"
              >
                {deleting ? 'Deleting...' : 'Yes, Delete Product'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
