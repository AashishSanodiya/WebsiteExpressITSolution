# ============================================
# 4. contact/admin.py
# ============================================

from django.contrib import admin
from .models import ContactInquiry

@admin.register(ContactInquiry)
class ContactInquiryAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'email', 'phone', 'service', 'created_at', 'is_read')
    list_filter = ('service', 'created_at', 'is_read')
    search_fields = ('first_name', 'last_name', 'email', 'business_name', 'phone')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Personal Information', {
            'fields': ('first_name', 'last_name', 'email', 'phone')
        }),
        ('Business Information', {
            'fields': ('business_name', 'address', 'service')
        }),
        ('Inquiry Details', {
            'fields': ('description', 'is_read')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at'),
        }),
    )