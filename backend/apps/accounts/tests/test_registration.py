from unittest.mock import patch

from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from ..models import EmailVerificationToken, SellerProfile


User = get_user_model()


class RegistrationAPITestCase(APITestCase):
    url = '/api/auth/register/'
    valid_password = 'Strong-EasyCart-2026!'

    def customer_payload(self, **overrides):
        payload = {
            'full_name': 'Customer User',
            'email': 'customer@example.com',
            'phone_number': '+15550000001',
            'password': self.valid_password,
            'confirm_password': self.valid_password,
            'role': 'CUSTOMER',
        }
        payload.update(overrides)
        return payload

    def seller_payload(self, **overrides):
        payload = {
            'full_name': 'Seller User',
            'email': 'seller@example.com',
            'phone_number': '+15550000002',
            'password': self.valid_password,
            'confirm_password': self.valid_password,
            'role': 'SELLER',
            'shop_name': 'Easy Seller Shop',
        }
        payload.update(overrides)
        return payload

    def test_successful_customer_registration(self):
        response = self.client.post(self.url, self.customer_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email='customer@example.com').exists())
        self.assertFalse(
            EmailVerificationToken.objects.filter(
                user__email='customer@example.com',
            ).exists()
        )

    def test_successful_seller_registration(self):
        response = self.client.post(self.url, self.seller_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(email='seller@example.com').exists())
        self.assertFalse(
            EmailVerificationToken.objects.filter(
                user__email='seller@example.com',
            ).exists()
        )

    def test_seller_profile_is_created_for_seller(self):
        response = self.client.post(self.url, self.seller_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='seller@example.com')
        self.assertTrue(hasattr(user, 'seller_profile'))

    def test_seller_profile_starts_pending(self):
        self.client.post(self.url, self.seller_payload(), format='json')
        profile = SellerProfile.objects.get(user__email='seller@example.com')
        self.assertEqual(profile.approval_status, SellerProfile.ApprovalStatus.PENDING)

    def test_customer_registration_does_not_create_seller_profile(self):
        response = self.client.post(self.url, self.customer_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='customer@example.com')
        self.assertFalse(hasattr(user, 'seller_profile'))

    def test_duplicate_email_rejection(self):
        User.objects.create_user(
            email='customer@example.com',
            password=self.valid_password,
            full_name='Existing User',
            phone_number='+15550000003',
        )
        response = self.client.post(self.url, self.customer_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_duplicate_email_rejection_is_case_insensitive(self):
        User.objects.create_user(
            email='customer@example.com',
            password=self.valid_password,
            full_name='Existing User',
            phone_number='+15550000003',
        )
        response = self.client.post(
            self.url,
            self.customer_payload(email='Customer@Example.com'),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_missing_role_defaults_to_customer(self):
        payload = self.customer_payload()
        payload.pop('role')

        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='customer@example.com')
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(hasattr(user, 'seller_profile'))

    def test_invalid_email_rejection(self):
        response = self.client.post(
            self.url,
            self.customer_payload(email='not-an-email'),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_password_confirmation_mismatch(self):
        response = self.client.post(
            self.url,
            self.customer_payload(confirm_password='DifferentPassword123!'),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('confirm_password', response.data)

    def test_weak_password_rejection(self):
        response = self.client.post(
            self.url,
            self.customer_payload(
                password='password',
                confirm_password='password',
            ),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('password', response.data)

    def test_missing_seller_shop_name(self):
        response = self.client.post(
            self.url,
            self.seller_payload(shop_name=''),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('shop_name', response.data)

    def test_admin_registration_rejection(self):
        response = self.client.post(
            self.url,
            self.customer_payload(role='ADMIN'),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('role', response.data)
        self.assertFalse(User.objects.exists())

    def test_invalid_role_rejection(self):
        response = self.client.post(
            self.url,
            self.customer_payload(role='MANAGER'),
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('role', response.data)

    def test_privileged_fields_cannot_create_admin_or_verified_account(self):
        response = self.client.post(
            self.url,
            {
                **self.customer_payload(),
                'is_staff': True,
                'is_superuser': True,
                'email_verified': True,
                'approval_status': 'APPROVED',
            },
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.exists())

    def test_password_is_stored_as_hash(self):
        response = self.client.post(self.url, self.customer_payload(), format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='customer@example.com')
        self.assertNotEqual(user.password, self.valid_password)
        self.assertTrue(user.check_password(self.valid_password))

    @patch('django.db.transaction.on_commit')
    @patch('django.core.mail.send_mail')
    def test_registration_does_not_schedule_or_send_verification_email(
        self,
        mock_send_mail,
        mock_on_commit,
    ):
        response = self.client.post(
            self.url,
            self.customer_payload(),
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_on_commit.assert_not_called()
        mock_send_mail.assert_not_called()
        user = User.objects.get(email='customer@example.com')
        self.assertFalse(
            EmailVerificationToken.objects.filter(user=user).exists()
        )

    def test_seller_profile_failure_rolls_back_user_creation(self):
        with patch.object(
            SellerProfile.objects,
            'create',
            side_effect=RuntimeError('SellerProfile creation failed'),
        ):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url, self.seller_payload(), format='json')

        self.assertFalse(User.objects.filter(email='seller@example.com').exists())
