
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from .models import (
    Category,
    Supplier,
    Product,
    Customer,
    Sale,
    StockMovement,
)
from .serializers import (
    CategorySerializer,
    SupplierSerializer,
    ProductSerializer,
    CustomerSerializer,
    SaleSerializer,
    SaleCreateSerializer,
    StockMovementSerializer,
    StockMovementCreateSerializer,
)
from .services import record_stock_movement
from .sales_service import create_sale, cancel_sale
from .permissions import IsAdminOrStaff, IsAdminOrReadOnly


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all().order_by("id")
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.all().order_by("id")
    serializer_class = SupplierSerializer
    permission_classes = [IsAdminOrReadOnly]


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related(
        "category", "supplier"
    ).order_by("id")
    serializer_class = ProductSerializer
    permission_classes = [IsAdminOrReadOnly]


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all().order_by("id")
    serializer_class = CustomerSerializer
    permission_classes = [IsAdminOrReadOnly]


class SaleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = SaleSerializer
    permission_classes = [IsAdminOrStaff]

    def get_queryset(self):
        return (
            Sale.objects.select_related("customer")
            .prefetch_related("items__product")
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        input_serializer = SaleCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            sale = create_sale(**input_serializer.validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        output_serializer = self.get_serializer(sale)

        return Response(
            output_serializer.data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        try:
            sale = cancel_sale(sale_id=pk)
        except Sale.DoesNotExist:
            raise NotFound("Sale not found.")
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        return Response(self.get_serializer(sale).data)


class StockMovementViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = StockMovementSerializer
    permission_classes = [IsAdminOrStaff]

    def get_queryset(self):
        return (
            StockMovement.objects.select_related("product", "sale")
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        input_serializer = StockMovementCreateSerializer(
            data=request.data
        )
        input_serializer.is_valid(raise_exception=True)

        try:
            movement = record_stock_movement(
                **input_serializer.validated_data
            )
        except Product.DoesNotExist:
            raise NotFound("Product not found.")
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        output_serializer = self.get_serializer(movement)

        return Response(
            output_serializer.data,
            status=status.HTTP_201_CREATED,
        )
