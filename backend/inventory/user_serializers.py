
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers


User = get_user_model()


class UserManagementSerializer(serializers.ModelSerializer):

    role = serializers.ChoiceField(
        choices=[
            ("Admin", "Admin"),
            ("Staff", "Staff"),
        ],
        write_only=True,
        required=False,
    )

    password = serializers.CharField(
        write_only=True,
        required=False,
        trim_whitespace=False,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "role",
            "is_active",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        password = attrs.get("password")

        if not self.instance and not password:
            raise serializers.ValidationError({
                "password": "Password is required when creating a user."
            })

        if password:
            try:
                validate_password(password, user=self.instance)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({
                    "password": exc.messages
                })

        if not self.instance and not attrs.get("role"):
            raise serializers.ValidationError({
                "role": "Role is required when creating a user."
            })

        return attrs

    def _assign_role(self, user, role):
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        staff_group, _ = Group.objects.get_or_create(name="Staff")

        user.groups.remove(admin_group, staff_group)

        selected_group = (
            admin_group if role == "Admin" else staff_group
        )

        user.groups.add(selected_group)

        # Only Admin-group users receive Django admin-site access.
        user.is_staff = role == "Admin"

    def create(self, validated_data):
        password = validated_data.pop("password")
        role = validated_data.pop("role")

        user = User.objects.create_user(
            password=password,
            is_superuser=False,
            **validated_data,
        )

        self._assign_role(user, role)
        user.save()

        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        role = validated_data.pop("role", None)

        for attribute, value in validated_data.items():
            setattr(instance, attribute, value)

        if password:
            instance.set_password(password)

        if role:
            self._assign_role(instance, role)

        instance.save()

        return instance

    def to_representation(self, instance):
        data = super().to_representation(instance)

        if instance.groups.filter(name="Admin").exists():
            data["role"] = "Admin"
        elif instance.groups.filter(name="Staff").exists():
            data["role"] = "Staff"
        else:
            data["role"] = None

        return data
