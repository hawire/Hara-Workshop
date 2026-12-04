import json
import logging
from django.conf import settings
from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from django.utils.text import slugify
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, permissions, status, views, viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User, UserRole
from apps.accounts.serializers import UserSerializer
from apps.accounts.utils import is_demo_admin_blocked, normalize_email_address
from apps.core.models import AuditLog

from .cloudinary_service import (
    CloudinaryConfigurationError,
    CloudinaryUploadError,
    delete_cloudinary_asset,
    is_cloudinary_configured,
    upload_product_image,
    validate_image_file,
)
from .models import Category, Product, ProductImage, ServiceCategoryChoice
from .serializers import (
    AdminProductImageSerializer,
    AdminProductSerializer,
    CategorySerializer,
)

logger = logging.getLogger(__name__)


class IsManagerAdmin(permissions.BasePermission):
    """
    Strictly restricts access to the single authorized active Workshop Manager / Admin.
    Rejects customers, anonymous users, and inactive accounts.
    """
    message = 'Unauthorized: Authorized Workshop Manager access only.'

    def has_permission(self, request, view):
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if is_demo_admin_blocked(user):
            return False
        is_admin_user = bool(user.role == UserRole.ADMIN or user.is_superuser or user.is_staff)
        if not is_admin_user:
            return False
        restricted_email = (getattr(settings, 'ADMIN_MANAGER_EMAIL', '') or '').strip().lower()
        if restricted_email and (user.email or '').strip().lower() != restricted_email:
            return False
        return True


def _resequence_product_images(product: Product) -> None:
    """Normalizes order values (0, 1, 2, ...) contiguously for all images of a product."""
    images = list(product.images.order_by('order', 'created_at'))
    for idx, img in enumerate(images):
        if img.order != idx:
            img.order = idx
            img.save(update_fields=['order'])


def _parse_bool(val, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    return str(val).strip().lower() in ('true', '1', 'yes', 'on')


class AdminLoginView(views.APIView):
    """
    POST /api/admin/login/
    Authenticates an authorized Workshop Manager using Django's credential verification
    and issues JWT access/refresh tokens. Never exposes public registration.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response(
                {'detail': 'Request body must be a JSON object.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        raw_email_val = request.data.get('email') if 'email' in request.data else request.data.get('username')
        raw_password_val = request.data.get('password')
        raw_email = raw_email_val.strip() if isinstance(raw_email_val, str) else ''
        password = raw_password_val if isinstance(raw_password_val, str) else ''

        if not raw_email or not password:
            return Response(
                {'detail': 'Email and password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = normalize_email_address(raw_email)
        if is_demo_admin_blocked(email):
            return Response(
                {'detail': 'Demo administrator login is disabled. Complete manager initialization with a dedicated manager account.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        user = authenticate(request=request, username=email, password=password)

        if user is None:
            return Response(
                {'detail': 'Invalid email or password.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not user.is_active:
            return Response(
                {'detail': 'This manager account is inactive.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        if is_demo_admin_blocked(user):
            return Response(
                {'detail': 'Demo administrator login is disabled.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        is_admin_user = bool(user.role == UserRole.ADMIN or user.is_superuser or user.is_staff)
        restricted_email = (getattr(settings, 'ADMIN_MANAGER_EMAIL', '') or '').strip().lower()
        if not is_admin_user or (restricted_email and (user.email or '').strip().lower() != restricted_email):
            return Response(
                {'detail': 'Access denied. Only an authorized workshop manager can access this dashboard.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        refresh = RefreshToken.for_user(user)
        try:
            AuditLog.objects.create(
                user=user,
                action='LOGIN',
                resource='AdminDashboard',
                resource_id=str(user.id),
                metadata={'email': user.email},
            )
        except Exception as exc:
            logger.warning('[ADMIN LOGIN] Failed to write AuditLog: %s', exc)

        return Response(
            {
                'access': str(refresh.access_token),
                'refresh': str(refresh),
                'user': UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminTokenRefreshView(views.APIView):
    """
    POST /api/admin/refresh/
    Refreshes the manager's JWT access token while re-verifying manager privileges.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'

    def post(self, request):
        refresh_str = request.data.get('refresh', '') if isinstance(request.data, dict) else ''
        if isinstance(refresh_str, str) and refresh_str.strip():
            try:
                token_obj = RefreshToken(refresh_str.strip())
                user_id = token_obj.get('user_id')
                user = User.objects.filter(id=user_id, is_active=True).first()
                is_admin_user = bool(
                    user and
                    not is_demo_admin_blocked(user) and
                    (user.role == UserRole.ADMIN or user.is_superuser or user.is_staff)
                )
                restricted_email = (getattr(settings, 'ADMIN_MANAGER_EMAIL', '') or '').strip().lower()
                if not is_admin_user or (restricted_email and (user.email or '').strip().lower() != restricted_email):
                    return Response(
                        {'detail': 'Unauthorized: Manager privileges required.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            except TokenError:
                pass

        serializer = TokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0])

        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class AdminLogoutView(views.APIView):
    """
    POST /api/admin/logout/
    Blacklists the manager's refresh token and logs the sign-out event.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]

    def post(self, request):
        refresh_token = request.data.get('refresh')
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                pass

        try:
            AuditLog.objects.create(
                user=request.user,
                action='LOGOUT',
                resource='AdminDashboard',
                resource_id=str(request.user.id),
                metadata={'email': request.user.email},
            )
        except Exception:
            pass

        return Response({'message': 'Logged out successfully.'}, status=status.HTTP_200_OK)


class AdminMeView(views.APIView):
    """
    GET /api/admin/me/
    Verifies and returns the authenticated manager profile & non-secret storage capability flags.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]

    def get(self, request):
        data = UserSerializer(request.user).data
        data['cloudinary_configured'] = is_cloudinary_configured()
        return Response(data, status=status.HTTP_200_OK)


class AdminOverviewView(views.APIView):
    """
    GET /api/admin/overview/
    Returns real-time catalog overview statistics for the Manager Dashboard:
    - total_products
    - available_products (is_active=True and stock_status != OUT_OF_STOCK)
    - unavailable_products (is_active=False or stock_status == OUT_OF_STOCK)
    - products_by_service (Wood, Metal, Hybrid)
    - products_by_category
    - recently_updated_products
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]

    def get(self, request):
        all_products = Product.objects.select_related('category', 'service').prefetch_related('images').all()
        total_products = all_products.count()

        available_q = Q(is_active=True) & ~Q(stock_status=Product.StockStatus.OUT_OF_STOCK)
        available_products = all_products.filter(available_q).count()
        unavailable_products = total_products - available_products

        products_by_service = []
        for choice_val, choice_label in ServiceCategoryChoice.choices:
            svc_qs = all_products.filter(service_category=choice_val)
            svc_total = svc_qs.count()
            svc_avail = svc_qs.filter(available_q).count()
            products_by_service.append({
                'service_category': choice_val,
                'label': choice_label,
                'total': svc_total,
                'available': svc_avail,
                'unavailable': svc_total - svc_avail,
            })

        categories_qs = Category.objects.annotate(
            total=Count('products'),
            available=Count('products', filter=Q(products__is_active=True) & ~Q(products__stock_status=Product.StockStatus.OUT_OF_STOCK)),
        ).filter(Q(is_active=True) | Q(total__gt=0)).order_by('-total', 'name')

        products_by_category = [
            {
                'id': str(cat.id),
                'name': cat.name,
                'slug': cat.slug,
                'total': cat.total,
                'available': cat.available,
                'unavailable': cat.total - cat.available,
            }
            for cat in categories_qs
        ]

        recent_products = all_products.order_by('-updated_at')[:8]
        recently_updated = AdminProductSerializer(recent_products, many=True).data

        return Response({
            'total_products': total_products,
            'available_products': available_products,
            'unavailable_products': unavailable_products,
            'products_by_service': products_by_service,
            'products_by_category': products_by_category,
            'recently_updated_products': recently_updated,
            'cloudinary_configured': is_cloudinary_configured(),
        }, status=status.HTTP_200_OK)


class AdminCatalogPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = 'page_size'
    max_page_size = 500


class AdminProductViewSet(viewsets.ModelViewSet):
    """
    Authenticated Manager-only CRUD + multi-image management for workshop products.
    Endpoints:
    - GET /api/admin/products/
    - POST /api/admin/products/
    - GET /api/admin/products/{id}/
    - PATCH /api/admin/products/{id}/
    - DELETE /api/admin/products/{id}/
    - POST /api/admin/products/{id}/images/
    - POST /api/admin/products/{id}/images/reorder/
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]
    serializer_class = AdminProductSerializer
    pagination_class = AdminCatalogPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['category', 'category__slug', 'stock_status', 'is_active', 'is_featured']
    search_fields = ['name', 'name_am', 'sku', 'description', 'material', 'subcategory', 'product_type']
    ordering_fields = ['updated_at', 'created_at', 'name', 'starting_price', 'sku']
    ordering = ['-updated_at']

    def get_queryset(self):
        qs = Product.objects.select_related('category', 'service').prefetch_related('images').all()

        service_category = self.request.query_params.get('service_category')
        if service_category and service_category.upper() != 'ALL':
            cat_norm = service_category.strip().upper().replace('-', '_').replace(' ', '_')
            if 'HYBRID' in cat_norm:
                qs = qs.filter(service_category=ServiceCategoryChoice.HYBRID_METAL_WOOD)
            elif 'WOOD' in cat_norm:
                qs = qs.filter(service_category=ServiceCategoryChoice.WOOD_WORKS)
            elif 'METAL' in cat_norm:
                qs = qs.filter(service_category=ServiceCategoryChoice.METAL_WORKS)
            else:
                qs = qs.filter(service_category=cat_norm)

        availability = (self.request.query_params.get('availability') or '').strip().lower()
        if availability == 'available':
            qs = qs.filter(is_active=True).exclude(stock_status=Product.StockStatus.OUT_OF_STOCK)
        elif availability == 'unavailable':
            qs = qs.filter(Q(is_active=False) | Q(stock_status=Product.StockStatus.OUT_OF_STOCK))

        return qs

    def create(self, request, *args, **kwargs):
        uploaded_files = request.FILES.getlist('images') or request.FILES.getlist('image')
        # Validate all image files BEFORE creating DB records or uploading to Cloudinary
        for img_file in uploaded_files:
            try:
                validate_image_file(img_file)
            except DjangoValidationError as exc:
                return Response({'detail': exc.message, 'error': exc.message}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        uploaded_cloudinary_ids = []
        try:
            with transaction.atomic():
                product = serializer.save()

                try:
                    primary_index = int(request.data.get('primary_image_index', 0))
                except (ValueError, TypeError):
                    primary_index = 0

                for idx, img_file in enumerate(uploaded_files):
                    upload_res = upload_product_image(img_file, product_identifier=product.sku or str(product.id))
                    if upload_res.get('public_id'):
                        uploaded_cloudinary_ids.append(upload_res['public_id'])

                    ProductImage.objects.create(
                        product=product,
                        image=img_file if upload_res['storage'] == 'local' else None,
                        image_url=upload_res['url'],
                        cloudinary_public_id=upload_res['public_id'],
                        is_primary=(idx == primary_index),
                        order=idx,
                        caption=f'{product.name} Photo {idx + 1}',
                    )

                AuditLog.objects.create(
                    user=request.user,
                    action='CREATE',
                    resource='Product',
                    resource_id=str(product.id),
                    metadata={'sku': product.sku, 'name': product.name},
                )
        except CloudinaryConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except CloudinaryUploadError as exc:
            for pid in uploaded_cloudinary_ids:
                delete_cloudinary_asset(pid)
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as exc:
            for pid in uploaded_cloudinary_ids:
                delete_cloudinary_asset(pid)
            logger.error('[ADMIN PRODUCT CREATE ERROR] %s', exc, exc_info=True)
            return Response({'detail': 'Failed to create product.'}, status=status.HTTP_400_BAD_REQUEST)

        product.refresh_from_db()
        return Response(self.get_serializer(product).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        product = serializer.save()

        try:
            AuditLog.objects.create(
                user=request.user,
                action='UPDATE',
                resource='Product',
                resource_id=str(product.id),
                metadata={'sku': product.sku, 'name': product.name},
            )
        except Exception:
            pass

        product.refresh_from_db()
        return Response(self.get_serializer(product).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        public_ids = [
            img.cloudinary_public_id
            for img in instance.images.all()
            if img.cloudinary_public_id
        ]
        product_id = str(instance.id)
        sku = instance.sku
        name = instance.name

        with transaction.atomic():
            instance.delete()
            AuditLog.objects.create(
                user=request.user,
                action='DELETE',
                resource='Product',
                resource_id=product_id,
                metadata={'sku': sku, 'name': name, 'deleted_cloudinary_assets': len(public_ids)},
            )
            if public_ids:
                transaction.on_commit(lambda: [delete_cloudinary_asset(pid) for pid in public_ids])

        return Response({'message': f'Product "{name}" deleted permanently.'}, status=status.HTTP_200_OK)

    @action(detail=True, methods=['post'], url_path='images')
    def upload_images(self, request, pk=None):
        """
        POST /api/admin/products/{id}/images/
        Uploads one or multiple photographs for the product through the authenticated backend to Cloudinary.
        """
        product = self.get_object()
        uploaded_files = request.FILES.getlist('images') or request.FILES.getlist('image')
        if not uploaded_files:
            return Response({'detail': 'Please select at least one image file to upload.'}, status=status.HTTP_400_BAD_REQUEST)

        # Validate all files first
        for img_file in uploaded_files:
            try:
                validate_image_file(img_file)
            except DjangoValidationError as exc:
                return Response({'detail': exc.message}, status=status.HTTP_400_BAD_REQUEST)

        # Optional captions list or single caption
        captions_list = []
        raw_captions = request.data.get('captions')
        if isinstance(raw_captions, str) and raw_captions.strip().startswith('['):
            try:
                captions_list = json.loads(raw_captions)
            except Exception:
                captions_list = []
        single_caption = (request.data.get('caption') or '').strip()

        set_primary = _parse_bool(request.data.get('is_primary'), default=False)
        primary_index = None
        if 'primary_index' in request.data:
            try:
                primary_index = int(request.data.get('primary_index'))
            except (ValueError, TypeError):
                primary_index = None
        elif set_primary:
            primary_index = 0

        existing_count = product.images.count()
        has_existing_primary = product.images.filter(is_primary=True).exists()

        uploaded_cloudinary_ids = []
        created_images = []

        try:
            with transaction.atomic():
                if primary_index is not None:
                    product.images.update(is_primary=False)

                for idx, img_file in enumerate(uploaded_files):
                    upload_res = upload_product_image(img_file, product_identifier=product.sku or str(product.id))
                    if upload_res.get('public_id'):
                        uploaded_cloudinary_ids.append(upload_res['public_id'])

                    caption_val = ''
                    if idx < len(captions_list) and captions_list[idx]:
                        caption_val = str(captions_list[idx])[:150]
                    elif single_caption:
                        caption_val = single_caption[:150]
                    else:
                        caption_val = f'{product.name} Photo {existing_count + idx + 1}'[:150]

                    should_be_primary = (
                        (primary_index is not None and idx == primary_index)
                        or (primary_index is None and not has_existing_primary and idx == 0)
                    )

                    pi = ProductImage.objects.create(
                        product=product,
                        image=img_file if upload_res['storage'] == 'local' else None,
                        image_url=upload_res['url'],
                        cloudinary_public_id=upload_res['public_id'],
                        is_primary=should_be_primary,
                        order=existing_count + idx,
                        caption=caption_val,
                    )
                    created_images.append(pi)

                _resequence_product_images(product)
                product.save(update_fields=['updated_at'])
        except CloudinaryConfigurationError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except CloudinaryUploadError as exc:
            for pid in uploaded_cloudinary_ids:
                delete_cloudinary_asset(pid)
            return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as exc:
            for pid in uploaded_cloudinary_ids:
                delete_cloudinary_asset(pid)
            logger.error('[ADMIN IMAGE UPLOAD ERROR] %s', exc, exc_info=True)
            return Response({'detail': 'Failed to save uploaded images.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        all_images = product.images.order_by('order', 'created_at')
        return Response(
            {
                'uploaded': AdminProductImageSerializer(created_images, many=True).data,
                'images': AdminProductImageSerializer(all_images, many=True).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='images/reorder')
    def reorder_images(self, request, pk=None):
        """
        POST /api/admin/products/{id}/images/reorder/
        Reorders all product images based on ordered `image_ids` array.
        """
        product = self.get_object()
        image_ids = request.data.get('image_ids')
        if not isinstance(image_ids, list) or len(image_ids) == 0:
            return Response(
                {'detail': 'image_ids must be a non-empty list of image IDs.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing_map = {str(img.id): img for img in product.images.all()}
        cleaned_ids = [str(iid) for iid in image_ids]
        unknown_ids = [iid for iid in cleaned_ids if iid not in existing_map]
        if unknown_ids:
            return Response(
                {'detail': f'Invalid image IDs for this product: {", ".join(unknown_ids)}'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            order_counter = 0
            seen = set()
            for iid in cleaned_ids:
                if iid in seen:
                    continue
                seen.add(iid)
                img = existing_map[iid]
                if img.order != order_counter:
                    img.order = order_counter
                    img.save(update_fields=['order'])
                order_counter += 1

            # Append any omitted images at the end preserving relative order
            for img in product.images.order_by('order', 'created_at'):
                if str(img.id) not in seen:
                    if img.order != order_counter:
                        img.order = order_counter
                        img.save(update_fields=['order'])
                    order_counter += 1

            product.save(update_fields=['updated_at'])

        ordered = product.images.order_by('order', 'created_at')
        return Response(
            {
                'message': 'Images reordered successfully.',
                'images': AdminProductImageSerializer(ordered, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminImageDetailView(views.APIView):
    """
    PATCH /api/admin/images/{id}/ -> Replace image file, set primary/cover, update order or caption.
    DELETE /api/admin/images/{id}/ -> Delete DB record, resequence remaining images, delete Cloudinary asset.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]

    def _get_image(self, image_id: str) -> ProductImage:
        img = ProductImage.objects.select_related('product').filter(id=image_id).first()
        if not img:
            raise Http404('Product image not found.')
        return img

    def patch(self, request, image_id: str):
        img = self._get_image(image_id)
        product = img.product

        new_file = request.FILES.get('image') or (request.FILES.getlist('images')[0] if request.FILES.getlist('images') else None)
        old_public_id = img.cloudinary_public_id
        new_public_id = ''

        if new_file:
            try:
                validate_image_file(new_file)
            except DjangoValidationError as exc:
                return Response({'detail': exc.message}, status=status.HTTP_400_BAD_REQUEST)

            try:
                upload_res = upload_product_image(new_file, product_identifier=product.sku or str(product.id))
                new_public_id = upload_res.get('public_id', '')
            except CloudinaryConfigurationError as exc:
                return Response({'detail': str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            except CloudinaryUploadError as exc:
                return Response({'detail': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        try:
            with transaction.atomic():
                if new_file:
                    if upload_res['storage'] == 'cloudinary':
                        img.image = None
                        img.image_url = upload_res['url']
                        img.cloudinary_public_id = new_public_id
                    else:
                        img.image = new_file
                        img.image_url = ''
                        img.cloudinary_public_id = ''

                if 'caption' in request.data:
                    img.caption = (request.data.get('caption') or '')[:150]

                if 'is_primary' in request.data:
                    make_primary = _parse_bool(request.data.get('is_primary'))
                    if make_primary:
                        product.images.exclude(id=img.id).update(is_primary=False)
                        img.is_primary = True
                    else:
                        img.is_primary = False

                if 'order' in request.data:
                    try:
                        target_order = max(0, int(request.data.get('order')))
                    except (ValueError, TypeError):
                        return Response({'detail': 'order must be a non-negative integer.'}, status=status.HTTP_400_BAD_REQUEST)
                    siblings = list(product.images.exclude(id=img.id).order_by('order', 'created_at'))
                    target_order = min(target_order, len(siblings))
                    siblings.insert(target_order, img)
                    for idx, item in enumerate(siblings):
                        item.order = idx
                        if item.id != img.id:
                            item.save(update_fields=['order'])

                img.save()
                product.save(update_fields=['updated_at'])

                if new_file and old_public_id and old_public_id != new_public_id:
                    transaction.on_commit(lambda: delete_cloudinary_asset(old_public_id))
        except Exception as exc:
            if new_public_id:
                delete_cloudinary_asset(new_public_id)
            logger.error('[ADMIN IMAGE PATCH ERROR] %s', exc, exc_info=True)
            return Response({'detail': 'Failed to update product image.'}, status=status.HTTP_400_BAD_REQUEST)

        ordered = product.images.order_by('order', 'created_at')
        return Response(
            {
                'image': AdminProductImageSerializer(img).data,
                'images': AdminProductImageSerializer(ordered, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, image_id: str):
        img = self._get_image(image_id)
        product = img.product
        public_id = img.cloudinary_public_id
        was_primary = img.is_primary

        with transaction.atomic():
            img.delete()
            _resequence_product_images(product)

            if was_primary:
                first_remaining = product.images.order_by('order', 'created_at').first()
                if first_remaining:
                    first_remaining.is_primary = True
                    first_remaining.save(update_fields=['is_primary'])

            product.save(update_fields=['updated_at'])
            if public_id:
                transaction.on_commit(lambda: delete_cloudinary_asset(public_id))

        ordered = product.images.order_by('order', 'created_at')
        return Response(
            {
                'message': 'Product image deleted successfully.',
                'remaining_count': ordered.count(),
                'images': AdminProductImageSerializer(ordered, many=True).data,
            },
            status=status.HTTP_200_OK,
        )


class AdminCategoryViewSet(viewsets.ModelViewSet):
    """
    GET/POST/PATCH/DELETE /api/admin/categories/
    Allows the manager to inspect all product categories (including counts) and create/toggle categories.
    """
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated, IsManagerAdmin]
    queryset = Category.objects.all().order_by('name')
    serializer_class = CategorySerializer
    pagination_class = None

    def perform_create(self, serializer):
        name = serializer.validated_data.get('name', '')
        slug = serializer.validated_data.get('slug') or slugify(name)
        base_slug = slug
        counter = 1
        while Category.objects.filter(slug=slug).exists():
            slug = f'{base_slug}-{counter}'
            counter += 1
        serializer.save(slug=slug)
