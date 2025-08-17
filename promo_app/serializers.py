from rest_framework import serializers
from .models import PromoCode, SMSAttempt, Winner

class PromoCodeSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromoCode
        fields = ['code', 'status', 'created_at', 'expires_at', 'used_at', 'used_by']
        read_only_fields = ['used_at', 'used_by']

class SMSAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSAttempt
        fields = ['phone_number', 'promo_code', 'is_successful', 'response_message', 'created_at']
        read_only_fields = ['created_at']

class SMSRequestSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)
    message = serializers.CharField(max_length=160)
    
    def validate_phone_number(self, value):
        # Telefon raqam formatini tekshirish
        import re
        if not re.match(r'^\+?998\d{9}$', value.replace(' ', '').replace('-', '')):
            raise serializers.ValidationError("Telefon raqam formati noto'g'ri")
        return value.replace(' ', '').replace('-', '')

class WinnerSerializer(serializers.ModelSerializer):
    promo_code_text = serializers.CharField(source='promo_code.code', read_only=True)
    
    class Meta:
        model = Winner
        fields = ['phone_number', 'promo_code_text', 'selected_at', 'prize_description', 'is_notified']
