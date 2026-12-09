from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from bloodconnect.choices import BloodGroup
from donors.models import DonorProfile
from notifications.models import Notification

from . import services
from .forms import AcceptForm, BloodRequestForm, RequestFilterForm
from .models import Acceptance, BloodRequest
from .services import WorkflowError


def _own_request(request, pk):
    """Requester-only actions: anyone else gets a 404."""
    return get_object_or_404(BloodRequest, pk=pk, requester=request.user)


def _back(request, fallback):
    nxt = request.POST.get('next', '')
    return redirect(nxt) if nxt.startswith('/') and not nxt.startswith('//') else redirect(fallback)


# --------------------------------------------------------------------------- public
def home(request):
    """Module 1: landing page with live statistics."""
    return render(request, 'blood_requests/index.html', {
        'stats': {
            'donors': DonorProfile.objects.count(),
            'requests': BloodRequest.objects.count(),
            'completed': BloodRequest.objects.filter(status=BloodRequest.Status.COMPLETED).count(),
        },
    })


# --------------------------------------------------------------------------- dashboard
@login_required
def dashboard(request):
    """Module 5."""
    user = request.user
    recent = BloodRequest.with_interest_count().select_related('requester')[:5]
    return render(request, 'blood_requests/dashboard.html', {
        'stats': BloodRequest.stats_for(user),
        'recent_requests': recent,
        'recent_notifications': Notification.objects.filter(user=user)[:5],
        'donor_profile': getattr(user, 'donor_profile', None),
    })


# --------------------------------------------------------------------------- create / edit
@login_required
def create_request(request):
    """Module 6."""
    form = BloodRequestForm(request.POST or None, initial={
        'contact_number': request.user.phone,
        'city': request.user.city,
        'district': request.user.district,
        'urgency': BloodRequest.Urgency.CRITICAL,
        'units': 1,
        'required_date': timezone.localdate() + timezone.timedelta(days=1),
    })
    if request.method == 'POST':
        if form.is_valid():
            req = services.create_request(request.user, **form.cleaned_data)
            messages.success(request, f'Request {req.code} published successfully!')
            return redirect('blood_requests:my_requests')
        messages.error(request, 'Please fill out all required fields.')
    return render(request, 'blood_requests/request_form.html', {'form': form, 'editing': False})


@login_required
def edit_request(request, pk):
    req = _own_request(request, pk)
    if not req.is_editable:
        messages.warning(request, 'Only open requests can be edited.')
        return redirect(req)
    form = BloodRequestForm(request.POST or None, instance=req)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, f'Request {req.code} updated.')
            return redirect(req)
        messages.error(request, 'Please correct the highlighted fields.')
    return render(request, 'blood_requests/request_form.html', {'form': form, 'editing': True, 'req': req})


# --------------------------------------------------------------------------- feed / detail
@login_required
def request_list(request):
    """Module 7: search and filters (blood group, location, district, urgency, status)."""
    f = RequestFilterForm(request.GET)
    f.is_valid()
    data = f.cleaned_data
    qs = BloodRequest.with_interest_count().select_related('requester')
    if data.get('q'):
        q = data['q'].strip()
        cond = (Q(patient_name__icontains=q) | Q(hospital_name__icontains=q) | Q(city__icontains=q)
                | Q(district__icontains=q) | Q(description__icontains=q) | Q(blood_group__iexact=q))
        if q.upper().startswith('REQ-') and q[4:].isdigit():
            cond |= Q(pk=int(q[4:]) - 100)
        qs = qs.filter(cond)
    if data.get('blood_group') in BloodGroup.values:
        qs = qs.filter(blood_group=data['blood_group'])
    if data.get('urgency') in BloodRequest.Urgency.values:
        qs = qs.filter(urgency=data['urgency'])
    if data.get('status') in BloodRequest.Status.values:
        qs = qs.filter(status=data['status'])
    if data.get('city'):
        qs = qs.filter(city__icontains=data['city'].strip())
    if data.get('district'):
        qs = qs.filter(district__icontains=data['district'].strip())

    requests_ = list(qs)
    accepted_ids = set(Acceptance.objects.filter(donor=request.user, request__in=requests_)
                       .exclude(status=Acceptance.Status.WITHDRAWN).values_list('request_id', flat=True))
    for r in requests_:
        r.user_accepted = r.pk in accepted_ids
    return render(request, 'blood_requests/request_list.html', {
        'requests': requests_,
        'filters': data,
        'blood_groups': BloodGroup.values,
        'urgencies': BloodRequest.Urgency.values,
        'statuses': BloodRequest.Status.values,
    })


@login_required
def request_detail(request, pk):
    """Module 8 + Module 11 (donor selection for the owner)."""
    req = get_object_or_404(BloodRequest.objects.select_related('requester', 'selected_donor'), pk=pk)
    user = request.user
    is_owner = req.requester_id == user.pk
    acceptances = list(req.acceptances.select_related('donor', 'donor__donor_profile')
                       .exclude(status=Acceptance.Status.WITHDRAWN))
    my_acceptance = req.acceptances.filter(donor=user).first()
    has_responded = bool(my_acceptance and my_acceptance.status != Acceptance.Status.WITHDRAWN)
    return render(request, 'blood_requests/request_detail.html', {
        'req': req,
        'is_owner': is_owner,
        'acceptances': acceptances,
        'my_acceptance': my_acceptance,
        'has_responded': has_responded,
        # Privacy (PRD 12): contact number only for the parties involved and admins.
        'can_see_contact': is_owner or has_responded or user.is_platform_admin,
        'can_see_donors': is_owner or user.is_platform_admin,
        'accept_block_reason': None if is_owner else services.acceptance_block_reason(req, user),
        'accept_form': AcceptForm(),
    })


# --------------------------------------------------------------------------- donor actions
@login_required
@require_POST
def accept_request(request, pk):
    req = get_object_or_404(BloodRequest, pk=pk)
    form = AcceptForm(request.POST)
    form.is_valid()
    try:
        services.accept_request(req, request.user, note=form.cleaned_data.get('note', '').strip(),
                                confirmed_availability=form.cleaned_data.get('confirm_eligibility', False))
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, 'You have accepted this request! Requester notified.')
    return redirect(req)


@login_required
@require_POST
def withdraw_acceptance(request, pk):
    acc = get_object_or_404(Acceptance.objects.select_related('request'), pk=pk, donor=request.user)
    try:
        services.withdraw_acceptance(acc)
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.info(request, f'You withdrew your interest in {acc.request.code}.')
    return _back(request, 'blood_requests:accepted_requests')


# --------------------------------------------------------------------------- requester actions
@login_required
@require_POST
def select_donor(request, pk, acceptance_pk):
    req = _own_request(request, pk)
    acc = get_object_or_404(Acceptance.objects.select_related('donor'), pk=acceptance_pk, request=req)
    try:
        services.select_donor(req, acc)
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'{acc.donor.full_name} selected! Notification sent to donor.')
    return redirect(req)


@login_required
@require_POST
def start_progress(request, pk):
    req = _own_request(request, pk)
    try:
        services.start_progress(req)
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f'{req.code} is now In Progress.')
    return _back(request, req.get_absolute_url())


@login_required
@require_POST
def complete_request(request, pk):
    req = _own_request(request, pk)
    try:
        services.complete_request(req)
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, 'Request marked as Completed! Thank you for updating.')
    return _back(request, 'blood_requests:my_requests')


@login_required
@require_POST
def cancel_request(request, pk):
    req = _own_request(request, pk)
    try:
        services.cancel_request(req)
    except WorkflowError as exc:
        messages.error(request, str(exc))
    else:
        messages.info(request, 'Request cancelled.')
    return _back(request, 'blood_requests:my_requests')


# --------------------------------------------------------------------------- lists
MY_REQUEST_TABS = [
    ('all', 'All'), ('open', 'Open'), ('responses', 'With Responses'), ('selected', 'Donor Selected'),
    ('completed', 'Completed'), ('cancelled', 'Cancelled'),
]


@login_required
def my_requests(request):
    """Module 9."""
    S = BloodRequest.Status
    tab = request.GET.get('tab', 'all')
    qs = BloodRequest.with_interest_count(BloodRequest.objects.filter(requester=request.user)) \
        .select_related('selected_donor')
    filters = {
        'open': Q(status=S.OPEN),
        'responses': Q(status=S.DONOR_INTERESTED),
        'selected': Q(status__in=(S.DONOR_SELECTED, S.IN_PROGRESS)),
        'completed': Q(status=S.COMPLETED),
        'cancelled': Q(status=S.CANCELLED),
    }
    if tab in filters:
        qs = qs.filter(filters[tab])
    else:
        tab = 'all'
    return render(request, 'blood_requests/my_requests.html', {
        'requests': qs, 'tab': tab, 'tabs': MY_REQUEST_TABS,
    })


@login_required
def accepted_requests(request):
    """Module 10."""
    acceptances = (Acceptance.objects.filter(donor=request.user)
                   .select_related('request', 'request__requester').order_by('-accepted_at'))
    return render(request, 'blood_requests/accepted_requests.html', {
        'acceptances': acceptances,
        'donations': request.user.donations.all(),
    })
