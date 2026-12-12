from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from .models import SellerProfile


User = get_user_model()

INVALID_LOGIN_DETAIL = 'Invalid email or password.'


class CurrentUserSerializer(serializers.ModelSerializer):
    seller_approval_status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            'id',
            'full_name',
            'email',
            'role',
            'seller_approval_status',
        )
        read_only_fields = fields

    def get_seller_approval_status(self, user):
        if user.role != User.Role.SELLER:
            return None

        try:
            profile = user.seller_profile
        except SellerProfile.DoesNotExist:
            return None
        return profile.approval_status


class LoginSerializer(serializers.Serializer):
    email = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        email = attrs.get('email', '').strip()
        password = attrs.get('password', '')

        try:
            validate_email(email)
        except DjangoValidationError:
            raise serializers.ValidationError({
                'non_field_errors': [_(INVALID_LOGIN_DETAIL)]
            })

        normalized_email = User.objects.normalize_email(email)
        user = authenticate(
            request=self.context.get('request'),
            username=normalized_email,
            password=password,
        )

        if (
            user is None
            or not user.is_active
            or user.role not in {
                User.Role.CUSTOMER,
                User.Role.SELLER,
                User.Role.ADMIN,
            }
        ):
            raise serializers.ValidationError({
                'non_field_errors': [_(INVALID_LOGIN_DETAIL)]
            })

        attrs['user'] = user
        return attrs

    def to_representation(self, instance):
        user = instance
        return {
            'id': user.pk,
            'full_name': user.full_name,
            'email': user.email,
            'role': user.role,
        }


class RegistrationSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=255)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=30)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.ChoiceField(
        choices=(User.Role.CUSTOMER, User.Role.SELLER),
        default=User.Role.CUSTOMER,
    )
    shop_name = serializers.CharField(max_length=255, required=False)

    def to_internal_value(self, data):
        if hasattr(data, 'keys'):
            allowed_fields = set(self.fields)
            received_fields = set(data.keys())
            rejected_fields = received_fields - allowed_fields
            if rejected_fields:
                raise serializers.ValidationError({
                    'non_field_errors': [
                        _('Unexpected or privileged fields are not allowed.')
                    ]
                })
        return super().to_internal_value(data)

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_('Full name is required.'))
        return value

    def validate_phone_number(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(_('Phone number is required.'))
        return value

    def validate_email(self, value):
        value = value.strip()
        try:
            validate_email(value)
        except DjangoValidationError:
            raise serializers.ValidationError(_('Enter a valid email address.'))

        normalized_email = User.objects.normalize_email(value)
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError(_('An account with this email already exists.'))
        return normalized_email

    def validate(self, attrs):
        password = attrs.get('password')
        confirm_password = attrs.get('confirm_password')

        if password != confirm_password:
            raise serializers.ValidationError({
                'confirm_password': _('Password confirmation does not match.')
            })

        prospective_user = User(
            email=attrs['email'],
            full_name=attrs['full_name'],
        )

        try:
            validate_password(password, user=prospective_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                'password': list(exc.messages)
            })

        if attrs['role'] == User.Role.SELLER and not attrs.get('shop_name', '').strip():
            raise serializers.ValidationError({
                'shop_name': _('Shop name is required for seller registration.')
            })

        return attrs

    def create(self, validated_data):
        email = validated_data['email']
        try:
            with transaction.atomic():
                validated_data.pop('confirm_password')
                role = validated_data.pop('role')
                shop_name = validated_data.pop('shop_name', '').strip()

                user = User.objects.create_user(
                    role=role,
                    **validated_data,
                )

                if role == User.Role.SELLER:
                    SellerProfile.objects.create(
                        user=user,
                        shop_name=shop_name,
                        approval_status=SellerProfile.ApprovalStatus.PENDING,
                    )
                return user
        except IntegrityError:
            if User.objects.filter(email__iexact=email).exists():
                raise serializers.ValidationError({
                    'email': [_('An account with this email already exists.')]
                })
            raise

    def to_representation(self, instance):
        data = {
            'id': instance.pk,
            'full_name': instance.full_name,
            'email': instance.email,
            'phone_number': instance.phone_number,
            'role': instance.role,
            'email_verified': instance.email_verified,
        }
        if hasattr(instance, 'seller_profile'):
            data['seller_profile'] = {
                'shop_name': instance.seller_profile.shop_name,
                'approval_status': instance.seller_profile.approval_status,
            }
        return data
