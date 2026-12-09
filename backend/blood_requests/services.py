"""The Request → Accept → Select → Complete workflow (PRD sections 3 and 5).

Views, the seed command and tests all go through these functions so the status rules
and notifications live in one place. Each function raises WorkflowError with a
user-facing message when an action isn't allowed.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from donors.models import DonationHistory, DonorProfile
from notifications.models import Notification
from notifications.services import notify

from .models import Acceptance, BloodRequest

Status = BloodRequest.Status
AccStatus = Acceptance.Status
NType = Notification.Type


class WorkflowError(Exception):
    """An action that the rules don't allow; str(exc) is shown to the user."""


# --------------------------------------------------------------------------- create / edit
@transaction.atomic
def create_request(requester, **fields):
    """Publish a request with status Open and notify matching donors (Module 6)."""
    req = BloodRequest.objects.create(requester=requester, status=Status.OPEN, **fields)
    notify_matching_donors(req)
    return req


def matching_donors(req):
    """Available donors with the same blood group in the same city, excluding the requester."""
    return (DonorProfile.objects
            .filter(user__blood_group=req.blood_group, user__city__iexact=req.city,
                    availability_status=DonorProfile.Availability.AVAILABLE, user__is_active=True)
            .exclude(user=req.requester)
            .select_related('user'))


def notify_matching_donors(req):
    donors = list(matching_donors(req))
    for profile in donors:
        notify(profile.user, NType.MATCHING_REQUEST,
               f'URGENT: {req.blood_group} Blood Needed!' if req.urgency != 'Normal'
               else f'{req.blood_group} Blood Needed',
               f'{req.units} unit(s) of {req.blood_group} required for {req.patient_name} '
               f'at {req.hospital_name}, {req.city}.',
               request=req)
    return len(donors)


def update_request(req, **fields):
    req.refresh_from_db()
    if not req.is_editable:
        raise WorkflowError('Only open requests can be edited.')
    for name, value in fields.items():
        setattr(req, name, value)
    req.save()
    return req


# --------------------------------------------------------------------------- donor actions
def acceptance_block_reason(req, user):
    """Why `user` can't accept `req` right now, or None if they can (Module 8 conditions)."""
    if req.requester_id == user.pk:
        return 'You cannot accept your own blood request.'
    if not hasattr(user, 'donor_profile'):
        return 'Only registered donors can accept requests. Turn on donor availability in your profile first.'
    if not req.is_accepting:
        return 'This request is no longer accepting new donors.'
    existing = req.acceptances.filter(donor=user).first()
    if existing and existing.status != AccStatus.WITHDRAWN:
        return 'You have already accepted this request.'
    return None


@transaction.atomic
def accept_request(req, donor, note='', confirmed_availability=False):
    req = BloodRequest.objects.select_for_update().get(pk=req.pk)
    reason = acceptance_block_reason(req, donor)
    if reason:
        raise WorkflowError(reason)
    if not confirmed_availability:
        raise WorkflowError('Please confirm medical eligibility.')

    acc = req.acceptances.filter(donor=donor).first()
    try:
        if acc:  # re-accepting after a withdrawal
            acc.status, acc.note = AccStatus.INTERESTED, note
            acc.save()
        else:
            acc = Acceptance.objects.create(request=req, donor=donor, note=note)
    except IntegrityError:
        raise WorkflowError('You have already accepted this request.')

    if req.status == Status.OPEN:
        req.status = Status.DONOR_INTERESTED
        req.save(update_fields=['status', 'updated_at'])

    notify(req.requester, NType.DONOR_ACCEPTED, 'New Donor Acceptance!',
           f'{donor.full_name} ({donor.blood_group or "?"}) is willing to donate for {req.patient_name}.',
           request=req)
    return acc


@transaction.atomic
def withdraw_acceptance(acc):
    acc.refresh_from_db()
    req = acc.request
    req.refresh_from_db()
    if not acc.can_withdraw:
        raise WorkflowError('This acceptance can no longer be withdrawn.')
    was_selected = acc.status == AccStatus.SELECTED
    acc.status = AccStatus.WITHDRAWN
    acc.save(update_fields=['status', 'updated_at'])

    if was_selected:
        req.selected_donor = None
        # Other donors who weren't picked become candidates again.
        req.acceptances.filter(status=AccStatus.NOT_SELECTED).update(status=AccStatus.INTERESTED)
    _recompute_waiting_status(req)
    req.save()

    notify(req.requester, NType.STATUS_CHANGED, 'Donor Withdrew',
           f'{acc.donor.full_name} withdrew from your request {req.code} for {req.patient_name}.'
           + (' Please select another donor.' if was_selected else ''),
           request=req)
    return acc


def _recompute_waiting_status(req):
    """Back to Open / Donor Interested when nobody is selected any more."""
    if req.selected_donor_id or req.is_closed:
        return
    has_interest = req.acceptances.filter(status=AccStatus.INTERESTED).exists()
    req.status = Status.DONOR_INTERESTED if has_interest else Status.OPEN


# --------------------------------------------------------------------------- requester actions
@transaction.atomic
def select_donor(req, acceptance):
    """Module 11: pick one interested donor; notify them and the others."""
    req.refresh_from_db()
    acceptance.refresh_from_db()
    if acceptance.request_id != req.pk:
        raise WorkflowError('That donor did not accept this request.')
    if req.status not in (Status.DONOR_INTERESTED, Status.DONOR_SELECTED):
        raise WorkflowError('A donor can only be selected before the request is in progress.')
    if acceptance.status not in (AccStatus.INTERESTED, AccStatus.NOT_SELECTED, AccStatus.SELECTED):
        raise WorkflowError('This donor is no longer available for this request.')
    if acceptance.status == AccStatus.SELECTED:
        return acceptance

    others = list(req.acceptances.filter(status__in=(AccStatus.INTERESTED, AccStatus.SELECTED))
                  .exclude(pk=acceptance.pk).select_related('donor'))
    for other in others:
        other.status = AccStatus.NOT_SELECTED
        other.save(update_fields=['status', 'updated_at'])
        notify(other.donor, NType.STATUS_CHANGED, 'Another Donor Was Selected',
               f'The requester for {req.patient_name} ({req.code}) selected another donor. '
               'Thank you for offering to help!', request=req)

    acceptance.status = AccStatus.SELECTED
    acceptance.save(update_fields=['status', 'updated_at'])
    req.status = Status.DONOR_SELECTED
    req.selected_donor = acceptance.donor
    req.save(update_fields=['status', 'selected_donor', 'updated_at'])

    notify(acceptance.donor, NType.REQUESTER_SELECTED, 'You Have Been Selected!',
           f'The requester for {req.patient_name} ({req.blood_group}) selected you as their donor!',
           request=req)
    return acceptance


def start_progress(req):
    req.refresh_from_db()
    if req.status != Status.DONOR_SELECTED:
        raise WorkflowError('Select a donor before moving the request to In Progress.')
    req.status = Status.IN_PROGRESS
    req.save(update_fields=['status', 'updated_at'])
    notify(req.selected_donor, NType.STATUS_CHANGED, 'Request Marked In Progress',
           f'Donation coordination is ongoing for {req.code} ({req.patient_name}).', request=req)
    return req


@transaction.atomic
def complete_request(req, donation_date=None):
    """Mark fulfilled; record the selected donor's donation in their history."""
    req.refresh_from_db()
    if req.is_closed:
        raise WorkflowError('This request is already closed.')
    req.status = Status.COMPLETED
    req.save(update_fields=['status', 'updated_at'])

    selected = req.acceptances.filter(status=AccStatus.SELECTED).select_related('donor').first()
    if selected:
        selected.status = AccStatus.COMPLETED
        selected.save(update_fields=['status', 'updated_at'])
        record_donation(selected.donor, req, donation_date or timezone.localdate())
        notify(selected.donor, NType.REQUEST_COMPLETED, 'Donation Completed – Thank You!',
               f'{req.code} for {req.patient_name} has been marked completed. '
               'Your donation was added to your history.', request=req)
    return req


def record_donation(donor, req, donation_date, units=1):
    DonationHistory.objects.create(donor=donor, request=req, hospital_name=req.hospital_name,
                                   donation_date=donation_date, units=units,
                                   blood_group=donor.blood_group or req.blood_group)
    profile, _ = DonorProfile.objects.get_or_create(user=donor)
    profile.total_donations += 1
    if not profile.last_donation_date or donation_date > profile.last_donation_date:
        profile.last_donation_date = donation_date
    profile.save()


@transaction.atomic
def cancel_request(req):
    req.refresh_from_db()
    if req.is_closed:
        raise WorkflowError('This request is already closed.')
    req.status = Status.CANCELLED
    req.save(update_fields=['status', 'updated_at'])
    for acc in req.acceptances.filter(status__in=(AccStatus.INTERESTED, AccStatus.SELECTED)).select_related('donor'):
        notify(acc.donor, NType.STATUS_CHANGED, 'Request Cancelled',
               f'{req.code} for {req.patient_name} was cancelled by the requester.', request=req)
    return req


def admin_set_status(req, new_status):
    """Admin override from the monitoring table; notifies the requester."""
    if new_status not in Status.values:
        raise WorkflowError('Unknown status.')
    if new_status == req.status:
        return req
    req.status = new_status
    if new_status in (Status.OPEN, Status.DONOR_INTERESTED):
        req.selected_donor = None
    req.save()
    notify(req.requester, NType.STATUS_CHANGED, 'Request Status Changed',
           f'An administrator changed the status of {req.code} to {new_status}.', request=req)
    return req
