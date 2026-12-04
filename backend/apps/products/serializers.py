import secrets
from decimal import Decimal
from django.utils.text import slugify
from rest_framework import serializers
from .models import Category, Product, ProductImage, ServiceCategoryChoice


class ProductImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ['id', 'image', 'is_primary', 'order', 'caption']

    def get_image(self, obj):
        return obj.resolved_url


class AdminProductImageSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = [
            'id', 'image', 'image_url', 'cloudinary_public_id',
            'is_primary', 'order', 'caption', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'image', 'image_url', 'cloudinary_public_id', 'created_at', 'updated_at']

    def get_image(self, obj):
        return obj.resolved_url


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(source='products.count', read_only=True)
    image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'name_am', 'slug', 'description', 'description_am', 'image', 'is_active', 'product_count']

    def get_image(self, obj):
        try:
            return obj.image.url if obj.image else None
        except Exception:
            return None


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    service_category_display = serializers.CharField(source='get_service_category_display', read_only=True)
    service_slug = serializers.SerializerMethodField()
    images = ProductImageSerializer(many=True, read_only=True)
    primary_image = serializers.CharField(source='primary_image_url', read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'name_am', 'slug', 'sku', 'service_category', 'service_category_display',
            'service', 'service_slug', 'category', 'category_name', 'product_type', 'subcategory', 'subcategory_am',
            'short_description', 'short_description_am', 'description', 'description_am', 'detailed_description',
            'material', 'material_am', 'metal_materials', 'wood_materials', 'finish_options',
            'applications', 'customization_options', 'estimated_production_time',
            'dimensions_length', 'dimensions_width', 'dimensions_height',
            'dimensions_unit', 'starting_price', 'unit', 'is_featured', 'is_active',
            'stock_status', 'is_customizable', 'images', 'primary_image',
            'created_at', 'updated_at'
        ]

    def get_service_slug(self, obj):
        if obj.service and obj.service.slug:
            return obj.service.slug
        mapping = {
            'METAL_WORKS': 'metal-works',
            'WOOD_WORKS': 'wood-works',
            'HYBRID_METAL_WOOD': 'hybrid-metal-wood'
        }
        return mapping.get(obj.service_category, 'metal-works')


class AdminProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default='')
    service_category_display = serializers.CharField(source='get_service_category_display', read_only=True)
    service_slug = serializers.SerializerMethodField()
    images = AdminProductImageSerializer(many=True, read_only=True)
    primary_image = serializers.CharField(source='primary_image_url', read_only=True)
    is_available = serializers.SerializerMethodField()

    sku = serializers.CharField(max_length=50, required=False, allow_blank=True)
    material = serializers.CharField(max_length=200, required=False, allow_blank=True)
    starting_price = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=Decimal('0.00'))

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'name_am', 'slug', 'sku', 'service_category', 'service_category_display',
            'service', 'service_slug', 'category', 'category_name', 'product_type', 'subcategory', 'subcategory_am',
            'short_description', 'short_description_am', 'description', 'description_am', 'detailed_description',
            'material', 'material_am', 'metal_materials', 'wood_materials', 'finish_options',
            'applications', 'customization_options', 'estimated_production_time',
            'dimensions_length', 'dimensions_width', 'dimensions_height',
            'dimensions_unit', 'starting_price', 'unit', 'is_featured', 'is_active',
            'stock_status', 'is_customizable', 'is_available', 'images', 'primary_image',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_service_slug(self, obj):
        mapping = {
            'METAL_WORKS': 'metal-works',
            'WOOD_WORKS': 'wood-works',
            'HYBRID_METAL_WOOD': 'hybrid-metal-wood',
        }
        if obj.service and obj.service.slug:
            return obj.service.slug
        return mapping.get(obj.service_category, 'metal-works')

    def get_is_available(self, obj):
        return bool(obj.is_active and obj.stock_status != Product.StockStatus.OUT_OF_STOCK)

    def validate_name(self, value):
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Product name is required.')
        return cleaned

    def validate_description(self, value):
        cleaned = (value or '').strip()
        if not cleaned:
            raise serializers.ValidationError('Product description is required.')
        return cleaned

    def validate_starting_price(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError('Price cannot be negative.')
        return value

    def validate_sku(self, value):
        cleaned = (value or '').strip().upper()
        if not cleaned:
            return ''
        qs = Product.objects.filter(sku__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(f'A product with SKU "{cleaned}" already exists.')
        return cleaned

    def _resolve_service_record(self, service_category: str):
        from apps.services.models import Service
        slug_map = {
            ServiceCategoryChoice.WOOD_WORKS: ['wood-works', 'woodworks'],
            ServiceCategoryChoice.METAL_WORKS: ['metal-works', 'metalworks'],
            ServiceCategoryChoice.HYBRID_METAL_WOOD: ['hybrid-metal-wood', 'hybrid-metal-wood-construction', 'hybrid'],
        }
        candidates = slug_map.get(service_category, [])
        if candidates:
            return Service.objects.filter(slug__in=candidates).first()
        return None

    def _generate_unique_sku(self, service_category: str) -> str:
        prefix_map = {
            ServiceCategoryChoice.WOOD_WORKS: 'WOD',
            ServiceCategoryChoice.METAL_WORKS: 'MET',
            ServiceCategoryChoice.HYBRID_METAL_WOOD: 'HYB',
        }
        prefix = prefix_map.get(service_category, 'HW')
        for _ in range(20):
            candidate = f'{prefix}-{secrets.randbelow(9000) + 1000}'
            if not Product.objects.filter(sku__iexact=candidate).exists():
                return candidate
        return f'{prefix}-{secrets.token_hex(3).upper()}'

    def create(self, validated_data):
        service_category = validated_data.get('service_category') or ServiceCategoryChoice.WOOD_WORKS
        if not validated_data.get('sku'):
            validated_data['sku'] = self._generate_unique_sku(service_category)
        if not validated_data.get('material'):
            default_materials = {
                ServiceCategoryChoice.WOOD_WORKS: 'Seasoned Solid Hardwood',
                ServiceCategoryChoice.METAL_WORKS: 'Structural Mild Steel',
                ServiceCategoryChoice.HYBRID_METAL_WOOD: 'Structural Steel & Solid Hardwood',
            }
            validated_data['material'] = default_materials.get(service_category, 'Workshop Custom Material')
        if not validated_data.get('service'):
            svc = self._resolve_service_record(service_category)
            if svc:
                validated_data['service'] = svc
        if validated_data.get('category') and not validated_data.get('subcategory') and not validated_data.get('product_type'):
            validated_data['subcategory'] = validated_data['category'].name
            validated_data['product_type'] = validated_data['category'].name
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if 'sku' in validated_data and not validated_data['sku']:
            validated_data.pop('sku')
        if 'service_category' in validated_data and 'service' not in validated_data:
            svc = self._resolve_service_record(validated_data['service_category'])
            if svc:
                validated_data['service'] = svc
        if validated_data.get('category') and 'subcategory' not in validated_data and 'product_type' not in validated_data:
            if not instance.subcategory or instance.category_id != validated_data['category'].id:
                validated_data['subcategory'] = validated_data['category'].name
                validated_data['product_type'] = validated_data['category'].name
        # Keep slug valid & unique if explicitly cleared or changed
        if 'slug' in validated_data and not validated_data['slug']:
            base_slug = slugify(validated_data.get('name', instance.name)) or 'product'
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(id=instance.id).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            validated_data['slug'] = slug
        return super().update(instance, validated_data)
