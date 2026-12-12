from django.contrib.auth.models import UserManager as DjangoUserManager
from django.core.validators import validate_email
from django.utils.translation import gettext_lazy as _


class UserManager(DjangoUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email or not email.strip():
            raise ValueError(_('The email address is required.'))
        if not password:
            raise ValueError(_('A password is required.'))

        email = self.normalize_email(email.strip())
        validate_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        if not email or not email.strip():
            raise ValueError(_('The email address is required.'))
        if not password:
            raise ValueError(_('A password is required for normal user creation.'))

        role = extra_fields.pop('role', self.model.Role.CUSTOMER)
        allowed_roles = {
            self.model.Role.CUSTOMER,
            self.model.Role.SELLER,
        }
        if role not in allowed_roles:
            raise ValueError(_('Normal users may only have the CUSTOMER or SELLER role.'))

        extra_fields.pop('is_staff', None)
        extra_fields.pop('is_superuser', None)
        extra_fields['is_staff'] = False
        extra_fields['is_superuser'] = False
        extra_fields['role'] = role
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        if not email or not email.strip():
            raise ValueError(_('The email address is required.'))
        if not password:
            raise ValueError(_('A password is required for superuser creation.'))

        is_staff = extra_fields.pop('is_staff', True)
        is_superuser = extra_fields.pop('is_superuser', True)

        if is_staff is not True:
            raise ValueError(_('Superusers must have is_staff=True.'))
        if is_superuser is not True:
            raise ValueError(_('Superusers must have is_superuser=True.'))

        extra_fields.setdefault('is_active', True)
        extra_fields['is_staff'] = True
        extra_fields['is_superuser'] = True
        extra_fields['role'] = self.model.Role.ADMIN

        return self._create_user(email, password, **extra_fields)
