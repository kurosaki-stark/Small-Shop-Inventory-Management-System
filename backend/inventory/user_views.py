
from django.contrib.auth import get_user_model

from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from .permissions import IsAdminUserManagement
from .user_serializers import UserManagementSerializer


User = get_user_model()


class UserManagementViewSet(viewsets.ModelViewSet):

    queryset = User.objects.filter(
        is_superuser=False
    ).order_by("id")

    serializer_class = UserManagementSerializer
    permission_classes = [IsAdminUserManagement]

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise PermissionDenied(
                "You cannot delete your own account."
            )

        instance.delete()
