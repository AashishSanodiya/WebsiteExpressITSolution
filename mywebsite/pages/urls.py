from django.urls import path
from . import views

urlpatterns = [
    # path('', views.index, name='home'),  # ✅ home, NOT index
    path('auth/', views.auth, name='auth'),
    path('contact/', views.contact, name='contact'),
    
    # ✅ PORTFOLIO ROUTES - BILKUL THEEK
    path('portfolio/', views.portfolio_detail, name='portfolio_list'),  # List page - http://localhost:8000/portfolio/
    path('portfolio/<int:id>/', views.portfolio_detail, name='portfolio_detail_view'),  # Detail page - http://localhost:8000/portfolio/1/
    
    # Services
    path('services/', views.services, name='services'),
    path('service/web-development/', views.service_detail_webdevelopment, name='web_development'),
    path('service/seo/', views.service_detail_seo_digitalmarketing, name='seo'),
    path('service/business-development/', views.service_detail_businessdevelopment, name='business_development'),
    path('service/consultation/', views.service_detail_consultation, name='consultation'),
    path('service/ui-ux/', views.service_detail_uiuxdesign, name='ui_ux'),
    path('service/data-optimization/', views.service_detail_data_optimization, name='data_optimization'),
    path('service/digital-marketing/', views.service_detail_DigitalMarketing, name='digital_marketing'),
    path('service/ecommerce/', views.service_detail_ecommerce, name='ecommerce'),
    path('service/mobile-app/', views.service_detail_mobileapp, name='mobile_app'),
    path('service/cloud-hosting/', views.service_detail_cloudhosting, name='cloud_hosting'),
    path('service/custom-software/', views.service_detail_customsoftwaredevelopment, name='custom_software'),
    path('service/contentwriting/', views.service_detail_contentwriting, name='content_writing'),
    path('service/maintenance/', views.service_detail_maintainance_support, name='maintenance'),
    
    # Other Pages
    path('about/', views.about, name='about'),
    path('terminal/', views.terminalaai, name='terminal'),
    
    # AI Terminal APIs
    path('api/ai-reply/', views.ai_reply, name='ai_reply'),
    path('terminal/', views.terminalaai, name='terminal'),

    # ── NEW: Business Doctor URLs ─────────────────────────
    path('business-doctor/', views.start_diagnosis, name='business_doctor'),
    path('api/diagnosis/', views.save_diagnosis, name='save_diagnosis'),
    path('api/diagnosis-report/', views.generate_report, name='generate_report'),
    path('api/lead-capture/', views.lead_capture, name='lead_capture'),
    path('report/<int:id>/', views.view_report, name='view_report'),

    path('report/<int:id>/pdf/', views.download_pdf, name='download_pdf'),
]