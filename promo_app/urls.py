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
    RandomStatisticsAPI,
    DeleteWinnerAPI,
    ExportWinnersAPI,
)
from .admin import admin_site

urlpatterns = [
    # === API endpoints ===
    path("sms/webhooktest/", views.sms_webhook, name="sms_webhook_test"),
    path("send/", test_sms, name="send_sms"),
    path("sms/webhook/", SMSWebhookView.as_view(), name="sms_webhook"),
    path("sms/receive/", SMSReceiveView.as_view(), name="sms_receive"),
    path("playmobile/status/", PlayMobileStatusView.as_view(), name="playmobile_status"),
    path("statistics/", StatisticsView.as_view(), name="api_statistics"),
    path("winners/", WinnersListView.as_view(), name="api_winners"),
    path("health/", HealthCheckView.as_view(), name="health_check"),
    path("api/winners-list/", WinnersListView.as_view(), name="admin_winners_list"),
    # 🎯 Tasodifiy raqam tanlash (asosiy API)
    path("random-phone/", RandomPhoneView.as_view(), name="random_phone"),

    # 🧩 Admin uchun alohida API’lar (admin bilan to‘qnashmaydigan qilib)
    path("admin-random-phone/", RandomPhoneView.as_view(), name="admin_random_phone"),
    path("download-winners/", WinnersDownloadView.as_view(), name="download_winners"),
    path("weekly-winners/", WeeklyWinnersView.as_view(), name="weekly_winners"),
    path("api/random-statistics/", RandomStatisticsAPI.as_view(), name="random_statistics"),
    path("api/delete-winner/", DeleteWinnerAPI.as_view(), name="delete_winner"),
    path("api/export-winners-<str:report_type>/", ExportWinnersAPI.as_view(), name="export_winners"),

    # === Django Admin panel ===
    path("admin/", admin_site.urls),
]
