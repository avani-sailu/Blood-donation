import re
from datetime import date

from django import forms
from django.conf import settings
from django.contrib.auth import authenticate, password_validation

from bloodconnect.choices import BloodGroup

from .models import User, normalize_phone

PHONE_RE = re.compile(r'^\+?[\d\s\-()]{10,20}$')
REQUIRED = 'Please fill in all required fields.'


def validate_phone(value):
    value = (value or '').strip()
    digits = re.sub(r'\D', '', value)
    if not PHONE_RE.match(value) or not 10 <= len(digits) <= 13:
        raise forms.ValidationError('Please enter a valid phone number (10–13 digits).')
    return value


class SignupForm(forms.Form):
    """PRD Module 2. Messages match the prototype's toasts."""

    full_name = forms.CharField(max_length=150, error_messages={'required': 'Full name is required.'})
    email = forms.EmailField(error_messages={'required': 'Email address is required.',
                                             'invalid': 'Please enter a valid email address.'})
    phone = forms.CharField(max_length=20, error_messages={'required': 'Phone number is required.'})
    password = forms.CharField(widget=forms.PasswordInput, strip=False,
                               error_messages={'required': 'Password is required.'})
    confirm_password = forms.CharField(widget=forms.PasswordInput, strip=False,
                                       error_messages={'required': 'Please confirm your password.'})
    date_of_birth = forms.DateField(error_messages={'required': 'Date of birth is required.',
                                                    'invalid': 'Please enter a valid date.'})
    gender = forms.ChoiceField(choices=User.Gender.choices, error_messages={'required': 'Gender is required.'})
    blood_group = forms.ChoiceField(choices=BloodGroup.choices,
                                    error_messages={'required': 'Please select your blood group.'})
    state = forms.CharField(max_length=80, error_messages={'required': 'State is required.'})
    district = forms.CharField(max_length=80, error_messages={'required': 'District is required.'})
    city = forms.CharField(max_length=80, error_messages={'required': 'City is required.'})
    address = forms.CharField(max_length=255, required=False)
    is_donor = forms.BooleanField(required=False)

    def clean_full_name(self):
        return ' '.join(self.cleaned_data['full_name'].split())

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_phone(self):
        phone = validate_phone(self.cleaned_data['phone'])
        if User.objects.filter(phone_normalized=normalize_phone(phone)).exists():
            raise forms.ValidationError('An account with this phone number already exists.')
        return phone

    def clean_date_of_birth(self):
        dob = self.cleaned_data['date_of_birth']
        if dob >= date.today():
            raise forms.ValidationError('Date of birth must be in the past.')
        return dob

    def clean(self):
        cleaned = super().clean()
        pw, confirm = cleaned.get('password'), cleaned.get('confirm_password')
        if pw and confirm and pw != confirm:
            self.add_error('confirm_password', 'Passwords do not match.')
        if pw:
            try:
                password_validation.validate_password(
                    pw, User(email=cleaned.get('email', ''), full_name=cleaned.get('full_name', '')))
            except forms.ValidationError as exc:
                self.add_error('password', exc)
        dob = cleaned.get('date_of_birth')
        if cleaned.get('is_donor') and dob:
            age = User(date_of_birth=dob).age
            if age is not None and age < 18:
                self.add_error('is_donor', 'You must be at least 18 years old to register as a donor.')
        return cleaned


class LoginForm(forms.Form):
    """PRD Module 3: email *or* phone number plus password."""

    identifier = forms.CharField(max_length=254, error_messages={'required': 'Please enter your email or phone number.'})
    password = forms.CharField(widget=forms.PasswordInput, strip=False,
                               error_messages={'required': 'Please enter your password.'})
    remember_me = forms.BooleanField(required=False, initial=True)

    def __init__(self, request=None, *args, **kwargs):
        self.request, self.user = request, None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        identifier, password = cleaned.get('identifier', '').strip(), cleaned.get('password')
        if identifier and password:
            self.user = authenticate(self.request, username=identifier, password=password)
            if self.user is None:
                raise forms.ValidationError('Invalid email/phone or password. Please try again.')
        return cleaned


class ProfileForm(forms.ModelForm):
    """PRD Module 16: edit profile, contact details, donor availability."""

    is_available = forms.BooleanField(required=False, label='Available for Emergency Blood Donation')

    class Meta:
        model = User
        fields = ['full_name', 'phone', 'blood_group', 'state', 'district', 'city', 'address', 'avatar']
        error_messages = {
            'full_name': {'required': 'Full name is required.'},
            'phone': {'required': 'Phone number is required.'},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['blood_group'].required = True
        profile = getattr(self.instance, 'donor_profile', None)
        self.fields['is_available'].initial = bool(profile and profile.is_available)

    def clean_phone(self):
        phone = validate_phone(self.cleaned_data['phone'])
        clash = User.objects.filter(phone_normalized=normalize_phone(phone)).exclude(pk=self.instance.pk)
        if clash.exists():
            raise forms.ValidationError('An account with this phone number already exists.')
        return phone

    def clean_avatar(self):
        avatar = self.cleaned_data.get('avatar')
        if avatar and hasattr(avatar, 'size'):
            if avatar.size > settings.UPLOAD_MAX_BYTES:
                raise forms.ValidationError('Profile picture must be 2 MB or smaller.')
            ext = avatar.name.rsplit('.', 1)[-1].lower()
            if ext not in ('jpg', 'jpeg', 'png', 'gif', 'webp'):
                raise forms.ValidationError('Please upload a JPG, PNG, GIF or WEBP image.')
        return avatar
