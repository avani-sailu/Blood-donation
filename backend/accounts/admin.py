from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class AdminUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ('email', 'full_name', 'phone')


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = '__all__'


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = AdminUserCreationForm
    form = AdminUserChangeForm
    ordering = ['email']
    list_display = ['email', 'full_name', 'phone', 'blood_group', 'city', 'role', 'is_staff', 'date_joined']
    list_filter = ['role', 'blood_group', 'is_staff', 'is_active']
    search_fields = ['email', 'full_name', 'phone', 'city']
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Profile', {'fields': ('full_name', 'phone', 'date_of_birth', 'gender', 'blood_group', 'avatar')}),
        ('Location', {'fields': ('state', 'district', 'city', 'address')}),
        ('Permissions', {'fields': ('role', 'is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = ((None, {'classes': ('wide',),
                             'fields': ('email', 'full_name', 'phone', 'password1', 'password2')}),)
