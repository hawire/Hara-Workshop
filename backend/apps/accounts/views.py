import logging
import secrets
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email, validate_ipv46_address
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Q
from rest_framework import generics, status, views, permissions, viewsets
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.core.models import AuditLog
from .models import CustomerProfile, EmployeeProfile, ManagerInitializationState, User, UserRole
from .serializers import (
    UserSerializer, RegisterSerializer, CustomTokenObtainPairSerializer,
    ChangePasswordSerializer, UserAdminCreateUpdateSerializer,
    CustomerProfileSerializer, EmployeeProfileSerializer
)
from .permissions import IsSuperAdmin, IsManagerOrAdmin, IsStaffUser
from .utils import (
    deactivate_demo_admin_and_revoke_tokens,
    is_demo_admin_blocked,
    lock_manager_initialization_state,
    normalize_email_address,
    normalize_phone_number,
)

logger = logging.getLogger(__name__)

MIN_MANAGER_SETUP_TOKEN_LENGTH = 32
MAX_PASSWORD_LENGTH = 128


def _get_client_ip(request) -> str | None:
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    candidates = []
    if xff and isinstance(xff, str):
        candidates.append(xff.split(',')[0].strip())
    remote = request.META.get('REMOTE_ADDR')
    if remote and isinstance(remote, str):
        candidates.append(remote.strip())
    for candidate in candidates:
        if not candidate:
            continue
        try:
            validate_ipv46_address(candidate)
            return candidate
        except DjangoValidationError:
            continue
    return None


class AdminInitializeManagerView(views.APIView):
    """
    POST /api/admin/initialize/
    Temporary, single-use endpoint to initialize the production Workshop Manager account
    on hosts without interactive shell access (e.g. Render free tier).

    Security guarantees:
    - POST-only; rejects all URL query parameters so credentials/tokens never hit URL logs.
    - Scoped rate limiting (manager_initialize) to resist brute-force attempts.
    - Protected by constant-time comparison against a strong (>= 32 char) MANAGER_SETUP_TOKEN.
    - Permanently locked in PostgreSQL (ManagerInitializationState.is_initialized) after setup.
    - Rejects creation if any non-demo manager/admin account already exists.
    - Cannot create additional managers or reset existing user passwords.
    - Deactivates the seeded demo admin@haraworkshop.com account, strips its admin role,
      and blacklists any outstanding JWT refresh tokens upon initialization.
    """
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'manager_initialize'

    def post(self, request):
        if request.query_params:
            return Response(
                {'detail': 'Query parameters are not permitted on this endpoint. Send required fields in the POST JSON body.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(request.data, dict):
            return Response(
                {'detail': 'Request body must be a JSON object.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        raw_token = request.data.get('setup_token')
        raw_email = request.data.get('email')
        raw_password = request.data.get('password')
        raw_first_name = request.data.get('first_name')
        raw_last_name = request.data.get('last_name')

        if raw_token is not None and not isinstance(raw_token, str):
            return Response(
                {'detail': 'Field setup_token must be a string.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(raw_email, str) or not isinstance(raw_password, str):
            return Response(
                {'detail': 'Manager email and password are required and must be strings.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if raw_first_name is not None and not isinstance(raw_first_name, str):
            return Response(
                {'detail': 'Field first_name must be a string.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if raw_last_name is not None and not isinstance(raw_last_name, str):
            return Response(
                {'detail': 'Field last_name must be a string.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        provided_token = (raw_token or '').strip()
        email_input = raw_email.strip()
        password = raw_password
        first_name = (raw_first_name or '').strip() or 'Workshop'
        last_name = (raw_last_name or '').strip() or 'Manager'

        if not email_input or not password:
            return Response(
                {'detail': 'Manager email and password are required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(email_input) > 254:
            return Response(
                {'detail': 'Email address must not exceed 254 characters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(password) > MAX_PASSWORD_LENGTH:
            return Response(
                {'detail': f'Password must not exceed {MAX_PASSWORD_LENGTH} characters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if len(first_name) > 150 or len(last_name) > 150:
            return Response(
                {'detail': 'First name and last name must not exceed 150 characters.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                state, _ = ManagerInitializationState.objects.select_for_update().get_or_create(pk=1)
                if state.is_initialized:
                    return Response(
                        {'detail': 'Manager initialization has already been completed and is permanently disabled.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                expected_token = (getattr(settings, 'MANAGER_SETUP_TOKEN', '') or '').strip()
                if not expected_token or len(expected_token) < MIN_MANAGER_SETUP_TOKEN_LENGTH:
                    return Response(
                        {
                            'detail': (
                                'Manager initialization is disabled: MANAGER_SETUP_TOKEN must be '
                                f'configured with at least {MIN_MANAGER_SETUP_TOKEN_LENGTH} characters.'
                            )
                        },
                        status=status.HTTP_503_SERVICE_UNAVAILABLE,
                    )

                if not provided_token or not secrets.compare_digest(provided_token, expected_token):
                    return Response(
                        {'detail': 'Invalid setup token.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                existing_real_managers = User.objects.filter(
                    Q(role=UserRole.ADMIN) | Q(is_superuser=True) | Q(is_staff=True)
                ).exclude(email__iexact='admin@haraworkshop.com')
                if existing_real_managers.exists():
                    return Response(
                        {'detail': 'A manager account already exists. Initialization cannot create additional managers or reset existing passwords.'},
                        status=status.HTTP_409_CONFLICT,
                    )

                try:
                    validate_email(email_input)
                except DjangoValidationError:
                    return Response(
                        {'detail': 'Please provide a valid email address.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                email = normalize_email_address(email_input)

                if email == 'admin@haraworkshop.com' or User.objects.filter(email__iexact=email).exists():
                    return Response(
                        {'detail': 'An account with this email already exists. Use a unique manager email; existing passwords cannot be reset here.'},
                        status=status.HTTP_409_CONFLICT,
                    )

                restricted_email = (getattr(settings, 'ADMIN_MANAGER_EMAIL', '') or '').strip().lower()
                if restricted_email and email != restricted_email:
                    return Response(
                        {'detail': 'Email does not match the configured ADMIN_MANAGER_EMAIL restriction.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                candidate_user = User(email=email, first_name=first_name, last_name=last_name)
                try:
                    validate_password(password, user=candidate_user)
                except DjangoValidationError as exc:
                    return Response(
                        {'detail': ' '.join(exc.messages), 'errors': list(exc.messages)},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                manager = User.objects.create_superuser(
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                )

                demo_deactivated, revoked_demo_tokens = deactivate_demo_admin_and_revoke_tokens()
                lock_manager_initialization_state(manager.email, state=state)

                try:
                    with transaction.atomic():
                        AuditLog.objects.create(
                            user=manager,
                            action='CREATE',
                            resource='ManagerInitialization',
                            resource_id=str(manager.id),
                            ip_address=_get_client_ip(request),
                            metadata={
                                'email': manager.email,
                                'demo_admin_deactivated': demo_deactivated,
                                'revoked_demo_tokens': revoked_demo_tokens,
                            },
                        )
                except Exception as exc:
                    logger.warning('[MANAGER INIT] Failed to write AuditLog (non-fatal): %s', exc.__class__.__name__)

                logger.info('[MANAGER INIT] Initial workshop manager account initialized: %s', manager.email)
        except (IntegrityError, OperationalError) as exc:
            logger.warning('[MANAGER INIT] Concurrent initialization contention (%s)', exc.__class__.__name__)
            try:
                if ManagerInitializationState.objects.filter(pk=1, is_initialized=True).exists():
                    return Response(
                        {'detail': 'Manager initialization has already been completed and is permanently disabled.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                if User.objects.filter(
                    Q(role=UserRole.ADMIN) | Q(is_superuser=True) | Q(is_staff=True)
                ).exclude(email__iexact='admin@haraworkshop.com').exists():
                    return Response(
                        {'detail': 'A manager account already exists. Initialization cannot create additional managers or reset existing passwords.'},
                        status=status.HTTP_409_CONFLICT,
                    )
            except OperationalError:
                pass
            return Response(
                {'detail': 'Manager initialization is already in progress. Please verify setup status rather than repeating initialization.'},
                status=status.HTTP_409_CONFLICT,
            )
        except Exception as exc:
            logger.error('[MANAGER INIT] Unexpected initialization error: %s', exc.__class__.__name__)
            return Response(
                {'detail': 'Manager initialization failed due to an unexpected error.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {
                'message': 'Initial manager account created and setup permanently locked.',
                'demo_admin_deactivated': demo_deactivated,
                'user': UserSerializer(manager).data,
            },
            status=status.HTTP_201_CREATED,
        )


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class CustomTokenRefreshView(TokenRefreshView):
    def post(self, request, *args, **kwargs):
        refresh_str = request.data.get('refresh') if isinstance(request.data, dict) else None
        if isinstance(refresh_str, str) and refresh_str.strip():
            try:
                token_obj = RefreshToken(refresh_str.strip())
                user_id = token_obj.get('user_id')
                user = User.objects.filter(id=user_id).first()
                if user and (not user.is_active or is_demo_admin_blocked(user)):
                    return Response(
                        {'detail': 'This account is inactive or disabled from refreshing tokens.'},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            except TokenError:
                pass
        return super().post(request, *args, **kwargs)

class RegisterView(generics.CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = serializer.save()
        except IntegrityError as e:
            err_str = str(e).lower()
            if 'phone_number' in err_str:
                return Response(
                    {'phone_number': ['This phone number is already registered. Please use another number.']},
                    status=status.HTTP_400_BAD_REQUEST
                )
            elif 'email' in err_str:
                return Response(
                    {'email': ['This email address is already registered. Please use another email or sign in to your existing account.']},
                    status=status.HTTP_400_BAD_REQUEST
                )
            return Response(
                {'detail': 'A customer with this information already exists.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        refresh = RefreshToken.for_user(user)
        return Response({
            'user': UserSerializer(user).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            },
            'message': 'Account created successfully'
        }, status=status.HTTP_201_CREATED)

class MeView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        user = request.user
        data = request.data

        if 'email' in data:
            new_email = normalize_email_address(data['email'])
            if not new_email:
                return Response({'email': ['Email cannot be blank.']}, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(email__iexact=new_email).exclude(id=user.id).exists():
                return Response(
                    {'email': ['This email address is already registered. Please use another email or sign in to your existing account.']},
                    status=status.HTTP_400_BAD_REQUEST
                )
            user.email = new_email

        if 'phone_number' in data:
            raw_phone = data['phone_number']
            if raw_phone:
                from rest_framework.exceptions import ValidationError as DRFValidationError
                try:
                    normalized_phone = normalize_phone_number(raw_phone)
                except DRFValidationError as e:
                    msg = str(e.detail[0]) if isinstance(e.detail, list) else str(e.detail)
                    return Response({'phone_number': [msg]}, status=status.HTTP_400_BAD_REQUEST)
                if User.objects.filter(phone_number=normalized_phone).exclude(id=user.id).exists():
                    return Response(
                        {'phone_number': ['This phone number is already registered. Please use another number.']},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                user.phone_number = normalized_phone
            else:
                user.phone_number = None

        if 'first_name' in data:
            user.first_name = data['first_name']
        if 'last_name' in data:
            user.last_name = data['last_name']
        user.save()

        if user.is_customer and hasattr(user, 'customer_profile') and user.customer_profile:
            profile = user.customer_profile
            profile_data = data.get('customer_profile')
            if not isinstance(profile_data, dict):
                profile_data = {}

            if 'address' in profile_data:
                profile.address = profile_data['address']
            elif 'address' in data:
                profile.address = data['address']

            if 'city' in profile_data:
                profile.city = profile_data['city']
            elif 'city' in data:
                profile.city = data['city']

            if 'company_name' in profile_data:
                profile.company_name = profile_data['company_name']
            elif 'company_name' in data:
                profile.company_name = data['company_name']

            if 'tin_number' in profile_data:
                profile.tin_number = profile_data['tin_number']
            elif 'tin_number' in data:
                profile.tin_number = data['tin_number']

            if 'notes' in profile_data:
                profile.notes = profile_data['notes']
            elif 'notes' in data:
                profile.notes = data['notes']

            profile.save()

        return Response(UserSerializer(user).data)

class ChangePasswordView(generics.UpdateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def update(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        if not user.check_password(serializer.validated_data['old_password']):
            return Response({'old_password': ['Wrong password.']}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(serializer.validated_data['new_password'])
        user.save()
        return Response({'message': 'Password updated successfully'}, status=status.HTTP_200_OK)

class LogoutView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get('refresh')
            if refresh_token:
                token = RefreshToken(refresh_token)
                token.blacklist()
            return Response({'message': 'Logged out successfully'}, status=status.HTTP_200_OK)
        except Exception:
            return Response({'message': 'Logged out successfully'}, status=status.HTTP_200_OK)

class UserAdminViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().select_related('customer_profile', 'employee_profile')
    serializer_class = UserAdminCreateUpdateSerializer
    permission_classes = [IsManagerOrAdmin]
    filterset_fields = ['role', 'is_active']
    search_fields = ['email', 'first_name', 'last_name', 'phone_number']
    ordering_fields = ['created_at', 'email', 'role']

    def get_serializer_class(self):
        if self.action in ['list', 'retrieve']:
            return UserSerializer
        return UserAdminCreateUpdateSerializer

from rest_framework.decorators import action

class CustomersViewSet(viewsets.ModelViewSet):
    queryset = User.objects.filter(role=UserRole.CUSTOMER).select_related('customer_profile')
    serializer_class = UserSerializer
    permission_classes = [IsStaffUser]
    filterset_fields = ['is_active']
    search_fields = ['email', 'first_name', 'last_name', 'phone_number']

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        data = self.get_serializer(instance).data
        data['quotation_count'] = getattr(instance, 'quotes', User.objects.none()).count()
        data['order_count'] = getattr(instance, 'orders', User.objects.none()).count()
        data['potential_duplicate_name'] = User.objects.filter(
            role=UserRole.CUSTOMER,
            first_name__iexact=instance.first_name,
            last_name__iexact=instance.last_name
        ).exclude(id=instance.id).exists()
        return Response(data)

    @action(detail=True, methods=['post'])
    def toggle_active(self, request, pk=None):
        customer = self.get_object()
        customer.is_active = not customer.is_active
        customer.save()
        return Response({
            'id': str(customer.id),
            'is_active': customer.is_active,
            'message': f"Customer account {'activated' if customer.is_active else 'deactivated'} successfully."
        })

CustomersListViewSet = CustomersViewSet
