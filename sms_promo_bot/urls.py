from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from promo_app.admin import admin_site  # Custom admin site

urlpatterns = [
    path('admin/', admin_site.urls),  # Custom admin site
    path('api/', include('promo_app.urls')),  # API va custom admin
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
