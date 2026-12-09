"""Small factories shared by the app test suites."""
from datetime import timedelta
from itertools import count

from django.utils import timezone

from accounts.models import User
from blood_requests import services
from donors.models import DonorProfile

PASSWORD = 'Str0ng!Pass'
_seq = count(1)


def make_user(donor=False, **extra):
    n = next(_seq)
    fields = dict(email=f'user{n}@example.com', full_name=f'User {n}', phone=f'+91 90000 {n:05d}',
                  blood_group='O+', city='Mumbai', state='Maharashtra', district='Mumbai Suburban')
    fields.update(extra)
    user = User.objects.create_user(password=PASSWORD, **fields)
    if donor:
        DonorProfile.objects.create(user=user)
    return user


def make_request(requester, **extra):
    fields = dict(patient_name='Patient', blood_group='O+', units=2, hospital_name='City Hospital',
                  hospital_address='SV Road', district='Mumbai Suburban', city='Mumbai',
                  required_date=timezone.localdate() + timedelta(days=2), contact_number='+91 98765 43210',
                  urgency='Critical', description='Needed urgently')
    fields.update(extra)
    return services.create_request(requester, **fields)


def request_form_data(**extra):
    data = dict(patient_name='Ramesh Kumar', blood_group='B+', units='2',
                required_date=(timezone.localdate() + timedelta(days=1)).isoformat(), urgency='Urgent',
                hospital_name='Lilavati Hospital', contact_number='+91 98765 43210', city='Mumbai',
                district='Mumbai Suburban', hospital_address='Bandra West', description='ICU patient')
    data.update(extra)
    return data
