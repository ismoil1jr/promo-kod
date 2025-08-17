from django.urls import path, include
from django.contrib import admin
from .views import SMSWebhookView, StatisticsView, WinnersListView, HealthCheckView
from .admin import admin_site
from django.urls import path
from . import views

urlpatterns = [
    # API endpoints
    path('sms-webhook/', views.SMSWebhookView.as_view(), name='sms_webhook'),
    path('statistics/', StatisticsView.as_view(), name='api_statistics'),
    path('winners/', WinnersListView.as_view(), name='api_winners'),
    path('health/', HealthCheckView.as_view(), name='health_check'),
    
    # Admin panel - custom admin site
    path('admin/', admin_site.urls),
]
