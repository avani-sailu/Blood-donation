"""Demo data ported from the prototype's js/storage.js seed lists.

Everything is created through the same services the views use, so statuses,
acceptances and notifications are consistent. Dates are relative to today so the
demo always looks current.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from donors.models import DonationHistory, DonationInterest, DonorProfile
from messaging.models import Message
from messaging.services import send_message, start_conversation
from notifications.models import Notification

from . import services
from .models import Acceptance, BloodRequest

DEMO_PASSWORD = 'Demo@1234'

DEMO_USERS = [
    dict(key='john', email='john@example.com', full_name='John Doe', phone='+91 98765 43210', blood_group='O+',
         state='Maharashtra', district='Mumbai Suburban', city='Mumbai', address='402 Sunrise Heights, Andheri West',
         gender='Male', dob='1992-05-14', donor=dict(total=3, last_days_ago=191, lat=19.1197, lng=72.8468)),
    dict(key='sarah', email='sarah@example.com', full_name='Sarah Jenkins', phone='+91 98220 12345', blood_group='A+',
         state='Maharashtra', district='Mumbai City', city='Mumbai', address='15 Marine Drive, Colaba',
         gender='Female', dob='1995-08-22', role='donor', donor=dict(total=4, last_days_ago=121, lat=18.9388, lng=72.8258)),
    dict(key='admin', email='admin@bloodconnect.org', full_name='Dr. Rajesh Sharma', phone='+91 99999 88888',
         blood_group='B+', state='Delhi', district='New Delhi', city='Delhi', address='AIIMS Campus, Ansari Nagar',
         gender='Male', dob='1980-03-12', role='admin'),
    dict(key='david', email='david@example.com', full_name='David Miller', phone='+91 98450 67890', blood_group='B+',
         state='Karnataka', district='Bangalore Urban', city='Bangalore', address='78 Koramangala 4th Block',
         gender='Male', dob='1991-11-30', role='donor', donor=dict(total=6, last_days_ago=86, lat=12.9352, lng=77.6245)),
    dict(key='priya', email='priya@example.com', full_name='Priya Patel', phone='+91 98111 22334', blood_group='AB-',
         state='Maharashtra', district='Pune', city='Pune', address='12 Shivaji Nagar, FC Road',
         gender='Female', dob='1996-04-18'),
    dict(key='vikram', email='vikram@example.com', full_name='Vikram Rao', phone='+91 97333 44556', blood_group='O-',
         state='Maharashtra', district='Mumbai Suburban', city='Mumbai', address='204 Powai Lake View',
         gender='Male', dob='1988-09-05', role='donor', donor=dict(total=9, last_days_ago=142, lat=19.1176, lng=72.9060)),
]
DEMO_EMAILS = [u['email'] for u in DEMO_USERS]

DEMO_REQUESTS = [
    dict(key='r101', requester='john', patient_name='Aarav Sharma', blood_group='O+', units=2,
         hospital_name='City Care Hospital', hospital_address='SV Road, Andheri West', district='Mumbai Suburban',
         city='Mumbai', required_in=1, contact_number='+91 98765 43210', urgency='Critical', days_ago=0.6,
         description='Patient undergoing emergency cardiac surgery tomorrow morning. Immediate O+ blood required.'),
    dict(key='r102', requester='priya', patient_name='Meera Nair', blood_group='A+', units=1,
         hospital_name='Apollo Hospital', hospital_address='Bannerghatta Road', district='Bangalore Urban',
         city='Bangalore', required_in=2, contact_number='+91 98111 22334', urgency='Urgent', days_ago=0.8,
         description='Required for scheduled chemotherapy platelet support treatment.'),
    dict(key='r103', requester='john', patient_name='Rahul Verma', blood_group='B+', units=3,
         hospital_name='Lilavati Hospital', hospital_address='Bandra Reclamation, Bandra West',
         district='Mumbai Suburban', city='Mumbai', required_in=0, contact_number='+91 98765 43210',
         urgency='Critical', days_ago=1.4,
         description='Accident trauma patient in ICU. Urgent transfusion needed immediately.'),
    dict(key='r104', requester='priya', patient_name='Ananya Sen', blood_group='AB-', units=1,
         hospital_name='Fortis Hospital', hospital_address='Sector 10A, Vashi', district='Thane', city='Navi Mumbai',
         required_in=6, contact_number='+91 98111 22334', urgency='Normal', days_ago=2,
         description='Planned orthopaedic hip replacement surgery next week.'),
    dict(key='r105', requester='john', patient_name='Kavita Reddy', blood_group='O-', units=2,
         hospital_name='Manipal Hospital', hospital_address='98 HAL Old Airport Road', district='Bangalore Urban',
         city='Bangalore', required_in=1, contact_number='+91 98765 43210', urgency='Urgent', days_ago=3,
         description='Transfusion for Thalassemia major patient.'),
    dict(key='r106', requester='priya', patient_name='Rohan Kulkarni', blood_group='B-', units=2,
         hospital_name='Ruby Hall Clinic', hospital_address='Sassoon Road', district='Pune', city='Pune',
         required_in=-9, contact_number='+91 98111 22334', urgency='Critical', days_ago=10,
         description='Emergency trauma transfusion successfully completed.'),
]


def _ago(days):
    return timezone.now() - timedelta(days=days)


@transaction.atomic
def load_demo_data(reset=False, stdout=None):
    """Create the six prototype accounts and their requests, chats and history.

    With reset=True the demo accounts (and everything they own) are deleted first.
    Returns the dict of users keyed by short name.
    """
    User = get_user_model()
    if reset:
        User.objects.filter(email__in=DEMO_EMAILS).delete()
    if User.objects.filter(email__in=DEMO_EMAILS).exists():
        if stdout:
            stdout.write('Demo accounts already exist; use --reset to recreate them.')
        return {u['key']: User.objects.filter(email=u['email']).first() for u in DEMO_USERS}

    today = timezone.localdate()
    users = {}
    for spec in DEMO_USERS:
        role = spec.get('role', 'user')
        user = User(email=spec['email'], full_name=spec['full_name'], phone=spec['phone'],
                    blood_group=spec['blood_group'], state=spec['state'], district=spec['district'],
                    city=spec['city'], address=spec['address'], gender=spec['gender'],
                    date_of_birth=spec['dob'], role=role,
                    is_staff=role == 'admin', is_superuser=role == 'admin')
        user.set_password(DEMO_PASSWORD)  # bypasses validators on purpose (demo only)
        user.save()
        if spec.get('donor'):
            d = spec['donor']
            DonorProfile.objects.create(user=user, total_donations=d['total'],
                                        last_donation_date=today - timedelta(days=d['last_days_ago']),
                                        latitude=d['lat'], longitude=d['lng'])
        users[spec['key']] = user

    # Earlier donations that aren't tied to a request on the platform.
    for key, hospital, days in (('sarah', 'Lilavati Hospital', 121), ('david', 'Manipal Hospital', 86),
                                ('john', 'KEM Hospital, Parel', 191)):
        DonationHistory.objects.create(donor=users[key], hospital_name=hospital,
                                       donation_date=today - timedelta(days=days),
                                       blood_group=users[key].blood_group)

    reqs = {}
    for spec in DEMO_REQUESTS:
        spec = dict(spec)
        key, requester = spec.pop('key'), users[spec.pop('requester')]
        days_ago = spec.pop('days_ago')
        spec['required_date'] = today + timedelta(days=spec.pop('required_in'))
        req = services.create_request(requester, **spec)
        BloodRequest.objects.filter(pk=req.pk).update(created_at=_ago(days_ago))
        reqs[key] = req

    def accept(req_key, donor_key, note, hours_after):
        req = BloodRequest.objects.get(pk=reqs[req_key].pk)
        acc = services.accept_request(req, users[donor_key], note, confirmed_availability=True)
        Acceptance.objects.filter(pk=acc.pk).update(accepted_at=req.created_at + timedelta(hours=hours_after))
        return acc

    accept('r101', 'sarah', 'I am available tomorrow morning at 8:30 AM at City Care Hospital.', 0.7)
    a103 = accept('r103', 'david', 'In Mumbai today, can donate immediately at Lilavati Hospital.', 0.75)
    services.select_donor(BloodRequest.objects.get(pk=reqs['r103'].pk), a103)
    a105 = accept('r105', 'vikram', 'Universal donor O-, happy to assist Kavita.', 0.7)
    services.select_donor(BloodRequest.objects.get(pk=reqs['r105'].pk), a105)
    services.start_progress(BloodRequest.objects.get(pk=reqs['r105'].pk))
    a106 = accept('r106', 'david', 'Can reach Ruby Hall within the hour.', 0.5)
    r106 = BloodRequest.objects.get(pk=reqs['r106'].pk)
    services.select_donor(r106, a106)
    services.complete_request(r106, donation_date=today - timedelta(days=9))

    # Conversations from the prototype.
    chats = [
        ('r101', 'sarah', [
            ('sarah', 'Hello John! I saw your urgent request for O+ blood at City Care Hospital. I am ready to donate.', 50),
            ('john', 'Thank you so much Sarah! The surgery is scheduled tomorrow at 9:00 AM. '
                     'Can you reach the hospital blood bank by 8:30 AM?', 45),
            ('sarah', 'Yes absolutely, I will be there at 8:30 AM sharp. I will carry my Aadhaar card and donor card.', 40),
        ]),
        ('r103', 'david', [
            ('david', 'Hi John, I am currently at Lilavati Hospital waiting near the 2nd-floor blood bank.', 1500),
            ('john', 'Doctor Dr. Mehta is coordinating. Meeting you there now, thank you so much!', 1498),
        ]),
    ]
    for req_key, donor_key, lines in chats:
        req = reqs[req_key]
        conv = start_conversation(users['john'], users[donor_key], request=req)
        for i, (sender_key, text, minutes_ago) in enumerate(lines):
            msg = send_message(conv, users[sender_key], text)
            is_last_incoming = i == len(lines) - 1 and sender_key != 'john'
            Message.objects.filter(pk=msg.pk).update(sent_at=timezone.now() - timedelta(minutes=minutes_ago),
                                                     is_read=not is_last_incoming)
        type(conv).objects.filter(pk=conv.pk).update(updated_at=timezone.now() - timedelta(minutes=lines[-1][2]))

    DonationInterest.objects.create(user=users['sarah'], blood_group='A+', city='Mumbai',
                                    preferred_location='Andheri / Bandra / South Mumbai',
                                    availability_date=today + timedelta(days=5),
                                    contact_preference='In-App Messaging',
                                    additional_info='Eligible regular donor, hemoglobin 13.5 g/dL.')
    DonationInterest.objects.create(user=users['vikram'], blood_group='O-', city='Mumbai',
                                    preferred_location='Powai / Ghatkopar / Thane',
                                    availability_date=today + timedelta(days=8),
                                    contact_preference='Phone Call & WhatsApp',
                                    additional_info='Universal donor ready for weekend emergency donations.')

    # Back-date notifications to their request, then mark everything older than a day
    # as read so the demo shows a realistic mix of read and unread.
    demo_notes = Notification.objects.filter(user__email__in=DEMO_EMAILS)
    for n in demo_notes.filter(request__isnull=False).select_related('request'):
        Notification.objects.filter(pk=n.pk).update(created_at=n.request.created_at + timedelta(hours=1))
    demo_notes.filter(created_at__lt=timezone.now() - timedelta(days=1)).update(is_read=True)
    demo_notes.filter(user=users['john'], type__in=('donor_accepted', 'new_message'), request=reqs['r101']) \
        .update(is_read=False, created_at=timezone.now() - timedelta(minutes=40))
    return users
