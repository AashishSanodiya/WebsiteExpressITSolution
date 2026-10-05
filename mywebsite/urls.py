# urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('pages.urls')),
    path('', include('portfolios.urls')),  # ← PORTFOLIOS APP KA URL
    path('api/', include('contact.urls')),
    path('api/ai/', include('ai_core.urls')),  # ← AI CORE API ENDPOINTS
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)