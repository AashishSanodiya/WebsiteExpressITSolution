# ============================================
# 1. contact/models.py
# ============================================

from django.db import models

class ContactInquiry(models.Model):
    SERVICE_CHOICES = [
        ('website-development', 'Website Development'),
        ('ecommerce', 'E-Commerce Development'),
        ('seo', 'SEO Services'),
        ('digital-marketing', 'Digital Marketing'),
        ('mobile-app', 'Mobile App Development'),
        ('business-consulting', 'Business Consulting'),
        ('domain-hosting', 'Domain & Hosting'),
        ('maintenance', 'Website Maintenance'),
        ('content-writing', 'Content Writing'),
        ('graphic-design', 'Graphic Design'),
        ('other', 'Other Services'),
    ]

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    address = models.CharField(max_length=255)
    business_name = models.CharField(max_length=150)
    service = models.CharField(max_length=50, choices=SERVICE_CHOICES)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'Contact Inquiries'

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

