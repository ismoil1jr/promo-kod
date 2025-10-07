# promo_app/urls.py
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
    WeeklyWinnersView,
)
from .admin import admin_site

urlpatterns = [
    # === API endpoints ===
    path("api/sms/webhooktest/", views.sms_webhook, name="sms_webhook_test"),
    path("api/sms/receive/", SMSReceiveView.as_view(), name="sms_receive"),
    path("api/send/", test_sms, name="send_sms"),
    path("api/sms/webhook/", SMSWebhookView.as_view(), name="sms_webhook"),
    path("api/playmobile/status/", PlayMobileStatusView.as_view(), name="playmobile_status"),
    path("api/statistics/", StatisticsView.as_view(), name="api_statistics"),
    path("api/winners/", WinnersListView.as_view(), name="api_winners"),
    path("api/health/", HealthCheckView.as_view(), name="health_check"),

    # 🎯 Tasodifiy raqam tanlash (asosiy API)
    path("api/random-phone/", RandomPhoneView.as_view(), name="random_phone"),

    # 🧩 Admin uchun alohida API’lar (admin bilan to‘qnashmaydigan qilib)
    path("api/admin-random-phone/", RandomPhoneView.as_view(), name="admin_random_phone"),
    path("api/download-winners/", WinnersDownloadView.as_view(), name="download_winners"),
    path("api/weekly-winners/", WeeklyWinnersView.as_view(), name="weekly_winners"),

    # === Django Admin panel ===
    path("admin/", admin_site.urls),
]
