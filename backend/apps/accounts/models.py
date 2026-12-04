from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from apps.core.models import TimeStampedModel

class UserRole(models.TextChoices):
    ADMIN = 'ADMIN', 'Admin'
    CUSTOMER = 'CUSTOMER', 'Customer'

class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        email = self.normalize_email(email).lower()
        extra_fields.setdefault('role', UserRole.CUSTOMER)
        if 'phone_number' in extra_fields:
            if extra_fields['phone_number']:
                from .utils import normalize_phone_number
                try:
                    extra_fields['phone_number'] = normalize_phone_number(extra_fields['phone_number'])
                except Exception:
                    pass
            else:
                extra_fields['phone_number'] = None
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', UserRole.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=30, blank=True, null=True, unique=True, db_index=True)
    role = models.CharField(max_length=30, choices=UserRole.choices, default=UserRole.CUSTOMER, db_index=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = CustomUserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.phone_number:
            p = str(self.phone_number).strip()
            self.phone_number = p if p else None
        else:
            self.phone_number = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.get_full_name()} ({self.email}) - {self.role}'

    def get_full_name(self):
        full = f'{self.first_name} {self.last_name}'.strip()
        return full if full else self.email

    def get_short_name(self):
        return self.first_name if self.first_name else self.email

    @property
    def is_admin(self):
        return self.role == UserRole.ADMIN or self.is_superuser or self.is_staff

    @property
    def is_customer(self):
        return self.role == UserRole.CUSTOMER

    @property
    def is_super_admin(self):
        return self.is_admin

    @property
    def is_manager(self):
        return self.is_admin

    @property
    def is_sales(self):
        return self.is_admin

    @property
    def is_production(self):
        return self.is_admin

    @property
    def is_accountant(self):
        return self.is_admin

class CustomerProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='customer_profile')
    address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, default='Addis Ababa')
    company_name = models.CharField(max_length=200, blank=True, null=True)
    tin_number = models.CharField(max_length=50, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    def __str__(self):
        return f'Customer: {self.user.get_full_name()}'

class EmployeeProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='employee_profile')
    department = models.CharField(max_length=100, blank=True, null=True)
    job_title = models.CharField(max_length=100, blank=True, null=True)
    hire_date = models.DateField(blank=True, null=True)
    emergency_contact = models.CharField(max_length=100, blank=True, null=True)
    skills = models.TextField(blank=True, null=True)

    def __str__(self):
        return f'Employee: {self.user.get_full_name()} ({self.job_title})'


class ManagerInitializationState(models.Model):
    """
    Persistent singleton lock ensuring initial manager account setup can only ever
    succeed once in the database, independent of temporary environment variables.
    """
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    is_initialized = models.BooleanField(default=False, db_index=True)
    initialized_at = models.DateTimeField(null=True, blank=True)
    initialized_by_email = models.EmailField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Manager Initialization State'
        verbose_name_plural = 'Manager Initialization State'
        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name='accounts_managerinit_singleton_id_1',
            ),
        ]

    def save(self, *args, **kwargs):
        self.id = 1
        super().save(*args, **kwargs)

    def __str__(self):
        status_str = 'Initialized' if self.is_initialized else 'Pending'
        return f'Manager Setup ({status_str})'
