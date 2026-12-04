import secrets
import string
import unittest
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from .models import User, UserRole


def _make_test_password():
    return (
        secrets.choice(string.ascii_uppercase)
        + secrets.choice(string.ascii_lowercase)
        + secrets.choice(string.digits)
        + chr(33)
        + secrets.token_urlsafe(12)
    )


def _make_test_setup_token():
    return secrets.token_urlsafe(32)


class AccountsAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.customer_password = _make_test_password()
        self.registration_password = _make_test_password()
        self.user = User.objects.create_user(
            email='testcustomer@example.com',
            password=self.customer_password,
            first_name='Dawit',
            last_name='Tadesse',
            role=UserRole.CUSTOMER
        )

    def test_customer_registration(self):
        url = reverse('auth-register')
        data = {
            'email': 'newcustomer@example.com',
            'password': self.registration_password,
            'first_name': 'Solomon',
            'last_name': 'Girma',
            'phone_number': '+251911998877',
            'city': 'Addis Ababa',
            'address': 'Bole Atlas'
        }
        res = self.client.post(url, data, format='json')
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn('tokens', res.data)
        self.assertEqual(res.data['user']['email'], 'newcustomer@example.com')
        self.assertTrue(User.objects.filter(email='newcustomer@example.com').exists())

    def test_jwt_login(self):
        url = reverse('auth-login')
        data = {
            'email': 'testcustomer@example.com',
            'password': self.customer_password
        }
        res = self.client.post(url, data, format='json')
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertIn('access', res.data)
        self.assertIn('refresh', res.data)
        self.assertEqual(res.data['user']['role'], 'CUSTOMER')

    def test_token_refresh(self):
        login_res = self.client.post(reverse('auth-login'), {
            'email': 'testcustomer@example.com',
            'password': self.customer_password
        }, format='json')
        refresh_token = login_res.data['refresh']

        refresh_res = self.client.post(reverse('auth-refresh'), {'refresh': refresh_token}, format='json')
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn('access', refresh_res.data)


class ManagerInitializationTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        self.client = APIClient()
        self.url = "/api/admin/initialize/"
        self.admin_login_url = "/api/admin/login/"
        self.admin_refresh_url = "/api/admin/refresh/"
        self.admin_me_url = "/api/admin/me/"
        self.admin_overview_url = "/api/admin/overview/"
        self.auth_login_url = "/api/auth/login/"
        self.auth_refresh_url = "/api/auth/refresh/"
        self.setup_token = _make_test_setup_token()
        self.rotated_setup_token = _make_test_setup_token()
        self.short_setup_token = secrets.token_urlsafe(12)
        self.manager_email = "samuel.manager@haraworkshop.com"
        self.manager_password = _make_test_password()
        self.demo_password = _make_test_password()
        self.customer_password = _make_test_password()
        self.existing_manager_password = _make_test_password()

    def tearDown(self):
        from django.core.cache import cache

        cache.clear()
        super().tearDown()

    def test_singleton_state_preseeded_and_db_constrained(self):
        from django.db import IntegrityError, connection
        from apps.accounts.models import ManagerInitializationState

        state = ManagerInitializationState.objects.get(pk=1)
        self.assertFalse(state.is_initialized)

        with self.assertRaises(IntegrityError):
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO accounts_managerinitializationstate "
                    "(id, is_initialized, initialized_by_email, created_at, updated_at) "
                    "VALUES (2, 0, '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )

    def test_requires_configured_and_strong_setup_token(self):
        from django.test import override_settings

        for bad_token in ("", self.short_setup_token):
            with override_settings(MANAGER_SETUP_TOKEN=bad_token, ADMIN_MANAGER_EMAIL=""):
                resp = self.client.post(
                    self.url,
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": bad_token or self.setup_token,
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, 503)

    def test_rejects_non_post_methods(self):
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token):
            for method in ("get", "put", "patch", "delete"):
                resp = getattr(self.client, method)(self.url)
                self.assertEqual(resp.status_code, 405, f"Expected 405 for {method.upper()}")

    def test_rejects_any_query_params_case_insensitively(self):
        from django.core.cache import cache
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            for param in ("setup_token", "SETUP_TOKEN", "Password", "email", "extra"):
                cache.clear()
                resp = self.client.post(
                    f"{self.url}?{param}=leaked",
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, 400)

    def test_rejects_malformed_json_and_non_string_fields(self):
        from django.core.cache import cache
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            resp_syntax = self.client.post(
                self.url,
                data="{malformed json",
                content_type="application/json",
            )
            self.assertEqual(resp_syntax.status_code, 400)

            cache.clear()
            resp_array = self.client.post(
                self.url,
                data='["not", "an", "object"]',
                content_type="application/json",
            )
            self.assertEqual(resp_array.status_code, 400)

            invalid_payloads = [
                {"email": ["a@b.com"], "password": self.manager_password, "setup_token": self.setup_token},
                {"email": self.manager_email, "password": 12345678, "setup_token": self.setup_token},
                {"email": self.manager_email, "password": self.manager_password, "setup_token": 12345},
                {"email": self.manager_email, "password": self.manager_password, "setup_token": self.setup_token, "first_name": {"bad": 1}},
                {"email": self.manager_email, "password": "a" * 129, "setup_token": self.setup_token},
            ]
            for payload in invalid_payloads:
                cache.clear()
                resp = self.client.post(self.url, payload, format="json")
                self.assertEqual(resp.status_code, 400)

    def test_rejects_missing_fields_and_invalid_email(self):
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            for payload in (
                {"password": self.manager_password, "setup_token": self.setup_token},
                {"email": "", "password": self.manager_password, "setup_token": self.setup_token},
                {"email": self.manager_email, "setup_token": self.setup_token},
                {"email": "not-an-email", "password": self.manager_password, "setup_token": self.setup_token},
            ):
                resp = self.client.post(self.url, payload, format="json")
                self.assertEqual(resp.status_code, 400)

    def test_rejects_invalid_or_missing_setup_token(self):
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            resp_missing = self.client.post(
                self.url,
                {"email": self.manager_email, "password": self.manager_password},
                format="json",
            )
            self.assertEqual(resp_missing.status_code, 403)

            resp_wrong = self.client.post(
                self.url,
                {
                    "email": self.manager_email,
                    "password": self.manager_password,
                    "setup_token": self.rotated_setup_token,
                },
                format="json",
            )
            self.assertEqual(resp_wrong.status_code, 403)
            self.assertFalse(User.objects.filter(email=self.manager_email).exists())

    def test_rejects_weak_password_via_django_validators(self):
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            resp = self.client.post(
                self.url,
                {
                    "email": self.manager_email,
                    "password": "password",
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, 400)
            self.assertFalse(User.objects.filter(email=self.manager_email).exists())

    def test_rate_limiting_blocks_excessive_attempts(self):
        from django.test import override_settings

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            statuses = []
            for _ in range(6):
                resp = self.client.post(
                    self.url,
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": self.rotated_setup_token,
                    },
                    format="json",
                )
                statuses.append(resp.status_code)
            self.assertEqual(statuses[:5], [403, 403, 403, 403, 403])
            self.assertEqual(statuses[5], 429)

    def test_successful_initialization_empty_db_permanent_lock_and_no_secret_leak(self):
        from django.test import override_settings
        from apps.accounts.models import ManagerInitializationState
        from apps.core.models import AuditLog

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            with self.assertLogs("apps.accounts.views", level="INFO") as captured_logs:
                resp = self.client.post(
                    self.url,
                    {
                        "email": "  Samuel.Manager@HaraWorkshop.com ",
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                        "first_name": "Samuel",
                        "last_name": "A",
                    },
                    format="json",
                    REMOTE_ADDR="198.51.100.42",
                )
            self.assertEqual(resp.status_code, 201)
            self.assertFalse(resp.data["demo_admin_deactivated"])
            self.assertEqual(resp.data["user"]["email"], self.manager_email)

            body_text = resp.content.decode("utf-8")
            logs_text = "\n".join(captured_logs.output)
            for secret in (self.manager_password, self.setup_token):
                self.assertNotIn(secret, body_text)
                self.assertNotIn(secret, logs_text)

            manager = User.objects.get(email=self.manager_email)
            self.assertEqual(manager.role, UserRole.ADMIN)
            self.assertTrue(manager.is_staff)
            self.assertTrue(manager.is_superuser)
            self.assertTrue(manager.is_active)
            self.assertNotEqual(manager.password, self.manager_password)
            self.assertTrue(manager.check_password(self.manager_password))

            state = ManagerInitializationState.objects.get(pk=1)
            self.assertTrue(state.is_initialized)
            self.assertIsNotNone(state.initialized_at)
            self.assertEqual(state.initialized_by_email, self.manager_email)

            audit = AuditLog.objects.filter(resource="ManagerInitialization").latest("created_at")
            self.assertEqual(audit.ip_address, "198.51.100.42")
            audit_str = str(audit.metadata)
            self.assertNotIn(self.manager_password, audit_str)
            self.assertNotIn(self.setup_token, audit_str)

            # New manager authenticates cleanly via both /api/admin/login/ and /api/auth/login/
            admin_login_resp = self.client.post(
                self.admin_login_url,
                {"email": self.manager_email, "password": self.manager_password},
                format="json",
            )
            self.assertEqual(admin_login_resp.status_code, 200)
            self.assertIn("access", admin_login_resp.data)

            login_resp = self.client.post(
                self.auth_login_url,
                {"email": self.manager_email, "password": self.manager_password},
                format="json",
            )
            self.assertEqual(login_resp.status_code, 200)
            self.assertIn("access", login_resp.data)
            refresh_resp = self.client.post(
                self.auth_refresh_url,
                {"refresh": login_resp.data["refresh"]},
                format="json",
            )
            self.assertEqual(refresh_resp.status_code, 200)

            with override_settings(MANAGER_SETUP_TOKEN=self.rotated_setup_token):
                repeat_resp = self.client.post(
                    self.url,
                    {
                        "email": "second.manager@haraworkshop.com",
                        "password": self.manager_password,
                        "setup_token": self.rotated_setup_token,
                    },
                    format="json",
                )
                self.assertEqual(repeat_resp.status_code, 403)
                self.assertFalse(User.objects.filter(email="second.manager@haraworkshop.com").exists())

    def test_audit_log_failure_savepoint_does_not_abort_initialization(self):
        from unittest.mock import patch
        from django.db import DatabaseError
        from django.test import override_settings
        from apps.accounts.models import ManagerInitializationState

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            with patch(
                "apps.accounts.views.AuditLog.objects.create",
                side_effect=DatabaseError("simulated audit failure"),
            ):
                resp = self.client.post(
                    self.url,
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                    },
                    format="json",
                )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(User.objects.filter(email=self.manager_email).exists())
        self.assertTrue(ManagerInitializationState.objects.get(pk=1).is_initialized)

    def test_deactivates_demo_admin_revokes_tokens_and_blocks_seed_reactivation(self):
        from django.contrib.auth import authenticate
        from django.core.management import call_command
        from django.test import override_settings
        from rest_framework_simplejwt.tokens import RefreshToken
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
        from apps.accounts.models import ManagerInitializationState

        demo_admin = User.objects.create_superuser(
            email="admin@haraworkshop.com",
            password=self.demo_password,
            first_name="Demo",
            last_name="Admin",
        )
        self.assertIsNone(
            authenticate(username="admin@haraworkshop.com", password=self.demo_password)
        )
        self.assertEqual(
            self.client.post(
                self.admin_login_url,
                {"email": "admin@haraworkshop.com", "password": self.demo_password},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.auth_login_url,
                {"email": "admin@haraworkshop.com", "password": self.demo_password},
                format="json",
            ).status_code,
            403,
        )

        legacy_refresh = RefreshToken.for_user(demo_admin)
        demo_refresh = str(legacy_refresh)

        self.assertEqual(
            self.client.post(self.admin_refresh_url, {"refresh": demo_refresh}, format="json").status_code,
            403,
        )
        self.assertEqual(
            self.client.post(self.auth_refresh_url, {"refresh": demo_refresh}, format="json").status_code,
            403,
        )

        with override_settings(
            MANAGER_SETUP_TOKEN=self.setup_token,
            ADMIN_MANAGER_EMAIL=self.manager_email,
        ):
            mismatch_resp = self.client.post(
                self.url,
                {
                    "email": "other@haraworkshop.com",
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(mismatch_resp.status_code, 400)

            resp = self.client.post(
                self.url,
                {
                    "email": self.manager_email,
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(resp.status_code, 201)
            self.assertTrue(resp.data["demo_admin_deactivated"])

            demo_admin.refresh_from_db()
            self.assertFalse(demo_admin.is_active)
            self.assertFalse(demo_admin.is_staff)
            self.assertFalse(demo_admin.is_superuser)
            self.assertEqual(demo_admin.role, UserRole.CUSTOMER)
            self.assertFalse(demo_admin.has_usable_password())

            demo_tokens = OutstandingToken.objects.filter(user=demo_admin)
            self.assertTrue(demo_tokens.exists())
            for tok in demo_tokens:
                self.assertTrue(BlacklistedToken.objects.filter(token=tok).exists())

            self.assertIn(
                self.client.post(self.admin_refresh_url, {"refresh": demo_refresh}, format="json").status_code,
                (401, 403),
            )
            self.assertIn(
                self.client.post(self.auth_refresh_url, {"refresh": demo_refresh}, format="json").status_code,
                (401, 403),
            )

            call_command("seed_data")
            demo_admin.refresh_from_db()
            self.assertFalse(demo_admin.is_active)
            self.assertFalse(demo_admin.has_usable_password())
            self.assertTrue(ManagerInitializationState.objects.get(pk=1).is_initialized)
            self.assertEqual(User.objects.filter(role=UserRole.ADMIN).count(), 1)
            self.assertEqual(User.objects.filter(role=UserRole.ADMIN, is_active=True).count(), 1)

    def test_demo_admin_blocked_across_all_auth_paths_while_customer_and_new_manager_work(self):
        from django.contrib.auth import authenticate
        from django.test import override_settings
        from rest_framework.test import APIRequestFactory
        from apps.accounts.permissions import IsAdmin, IsOwnerOrAdmin
        from apps.products.admin_views import IsManagerAdmin

        demo_admin = User.objects.create_superuser(
            email="ADMIN@HaraWorkshop.com",
            password=self.demo_password,
        )
        customer = User.objects.create_user(
            email="normal.customer@haraworkshop.com",
            password=self.customer_password,
        )

        self.assertIsNone(authenticate(username="admin@haraworkshop.com", password=self.demo_password))
        self.assertEqual(
            self.client.post(
                self.admin_login_url,
                {"email": "admin@haraworkshop.com", "password": self.demo_password},
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.auth_login_url,
                {"email": "admin@haraworkshop.com", "password": self.demo_password},
                format="json",
            ).status_code,
            403,
        )

        req = APIRequestFactory().get("/")
        req.user = demo_admin
        self.assertFalse(IsAdmin().has_permission(req, None))
        self.assertFalse(IsOwnerOrAdmin().has_permission(req, None))
        self.assertFalse(IsOwnerOrAdmin().has_object_permission(req, None, customer))
        self.assertFalse(IsManagerAdmin().has_permission(req, None))

        self.client.force_authenticate(user=demo_admin)
        self.assertEqual(self.client.get("/api/customers/").status_code, 403)
        self.client.force_authenticate(user=None)

        cust_login = self.client.post(
            self.auth_login_url,
            {"email": "normal.customer@haraworkshop.com", "password": self.customer_password},
            format="json",
        )
        self.assertEqual(cust_login.status_code, 200)
        cust_refresh = self.client.post(
            self.auth_refresh_url,
            {"refresh": cust_login.data["refresh"]},
            format="json",
        )
        self.assertEqual(cust_refresh.status_code, 200)

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=self.manager_email):
            init_resp = self.client.post(
                self.url,
                {
                    "email": self.manager_email,
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(init_resp.status_code, 201)

            mgr_admin_login = self.client.post(
                self.admin_login_url,
                {"email": self.manager_email, "password": self.manager_password},
                format="json",
            )
            self.assertEqual(mgr_admin_login.status_code, 200)
            mgr_admin_refresh = self.client.post(
                self.admin_refresh_url,
                {"refresh": mgr_admin_login.data["refresh"]},
                format="json",
            )
            self.assertEqual(mgr_admin_refresh.status_code, 200)

            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {mgr_admin_refresh.data['access']}")
            self.assertEqual(self.client.get(self.admin_me_url).status_code, 200)
            self.assertEqual(self.client.get(self.admin_overview_url).status_code, 200)
            self.client.credentials()

            mgr_login = self.client.post(
                self.auth_login_url,
                {"email": self.manager_email, "password": self.manager_password},
                format="json",
            )
            self.assertEqual(mgr_login.status_code, 200)
            mgr_refresh = self.client.post(
                self.auth_refresh_url,
                {"refresh": mgr_login.data["refresh"]},
                format="json",
            )
            self.assertEqual(mgr_refresh.status_code, 200)

            manager_user = User.objects.get(email=self.manager_email)
            req.user = manager_user
            self.assertTrue(IsAdmin().has_permission(req, None))
            self.assertTrue(IsOwnerOrAdmin().has_permission(req, None))
            self.assertTrue(IsManagerAdmin().has_permission(req, None))
            self.client.force_authenticate(user=manager_user)
            self.assertEqual(self.client.get("/api/customers/").status_code, 200)
            self.client.force_authenticate(user=None)

    def test_lock_and_integrity_error_handlers_return_controlled_responses(self):
        from unittest.mock import patch
        from django.db import IntegrityError, OperationalError
        from django.test import override_settings
        from apps.accounts.models import ManagerInitializationState

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            with patch(
                "apps.accounts.views.User.objects.create_superuser",
                side_effect=OperationalError("sensitive-lock-detail-should-not-leak"),
            ):
                resp_lock = self.client.post(
                    self.url,
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                    },
                    format="json",
                )
            self.assertEqual(resp_lock.status_code, 409)
            self.assertNotIn("sensitive-lock-detail", resp_lock.content.decode("utf-8"))

            ManagerInitializationState.objects.filter(pk=1).update(is_initialized=True)
            with patch(
                "apps.accounts.views.ManagerInitializationState.objects.select_for_update",
                side_effect=IntegrityError("duplicate key value secret-sql-detail"),
            ):
                resp_dup = self.client.post(
                    self.url,
                    {
                        "email": self.manager_email,
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                    },
                    format="json",
                )
            self.assertEqual(resp_dup.status_code, 403)
            self.assertNotIn("secret-sql-detail", resp_dup.content.decode("utf-8"))

    def test_rejects_when_real_manager_exists_or_reuses_existing_user_email(self):
        from django.test import override_settings

        existing_manager = User.objects.create_superuser(
            email="existing.mgr@haraworkshop.com",
            password=self.existing_manager_password,
        )
        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            resp_conflict = self.client.post(
                self.url,
                {
                    "email": self.manager_email,
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(resp_conflict.status_code, 409)
            existing_manager.refresh_from_db()
            self.assertTrue(existing_manager.check_password(self.existing_manager_password))

        existing_manager.delete()
        customer = User.objects.create_user(
            email="customer@haraworkshop.com",
            password=self.customer_password,
        )
        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            resp_existing_email = self.client.post(
                self.url,
                {
                    "email": "customer@haraworkshop.com",
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(resp_existing_email.status_code, 409)
            customer.refresh_from_db()
            self.assertTrue(customer.check_password(self.customer_password))
            self.assertFalse(customer.is_staff)
            self.assertFalse(customer.is_superuser)

            resp_demo_email = self.client.post(
                self.url,
                {
                    "email": "admin@haraworkshop.com",
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(resp_demo_email.status_code, 409)

    def test_cli_setup_manager_enforces_locking_and_blocks_http_init(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        from django.test import override_settings
        from apps.accounts.models import ManagerInitializationState

        demo_admin = User.objects.create_superuser(
            email="admin@haraworkshop.com",
            password=self.demo_password,
        )

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            call_command(
                "setup_manager",
                email=self.manager_email,
                password=self.manager_password,
                first_name="Samuel",
                last_name="A",
            )

            self.assertTrue(ManagerInitializationState.objects.get(pk=1).is_initialized)
            demo_admin.refresh_from_db()
            self.assertFalse(demo_admin.is_active)
            self.assertEqual(demo_admin.role, UserRole.CUSTOMER)

            with self.assertRaises(CommandError):
                call_command(
                    "setup_manager",
                    email="another@haraworkshop.com",
                    password=self.manager_password,
                )

            http_resp = self.client.post(
                self.url,
                {
                    "email": "another@haraworkshop.com",
                    "password": self.manager_password,
                    "setup_token": self.setup_token,
                },
                format="json",
            )
            self.assertEqual(http_resp.status_code, 403)


class ManagerInitializationConcurrencyTests(TransactionTestCase):
    def setUp(self):
        from django.core.cache import cache
        from apps.accounts.models import ManagerInitializationState

        cache.clear()
        ManagerInitializationState.objects.get_or_create(pk=1, defaults={"is_initialized": False})
        self.url = "/api/admin/initialize/"
        self.setup_token = _make_test_setup_token()
        self.manager_password = _make_test_password()

    def tearDown(self):
        from django.core.cache import cache
        from apps.accounts.models import ManagerInitializationState

        cache.clear()
        ManagerInitializationState.objects.update_or_create(
            pk=1,
            defaults={
                "is_initialized": False,
                "initialized_at": None,
                "initialized_by_email": "",
            },
        )
        super().tearDown()

    def _run_concurrent_requests(self):
        from concurrent.futures import ThreadPoolExecutor
        import threading
        from django.db import connections
        from django.test import override_settings

        barrier = threading.Barrier(2)

        def attempt_initialize(idx: int):
            client = APIClient()
            try:
                barrier.wait(timeout=5)
                resp = client.post(
                    self.url,
                    {
                        "email": f"concurrent.mgr{idx}@haraworkshop.com",
                        "password": self.manager_password,
                        "setup_token": self.setup_token,
                    },
                    format="json",
                )
                return resp.status_code
            finally:
                connections.close_all()

        with override_settings(MANAGER_SETUP_TOKEN=self.setup_token, ADMIN_MANAGER_EMAIL=""):
            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(attempt_initialize, (1, 2)))

    def test_concurrent_initialization_allows_only_one_manager_and_no_500(self):
        from apps.accounts.models import ManagerInitializationState

        results = self._run_concurrent_requests()
        self.assertEqual(results.count(201), 1, f"Expected exactly one 201 response, got: {results}")
        losing_statuses = [code for code in results if code != 201]
        self.assertTrue(
            all(code in (403, 409) for code in losing_statuses),
            f"Expected controlled 403/409 for losing request, got: {results}",
        )
        self.assertEqual(User.objects.filter(role=UserRole.ADMIN).count(), 1)
        self.assertTrue(ManagerInitializationState.objects.get(pk=1).is_initialized)

    @unittest.skipUnless(
        connection.vendor == "postgresql",
        "PostgreSQL row-level SELECT FOR UPDATE concurrency test requires a PostgreSQL database",
    )
    def test_postgresql_row_lock_concurrent_initialization(self):
        from apps.accounts.models import ManagerInitializationState

        results = self._run_concurrent_requests()
        self.assertEqual(sorted(results), [201, 403])
        self.assertEqual(User.objects.filter(role=UserRole.ADMIN).count(), 1)
        self.assertTrue(ManagerInitializationState.objects.get(pk=1).is_initialized)
