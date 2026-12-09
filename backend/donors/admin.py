from django.contrib import admin

from .models import DonationHistory, DonationInterest, DonorProfile


@admin.register(DonorProfile)
class DonorProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'blood_group', 'availability_status', 'total_donations', 'last_donation_date']
    list_filter = ['availability_status', 'user__blood_group']
    search_fields = ['user__full_name', 'user__email', 'user__city']


@admin.register(DonationHistory)
class DonationHistoryAdmin(admin.ModelAdmin):
    list_display = ['donor', 'hospital_name', 'donation_date', 'units', 'blood_group', 'status']
    list_filter = ['status', 'blood_group']


@admin.register(DonationInterest)
class DonationInterestAdmin(admin.ModelAdmin):
    list_display = ['user', 'blood_group', 'preferred_location', 'availability_date', 'created_at']
