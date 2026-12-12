import logging

from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


def send_verification_email(user, raw_token):
    if not raw_token:
        return False

    verification_url = (
        f"{settings.FRONTEND_BASE_URL}/verify-email"
        f"?token={raw_token}"
    )
    expiry_hours = getattr(
        settings,
        'EMAIL_VERIFICATION_EXPIRY_HOURS',
        24,
    )
    message = (
        'Verify your EasyCart email address by opening this link:\n\n'
        f'{verification_url}\n\n'
        f'This link expires in {expiry_hours} hours.\n'
    )

    try:
        sent_count = send_mail(
            subject='Verify your EasyCart email address',
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        return sent_count == 1
    except Exception:
        logger.warning(
            'EasyCart verification email delivery failed for user_id=%s',
            user.pk,
        )
        return False
