import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..models import EmailVerificationToken


INVALID_VERIFICATION_RESULT = {
    'success': False,
    'detail': 'Verification link is invalid or expired.',
}


def generate_verification_token():
    return secrets.token_urlsafe(32)


def hash_verification_token(raw_token):
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def invalidate_active_verification_tokens(user):
    now = timezone.now()
    EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
        invalidated_at__isnull=True,
        expires_at__gt=now,
    ).update(invalidated_at=now)


@transaction.atomic
def create_verification_token(user, is_resend=False):
    user = user.__class__.objects.select_for_update().get(pk=user.pk)
    invalidate_active_verification_tokens(user)

    raw_token = generate_verification_token()
    expiry_hours = getattr(settings, 'EMAIL_VERIFICATION_EXPIRY_HOURS', 24)
    token = EmailVerificationToken.objects.create(
        user=user,
        token_hash=hash_verification_token(raw_token),
        expires_at=timezone.now() + timedelta(hours=expiry_hours),
        is_resend=is_resend,
    )
    return raw_token, token


@transaction.atomic
def verify_verification_token(raw_token):
    if not isinstance(raw_token, str) or not raw_token:
        return dict(INVALID_VERIFICATION_RESULT)

    token_hash = hash_verification_token(raw_token)
    user_id = (
        EmailVerificationToken.objects
        .filter(token_hash=token_hash)
        .values_list('user_id', flat=True)
        .first()
    )
    if user_id is None:
        return dict(INVALID_VERIFICATION_RESULT)

    user_model = EmailVerificationToken._meta.get_field('user').remote_field.model
    try:
        user = user_model.objects.select_for_update().get(pk=user_id)
    except user_model.DoesNotExist:
        return dict(INVALID_VERIFICATION_RESULT)
    token = (
        EmailVerificationToken.objects
        .select_for_update()
        .select_related('user')
        .filter(token_hash=token_hash, user_id=user.pk)
        .first()
    )
    if token is None:
        return dict(INVALID_VERIFICATION_RESULT)

    now = timezone.now()

    if (
        token.used_at is not None
        or token.invalidated_at is not None
        or token.expires_at <= now
        or user.email_verified
    ):
        return dict(INVALID_VERIFICATION_RESULT)

    token.used_at = now
    token.save(update_fields=['used_at'])

    user.email_verified = True
    user.email_verified_at = now
    user.save(update_fields=['email_verified', 'email_verified_at'])

    EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
        invalidated_at__isnull=True,
    ).exclude(pk=token.pk).update(invalidated_at=now)

    return {
        'success': True,
        'detail': 'Email address verified successfully.',
    }
