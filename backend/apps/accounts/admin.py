from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import SellerProfile, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        'email',
        'full_name',
        'role',
        'email_verified',
        'is_active',
        'is_staff',
    )
    list_filter = ('role', 'email_verified', 'is_active', 'is_staff')
    search_fields = ('email', 'full_name', 'phone_number')
    ordering = ('email',)

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('full_name', 'phone_number')}),
        ('Role and verification', {'fields': ('role', 'email_verified', 'email_verified_at')}),
        (
            'Permissions',
            {
                'fields': (
                    'is_active',
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                )
            },
        ),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = (
        (
            None,
            {
                'classes': ('wide',),
                'fields': (
                    'email',
                    'full_name',
                    'phone_number',
                    'role',
                    'password1',
                    'password2',
                ),
            },
        ),
    )


@admin.register(SellerProfile)
class SellerProfileAdmin(admin.ModelAdmin):
    list_display = (
        'shop_name',
        'user',
        'approval_status',
        'approved_at',
        'approved_by',
    )
    list_filter = ('approval_status',)
    search_fields = ('shop_name', 'user__email', 'user__full_name')
    readonly_fields = ('created_at', 'updated_at')
