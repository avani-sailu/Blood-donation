from django import forms
from django.utils import timezone

from accounts.forms import validate_phone

from .models import BloodRequest


class BloodRequestForm(forms.ModelForm):
    """PRD Module 6."""

    class Meta:
        model = BloodRequest
        fields = ['patient_name', 'blood_group', 'units', 'required_date', 'urgency', 'hospital_name',
                  'contact_number', 'city', 'district', 'hospital_address', 'description']
        error_messages = {
            'patient_name': {'required': 'Patient name is required.'},
            'blood_group': {'required': 'Please select the required blood group.'},
            'units': {'required': 'Required units must be between 1 and 20.'},
            'required_date': {'required': 'Required date is required.', 'invalid': 'Please enter a valid date.'},
            'hospital_name': {'required': 'Hospital name is required.'},
            'contact_number': {'required': 'Contact number is required.'},
            'city': {'required': 'City is required.'},
            'urgency': {'required': 'Please choose an urgency level.'},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['district'].required = False
        self.fields['hospital_address'].required = False

    def clean_units(self):
        units = self.cleaned_data['units']
        if not 1 <= units <= 20:
            raise forms.ValidationError('Required units must be between 1 and 20.')
        return units

    def clean_required_date(self):
        value = self.cleaned_data['required_date']
        # Editing an older request keeps its original date valid.
        original = self.instance.required_date if self.instance.pk else None
        if value < timezone.localdate() and value != original:
            raise forms.ValidationError('Required date cannot be in the past.')
        return value

    def clean_contact_number(self):
        return validate_phone(self.cleaned_data['contact_number'])


class AcceptForm(forms.Form):
    note = forms.CharField(required=False, max_length=1000, widget=forms.Textarea)
    confirm_eligibility = forms.BooleanField(required=False)


class RequestFilterForm(forms.Form):
    """GET filters for the feed; unknown select values are ignored."""

    q = forms.CharField(required=False)
    blood_group = forms.CharField(required=False)
    urgency = forms.CharField(required=False)
    status = forms.CharField(required=False)
    city = forms.CharField(required=False)
    district = forms.CharField(required=False)
