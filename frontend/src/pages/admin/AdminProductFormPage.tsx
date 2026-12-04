import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Save,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Package,
  Image as ImageIcon,
} from 'lucide-react';
import { adminApi, extractResults } from '../../services/api';
import { Category, Product } from '../../types';
import { LoadingSpinner } from '../../components/common/LoadingSpinner';
import { ProductImageManager, ManagedImageItem } from '../../components/admin/ProductImageManager';

export const AdminProductFormPage: React.FC = () => {
  const { id } = useParams<{ id?: string }>();
  const isEditMode = Boolean(id);
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [imageBusy, setImageBusy] = useState(false);
  const [categories, setCategories] = useState<Category[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Core Product Form Fields
  const [name, setName] = useState('');
  const [nameAm, setNameAm] = useState('');
  const [sku, setSku] = useState('');
  const [serviceCategory, setServiceCategory] = useState<'WOOD_WORKS' | 'METAL_WORKS' | 'HYBRID_METAL_WOOD'>('WOOD_WORKS');
  const [categoryId, setCategoryId] = useState('');
  const [subcategory, setSubcategory] = useState('');
  const [shortDescription, setShortDescription] = useState('');
  const [description, setDescription] = useState('');
  const [detailedDescription, setDetailedDescription] = useState('');
  const [startingPrice, setStartingPrice] = useState('0');
  const [unit, setUnit] = useState('piece');
  const [stockStatus, setStockStatus] = useState<'IN_STOCK' | 'MADE_TO_ORDER' | 'OUT_OF_STOCK'>('MADE_TO_ORDER');
  const [isActive, setIsActive] = useState(true);
  const [isFeatured, setIsFeatured] = useState(false);
  const [isCustomizable, setIsCustomizable] = useState(true);

  // Technical Specifications
  const [material, setMaterial] = useState('');
  const [metalMaterials, setMetalMaterials] = useState('');
  const [woodMaterials, setWoodMaterials] = useState('');
  const [finishOptions, setFinishOptions] = useState('');
  const [dimensionsLength, setDimensionsLength] = useState('');
  const [dimensionsWidth, setDimensionsWidth] = useState('');
  const [dimensionsHeight, setDimensionsHeight] = useState('');
  const [dimensionsUnit, setDimensionsUnit] = useState('cm');
  const [estimatedProductionTime, setEstimatedProductionTime] = useState('1-3 weeks');
  const [applications, setApplications] = useState('');
  const [customizationOptions, setCustomizationOptions] = useState('');

  // Images State
  const [images, setImages] = useState<ManagedImageItem[]>([]);
  const [productSlug, setProductSlug] = useState('');

  const mapServerImages = (serverImages: Product['images']): ManagedImageItem[] => {
    return (serverImages || []).map((img, idx) => ({
      id: img.id,
      preview: img.image,
      isPrimary: Boolean(img.is_primary),
      order: typeof img.order === 'number' ? img.order : idx,
      caption: img.caption || '',
      cloudinaryPublicId: img.cloudinary_public_id,
    }));
  };

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      setError(null);
      try {
        const catRes = await adminApi.getCategories();
        const catList = extractResults<Category>(catRes.data);
        setCategories(catList);

        if (isEditMode && id) {
          const prodRes = await adminApi.getProduct(id);
          const p: Product = prodRes.data;
          setName(p.name || '');
          setNameAm(p.name_am || '');
          setSku(p.sku || '');
          setProductSlug(p.slug || '');
          setServiceCategory((p.service_category as any) || 'WOOD_WORKS');
          setCategoryId(p.category ? String(p.category) : '');
          setSubcategory(p.subcategory || p.product_type || '');
          setShortDescription(p.short_description || '');
          setDescription(p.description || '');
          setDetailedDescription(p.detailed_description || '');
          setStartingPrice(p.starting_price !== undefined ? String(p.starting_price) : '0');
          setUnit(p.unit || 'piece');
          setStockStatus(p.stock_status || 'MADE_TO_ORDER');
          setIsActive(Boolean(p.is_active));
          setIsFeatured(Boolean(p.is_featured));
          setIsCustomizable(Boolean(p.is_customizable));
          setMaterial(p.material || '');
          setMetalMaterials(p.metal_materials || '');
          setWoodMaterials(p.wood_materials || '');
          setFinishOptions(p.finish_options || '');
          setDimensionsLength(p.dimensions_length ? String(p.dimensions_length) : '');
          setDimensionsWidth(p.dimensions_width ? String(p.dimensions_width) : '');
          setDimensionsHeight(p.dimensions_height ? String(p.dimensions_height) : '');
          setDimensionsUnit(p.dimensions_unit || 'cm');
          setEstimatedProductionTime(p.estimated_production_time || '1-3 weeks');
          setApplications(p.applications || '');
          setCustomizationOptions(p.customization_options || '');
          setImages(mapServerImages(p.images));
        } else if (catList.length > 0) {
          setCategoryId(String(catList[0].id));
        }
      } catch (err: any) {
        setError(err?.response?.data?.detail || 'Failed to load product details.');
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [id, isEditMode]);

  const showSuccess = (msg: string) => {
    setSuccessMsg(msg);
    setTimeout(() => setSuccessMsg(null), 5000);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);

    if (!name.trim()) {
      setError('Product name is required.');
      return;
    }
    if (!description.trim()) {
      setError('Product description is required.');
      return;
    }
    const parsedPrice = Number(startingPrice || 0);
    if (Number.isNaN(parsedPrice) || parsedPrice < 0) {
      setError('Price must be a valid non-negative number.');
      return;
    }

    setSaving(true);
    try {
      const selectedCat = categories.find((c) => String(c.id) === categoryId);
      const effectiveSubcat = subcategory.trim() || selectedCat?.name || '';

      if (isEditMode && id) {
        const payload: any = {
          name: name.trim(),
          name_am: nameAm.trim(),
          sku: sku.trim(),
          service_category: serviceCategory,
          category: categoryId || null,
          product_type: effectiveSubcat,
          subcategory: effectiveSubcat,
          short_description: shortDescription.trim() || description.trim().slice(0, 280),
          description: description.trim(),
          detailed_description: detailedDescription.trim() || description.trim(),
          starting_price: parsedPrice.toFixed(2),
          unit: unit.trim() || 'piece',
          stock_status: stockStatus,
          is_active: isActive,
          is_featured: isFeatured,
          is_customizable: isCustomizable,
          material: material.trim() || 'Workshop Custom Material',
          metal_materials: metalMaterials.trim(),
          wood_materials: woodMaterials.trim(),
          finish_options: finishOptions.trim(),
          dimensions_length: dimensionsLength ? Number(dimensionsLength) : null,
          dimensions_width: dimensionsWidth ? Number(dimensionsWidth) : null,
          dimensions_height: dimensionsHeight ? Number(dimensionsHeight) : null,
          dimensions_unit: dimensionsUnit.trim() || 'cm',
          estimated_production_time: estimatedProductionTime.trim() || '1-3 weeks',
          applications: applications.trim(),
          customization_options: customizationOptions.trim(),
        };
        const res = await adminApi.updateProduct(id, payload);
        setSku(res.data.sku || sku);
        setProductSlug(res.data.slug || productSlug);
        showSuccess('Product details updated successfully and published to the website.');
      } else {
        const formData = new FormData();
        formData.append('name', name.trim());
        if (nameAm.trim()) formData.append('name_am', nameAm.trim());
        if (sku.trim()) formData.append('sku', sku.trim());
        formData.append('service_category', serviceCategory);
        if (categoryId) formData.append('category', categoryId);
        if (effectiveSubcat) {
          formData.append('product_type', effectiveSubcat);
          formData.append('subcategory', effectiveSubcat);
        }
        formData.append('short_description', shortDescription.trim() || description.trim().slice(0, 280));
        formData.append('description', description.trim());
        formData.append('detailed_description', detailedDescription.trim() || description.trim());
        formData.append('starting_price', parsedPrice.toFixed(2));
        formData.append('unit', unit.trim() || 'piece');
        formData.append('stock_status', stockStatus);
        formData.append('is_active', String(isActive));
        formData.append('is_featured', String(isFeatured));
        formData.append('is_customizable', String(isCustomizable));
        formData.append('material', material.trim() || 'Workshop Custom Material');
        if (metalMaterials.trim()) formData.append('metal_materials', metalMaterials.trim());
        if (woodMaterials.trim()) formData.append('wood_materials', woodMaterials.trim());
        if (finishOptions.trim()) formData.append('finish_options', finishOptions.trim());
        if (dimensionsLength) formData.append('dimensions_length', dimensionsLength);
        if (dimensionsWidth) formData.append('dimensions_width', dimensionsWidth);
        if (dimensionsHeight) formData.append('dimensions_height', dimensionsHeight);
        formData.append('dimensions_unit', dimensionsUnit.trim() || 'cm');
        formData.append('estimated_production_time', estimatedProductionTime.trim() || '1-3 weeks');
        if (applications.trim()) formData.append('applications', applications.trim());
        if (customizationOptions.trim()) formData.append('customization_options', customizationOptions.trim());

        let primaryIdx = 0;
        images.forEach((img, idx) => {
          if (img.file) {
            if (img.isPrimary) primaryIdx = idx;
            formData.append('images', img.file);
          }
        });
        formData.append('primary_image_index', String(primaryIdx));

        const res = await adminApi.createProduct(formData);
        const createdId = res.data?.id;
        navigate(`/admin/products/${createdId}/edit`, {
          replace: true,
          state: { justCreated: true },
        });
      }
    } catch (err: any) {
      const data = err?.response?.data;
      const firstErr =
        data?.detail ||
        data?.sku?.[0] ||
        data?.name?.[0] ||
        data?.description?.[0] ||
        data?.starting_price?.[0] ||
        'Failed to save product. Please check your inputs.';
      setError(String(firstErr));
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } finally {
      setSaving(false);
    }
  };

  // Edit-mode live Cloudinary image operations
  const handleUploadFiles = async (files: File[]) => {
    if (!id) return;
    setImageBusy(true);
    setError(null);
    try {
      const formData = new FormData();
      files.forEach((f) => formData.append('images', f));
      const res = await adminApi.uploadProductImages(id, formData);
      setImages(mapServerImages(res.data.images));
      showSuccess(`${files.length} photograph(s) uploaded to Cloudinary.`);
    } finally {
      setImageBusy(false);
    }
  };

  const handleReplaceImage = async (imageId: string, file: File) => {
    setImageBusy(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append('image', file);
      const res = await adminApi.updateImage(imageId, formData);
      setImages(mapServerImages(res.data.images));
      showSuccess('Photograph replaced cleanly.');
    } finally {
      setImageBusy(false);
    }
  };

  const handleDeleteImage = async (imageId: string) => {
    setImageBusy(true);
    setError(null);
    try {
      const res = await adminApi.deleteImage(imageId);
      setImages(mapServerImages(res.data.images));
      showSuccess('Photograph deleted permanently.');
    } finally {
      setImageBusy(false);
    }
  };

  const handleSetPrimary = async (imageId: string) => {
    setImageBusy(true);
    setError(null);
    try {
      const res = await adminApi.updateImage(imageId, { is_primary: true });
      setImages(mapServerImages(res.data.images));
      showSuccess('Primary cover photograph updated.');
    } finally {
      setImageBusy(false);
    }
  };

  const handleReorderImages = async (orderedIds: string[]) => {
    if (!id) return;
    setImageBusy(true);
    setError(null);
    try {
      const res = await adminApi.reorderProductImages(id, orderedIds);
      setImages(mapServerImages(res.data.images));
      showSuccess('Photograph order saved.');
    } finally {
      setImageBusy(false);
    }
  };

  if (loading) return <LoadingSpinner text="Loading product editor..." />;

  return (
    <div className="space-y-6 text-left max-w-5xl mx-auto">
      {/* Top Breadcrumb & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-metal-800 pb-4">
        <div className="flex items-center gap-3">
          <Link
            to="/admin/products"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-metal-900 hover:bg-metal-800 text-gray-300 hover:text-white border border-metal-800 text-xs font-semibold transition"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Products</span>
          </Link>
          <div>
            <h2 className="text-base sm:text-lg font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Package className="w-5 h-5 text-brand-red" />
              <span>{isEditMode ? `Edit: ${name || 'Product'}` : 'Create New Product'}</span>
            </h2>
            {isEditMode && sku && (
              <span className="text-[11px] font-mono text-gray-400">SKU: {sku}</span>
            )}
          </div>
        </div>

        {isEditMode && (sku || productSlug) && (
          <Link
            to={`/products/${sku || productSlug}`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-metal-800 hover:bg-metal-700 text-gray-200 text-xs font-semibold border border-metal-700 transition"
          >
            <span>View on Public Site</span>
            <ExternalLink className="w-3.5 h-3.5 text-brand-red" />
          </Link>
        )}
      </div>

      {/* Status Alerts */}
      {error && (
        <div role="alert" className="p-4 bg-red-950/70 border border-red-700 rounded-xl flex items-start gap-2.5 text-xs text-red-200">
          <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div role="status" className="p-4 bg-emerald-950/70 border border-emerald-700 rounded-xl flex items-start gap-2.5 text-xs text-emerald-200">
          <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Product Photographs Section (Placed prominently in edit mode for quick photo workflows) */}
      {isEditMode && (
        <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
          <div className="border-b border-metal-800 pb-3 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <ImageIcon className="w-4 h-4 text-brand-red" />
                <span>Product Photographs (Cloudinary)</span>
              </h3>
              <p className="text-xs text-gray-400 mt-0.5">
                Upload multiple photos, replace existing photos, delete unwanted ones, pick the cover image, and reorder angles.
              </p>
            </div>
          </div>

          <ProductImageManager
            mode="edit"
            productSku={sku}
            images={images}
            busy={imageBusy}
            onUploadFiles={handleUploadFiles}
            onReplaceImage={handleReplaceImage}
            onDeleteImage={handleDeleteImage}
            onSetPrimary={handleSetPrimary}
            onReorderImages={handleReorderImages}
          />
        </section>
      )}

      {/* Main Product Details Form */}
      <form onSubmit={handleSubmit} className="space-y-6">
        {/* 1. Core Identity & Category */}
        <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-brand-red uppercase tracking-wider border-b border-metal-800 pb-2">
            1. Basic Information &amp; Category
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Product Name *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Solid Mahogany Dining Table"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Product Name (Amharic - Optional)
              </label>
              <input
                type="text"
                value={nameAm}
                onChange={(e) => setNameAm(e.target.value)}
                placeholder="የእንጨት የመመገቢያ ጠረጴዛ"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Workshop Division *
              </label>
              <select
                value={serviceCategory}
                onChange={(e) => setServiceCategory(e.target.value as any)}
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2.5 text-xs text-white focus:outline-none focus:border-brand-red"
              >
                <option value="WOOD_WORKS">Wood</option>
                <option value="METAL_WORKS">Metal</option>
                <option value="HYBRID_METAL_WOOD">Hybrid</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Catalog Category
              </label>
              <select
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2.5 text-xs text-white focus:outline-none focus:border-brand-red"
              >
                <option value="">-- Select Category --</option>
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                SKU Code (Auto-generated if blank)
              </label>
              <input
                type="text"
                value={sku}
                onChange={(e) => setSku(e.target.value)}
                placeholder="e.g. CHR-001"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs font-mono text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
              />
            </div>
          </div>
        </section>

        {/* 2. Description */}
        <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-brand-red uppercase tracking-wider border-b border-metal-800 pb-2">
            2. Description
          </h3>

          <div>
            <label className="block text-xs font-semibold text-gray-300 mb-1.5">
              Short Summary (Optional)
            </label>
            <input
              type="text"
              value={shortDescription}
              onChange={(e) => setShortDescription(e.target.value)}
              placeholder="Concise summary for catalog cards (defaults from description)"
              className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-300 mb-1.5">
              Product Description *
            </label>
            <textarea
              required
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the design, craftsmanship, joinery/welding quality, and key features..."
              className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
            />
          </div>
        </section>

        {/* 3. Price & Availability */}
        <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-brand-red uppercase tracking-wider border-b border-metal-800 pb-2">
            3. Pricing &amp; Availability Status
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Starting Price (ETB) *
              </label>
              <input
                type="number"
                min="0"
                step="0.01"
                required
                value={startingPrice}
                onChange={(e) => setStartingPrice(e.target.value)}
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs font-mono text-white focus:outline-none focus:border-brand-red"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Pricing Unit
              </label>
              <input
                type="text"
                value={unit}
                onChange={(e) => setUnit(e.target.value)}
                placeholder="piece, set, meter"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-brand-red"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Availability Status *
              </label>
              <select
                value={stockStatus}
                onChange={(e) => setStockStatus(e.target.value as any)}
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2.5 text-xs text-white focus:outline-none focus:border-brand-red"
              >
                <option value="MADE_TO_ORDER">Made to Order (Available)</option>
                <option value="IN_STOCK">In Stock (Available)</option>
                <option value="OUT_OF_STOCK">Out of Stock (Unavailable)</option>
              </select>
            </div>
          </div>

          <div className="flex flex-wrap gap-6 pt-2">
            <label className="flex items-center gap-2 cursor-pointer text-xs text-gray-300">
              <input
                type="checkbox"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="w-4 h-4 rounded bg-metal-950 border-metal-700 text-brand-red focus:ring-brand-red"
              />
              <span className="font-semibold text-white">Published on Public Website</span>
            </label>

            <label className="flex items-center gap-2 cursor-pointer text-xs text-gray-300">
              <input
                type="checkbox"
                checked={isFeatured}
                onChange={(e) => setIsFeatured(e.target.checked)}
                className="w-4 h-4 rounded bg-metal-950 border-metal-700 text-brand-red focus:ring-brand-red"
              />
              <span>Featured Product</span>
            </label>

            <label className="flex items-center gap-2 cursor-pointer text-xs text-gray-300">
              <input
                type="checkbox"
                checked={isCustomizable}
                onChange={(e) => setIsCustomizable(e.target.checked)}
                className="w-4 h-4 rounded bg-metal-950 border-metal-700 text-brand-red focus:ring-brand-red"
              />
              <span>Custom Sizing Available</span>
            </label>
          </div>
        </section>

        {/* 4. Specifications */}
        <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
          <h3 className="text-xs font-bold text-brand-red uppercase tracking-wider border-b border-metal-800 pb-2">
            4. Specifications &amp; Dimensions
          </h3>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Primary Material
              </label>
              <input
                type="text"
                value={material}
                onChange={(e) => setMaterial(e.target.value)}
                placeholder="e.g. Solid White Oak Timber"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Estimated Production Lead Time
              </label>
              <input
                type="text"
                value={estimatedProductionTime}
                onChange={(e) => setEstimatedProductionTime(e.target.value)}
                placeholder="e.g. 1-3 weeks"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-brand-red"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">Length</label>
              <input
                type="number"
                step="0.01"
                value={dimensionsLength}
                onChange={(e) => setDimensionsLength(e.target.value)}
                placeholder="200"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">Width</label>
              <input
                type="number"
                step="0.01"
                value={dimensionsWidth}
                onChange={(e) => setDimensionsWidth(e.target.value)}
                placeholder="90"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">Height</label>
              <input
                type="number"
                step="0.01"
                value={dimensionsHeight}
                onChange={(e) => setDimensionsHeight(e.target.value)}
                placeholder="76"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2 text-xs font-mono text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">Unit</label>
              <input
                type="text"
                value={dimensionsUnit}
                onChange={(e) => setDimensionsUnit(e.target.value)}
                placeholder="cm"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3 py-2 text-xs text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Finish Options
              </label>
              <input
                type="text"
                value={finishOptions}
                onChange={(e) => setFinishOptions(e.target.value)}
                placeholder="e.g. Matte Black Powder Coat, Satin Oil"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2 text-xs text-white placeholder-gray-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Customization Options
              </label>
              <input
                type="text"
                value={customizationOptions}
                onChange={(e) => setCustomizationOptions(e.target.value)}
                placeholder="e.g. Custom dimensions, timber species, stain colors"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2 text-xs text-white placeholder-gray-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Wood Specifications
              </label>
              <input
                type="text"
                value={woodMaterials}
                onChange={(e) => setWoodMaterials(e.target.value)}
                placeholder="e.g. Kiln-dried Ethiopian Wanza / Oak"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2 text-xs text-white placeholder-gray-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-300 mb-1.5">
                Metal Specifications
              </label>
              <input
                type="text"
                value={metalMaterials}
                onChange={(e) => setMetalMaterials(e.target.value)}
                placeholder="e.g. 50x50mm RHS Steel Tubing"
                className="w-full bg-metal-950 border border-metal-700 rounded-lg px-3.5 py-2 text-xs text-white placeholder-gray-500"
              />
            </div>
          </div>
        </section>

        {/* 5. Initial Photographs in Create Mode */}
        {!isEditMode && (
          <section className="bg-metal-900 border border-metal-800 rounded-2xl p-5 sm:p-6 space-y-4 shadow-xl">
            <h3 className="text-xs font-bold text-brand-red uppercase tracking-wider border-b border-metal-800 pb-2">
              5. Product Photographs (Preview Before Saving)
            </h3>
            <ProductImageManager
              mode="create"
              images={images}
              onCreateModeChange={setImages}
            />
          </section>
        )}

        {/* Save Bar */}
        <div className="flex flex-wrap items-center justify-end gap-3 pt-2 pb-6">
          <Link
            to="/admin/products"
            className="px-5 py-2.5 bg-metal-800 hover:bg-metal-700 text-gray-300 rounded-lg text-xs font-bold uppercase tracking-wider transition"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 px-6 py-2.5 bg-brand-red hover:bg-red-700 disabled:opacity-50 text-white rounded-lg text-xs font-bold uppercase tracking-wider transition shadow-lg shadow-red-900/20"
          >
            {saving ? (
              <>
                <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                <span>Saving...</span>
              </>
            ) : (
              <>
                <Save className="w-4 h-4" />
                <span>{isEditMode ? 'Save Product Changes' : 'Create Product'}</span>
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
};
