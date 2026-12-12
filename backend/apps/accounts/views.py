from django.contrib.auth import get_user_model
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (
    CurrentUserSerializer,
    LoginSerializer,
    RegistrationSerializer,
)


User = get_user_model()

INVALID_REFRESH_DETAIL = 'Refresh session is invalid or expired.'
LOGOUT_DETAIL = 'Logout successful.'


def set_refresh_cookie(response, refresh_token):
    response.set_cookie(
        key=getattr(settings, 'REFRESH_COOKIE_NAME', 'easycart_refresh'),
        value=str(refresh_token),
        httponly=True,
        secure=getattr(settings, 'REFRESH_COOKIE_SECURE', not settings.DEBUG),
        samesite=getattr(settings, 'REFRESH_COOKIE_SAMESITE', 'Lax'),
        path=getattr(settings, 'REFRESH_COOKIE_PATH', '/api/auth'),
        domain=getattr(settings, 'REFRESH_COOKIE_DOMAIN', None),
        max_age=getattr(settings, 'REFRESH_COOKIE_MAX_AGE', 7 * 24 * 60 * 60),
    )
    return response


def clear_refresh_cookie(response):
    response.set_cookie(
        key=getattr(settings, 'REFRESH_COOKIE_NAME', 'easycart_refresh'),
        value='',
        max_age=0,
        expires='Thu, 01 Jan 1970 00:00:00 GMT',
        httponly=True,
        secure=getattr(settings, 'REFRESH_COOKIE_SECURE', not settings.DEBUG),
        samesite=getattr(settings, 'REFRESH_COOKIE_SAMESITE', 'Lax'),
        path=getattr(settings, 'REFRESH_COOKIE_PATH', '/api/auth'),
        domain=getattr(settings, 'REFRESH_COOKIE_DOMAIN', None),
    )
    return response


def validate_refresh_cookie(raw_refresh):
    if not isinstance(raw_refresh, str) or not raw_refresh.strip():
        return None

    try:
        refresh = RefreshToken(raw_refresh.strip())
    except TokenError:
        return None

    user_id = refresh.get(
        getattr(settings, 'SIMPLE_JWT', {}).get(
            'USER_ID_CLAIM',
            'user_id',
        )
    )
    if user_id is None:
        return None

    user = User.objects.filter(pk=user_id).first()
    if (
        user is None
        or not user.is_active
        or user.role not in {
            User.Role.CUSTOMER,
            User.Role.SELLER,
            User.Role.ADMIN,
        }
    ):
        return None
    return refresh, user


class LoginThrottle(AnonRateThrottle):
    scope = 'login'


class LoginView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (LoginThrottle,)

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        refresh = RefreshToken.for_user(user)
        access = refresh.access_token

        response = Response(
            {
                'access': str(access),
                'user': LoginSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )
        return set_refresh_cookie(response, refresh)


class CurrentUserView(APIView):
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        serializer = CurrentUserSerializer(request.user)
        return Response(serializer.data, status=status.HTTP_200_OK)


@method_decorator(ensure_csrf_cookie, name='dispatch')
class CsrfBootstrapView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request):
        return Response(
            {'detail': 'CSRF cookie issued.'},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name='dispatch')
class RefreshView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        raw_refresh = request.COOKIES.get(
            getattr(settings, 'REFRESH_COOKIE_NAME', 'easycart_refresh')
        )
        validated = validate_refresh_cookie(raw_refresh)
        if validated is None:
            response = Response(
                {'detail': INVALID_REFRESH_DETAIL},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            return clear_refresh_cookie(response)

        old_refresh, user = validated
        new_refresh = RefreshToken.for_user(user)
        old_refresh.blacklist()

        response = Response(
            {'access': str(new_refresh.access_token)},
            status=status.HTTP_200_OK,
        )
        return set_refresh_cookie(response, new_refresh)


@method_decorator(csrf_protect, name='dispatch')
class LogoutView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        raw_refresh = request.COOKIES.get(
            getattr(settings, 'REFRESH_COOKIE_NAME', 'easycart_refresh')
        )
        if isinstance(raw_refresh, str) and raw_refresh.strip():
            try:
                refresh = RefreshToken(raw_refresh.strip())
                refresh.blacklist()
            except TokenError:
                pass

        response = Response(
            {'detail': LOGOUT_DETAIL},
            status=status.HTTP_200_OK,
        )
        return clear_refresh_cookie(response)


class RegistrationView(APIView):
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            RegistrationSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


