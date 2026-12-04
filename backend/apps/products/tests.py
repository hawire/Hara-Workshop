from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.products.models import Product, Category, ServiceCategoryChoice
from apps.products.serializers import ProductSerializer, CategorySerializer

User = get_user_model()


class ProductsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Create Categories
        self.cat_wood = Category.objects.create(
            name="Wooden Furniture",
            slug="wooden-furniture",
            description="Wood craftsmanship"
        )
        self.cat_metal = Category.objects.create(
            name="Metal Structures",
            slug="metal-structures",
            description="Precision steel and iron fabrication"
        )
        self.cat_hybrid = Category.objects.create(
            name="Hybrid Pieces",
            slug="hybrid-pieces",
            description="Metal and wood fusion"
        )

        # Create Products
        self.prod_wood = Product.objects.create(
            name="Executive Wood Desk",
            slug="executive-wood-desk",
            sku="WD-DESK-01",
            category=self.cat_wood,
            service_category=ServiceCategoryChoice.WOOD_WORKS,
            material="Solid Wanza / Oak",
            description="High-end executive timber desk",
            starting_price=Decimal("18000.00"),
            is_active=True,
            is_featured=True
        )
        self.prod_metal = Product.objects.create(
            name="Security Metal Gate",
            slug="security-metal-gate",
            sku="MT-GATE-01",
            category=self.cat_metal,
            service_category=ServiceCategoryChoice.METAL_WORKS,
            material="Reinforced Steel Tubing",
            description="Perimeter security swing gate",
            starting_price=Decimal("35000.00"),
            is_active=True,
            is_featured=False
        )
        self.prod_hybrid = Product.objects.create(
            name="Industrial Coffee Table",
            slug="industrial-coffee-table",
            sku="HY-TABL-01",
            category=self.cat_hybrid,
            service_category=ServiceCategoryChoice.HYBRID_METAL_WOOD,
            material="Steel Frame & Hardwood Top",
            description="Modern industrial coffee table",
            starting_price=Decimal("12500.00"),
            is_active=True,
            is_featured=True
        )

    def test_products_list_endpoint_default(self):
        """Verifies GET /api/products/ returns HTTP 200 and all active products."""
        resp = self.client.get("/api/products/")
        self.assertEqual(resp.status_code, 200)
        results = resp.data.get("results", resp.data)
        self.assertGreaterEqual(len(results), 3)

    def test_products_list_with_service_category_wood_works_and_page_size_100(self):
        """Verifies GET /api/products/?service_category=WOOD_WORKS&page_size=100 returns 200 without error."""
        resp = self.client.get("/api/products/?service_category=WOOD_WORKS&page_size=100")
        self.assertEqual(resp.status_code, 200)
        results = resp.data.get("results", resp.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["sku"], "WD-DESK-01")
        self.assertEqual(results[0]["service_category"], ServiceCategoryChoice.WOOD_WORKS)

    def test_products_service_category_case_and_delimiter_normalization(self):
        """Verifies case-insensitive and hyphenated variants normalize accurately to the DB choices."""
        variants = [
            ("wood-works", "WD-DESK-01"),
            ("WOOD_WORKS", "WD-DESK-01"),
            ("wood_works", "WD-DESK-01"),
            ("wood", "WD-DESK-01"),
            ("metal-works", "MT-GATE-01"),
            ("METAL_WORKS", "MT-GATE-01"),
            ("metal", "MT-GATE-01"),
            ("hybrid", "HY-TABL-01"),
            ("HYBRID", "HY-TABL-01"),
            ("hybrid-metal-wood", "HY-TABL-01"),
            ("HYBRID_METAL_WOOD", "HY-TABL-01"),
        ]
        for query_val, expected_sku in variants:
            with self.subTest(query=query_val):
                resp = self.client.get(f"/api/products/?service_category={query_val}")
                self.assertEqual(resp.status_code, 200)
                results = resp.data.get("results", resp.data)
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0]["sku"], expected_sku)

    def test_products_service_category_invalid_fallback(self):
        """Verifies unknown service category does not raise 400 or 500, but returns an empty list gracefully."""
        resp = self.client.get("/api/products/?service_category=NONEXISTENT_CATEGORY")
        self.assertEqual(resp.status_code, 200)
        results = resp.data.get("results", resp.data)
        self.assertEqual(len(results), 0)

    def test_user_without_role_attribute_does_not_crash(self):
        """Verifies that an authenticated user lacking a 'role' attribute does not cause an AttributeError."""
        user = User.objects.create_user(
            email="staff@test.com",
            password="Password123!",
            first_name="Staff",
            last_name="Member"
        )
        self.client.force_authenticate(user=user)
        resp = self.client.get("/api/products/?service_category=WOOD_WORKS")
        self.assertEqual(resp.status_code, 200)

    def test_primary_image_url_safe_when_no_image(self):
        """Verifies primary_image_url returns None when no image is associated."""
        prod = Product.objects.create(
            name="Image-less Chair",
            slug="imageless-chair",
            sku="NO-IMG-01",
            category=self.cat_wood,
            service_category=ServiceCategoryChoice.WOOD_WORKS,
            material="Wood",
            description="Basic wooden chair",
            starting_price=Decimal("5000.00"),
            is_active=True
        )
        self.assertIsNone(prod.primary_image_url)

        serializer = ProductSerializer(prod)
        self.assertIsNone(serializer.data.get("primary_image_url"))

    def test_category_serializer_safe_without_image(self):
        """Verifies CategorySerializer handles missing image gracefully without throwing exceptions."""
        serializer = CategorySerializer(self.cat_wood)
        self.assertIsNone(serializer.data.get("image_url"))


class ManagerAdminDashboardTests(TestCase):
    """Comprehensive tests for Manager Admin authentication, product CRUD, Cloudinary image lifecycle, and public catalog sync."""

    def setUp(self):
        self.client = APIClient()
        self.manager = User.objects.create_superuser(
            email="manager@haraworkshop.com",
            password="StrongManagerPass123!",
            first_name="Samuel",
            last_name="Admin",
        )
        self.customer = User.objects.create_user(
            email="customer@example.com",
            password="CustomerPass123!",
            first_name="Abebe",
            last_name="Kebede",
        )
        self.cat_wood = Category.objects.create(
            name="Chairs",
            slug="chairs",
            description="Solid wood chairs",
        )
        self.cat_metal = Category.objects.create(
            name="Metal Gates",
            slug="metal-gates",
            description="Security steel gates",
        )
        self.product = Product.objects.create(
            name="Solid Oak Dining Chair",
            slug="solid-oak-dining-chair",
            sku="CHR-001",
            category=self.cat_wood,
            service_category=ServiceCategoryChoice.WOOD_WORKS,
            product_type="Chairs",
            subcategory="Chairs",
            material="Solid White Oak",
            description="Handcrafted oak dining chair.",
            starting_price=Decimal("6500.00"),
            stock_status=Product.StockStatus.MADE_TO_ORDER,
            is_active=True,
        )

    def _make_image_file(self, filename="photo.jpg", fmt="JPEG", color=(197, 22, 29), size=(120, 120)):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile

        buf = BytesIO()
        Image.new("RGB", size, color=color).save(buf, format=fmt)
        content_type = "image/jpeg" if fmt == "JPEG" else f"image/{fmt.lower()}"
        return SimpleUploadedFile(filename, buf.getvalue(), content_type=content_type)

    def _login_manager(self):
        res = self.client.post(
            "/api/admin/login/",
            {"email": "manager@haraworkshop.com", "password": "StrongManagerPass123!"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        return res.data["access"], res.data["refresh"]

    # 1. Authentication & Authorization Tests
    def test_manager_login_success_and_me_endpoint(self):
        access, refresh = self._login_manager()
        self.assertTrue(access)
        self.assertTrue(refresh)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_res = self.client.get("/api/admin/me/")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.data["email"], "manager@haraworkshop.com")
        self.assertEqual(me_res.data["role"], "ADMIN")

    def test_invalid_credentials_rejected(self):
        res = self.client.post(
            "/api/admin/login/",
            {"email": "manager@haraworkshop.com", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(res.status_code, 401)

    def test_customer_cannot_login_or_access_admin_endpoints(self):
        login_res = self.client.post(
            "/api/admin/login/",
            {"email": "customer@example.com", "password": "CustomerPass123!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 403)

        # Even if a customer obtains a token via /api/auth/login/, admin APIs must reject them
        cust_login = self.client.post(
            "/api/auth/login/",
            {"email": "customer@example.com", "password": "CustomerPass123!"},
            format="json",
        )
        cust_access = cust_login.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {cust_access}")

        for method, url in [
            ("get", "/api/admin/overview/"),
            ("get", "/api/admin/products/"),
            ("post", "/api/admin/products/"),
            ("get", f"/api/admin/products/{self.product.id}/"),
            ("patch", f"/api/admin/products/{self.product.id}/"),
            ("delete", f"/api/admin/products/{self.product.id}/"),
        ]:
            resp = getattr(self.client, method)(url, {}, format="json")
            self.assertEqual(resp.status_code, 403, f"Expected 403 for {method.upper()} {url}")

    def test_anonymous_cannot_access_admin_or_mutate_public_products(self):
        self.client.credentials()
        self.assertEqual(self.client.get("/api/admin/products/").status_code, 401)
        self.assertEqual(self.client.post("/api/admin/products/", {}, format="json").status_code, 401)
        self.assertEqual(self.client.delete(f"/api/admin/products/{self.product.id}/").status_code, 401)

        # Public endpoints must also block unauthenticated mutations while keeping GET open
        self.assertEqual(self.client.get("/api/products/").status_code, 200)
        self.assertEqual(self.client.post("/api/products/", {"name": "Hack"}, format="json").status_code, 401)
        self.assertEqual(self.client.delete(f"/api/products/{self.product.id}/").status_code, 401)

    def test_admin_manager_email_restriction(self):
        other_admin = User.objects.create_superuser(
            email="otheradmin@haraworkshop.com",
            password="OtherPass123!",
            first_name="Other",
            last_name="Admin",
        )
        with self.settings(ADMIN_MANAGER_EMAIL="manager@haraworkshop.com"):
            denied = self.client.post(
                "/api/admin/login/",
                {"email": other_admin.email, "password": "OtherPass123!"},
                format="json",
            )
            self.assertEqual(denied.status_code, 403)

            allowed = self.client.post(
                "/api/admin/login/",
                {"email": "manager@haraworkshop.com", "password": "StrongManagerPass123!"},
                format="json",
            )
            self.assertEqual(allowed.status_code, 200)

    def test_manager_logout_blacklists_refresh_token(self):
        access, refresh = self._login_manager()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        logout_res = self.client.post("/api/admin/logout/", {"refresh": refresh}, format="json")
        self.assertEqual(logout_res.status_code, 200)

        refresh_res = self.client.post("/api/admin/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(refresh_res.status_code, 401)

    # 2. Product Management & Overview Tests
    def test_create_edit_availability_and_overview(self):
        access, _ = self._login_manager()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        # Create product
        create_res = self.client.post(
            "/api/admin/products/",
            {
                "name": "Bespoke Wanza Conference Table",
                "service_category": "WOOD_WORKS",
                "category": str(self.cat_wood.id),
                "description": "Hand-crafted 10-seater timber conference table.",
                "material": "Ethiopian Wanza",
                "starting_price": "52000.00",
                "stock_status": "IN_STOCK",
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        new_id = create_res.data["id"]
        self.assertTrue(create_res.data["sku"].startswith("WOD-"))

        # Edit price, category, and availability
        patch_res = self.client.patch(
            f"/api/admin/products/{new_id}/",
            {
                "name": "Steel & Wanza Executive Table",
                "service_category": "HYBRID_METAL_WOOD",
                "category": str(self.cat_metal.id),
                "starting_price": "68000.00",
                "stock_status": "OUT_OF_STOCK",
                "is_active": False,
            },
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["starting_price"], "68000.00")
        self.assertEqual(patch_res.data["service_category"], "HYBRID_METAL_WOOD")
        self.assertFalse(patch_res.data["is_available"])

        # Overview counts
        ov_res = self.client.get("/api/admin/overview/")
        self.assertEqual(ov_res.status_code, 200)
        self.assertEqual(ov_res.data["total_products"], 2)
        self.assertEqual(ov_res.data["available_products"], 1)
        self.assertEqual(ov_res.data["unavailable_products"], 1)

        # Public API reflects unavailable/hidden state (only active product visible)
        self.client.credentials()
        pub_res = self.client.get("/api/products/")
        self.assertEqual(pub_res.status_code, 200)
        pub_ids = [p["id"] for p in pub_res.data["results"]]
        self.assertIn(str(self.product.id), pub_ids)
        self.assertNotIn(new_id, pub_ids)

    # 3. Cloudinary Image Management & Lifecycle Tests
    def test_upload_single_and_multiple_replace_primary_reorder_and_delete(self):
        from unittest.mock import patch
        from apps.products.models import ProductImage

        access, _ = self._login_manager()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        upload_counter = {"n": 0}

        def fake_upload(file_obj, product_identifier=""):
            upload_counter["n"] += 1
            idx = upload_counter["n"]
            return {
                "storage": "cloudinary",
                "url": f"https://res.cloudinary.com/hara-test/image/upload/v1/hara-workshop/products/{product_identifier}/img_{idx}.jpg",
                "public_id": f"hara-workshop/products/{product_identifier}/img_{idx}",
            }

        with patch("apps.products.admin_views.upload_product_image", side_effect=fake_upload) as mock_up, \
             patch("apps.products.admin_views.delete_cloudinary_asset", return_value=True) as mock_del:

            # A. Upload single image
            res_single = self.client.post(
                f"/api/admin/products/{self.product.id}/images/",
                {"images": [self._make_image_file("front.jpg")]},
                format="multipart",
            )
            self.assertEqual(res_single.status_code, 201)
            self.assertEqual(len(res_single.data["images"]), 1)
            img1 = res_single.data["images"][0]
            self.assertTrue(img1["is_primary"])
            self.assertEqual(img1["order"], 0)
            self.assertIn("res.cloudinary.com", img1["image"])
            self.assertEqual(img1["cloudinary_public_id"], "hara-workshop/products/CHR-001/img_1")

            # B. Upload multiple images
            res_multi = self.client.post(
                f"/api/admin/products/{self.product.id}/images/",
                {
                    "images": [
                        self._make_image_file("side.png", fmt="PNG"),
                        self._make_image_file("detail.webp", fmt="WEBP"),
                    ]
                },
                format="multipart",
            )
            self.assertEqual(res_multi.status_code, 201)
            self.assertEqual(len(res_multi.data["images"]), 3)
            img1_id, img2_id, img3_id = [i["id"] for i in res_multi.data["images"]]
            self.assertEqual([i["order"] for i in res_multi.data["images"]], [0, 1, 2])
            self.assertEqual(mock_up.call_count, 3)

            # C. Change primary image to img2
            res_primary = self.client.patch(
                f"/api/admin/images/{img2_id}/",
                {"is_primary": True},
                format="json",
            )
            self.assertEqual(res_primary.status_code, 200)
            self.product.refresh_from_db()
            self.assertEqual(
                self.product.primary_image_url,
                "https://res.cloudinary.com/hara-test/image/upload/v1/hara-workshop/products/CHR-001/img_2.jpg",
            )

            # D. Reorder images: [img3, img1, img2]
            res_reorder = self.client.post(
                f"/api/admin/products/{self.product.id}/images/reorder/",
                {"image_ids": [img3_id, img1_id, img2_id]},
                format="json",
            )
            self.assertEqual(res_reorder.status_code, 200)
            self.assertEqual([i["id"] for i in res_reorder.data["images"]], [img3_id, img1_id, img2_id])
            self.assertEqual([i["order"] for i in res_reorder.data["images"]], [0, 1, 2])

            # E. Replace img1 with a new file (must delete old img_1 from Cloudinary on commit)
            with self.captureOnCommitCallbacks(execute=True):
                res_replace = self.client.patch(
                    f"/api/admin/images/{img1_id}/",
                    {"image": self._make_image_file("replacement.jpg")},
                    format="multipart",
                )
            self.assertEqual(res_replace.status_code, 200)
            self.assertIn("img_4.jpg", res_replace.data["image"]["image"])
            mock_del.assert_any_call("hara-workshop/products/CHR-001/img_1")

            # F. Delete primary image img2 (must delete img_2 from Cloudinary, resequence remaining, and promote first remaining!)
            mock_del.reset_mock()
            with self.captureOnCommitCallbacks(execute=True):
                res_del = self.client.delete(f"/api/admin/images/{img2_id}/")
            self.assertEqual(res_del.status_code, 200)
            self.assertEqual(res_del.data["remaining_count"], 2)
            mock_del.assert_called_once_with("hara-workshop/products/CHR-001/img_2")
            self.assertEqual([i["order"] for i in res_del.data["images"]], [0, 1])
            self.assertTrue(res_del.data["images"][0]["is_primary"])

            # G. Verify public API returns updated Cloudinary image URLs immediately
            pub_detail = self.client.get(f"/api/products/{self.product.sku}/")
            self.assertEqual(pub_detail.status_code, 200)
            self.assertEqual(len(pub_detail.data["images"]), 2)
            self.assertTrue(pub_detail.data["primary_image"].startswith("https://res.cloudinary.com/"))

            # H. Delete entire product -> deletes remaining Cloudinary assets and preserves existing Quotes
            from apps.quotations.models import Quote
            quote = Quote.objects.create(
                customer_name="Tesfaye",
                customer_phone="+251911223344",
                customer_email="tesfaye@example.com",
                product=self.product,
                product_name=self.product.name,
                product_code=self.product.sku,
                project_title="Dining Chairs",
                service_type="Wood Works",
                description="Need 6 oak chairs",
            )
            mock_del.reset_mock()
            with self.captureOnCommitCallbacks(execute=True):
                del_prod = self.client.delete(f"/api/admin/products/{self.product.id}/")
            self.assertEqual(del_prod.status_code, 200)
            self.assertEqual(ProductImage.objects.filter(product_id=self.product.id).count(), 0)
            self.assertEqual(mock_del.call_count, 2)
            quote.refresh_from_db()
            self.assertIsNone(quote.product)
            self.assertEqual(quote.product_name, "Solid Oak Dining Chair")

    def test_invalid_image_file_rejected(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        access, _ = self._login_manager()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

        bad_file = SimpleUploadedFile("malicious.exe", b"MZ-not-an-image", content_type="application/octet-stream")
        res1 = self.client.post(
            f"/api/admin/products/{self.product.id}/images/",
            {"images": [bad_file]},
            format="multipart",
        )
        self.assertEqual(res1.status_code, 400)

        fake_jpg = SimpleUploadedFile("fake.jpg", b"not real jpeg bytes", content_type="image/jpeg")
        res2 = self.client.post(
            f"/api/admin/products/{self.product.id}/images/",
            {"images": [fake_jpg]},
            format="multipart",
        )
        self.assertEqual(res2.status_code, 400)
        self.assertEqual(self.product.images.count(), 0)

    def test_seed_official_catalog_preserves_manager_edits_and_cloudinary_images(self):
        from datetime import timedelta
        from django.core.management import call_command
        from apps.products.models import ProductImage

        Product.objects.filter(pk=self.product.pk).update(
            name="Manager Custom Oak Chair",
            starting_price=Decimal("9900.00"),
            updated_at=timezone.now() + timedelta(minutes=10),
        )
        ProductImage.objects.create(
            product=self.product,
            image_url="https://res.cloudinary.com/hara-test/image/upload/v1/custom_oak.jpg",
            cloudinary_public_id="hara-workshop/products/CHR-001/custom_oak",
            is_primary=True,
            order=0,
        )

        # Also create a manager-added product with custom SKU
        custom_prod = Product.objects.create(
            name="Manager Custom Pergola",
            sku="MGR-CUSTOM-01",
            category=self.cat_metal,
            service_category=ServiceCategoryChoice.METAL_WORKS,
            material="Steel",
            description="Added via dashboard",
            starting_price=Decimal("75000.00"),
            is_active=True,
        )

        call_command("seed_official_catalog")

        self.product.refresh_from_db()
        custom_prod.refresh_from_db()
        self.assertEqual(self.product.name, "Manager Custom Oak Chair")
        self.assertEqual(self.product.starting_price, Decimal("9900.00"))
        self.assertEqual(
            self.product.primary_image_url,
            "https://res.cloudinary.com/hara-test/image/upload/v1/custom_oak.jpg",
        )
        self.assertTrue(custom_prod.is_active)

