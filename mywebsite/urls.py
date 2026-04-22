# urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('accounts.urls')),
    path('', include('pages.urls')),      # ← pages pehle — api/diagnosis* yahan match hoga
    path('', include('portfolios.urls')),
    path('api/contact/', include('contact.urls')),  # ← contact ko alag prefix do
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)