from rest_framework import serializers
from .models import SMSAttempt, Winner, PromoCode

class SMSAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSAttempt
        fields = [
            "id",
            "phone_number",
            "promo_code",
            "is_successful",
            "response_message",
            "is_valid",
            "created_at",
            "ip_address",
            "region",
            "message_id",
            "originator",
            "received_at"
        ]
        read_only_fields = ["id", "created_at", "region"]

class WinnerSerializer(serializers.ModelSerializer):
    promo_code = serializers.CharField(source="promo_code.code", read_only=True)
    
    class Meta:
        model = Winner
        fields = [
            "id",
            "phone_number",
            "promo_code",
            "selected_at",
            "prize_description",
            "is_notified"
        ]
        read_only_fields = ["id", "selected_at", "is_notified"]

class PromoCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromoCode
        fields = [
            "id",
            "code",
            "status",
            "created_at",
            "expires_at",
            "used_at",
            "used_by",
            "description"
        ]
        read_only_fields = ["id", "created_at", "used_at", "used_by"]
