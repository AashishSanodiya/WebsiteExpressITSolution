from django.urls import path
from . import views

urlpatterns = [
    # Main Pages
    path('', views.index, name='home'),
    path('auth/', views.auth, name='auth'),
    path('contact/', views.contact, name='contact'),
    
    # ✅ PORTFOLIO ROUTES - THEEK HAI
    path('portfolio/', views.portfolio_list, name='portfolio_list'),  # Portfolio list page
    path('portfolio/<int:id>/', views.portfolio_detail_view, name='portfolio_detail_view'),  # Detail page
    
    # API Routes
    path('api/portfolio/', views.portfolio_api, name='portfolio_api'),  # API - sab portfolios
    path('api/portfolio/<int:id>/', views.portfolio_detail_api, name='portfolio_detail_api'),  # API - ek portfolio
    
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
    path('service/content-writing/', views.service_detail_contentwriting, name='content_writing'),
    path('service/maintainance/', views.service_detail_maintainance_support, name='maintainance'),
    
    # Other Pages
    path('about/', views.about, name='about'),
    path('terminal/', views.terminalaai, name='terminal'),
    
    # AI Terminal APIs
    path('api/ai-reply/', views.ai_terminal_response, name='ai_reply'),
    path('api/clear-chat/', views.clear_chat, name='clear_chat'),
    path('api/terminal-health/', views.terminal_health_check, name='health'),
]