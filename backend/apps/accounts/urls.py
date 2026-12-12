from django.urls import path

from .views import (
    CurrentUserView,
    CsrfBootstrapView,
    LoginView,
    LogoutView,
    RefreshView,
    RegistrationView,
)


urlpatterns = [
    path('me/', CurrentUserView.as_view(), name='auth-me'),
    path('csrf/', CsrfBootstrapView.as_view(), name='auth-csrf'),
    path('login/', LoginView.as_view(), name='auth-login'),
    path('refresh/', RefreshView.as_view(), name='auth-refresh'),
    path('logout/', LogoutView.as_view(), name='auth-logout'),
    path('register/', RegistrationView.as_view(), name='auth-register'),
]
