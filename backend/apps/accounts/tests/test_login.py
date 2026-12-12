from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken


User = get_user_model()


@override_settings(
    REST_FRAMEWORK={
        'DEFAULT_AUTHENTICATION_CLASSES': (
            'rest_framework_simplejwt.authentication.JWTAuthentication',
        ),
        'DEFAULT_THROTTLE_CLASSES': [
            'rest_framework.throttling.AnonRateThrottle',
        ],
        'DEFAULT_THROTTLE_RATES': {
            'anon': '60/hour',
            'login': '100/minute',
            'resend-verification': '10/hour',
        },
    }
)
class LoginAPITests(APITestCase):
    url = '/api/auth/login/'
    password = 'Strong-EasyCart-2026!'

    def setUp(self):
        cache.clear()

    def create_verified_user(self, email, role, **extra_fields):
        return User.objects.create_user(
            email=email,
            password=self.password,
            full_name='EasyCart User',
            phone_number='+15550000001',
            role=role,
            email_verified=True,
            **extra_fields,
        )

    def login(self, email, password=None):
        return self.client.post(
            self.url,
            {
                'email': email,
                'password': password or self.password,
            },
            format='json',
        )

    def test_verified_customer_login(self):
        user = self.create_verified_user(
            'customer@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login('Customer@Example.com')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user']['id'], user.pk)
        self.assertEqual(response.data['user']['email'], user.email)
        self.assertEqual(response.data['user']['role'], User.Role.CUSTOMER)

    def test_verified_seller_login(self):
        user = self.create_verified_user(
            'seller@example.com',
            User.Role.SELLER,
        )

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user']['role'], User.Role.SELLER)

    def test_verified_admin_login(self):
        user = User.objects.create_superuser(
            email='admin@example.com',
            password=self.password,
            full_name='EasyCart Admin',
            phone_number='+15550000003',
        )
        user.email_verified = True
        user.save(update_fields=['email_verified'])

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['user']['role'], User.Role.ADMIN)

    def test_unverified_customer_can_login(self):
        user = self.create_verified_user(
            'unverified@example.com',
            User.Role.CUSTOMER,
        )
        user.email_verified = False
        user.save(update_fields=['email_verified'])

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('easycart_refresh', response.cookies)

    def test_unverified_seller_can_login(self):
        user = self.create_verified_user(
            'unverified-seller@example.com',
            User.Role.SELLER,
        )
        user.email_verified = False
        user.save(update_fields=['email_verified'])

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertEqual(response.data['user']['role'], User.Role.SELLER)

    def test_invalid_password_rejected(self):
        user = self.create_verified_user(
            'invalid-password@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email, 'WrongPassword123!')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('access', response.data)

    def test_unknown_email_rejected(self):
        response = self.login('unknown@example.com')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('access', response.data)

    def test_malformed_email_has_generic_invalid_credentials_error(self):
        malformed = self.login('not-an-email')
        unknown = self.login('unknown@example.com')

        self.assertEqual(malformed.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(malformed.data, unknown.data)
        self.assertIn('non_field_errors', malformed.data)

    def test_missing_email_has_generic_invalid_credentials_error(self):
        invalid = self.login('unknown@example.com', 'WrongPassword123!')
        missing = self.client.post(
            self.url,
            {'password': 'WrongPassword123!'},
            format='json',
        )

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(missing.data, invalid.data)
        self.assertIn('non_field_errors', missing.data)

    def test_missing_password_has_generic_invalid_credentials_error(self):
        invalid = self.login('unknown@example.com', 'WrongPassword123!')
        missing = self.client.post(
            self.url,
            {'email': 'unknown@example.com'},
            format='json',
        )

        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(missing.data, invalid.data)
        self.assertIn('non_field_errors', missing.data)

    def test_unknown_role_cannot_receive_tokens(self):
        user = self.create_verified_user(
            'unknown-role@example.com',
            User.Role.CUSTOMER,
        )
        user.role = 'MANAGER'
        user.save(update_fields=['role'])

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('access', response.data)
        self.assertNotIn('easycart_refresh', response.cookies)

    def test_inactive_account_rejected(self):
        user = self.create_verified_user(
            'inactive@example.com',
            User.Role.CUSTOMER,
        )
        user.is_active = False
        user.save(update_fields=['is_active'])

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('access', response.data)

    def test_access_token_is_valid_with_fifteen_minute_lifetime(self):
        user = self.create_verified_user(
            'token@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        token = AccessToken(response.data['access'])
        self.assertEqual(str(token['user_id']), str(user.pk))
        lifetime_seconds = token['exp'] - token['iat']
        self.assertEqual(lifetime_seconds, 15 * 60)

    def test_refresh_token_is_http_only_cookie_and_not_json(self):
        user = self.create_verified_user(
            'cookie@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('easycart_refresh', response.cookies)
        cookie = response.cookies['easycart_refresh']
        self.assertTrue(cookie['httponly'])
        self.assertNotIn('refresh', response.data)
        self.assertNotIn('easycart_refresh', response.data)

    def test_password_is_never_returned(self):
        user = self.create_verified_user(
            'safe-response@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized = str(response.data)
        self.assertNotIn(self.password, serialized)
        self.assertNotIn('password', response.data['user'])

    def test_failed_login_does_not_set_refresh_cookie(self):
        user = self.create_verified_user(
            'failed-cookie@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email, 'WrongPassword123!')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn('easycart_refresh', response.cookies)
        self.assertNotIn('refresh', response.data)

    @override_settings(
        REFRESH_COOKIE_SECURE=True,
        REFRESH_COOKIE_SAMESITE='Strict',
        REFRESH_COOKIE_PATH='/api/auth',
        REFRESH_COOKIE_DOMAIN=None,
    )
    def test_refresh_cookie_security_attributes_and_lifetime(self):
        user = self.create_verified_user(
            'secure-cookie@example.com',
            User.Role.CUSTOMER,
        )

        response = self.login(user.email)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        cookie = response.cookies['easycart_refresh']
        self.assertTrue(cookie['httponly'])
        self.assertTrue(cookie['secure'])
        self.assertEqual(cookie['samesite'], 'Strict')
        self.assertEqual(cookie['path'], '/api/auth')
        self.assertEqual(cookie['max-age'], 7 * 24 * 60 * 60)
        self.assertFalse(cookie['domain'])
        self.assertNotIn('refresh', response.data)
        self.assertNotIn('easycart_refresh', response.data)

    def test_login_throttling_is_applied(self):
        cache.clear()
        for _ in range(10):
            invalid_credentials_response = self.login(
                'throttle-unknown@example.com',
                'WrongPassword123!',
            )
            self.assertEqual(
                invalid_credentials_response.status_code,
                status.HTTP_400_BAD_REQUEST,
            )

        throttled_response = self.login(
            'throttle-unknown@example.com',
            'WrongPassword123!',
        )

        self.assertEqual(
            throttled_response.status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )
