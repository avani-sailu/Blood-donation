from django.contrib import admin

from .models import Acceptance, BloodRequest


class AcceptanceInline(admin.TabularInline):
    model = Acceptance
    extra = 0


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display = ['code', 'patient_name', 'blood_group', 'units', 'hospital_name', 'city', 'urgency', 'status',
                    'requester', 'created_at']
    list_filter = ['status', 'urgency', 'blood_group']
    search_fields = ['patient_name', 'hospital_name', 'city', 'requester__email']
    inlines = [AcceptanceInline]


@admin.register(Acceptance)
class AcceptanceAdmin(admin.ModelAdmin):
    list_display = ['request', 'donor', 'status', 'accepted_at']
    list_filter = ['status']
