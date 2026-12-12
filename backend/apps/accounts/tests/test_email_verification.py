from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from ..models import EmailVerificationToken
from ..services.verification import (
    create_verification_token,
    generate_verification_token,
    hash_verification_token,
)


User = get_user_model()


class EmailVerificationServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='verify@example.com',
            password='Strong-EasyCart-2026!',
            full_name='Verify User',
            phone_number='+15550000010',
        )

    def test_token_generation(self):
        token = generate_verification_token()
        self.assertGreaterEqual(len(token), 32)

    def test_only_token_hash_is_stored(self):
        raw_token, token = create_verification_token(self.user)
        self.assertEqual(token.token_hash, hash_verification_token(raw_token))
        self.assertNotEqual(token.token_hash, raw_token)

    def test_valid_token_verifies_account(self):
        raw_token, _ = create_verification_token(self.user)
        from ..services.verification import verify_verification_token

        result = verify_verification_token(raw_token)
        self.user.refresh_from_db()
        self.assertTrue(result['success'])
        self.assertTrue(self.user.email_verified)

    def test_expired_token_is_rejected(self):
        raw_token, token = create_verification_token(self.user)
        token.expires_at = timezone.now() - timedelta(seconds=1)
        token.save(update_fields=['expires_at'])
        from ..services.verification import verify_verification_token

        result = verify_verification_token(raw_token)
        self.assertFalse(result['success'])

    def test_invalid_token_is_rejected(self):
        from ..services.verification import verify_verification_token

        result = verify_verification_token('invalid-token')
        self.assertFalse(result['success'])

    def test_reused_token_is_rejected(self):
        raw_token, _ = create_verification_token(self.user)
        from ..services.verification import verify_verification_token

        first = verify_verification_token(raw_token)
        second = verify_verification_token(raw_token)
        self.assertTrue(first['success'])
        self.assertFalse(second['success'])

    def test_invalidated_token_is_rejected(self):
        raw_token, token = create_verification_token(self.user)
        token.invalidated_at = timezone.now()
        token.save(update_fields=['invalidated_at'])
        from ..services.verification import verify_verification_token

        result = verify_verification_token(raw_token)
        self.assertFalse(result['success'])

    def test_verification_timestamp_is_set(self):
        raw_token, _ = create_verification_token(self.user)
        from ..services.verification import verify_verification_token

        verify_verification_token(raw_token)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.email_verified_at)

    def test_already_verified_account_cannot_reuse_token(self):
        raw_token, _ = create_verification_token(self.user)
        self.user.email_verified = True
        self.user.email_verified_at = timezone.now()
        self.user.save(update_fields=['email_verified', 'email_verified_at'])
        from ..services.verification import verify_verification_token

        result = verify_verification_token(raw_token)
        self.assertFalse(result['success'])

    def test_resend_creates_new_token_and_invalidates_old_token(self):
        old_raw_token, old_token = create_verification_token(self.user)
        new_raw_token, new_token = create_verification_token(
            self.user,
            is_resend=True,
        )
        old_token.refresh_from_db()
        self.assertNotEqual(old_raw_token, new_raw_token)
        self.assertIsNotNone(old_token.invalidated_at)
        self.assertIsNone(new_token.invalidated_at)
        self.assertTrue(new_token.is_resend)


class DecommissionedEmailVerificationAPITests(APITestCase):
    def test_verify_email_endpoint_is_unavailable(self):
        response = self.client.post(
            '/api/auth/verify-email/',
            {'token': 'unused-token'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_resend_verification_endpoint_is_unavailable(self):
        response = self.client.post(
            '/api/auth/resend-verification/',
            {'email': 'unused@example.com'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_registration_creates_no_verification_token(self):
        response = self.client.post(
            '/api/auth/register/',
            {
                'full_name': 'Immediate Login User',
                'email': 'immediate@example.com',
                'phone_number': '+15550000020',
                'password': 'Strong-EasyCart-2026!',
                'confirm_password': 'Strong-EasyCart-2026!',
                'role': 'CUSTOMER',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email='immediate@example.com')
        self.assertFalse(
            EmailVerificationToken.objects.filter(user=user).exists()
        )
