from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from blood_requests import services as request_services
from blood_requests.models import BloodRequest
from donors.models import DonorProfile

from .models import Report

User = get_user_model()


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_platform_admin:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


@admin_required
def dashboard(request):
    """Module 17."""
    S = BloodRequest.Status
    reqs = BloodRequest.objects.all()
    return render(request, 'adminpanel/admin_dashboard.html', {
        'stats': {
            'users': User.objects.count(),
            'donors': DonorProfile.objects.count(),
            'requests': reqs.count(),
            'open': reqs.filter(status=S.OPEN).count(),
            'accepted': reqs.filter(status__in=(S.DONOR_INTERESTED, S.DONOR_SELECTED, S.IN_PROGRESS)).count(),
            'completed': reqs.filter(status=S.COMPLETED).count(),
            'cancelled': reqs.filter(status=S.CANCELLED).count(),
        },
        'requests': BloodRequest.with_interest_count().select_related('requester'),
        'users': User.objects.select_related('donor_profile').order_by('date_joined'),
        'reports': Report.objects.select_related('reporter', 'request'),
        'statuses': S.values,
        'show_reset': settings.DEBUG,
    })


@admin_required
@require_POST
def set_request_status(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk)
    try:
        request_services.admin_set_status(req, request.POST.get('status', ''))
    except request_services.WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'Request {req.code} status changed to {req.status}')
    return redirect('adminpanel:dashboard')


@admin_required
@require_POST
def remove_user(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.is_platform_admin or target.pk == request.user.pk:
        messages.error(request, 'Administrator accounts are protected.')
    else:
        target.delete()
        messages.info(request, f'User {target.full_name} removed.')
    return redirect('adminpanel:dashboard')


@admin_required
@require_POST
def set_donor_availability(request, pk):
    profile = get_object_or_404(DonorProfile, pk=pk)
    value = request.POST.get('availability')
    if value in DonorProfile.Availability.values:
        profile.availability_status = value
        profile.save(update_fields=['availability_status', 'updated_at'])
        messages.success(request, f'{profile.user.full_name} is now {value}.')
    return redirect('adminpanel:dashboard')


@admin_required
@require_POST
def resolve_report(request, pk):
    report = get_object_or_404(Report, pk=pk)
    if request.POST.get('cancel_request') and not report.request.is_closed:
        request_services.cancel_request(report.request)
    report.status, report.resolved_at = Report.Status.RESOLVED, timezone.now()
    report.save(update_fields=['status', 'resolved_at'])
    messages.success(request, 'Report resolved.')
    return redirect('adminpanel:dashboard')


@admin_required
@require_POST
def reset_demo(request):
    if not settings.DEBUG:
        raise PermissionDenied
    from blood_requests.sample_data import load_demo_data
    load_demo_data(reset=True)
    messages.success(request, 'Demo data reloaded. Please log in again.')
    return redirect('accounts:login')


@login_required
@require_POST
def report_request(request, pk):
    """Any user can flag a request for moderators."""
    req = get_object_or_404(BloodRequest, pk=pk)
    reason = request.POST.get('reason', '').strip()
    if not reason:
        messages.error(request, 'Please describe the problem with this request.')
    elif Report.objects.filter(reporter=request.user, request=req, status=Report.Status.OPEN).exists():
        messages.info(request, 'You have already reported this request. Our team will review it.')
    else:
        Report.objects.create(reporter=request.user, request=req, reason=reason[:1000])
        messages.success(request, 'Thank you. The request was reported to the administrators.')
    return redirect(req)
