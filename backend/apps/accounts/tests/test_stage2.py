from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken


User = get_user_model()


class RefreshAndLogoutAPITests(APITestCase):
    client_class = APIClient
    csrf_url = '/api/auth/csrf/'
    refresh_url = '/api/auth/refresh/'
    logout_url = '/api/auth/logout/'
    password = 'Strong-EasyCart-2026!'

    def setUp(self):
        cache.clear()
        super().setUp()
        self.client = APIClient(enforce_csrf_checks=True)
        self.user = User.objects.create_user(
            email='stage2@example.com',
            password=self.password,
            full_name='Stage Two User',
            phone_number='+15550000002',
            role=User.Role.CUSTOMER,
            email_verified=True,
        )

    def csrf_headers(self):
        response = self.client.get(self.csrf_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        csrf_token = response.cookies['csrftoken'].value
        return {'HTTP_X_CSRFTOKEN': csrf_token}

    def set_refresh_cookie(self, refresh):
        self.client.cookies['easycart_refresh'] = str(refresh)

    def test_missing_refresh_cookie_is_rejected(self):
        headers = self.csrf_headers()

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('detail', response.data)
        self.assertNotIn('refresh', response.data)
        self.assertNotIn('easycart_refresh', response.data)

    def test_refresh_token_in_json_is_rejected(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)

        response = self.client.post(
            self.refresh_url,
            {'refresh': str(refresh)},
            format='json',
            **headers,
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', response.data)

    def test_invalid_refresh_cookie_is_rejected(self):
        headers = self.csrf_headers()
        self.client.cookies['easycart_refresh'] = 'invalid-token'

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', response.data)

    def test_expired_refresh_cookie_is_rejected(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        refresh.set_exp(
            from_time=timezone.now() - timedelta(seconds=1),
            lifetime=timedelta(0),
        )
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', response.data)

    def test_successful_refresh_rotates_cookie_and_returns_only_access(self):
        headers = self.csrf_headers()
        old_refresh = RefreshToken.for_user(self.user)
        old_refresh_string = str(old_refresh)
        self.set_refresh_cookie(old_refresh)

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertNotIn('refresh', response.data)
        self.assertNotIn('easycart_refresh', response.data)
        self.assertIn('easycart_refresh', response.cookies)
        self.assertNotEqual(
            response.cookies['easycart_refresh'].value,
            old_refresh_string,
        )
        cookie = response.cookies['easycart_refresh']
        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['path'], '/api/auth')
        self.assertEqual(cookie['max-age'], 7 * 24 * 60 * 60)

    def test_old_refresh_is_blacklisted_after_rotation(self):
        headers = self.csrf_headers()
        old_refresh = RefreshToken.for_user(self.user)
        old_refresh_string = str(old_refresh)
        self.set_refresh_cookie(old_refresh)

        first = self.client.post(self.refresh_url, {}, format='json', **headers)
        self.assertEqual(first.status_code, status.HTTP_200_OK)

        self.client.cookies['easycart_refresh'] = old_refresh_string
        reused = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_blacklisted_refresh_cookie_is_rejected(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        refresh.blacklist()
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_inactive_user_cannot_refresh(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)
        self.user.is_active = False
        self.user.save(update_fields=['is_active'])

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertNotIn('access', response.data)

    def test_unverified_user_can_refresh(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)
        self.user.email_verified = False
        self.user.save(update_fields=['email_verified'])

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)

    def test_successful_logout_blacklists_and_clears_cookie(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        refresh_string = str(refresh)
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.logout_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('detail', response.data)
        clear_cookie = response.cookies['easycart_refresh']
        self.assertEqual(clear_cookie['path'], '/api/auth')
        self.assertTrue(clear_cookie['httponly'])
        self.assertEqual(clear_cookie['max-age'], 0)

        self.client.cookies['easycart_refresh'] = refresh_string
        reused = self.client.post(
            self.logout_url,
            {},
            format='json',
            **headers,
        )
        self.assertEqual(reused.status_code, status.HTTP_200_OK)

    def test_logout_missing_cookie_is_safe_and_clears_cookie(self):
        headers = self.csrf_headers()

        response = self.client.post(self.logout_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('detail', response.data)
        clear_cookie = response.cookies['easycart_refresh']
        self.assertEqual(clear_cookie['path'], '/api/auth')
        self.assertTrue(clear_cookie['httponly'])
        self.assertEqual(clear_cookie['max-age'], 0)

    def test_logout_invalid_cookie_is_safe_and_clears_cookie(self):
        headers = self.csrf_headers()
        self.client.cookies['easycart_refresh'] = 'invalid-token'

        response = self.client.post(self.logout_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('detail', response.data)
        clear_cookie = response.cookies['easycart_refresh']
        self.assertEqual(clear_cookie['path'], '/api/auth')
        self.assertTrue(clear_cookie['httponly'])
        self.assertEqual(clear_cookie['max-age'], 0)

    def test_refresh_missing_csrf_is_rejected(self):
        self.client.enforce_csrf_checks = True
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.refresh_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_refresh_invalid_csrf_is_rejected(self):
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(
            self.refresh_url,
            {},
            format='json',
            HTTP_X_CSRFTOKEN='invalid-csrf-token',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_logout_invalid_csrf_is_rejected(self):
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(
            self.logout_url,
            {},
            format='json',
            HTTP_X_CSRFTOKEN='invalid-csrf-token',
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_refresh_valid_csrf_is_accepted(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.refresh_url, {}, format='json', **headers)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_logout_missing_csrf_is_rejected(self):
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(self.logout_url, {}, format='json')

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_logout_valid_csrf_is_accepted(self):
        headers = self.csrf_headers()
        refresh = RefreshToken.for_user(self.user)
        self.set_refresh_cookie(refresh)

        response = self.client.post(
            self.logout_url,
            {},
            format='json',
            **headers,
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
