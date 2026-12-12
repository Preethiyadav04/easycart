from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from ..models import SellerProfile


User = get_user_model()


class CurrentUserAPITests(APITestCase):
    url = '/api/auth/me/'
    password = 'Strong-EasyCart-2026!'

    def setUp(self):
        self.customer = User.objects.create_user(
            email='customer-me@example.com',
            password=self.password,
            full_name='Customer Me',
            phone_number='+15550000031',
            role=User.Role.CUSTOMER,
        )
        self.other_customer = User.objects.create_user(
            email='other-me@example.com',
            password=self.password,
            full_name='Other Customer',
            phone_number='+15550000032',
            role=User.Role.CUSTOMER,
        )

    def authenticate(self, user):
        access = AccessToken.for_user(user)
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {str(access)}',
        )

    def test_anonymous_request_receives_401(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_customer_receives_own_profile(self):
        self.authenticate(self.customer)

        response = self.client.get(
            self.url,
            {'id': self.other_customer.pk},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data,
            {
                'id': self.customer.pk,
                'full_name': 'Customer Me',
                'email': 'customer-me@example.com',
                'role': User.Role.CUSTOMER,
                'seller_approval_status': None,
            },
        )

    def test_seller_pending_profile_status(self):
        seller = User.objects.create_user(
            email='seller-me@example.com',
            password=self.password,
            full_name='Seller Me',
            phone_number='+15550000033',
            role=User.Role.SELLER,
        )
        SellerProfile.objects.create(
            user=seller,
            shop_name='My Seller Shop',
            approval_status=SellerProfile.ApprovalStatus.PENDING,
        )
        self.authenticate(seller)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['seller_approval_status'],
            SellerProfile.ApprovalStatus.PENDING,
        )
        self.assertEqual(response.data['email'], seller.email)

    def test_seller_approved_profile_status(self):
        seller = User.objects.create_user(
            email='approved-seller@example.com',
            password=self.password,
            full_name='Approved Seller',
            phone_number='+15550000034',
            role=User.Role.SELLER,
        )
        SellerProfile.objects.create(
            user=seller,
            shop_name='Approved Seller Shop',
            approval_status=SellerProfile.ApprovalStatus.APPROVED,
        )
        self.authenticate(seller)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['seller_approval_status'],
            SellerProfile.ApprovalStatus.APPROVED,
        )

    def test_seller_rejected_profile_status(self):
        seller = User.objects.create_user(
            email='rejected-seller@example.com',
            password=self.password,
            full_name='Rejected Seller',
            phone_number='+15550000035',
            role=User.Role.SELLER,
        )
        SellerProfile.objects.create(
            user=seller,
            shop_name='Rejected Seller Shop',
            approval_status=SellerProfile.ApprovalStatus.REJECTED,
        )
        self.authenticate(seller)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['seller_approval_status'],
            SellerProfile.ApprovalStatus.REJECTED,
        )

    def test_seller_missing_profile_returns_null(self):
        seller = User.objects.create_user(
            email='missing-profile@example.com',
            password=self.password,
            full_name='Missing Profile Seller',
            phone_number='+15550000036',
            role=User.Role.SELLER,
        )
        self.authenticate(seller)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data['seller_approval_status'])

    def test_admin_receives_null_seller_status(self):
        admin = User.objects.create_superuser(
            email='me-admin@example.com',
            password=self.password,
            full_name='Me Admin',
            phone_number='+15550000037',
        )
        self.authenticate(admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['id'], admin.pk)
        self.assertEqual(response.data['role'], User.Role.ADMIN)
        self.assertIsNone(response.data['seller_approval_status'])

    def test_sensitive_fields_are_not_exposed(self):
        self.authenticate(self.customer)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data.keys()),
            {
                'id',
                'full_name',
                'email',
                'role',
                'seller_approval_status',
            },
        )
        for sensitive_field in (
            'password',
            'refresh',
            'access',
            'token',
            'email_verified',
            'email_verified_at',
            'phone_number',
        ):
            self.assertNotIn(sensitive_field, response.data)
