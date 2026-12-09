from django import forms
from django.utils import timezone

from .models import DonationInterest


class DonationInterestForm(forms.ModelForm):
    """PRD Module 13."""

    class Meta:
        model = DonationInterest
        fields = ['blood_group', 'preferred_location', 'availability_date', 'contact_preference', 'additional_info']
        error_messages = {
            'blood_group': {'required': 'Please select your blood group.'},
            'preferred_location': {'required': 'Preferred location is required.'},
            'availability_date': {'required': 'Availability date is required.',
                                  'invalid': 'Please enter a valid date.'},
        }

    def clean_availability_date(self):
        value = self.cleaned_data['availability_date']
        if value < timezone.localdate():
            raise forms.ValidationError('Availability date cannot be in the past.')
        return value
