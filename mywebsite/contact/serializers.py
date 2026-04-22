# ============================================
# 2. contact/serializers.py
# ============================================

from rest_framework import serializers
from .models import ContactInquiry

class ContactInquirySerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactInquiry
        fields = [
            'id', 'first_name', 'last_name', 'email', 'phone',
            'address', 'business_name', 'service', 'description',
            'created_at', 'is_read'
        ]
        read_only_fields = ['id', 'created_at']