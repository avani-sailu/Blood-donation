
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from bloodconnect.choices import BloodGroup

from .forms import DonationInterestForm
from .models import DonationInterest, DonorProfile


@login_required
def find_donors(request):
    """Module 12: filter by blood group, state, district, city, availability."""
    g = request.GET
    qs = DonorProfile.objects.select_related('user').filter(user__is_active=True)
    q = g.get('q', '').strip()
    if q:
        qs = qs.filter(Q(user__full_name__icontains=q) | Q(user__city__icontains=q)
                       | Q(user__district__icontains=q) | Q(user__state__icontains=q))
    if g.get('blood_group') in BloodGroup.values:
        qs = qs.filter(user__blood_group=g['blood_group'])
    if g.get('availability') in DonorProfile.Availability.values:
        qs = qs.filter(availability_status=g['availability'])
    for field in ('state', 'district', 'city'):
        value = g.get(field, '').strip()
        if value:
            qs = qs.filter(**{f'user__{field}__icontains': value})
    donors = list(qs)
    # Only public, non-identifying info goes to the map (PRD: exact location needs consent).
    map_points = [{'name': d.user.first_name_display, 'blood': d.blood_group, 'city': d.user.city,
                   'url': d.get_absolute_url()} for d in donors]
    return render(request, 'donors/find_donors.html', {
        'donors': donors,
        'map_points': map_points,
        'filters': {k: g.get(k, '') for k in ('q', 'blood_group', 'availability', 'state', 'district', 'city')},
        'blood_groups': BloodGroup.values,
    })


@login_required
def donor_profile(request, pk):
    donor = get_object_or_404(DonorProfile.objects.select_related('user'), pk=pk, user__is_active=True)
    return render(request, 'donors/donor_profile.html', {
        'donor': donor,
        'history': donor.user.donations.all(),
        'is_self': donor.user_id == request.user.pk,
    })


@login_required
def donation_interest(request):
    """Module 13: publish willingness + feed of active posts (expired ones are hidden)."""
    user = request.user
    form = DonationInterestForm(request.POST or None, initial={
        'blood_group': user.blood_group, 'preferred_location': user.city,
        'availability_date': timezone.localdate(),
    })
    if request.method == 'POST':
        if form.is_valid():
            interest = form.save(commit=False)
            interest.user, interest.city = user, user.city
            interest.save()
            messages.success(request, 'Your donation availability has been posted successfully!')
            return redirect('donors:interest')
        messages.error(request, 'Please fill out all required fields.')
    today = timezone.localdate()
    return render(request, 'donors/donation_interest.html', {
        'form': form,
        'posts': DonationInterest.objects.filter(availability_date__gte=today).select_related('user',
                                                                                            'user__donor_profile'),
        'my_expired': DonationInterest.objects.filter(user=user, availability_date__lt=today),
    })


@login_required
@require_POST
def delete_interest(request, pk):
    post = get_object_or_404(DonationInterest, pk=pk, user=request.user)
    post.delete()
    messages.info(request, 'Your availability post was removed.')
    return redirect('donors:interest')


@login_required
@require_POST
def remove_expired_interests(request):
    n, _ = DonationInterest.objects.filter(user=request.user, availability_date__lt=timezone.localdate()).delete()
    messages.info(request, f'Removed {n} expired post(s).')
    return redirect('donors:interest')
