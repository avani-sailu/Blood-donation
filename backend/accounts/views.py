from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from blood_requests.sample_data import DEMO_PASSWORD
from donors.models import DonorProfile

from .forms import LoginForm, ProfileForm, SignupForm
from .models import User


def _home_for(user):
    return 'adminpanel:dashboard' if user.is_platform_admin else 'blood_requests:dashboard'


def _safe_next(request):
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
        return next_url
    return ''


def signup_view(request):
    if request.user.is_authenticated:
        return redirect(_home_for(request.user))
    form = SignupForm(request.POST or None, initial={'is_donor': True, 'gender': 'Male'})
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            user = User.objects.create_user(
                email=data['email'], password=data['password'], full_name=data['full_name'],
                phone=data['phone'], date_of_birth=data['date_of_birth'], gender=data['gender'],
                blood_group=data['blood_group'], state=data['state'], district=data['district'],
                city=data['city'], address=data['address'],
                role=User.Role.DONOR if data['is_donor'] else User.Role.USER,
            )
            if data['is_donor']:
                DonorProfile.objects.create(user=user)
        login(request, user, backend='accounts.backends.EmailOrPhoneBackend')
        messages.success(request, 'Registration successful! Welcome to BloodConnect.')
        return redirect('blood_requests:dashboard')
    if request.method == 'POST':
        messages.error(request, 'Please correct the highlighted fields.')
    return render(request, 'accounts/signup.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_home_for(request.user))
    form = LoginForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.user)
        if not form.cleaned_data.get('remember_me'):
            request.session.set_expiry(0)
        messages.success(request, f'Welcome back, {form.user.full_name}!')
        return redirect(_safe_next(request) or _home_for(form.user))
    return render(request, 'accounts/login.html', {
        'form': form,
        'next': _safe_next(request),
        'show_demo': settings.DEBUG,
        'demo_password': DEMO_PASSWORD if settings.DEBUG else '',
    })


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'Logged out successfully.')
    return redirect('blood_requests:home')


@login_required
def profile_view(request):
    user = request.user
    profile_form = ProfileForm(instance=user)
    password_form = PasswordChangeForm(user)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'password':
            password_form = PasswordChangeForm(user, request.POST)
            if password_form.is_valid():
                password_form.save()
                update_session_auth_hash(request, password_form.user)
                messages.success(request, 'Password changed successfully!')
                return redirect('accounts:profile')
            messages.error(request, 'Your password was not changed. Please check the errors below.')
        else:
            profile_form = ProfileForm(request.POST, request.FILES, instance=user)
            if profile_form.is_valid():
                with transaction.atomic():
                    profile_form.save()
                    _update_donor_availability(user, profile_form.cleaned_data['is_available'])
                messages.success(request, 'Profile updated successfully!')
                return redirect('accounts:profile')
            user.refresh_from_db()
            messages.error(request, 'Please correct the highlighted fields.')

    return render(request, 'accounts/profile.html', {
        'profile_form': profile_form,
        'password_form': password_form,
        'donor_profile': getattr(user, 'donor_profile', None),
        'history': user.donations.all(),
    })


def _update_donor_availability(user, available):
    """Checking the box registers you as a donor; unchecking marks you unavailable."""
    profile = getattr(user, 'donor_profile', None)
    if profile is None:
        if not available:
            return
        profile = DonorProfile(user=user)
        if user.role == User.Role.USER:
            user.role = User.Role.DONOR
            user.save(update_fields=['role'])
    profile.availability_status = (DonorProfile.Availability.AVAILABLE if available
                                   else DonorProfile.Availability.UNAVAILABLE)
    profile.save()
