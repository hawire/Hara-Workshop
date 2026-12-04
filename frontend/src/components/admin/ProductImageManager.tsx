import React, { useRef, useState } from 'react';
import {
  Upload,
  Camera,
  Star,
  Trash2,
  RefreshCw,
  ArrowLeft,
  ArrowRight,
  ZoomIn,
  X,
  AlertCircle,
  Image as ImageIcon,
  Check,
} from 'lucide-react';
import { resolveProductImageSrc } from '../../utils/productUtils';

export interface ManagedImageItem {
  id?: string;
  file?: File;
  preview: string;
  isPrimary: boolean;
  order: number;
  caption?: string;
  cloudinaryPublicId?: string;
  isNew?: boolean;
}

interface ProductImageManagerProps {
  mode: 'create' | 'edit';
  productSku?: string;
  images: ManagedImageItem[];
  maxImages?: number;
  maxSizeMB?: number;
  busy?: boolean;
  onCreateModeChange?: (images: ManagedImageItem[]) => void;
  onUploadFiles?: (files: File[]) => Promise<void>;
  onReplaceImage?: (imageId: string, file: File) => Promise<void>;
  onDeleteImage?: (imageId: string) => Promise<void>;
  onSetPrimary?: (imageId: string) => Promise<void>;
  onReorderImages?: (orderedIds: string[]) => Promise<void>;
}

const ALLOWED_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];

export const ProductImageManager: React.FC<ProductImageManagerProps> = ({
  mode,
  productSku,
  images,
  maxImages = 12,
  maxSizeMB = 10,
  busy = false,
  onCreateModeChange,
  onUploadFiles,
  onReplaceImage,
  onDeleteImage,
  onSetPrimary,
  onReorderImages,
}) => {
  const [validationError, setValidationError] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [previewModal, setPreviewModal] = useState<{ url: string; caption: string } | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<{ index: number; item: ManagedImageItem } | null>(null);
  const [pendingUploadFiles, setPendingUploadFiles] = useState<Array<{ file: File; preview: string }>>([]);
  const [activeActionId, setActiveActionId] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const cameraInputRef = useRef<HTMLInputElement | null>(null);
  const replaceInputRefs = useRef<Record<string, HTMLInputElement | null>>({});

  const validateSelectedFiles = (fileList: FileList | null): File[] => {
    setValidationError(null);
    if (!fileList || fileList.length === 0) return [];

    const valid: File[] = [];
    const maxBytes = maxSizeMB * 1024 * 1024;
    const remainingSlots = Math.max(0, maxImages - images.length - pendingUploadFiles.length);

    for (let i = 0; i < fileList.length; i++) {
      const f = fileList[i];
      const extOk = /\.(jpe?g|png|webp)$/i.test(f.name);
      const mimeOk = !f.type || ALLOWED_TYPES.includes(f.type.toLowerCase());
      if (!extOk || !mimeOk) {
        setValidationError(`Unsupported image "${f.name}". Only JPG, JPEG, PNG, and WEBP are allowed.`);
        continue;
      }
      if (f.size <= 0) {
        setValidationError(`File "${f.name}" is empty.`);
        continue;
      }
      if (f.size > maxBytes) {
        setValidationError(`Image "${f.name}" exceeds the ${maxSizeMB}MB maximum limit.`);
        continue;
      }
      if (valid.length >= remainingSlots) {
        setValidationError(`Maximum of ${maxImages} photographs allowed per product.`);
        break;
      }
      valid.push(f);
    }
    return valid;
  };

  const handleFilesSelected = (fileList: FileList | null) => {
    const valid = validateSelectedFiles(fileList);
    if (valid.length === 0) return;

    if (mode === 'create' && onCreateModeChange) {
      const startOrder = images.length;
      const added: ManagedImageItem[] = valid.map((f, idx) => ({
        file: f,
        preview: URL.createObjectURL(f),
        isPrimary: images.length === 0 && idx === 0,
        order: startOrder + idx,
        caption: f.name.replace(/\.[^/.]+$/, ''),
        isNew: true,
      }));
      onCreateModeChange([...images, ...added]);
      return;
    }

    // In edit mode, stage previews first so manager can preview before uploading!
    const staged = valid.map((f) => ({
      file: f,
      preview: URL.createObjectURL(f),
    }));
    setPendingUploadFiles((prev) => [...prev, ...staged]);
  };

  const handleCancelStaged = (idx: number) => {
    setPendingUploadFiles((prev) => {
      const target = prev[idx];
      if (target?.preview) URL.revokeObjectURL(target.preview);
      return prev.filter((_, i) => i !== idx);
    });
  };

  const handleCommitStagedUploads = async () => {
    if (!onUploadFiles || pendingUploadFiles.length === 0) return;
    setValidationError(null);
    const filesToUpload = pendingUploadFiles.map((p) => p.file);
    try {
      await onUploadFiles(filesToUpload);
      pendingUploadFiles.forEach((p) => URL.revokeObjectURL(p.preview));
      setPendingUploadFiles([]);
    } catch (err: any) {
      setValidationError(err?.response?.data?.detail || err?.message || 'Failed to upload photographs.');
    }
  };

  const handleReplaceSelection = async (imageId: string, fileList: FileList | null) => {
    const valid = validateSelectedFiles(fileList);
    if (valid.length === 0) return;
    if (mode === 'edit' && onReplaceImage) {
      setActiveActionId(imageId);
      try {
        await onReplaceImage(imageId, valid[0]);
      } catch (err: any) {
        setValidationError(err?.response?.data?.detail || 'Failed to replace photograph.');
      } finally {
        setActiveActionId(null);
      }
    }
  };

  const handleCreateModeReplace = (index: number, fileList: FileList | null) => {
    const valid = validateSelectedFiles(fileList);
    if (valid.length === 0 || !onCreateModeChange) return;
    const f = valid[0];
    const updated = images.map((item, idx) => {
      if (idx !== index) return item;
      if (item.file && item.preview.startsWith('blob:')) URL.revokeObjectURL(item.preview);
      return {
        ...item,
        file: f,
        preview: URL.createObjectURL(f),
        caption: f.name.replace(/\.[^/.]+$/, ''),
      };
    });
    onCreateModeChange(updated);
  };

  const handleSetPrimaryClick = async (index: number, item: ManagedImageItem) => {
    if (mode === 'create' && onCreateModeChange) {
      onCreateModeChange(
        images.map((img, i) => ({
          ...img,
          isPrimary: i === index,
        }))
      );
      return;
    }
    if (item.id && onSetPrimary) {
      setActiveActionId(item.id);
      try {
        await onSetPrimary(item.id);
      } catch (err: any) {
        setValidationError(err?.response?.data?.detail || 'Failed to set primary cover.');
      } finally {
        setActiveActionId(null);
      }
    }
  };

  const handleMove = async (index: number, direction: -1 | 1) => {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= images.length) return;

    const reordered = [...images];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(targetIdx, 0, moved);
    const normalized = reordered.map((img, idx) => ({ ...img, order: idx }));

    if (mode === 'create' && onCreateModeChange) {
      onCreateModeChange(normalized);
      return;
    }

    if (onReorderImages) {
      const orderedIds = normalized.map((img) => img.id).filter((id): id is string => Boolean(id));
      if (orderedIds.length === normalized.length) {
        setActiveActionId(moved.id || 'reorder');
        try {
          await onReorderImages(orderedIds);
        } catch (err: any) {
          setValidationError(err?.response?.data?.detail || 'Failed to reorder photographs.');
        } finally {
          setActiveActionId(null);
        }
      }
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    const { index, item } = deleteTarget;
    setDeleteTarget(null);

    if (mode === 'create' && onCreateModeChange) {
      if (item.file && item.preview.startsWith('blob:')) URL.revokeObjectURL(item.preview);
      const remaining = images.filter((_, idx) => idx !== index).map((img, idx) => ({ ...img, order: idx }));
      if (item.isPrimary && remaining.length > 0) {
        remaining[0].isPrimary = true;
      }
      onCreateModeChange(remaining);
      return;
    }

    if (item.id && onDeleteImage) {
      setActiveActionId(item.id);
      try {
        await onDeleteImage(item.id);
      } catch (err: any) {
        setValidationError(err?.response?.data?.detail || 'Failed to delete photograph.');
      } finally {
        setActiveActionId(null);
      }
    }
  };

  return (
    <div className="space-y-4">
      {/* Hidden File Inputs */}
      <input
        ref={fileInputRef}
        type="file"
        multiple
        accept="image/jpeg,image/png,image/webp"
        onChange={(e) => {
          handleFilesSelected(e.target.files);
          e.target.value = '';
        }}
        className="hidden"
      />
      <input
        ref={cameraInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        capture="environment"
        onChange={(e) => {
          handleFilesSelected(e.target.files);
          e.target.value = '';
        }}
        className="hidden"
      />

      {/* Action Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            disabled={busy || images.length + pendingUploadFiles.length >= maxImages}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center space-x-2 bg-metal-800 hover:bg-metal-700 disabled:opacity-50 text-white text-xs font-semibold py-2 px-3.5 rounded-lg border border-metal-700 transition-colors"
          >
            <Upload className="w-4 h-4 text-brand-red" />
            <span>Upload Photographs</span>
          </button>

          <button
            type="button"
            disabled={busy || images.length + pendingUploadFiles.length >= maxImages}
            onClick={() => cameraInputRef.current?.click()}
            className="inline-flex items-center space-x-2 bg-brand-red hover:bg-red-700 disabled:opacity-50 text-white text-xs font-bold py-2 px-3.5 rounded-lg transition-colors"
          >
            <Camera className="w-4 h-4" />
            <span>Take Photo</span>
          </button>
        </div>

        <span className="text-[11px] text-gray-400 font-mono">
          {images.length}/{maxImages} photos • JPG, PNG, WEBP (max {maxSizeMB}MB)
        </span>
      </div>

      {validationError && (
        <div className="p-3 bg-red-950/70 border border-red-800 rounded-lg text-red-300 text-xs flex items-center space-x-2">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-red-400" />
          <span>{validationError}</span>
        </div>
      )}

      {/* Staged Previews Before Uploading (Edit Mode) */}
      {mode === 'edit' && pendingUploadFiles.length > 0 && (
        <div className="bg-metal-900/90 border border-brand-gold/40 rounded-xl p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 className="text-xs font-bold text-amber-300 uppercase tracking-wider">
                Ready to Upload ({pendingUploadFiles.length} {pendingUploadFiles.length === 1 ? 'Photo' : 'Photos'})
              </h4>
              <p className="text-[11px] text-gray-400">
                Preview your selected photographs before uploading them to Cloudinary.
              </p>
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={handleCommitStagedUploads}
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-bold uppercase tracking-wider rounded-lg transition shadow"
            >
              {busy ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Uploading...</span>
                </>
              ) : (
                <>
                  <Check className="w-3.5 h-3.5" />
                  <span>Upload {pendingUploadFiles.length} {pendingUploadFiles.length === 1 ? 'Photo' : 'Photos'}</span>
                </>
              )}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-5 gap-3">
            {pendingUploadFiles.map((item, idx) => (
              <div key={idx} className="relative rounded-lg overflow-hidden border border-metal-700 bg-metal-950 aspect-square">
                <img src={item.preview} alt={item.file.name} className="w-full h-full object-cover" />
                <button
                  type="button"
                  onClick={() => handleCancelStaged(idx)}
                  className="absolute top-1.5 right-1.5 bg-black/80 hover:bg-red-600 text-white p-1 rounded-full"
                  title="Remove from upload queue"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
                <div className="absolute inset-x-0 bottom-0 px-2 py-1 bg-black/75 text-[10px] text-gray-300 truncate">
                  {item.file.name}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Drag & Drop Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFilesSelected(e.dataTransfer.files);
        }}
        className={`border-2 border-dashed rounded-xl p-4 text-center transition-colors ${
          dragOver ? 'border-brand-red bg-metal-900' : 'border-metal-800 bg-metal-950/60 hover:border-metal-700'
        }`}
      >
        {images.length === 0 ? (
          <div className="py-5 flex flex-col items-center space-y-2">
            <div className="w-11 h-11 rounded-full bg-metal-900 border border-metal-800 flex items-center justify-center">
              <ImageIcon className="w-5 h-5 text-brand-red" />
            </div>
            <p className="text-xs font-medium text-gray-300">
              Drag & drop product photographs here, or click &ldquo;Upload Photographs&rdquo; above
            </p>
            <p className="text-[11px] text-gray-500">
              {mode === 'create'
                ? 'You can preview, reorder, and select a primary cover before saving the product.'
                : 'Selected photos preview above before uploading persistently to Cloudinary.'}
            </p>
          </div>
        ) : (
          <p className="text-[11px] text-gray-400 py-1">
            Drag & drop additional photographs here to add more angles
          </p>
        )}
      </div>

      {/* Existing / Queued Images Grid */}
      {images.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {images.map((item, index) => {
            const imgSrc = item.preview.startsWith('blob:')
              ? item.preview
              : resolveProductImageSrc(item.preview, productSku);
            const itemKey = item.id || `new-${index}`;
            const isItemBusy = busy || (activeActionId !== null && activeActionId === item.id);

            return (
              <div
                key={itemKey}
                className={`rounded-xl overflow-hidden border bg-metal-900 flex flex-col justify-between transition-all ${
                  item.isPrimary
                    ? 'border-brand-red ring-2 ring-brand-red/30 shadow-lg'
                    : 'border-metal-800'
                }`}
              >
                {/* Hidden replace file input per image */}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  ref={(el) => {
                    replaceInputRefs.current[itemKey] = el;
                  }}
                  onChange={(e) => {
                    if (mode === 'edit' && item.id) {
                      handleReplaceSelection(item.id, e.target.files);
                    } else {
                      handleCreateModeReplace(index, e.target.files);
                    }
                    e.target.value = '';
                  }}
                  className="hidden"
                />

                {/* Thumbnail */}
                <div className="relative h-48 bg-metal-950 overflow-hidden group">
                  <img
                    src={imgSrc}
                    alt={item.caption || `Product photo ${index + 1}`}
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      (e.target as HTMLImageElement).src = '/hara-official-logo.png';
                    }}
                  />

                  {/* Top Badges */}
                  <div className="absolute top-2 left-2 flex items-center gap-1.5">
                    <span className="bg-black/75 backdrop-blur-sm text-white text-[10px] font-mono font-bold px-2 py-0.5 rounded">
                      #{index + 1}
                    </span>
                    {item.isPrimary && (
                      <span className="bg-brand-red text-white text-[10px] font-bold uppercase px-2 py-0.5 rounded shadow flex items-center gap-1">
                        <Star className="w-2.5 h-2.5 fill-current" />
                        <span>Primary Cover</span>
                      </span>
                    )}
                  </div>

                  {/* Fullscreen Preview Button */}
                  <button
                    type="button"
                    onClick={() => setPreviewModal({ url: imgSrc, caption: item.caption || `Photo #${index + 1}` })}
                    className="absolute top-2 right-2 p-1.5 bg-black/75 hover:bg-black text-white rounded-lg opacity-85 hover:opacity-100 transition"
                    title="Preview full image"
                  >
                    <ZoomIn className="w-4 h-4" />
                  </button>

                  {isItemBusy && (
                    <div className="absolute inset-0 bg-black/65 flex items-center justify-center">
                      <RefreshCw className="w-6 h-6 text-white animate-spin" />
                    </div>
                  )}
                </div>

                {/* Controls Bar */}
                <div className="p-3 bg-metal-900 border-t border-metal-800 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <button
                      type="button"
                      disabled={isItemBusy || item.isPrimary}
                      onClick={() => handleSetPrimaryClick(index, item)}
                      className={`flex-1 inline-flex items-center justify-center gap-1 py-1.5 px-2.5 rounded-lg text-[11px] font-semibold transition ${
                        item.isPrimary
                          ? 'bg-brand-red/15 text-brand-red border border-brand-red/30 cursor-default'
                          : 'bg-metal-800 hover:bg-metal-700 text-gray-200 border border-metal-700'
                      }`}
                    >
                      <Star className={`w-3.5 h-3.5 ${item.isPrimary ? 'fill-current' : ''}`} />
                      <span>{item.isPrimary ? 'Cover Photo' : 'Set as Cover'}</span>
                    </button>

                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={isItemBusy || index === 0}
                        onClick={() => handleMove(index, -1)}
                        className="p-1.5 rounded-lg bg-metal-800 hover:bg-metal-700 disabled:opacity-35 text-gray-300 border border-metal-700 transition"
                        title="Move left / earlier"
                        aria-label="Move image earlier"
                      >
                        <ArrowLeft className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={isItemBusy || index === images.length - 1}
                        onClick={() => handleMove(index, 1)}
                        className="p-1.5 rounded-lg bg-metal-800 hover:bg-metal-700 disabled:opacity-35 text-gray-300 border border-metal-700 transition"
                        title="Move right / later"
                        aria-label="Move image later"
                      >
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      disabled={isItemBusy}
                      onClick={() => replaceInputRefs.current[itemKey]?.click()}
                      className="inline-flex items-center justify-center gap-1.5 py-1.5 px-2.5 rounded-lg bg-metal-950 hover:bg-metal-800 text-gray-300 hover:text-white border border-metal-700 text-[11px] font-semibold transition"
                    >
                      <RefreshCw className="w-3 h-3" />
                      <span>Replace</span>
                    </button>
                    <button
                      type="button"
                      disabled={isItemBusy}
                      onClick={() => setDeleteTarget({ index, item })}
                      className="inline-flex items-center justify-center gap-1.5 py-1.5 px-2.5 rounded-lg bg-red-950/50 hover:bg-red-900/70 text-red-300 border border-red-900/50 text-[11px] font-semibold transition"
                    >
                      <Trash2 className="w-3 h-3" />
                      <span>Delete</span>
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Fullscreen Image Preview Modal */}
      {previewModal && (
        <div
          className="fixed inset-0 z-50 bg-black/90 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setPreviewModal(null)}
        >
          <div className="relative max-w-4xl w-full flex flex-col items-center space-y-3" onClick={(e) => e.stopPropagation()}>
            <div className="w-full flex items-center justify-between text-xs text-gray-300">
              <span className="font-semibold truncate">{previewModal.caption}</span>
              <button
                type="button"
                onClick={() => setPreviewModal(null)}
                className="p-2 bg-metal-900 hover:bg-metal-800 text-white rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <img
              src={previewModal.url}
              alt={previewModal.caption}
              className="max-h-[80vh] w-auto object-contain rounded-xl border border-metal-800 shadow-2xl"
            />
          </div>
        </div>
      )}

      {/* Delete Image Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-metal-900 border border-metal-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl text-left">
            <h4 className="text-sm font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <Trash2 className="w-4 h-4 text-brand-red" />
              <span>Delete Product Photograph?</span>
            </h4>
            <p className="text-xs text-gray-300 leading-relaxed">
              Are you sure you want to permanently delete{' '}
              <strong className="text-white">Photo #{deleteTarget.index + 1}</strong>?
              {mode === 'edit' && ' This will remove the image from the product catalog and delete the stored asset.'}
            </p>
            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 bg-metal-800 hover:bg-metal-700 text-gray-300 rounded-lg text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmDelete}
                className="px-4 py-2 bg-brand-red hover:bg-red-700 text-white rounded-lg text-xs font-bold uppercase tracking-wider"
              >
                Yes, Delete Photo
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
