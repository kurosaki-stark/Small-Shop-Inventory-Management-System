
from django.contrib import admin
from django.urls import include, path

from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token

from inventory.views import (
    CategoryViewSet,
    SupplierViewSet,
    ProductViewSet,
    CustomerViewSet,
    SaleViewSet,
    StockMovementViewSet,
)
from inventory.user_views import UserManagementViewSet


router = DefaultRouter()

router.register("categories", CategoryViewSet)
router.register("suppliers", SupplierViewSet)
router.register("products", ProductViewSet)
router.register("customers", CustomerViewSet)
router.register("sales", SaleViewSet, basename="sale")
router.register(
    "stock-movements",
    StockMovementViewSet,
    basename="stock-movement",
)
router.register(
    "users",
    UserManagementViewSet,
    basename="user-management",
)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include(router.urls)),
    path(
        "api/auth/token/",
        obtain_auth_token,
        name="api_token_auth",
    ),
]
