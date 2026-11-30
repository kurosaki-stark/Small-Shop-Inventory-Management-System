
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class UserManagementAPITests(APITestCase):

    def setUp(self):
        super().setUp()

        self.admin_group, _ = Group.objects.get_or_create(
            name="Admin"
        )
        self.staff_group, _ = Group.objects.get_or_create(
            name="Staff"
        )

        self.admin = User.objects.create_user(
            username="managementadmin",
            password="AdminPassword123!",
            is_staff=True,
        )
        self.admin.groups.add(self.admin_group)

        self.staff = User.objects.create_user(
            username="managementstaff",
            password="StaffPassword123!",
        )
        self.staff.groups.add(self.staff_group)

        self.client.force_authenticate(user=self.admin)

        self.url = "/api/users/"

    def test_admin_can_list_users(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        usernames = [user["username"] for user in response.data]

        self.assertIn("managementadmin", usernames)
        self.assertIn("managementstaff", usernames)

    def test_admin_can_create_staff_user(self):
        response = self.client.post(
            self.url,
            {
                "username": "newstaff",
                "email": "newstaff@example.com",
                "first_name": "New",
                "last_name": "Staff",
                "password": "StrongPassword123!",
                "role": "Staff",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(username="newstaff")

        self.assertTrue(user.check_password("StrongPassword123!"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.groups.filter(name="Staff").exists())

    def test_admin_can_create_admin_user(self):
        response = self.client.post(
            self.url,
            {
                "username": "newadmin",
                "password": "StrongPassword123!",
                "role": "Admin",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(username="newadmin")

        self.assertTrue(user.is_staff)
        self.assertTrue(user.groups.filter(name="Admin").exists())

    def test_password_is_not_returned_in_response(self):
        response = self.client.post(
            self.url,
            {
                "username": "passwordtest",
                "password": "StrongPassword123!",
                "role": "Staff",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)

    def test_password_is_required_when_creating_user(self):
        response = self.client.post(
            self.url,
            {
                "username": "nopassword",
                "role": "Staff",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_role_is_rejected(self):
        response = self.client.post(
            self.url,
            {
                "username": "invalidrole",
                "password": "StrongPassword123!",
                "role": "Manager",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_can_update_user_role(self):
        response = self.client.patch(
            f"{self.url}{self.staff.id}/",
            {"role": "Admin"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.staff.refresh_from_db()

        self.assertTrue(self.staff.is_staff)
        self.assertTrue(self.staff.groups.filter(name="Admin").exists())
        self.assertFalse(self.staff.groups.filter(name="Staff").exists())

    def test_admin_can_update_user_password(self):
        response = self.client.patch(
            f"{self.url}{self.staff.id}/",
            {"password": "NewStrongPassword123!"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.staff.refresh_from_db()

        self.assertTrue(
            self.staff.check_password("NewStrongPassword123!")
        )

    def test_admin_can_deactivate_user(self):
        response = self.client.patch(
            f"{self.url}{self.staff.id}/",
            {"is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.staff.refresh_from_db()
        self.assertFalse(self.staff.is_active)

    def test_admin_can_delete_user(self):
        response = self.client.delete(
            f"{self.url}{self.staff.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(
            User.objects.filter(username="managementstaff").exists()
        )

    def test_admin_cannot_delete_own_account(self):
        response = self.client.delete(
            f"{self.url}{self.admin.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(
            User.objects.filter(username="managementadmin").exists()
        )

    def test_staff_cannot_list_users(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_create_users(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.post(
            self.url,
            {
                "username": "unauthorized",
                "password": "StrongPassword123!",
                "role": "Staff",
                "is_active": True,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_delete_users(self):
        self.client.force_authenticate(user=self.staff)

        response = self.client.delete(
            f"{self.url}{self.admin.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_superuser_is_not_exposed(self):
        superuser = User.objects.create_superuser(
            username="rootadmin",
            email="root@example.com",
            password="RootPassword123!",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        usernames = [user["username"] for user in response.data]

        self.assertNotIn(superuser.username, usernames)
