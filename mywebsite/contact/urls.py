# ============================================
# 5. contact/urls.py
# ============================================

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ContactInquiryViewSet, submit_contact

router = DefaultRouter()
router.register(r'inquiries', ContactInquiryViewSet, basename='inquiry')

app_name = 'contact'

urlpatterns = [
    path('', include(router.urls)),
    path('contact/', submit_contact, name='submit_contact'),
]