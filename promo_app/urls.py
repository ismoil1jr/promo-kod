from django.urls import path
from django.contrib import admin
from . import views
from .views import (
    StatisticsView,
    WinnersListView,
    HealthCheckView,
    SMSWebhookView,
    PlayMobileStatusView,
    test_sms,
    SMSReceiveView,
    RandomPhoneView,
    WinnersDownloadView,
    WeeklyWinnersView
)
from .admin import admin_site

urlpatterns = [
    # API endpoints
    path("sms/webhoktest/", views.sms_webhook, name="sms_webhook"),
    path('sms/receive/', SMSReceiveView.as_view(), name='sms_receive'),
    path("send/", test_sms, name="send"),
    path("sms/webhook/", SMSWebhookView.as_view(), name="sms_webhook"),
    path("playmobile/status/", PlayMobileStatusView.as_view(), name="playmobile_status"),
    path("statistics/", StatisticsView.as_view(), name="api_statistics"),
    path("winners/", WinnersListView.as_view(), name="api_winners"),
    path("health/", HealthCheckView.as_view(), name="health_check"),
    
    path("api/random-phone/", RandomPhoneView.as_view(), name="api_random_phone"),
    path("random-phone/", RandomPhoneView.as_view(), name="random_phone"),
    path("admin/api/random-phone/", RandomPhoneView.as_view(), name="admin_random_phone"),
    
    # Admin APIs
    path("admin/api/download-winners/", WinnersDownloadView.as_view(), name="download_winners"),
    path("admin/api/weekly-winners/", WeeklyWinnersView.as_view(), name="weekly_winners"),

    # Admin panel
    path("admin/", admin_site.urls),
]