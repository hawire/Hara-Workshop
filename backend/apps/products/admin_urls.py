from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .admin_views import (
    AdminCategoryViewSet,
    AdminImageDetailView,
    AdminLoginView,
    AdminLogoutView,
    AdminMeView,
    AdminOverviewView,
    AdminProductViewSet,
    AdminTokenRefreshView,
)

router = DefaultRouter()
router.register(r'products', AdminProductViewSet, basename='admin-products')
router.register(r'categories', AdminCategoryViewSet, basename='admin-categories')

urlpatterns = [
    path('login/', AdminLoginView.as_view(), name='admin-login'),
    path('logout/', AdminLogoutView.as_view(), name='admin-logout'),
    path('refresh/', AdminTokenRefreshView.as_view(), name='admin-refresh'),
    path('me/', AdminMeView.as_view(), name='admin-me'),
    path('overview/', AdminOverviewView.as_view(), name='admin-overview'),
    path('images/<uuid:image_id>/', AdminImageDetailView.as_view(), name='admin-image-detail'),
    path('', include(router.urls)),
]
