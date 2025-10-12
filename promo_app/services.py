import uuid
import random
import string
from datetime import datetime, timedelta
from .models import PromoCode, SMSAttempt
from django.utils import timezone
from django.conf import settings

class PromoCodeService:
    """Promo kod bilan ishlash uchun servis"""

    @staticmethod
    def generate_code(length=8):
        """
        8 harfli random kod yaratadi
        0, O, 1, I, B, 8 raqamlarini chiqarilmaydi
        """
        chars = "2345679ACDEFGHJKLMNPQRSTUVWXYZ"
        return ''.join(random.choice(chars) for _ in range(length))

    @staticmethod
    def create_bulk_codes(count=10):
        codes = []
        for _ in range(count):
            code = PromoCodeService.generate_code()
            promo = PromoCode.objects.create(code=code)
            codes.append(promo)
        return codes

    @staticmethod
    def validate_code(code_str):
        try:
            promo = PromoCode.objects.get(code=code_str)
            return promo.is_valid()
        except PromoCode.DoesNotExist:
            return False

class SMSService:
    """SMS yuborish va loglash uchun servis"""

    def __init__(self, api_url=None, login=None, password=None):
        self.api_url = api_url or settings.SMS_API_URL
        self.login = login or settings.SMS_API_LOGIN
        self.password = password or settings.SMS_API_PASSWORD

    def send_sms(self, phone_number, text, originator="2600"):
        import uuid
        from django.utils import timezone
        import requests

        message_id = str(uuid.uuid4())

        # tashqi API ga POST qilish (real integratsiya)
        payload = {
            "recipient": phone_number,
            "message-id": message_id,
            "sms": {
                "originator": originator,
                "content": {"text": text}
            }
        }
        auth = (self.login, self.password)
        response = requests.post(self.api_url, json=payload, auth=auth)

        success = response.status_code == 200
        sms = SMSAttempt.objects.create(
            phone_number=phone_number,
            promo_code="DEMO",
            is_successful=success,
            response_message=response.text,
            message_id=message_id,
            originator=originator,
            received_at=timezone.now()
        )
        return {"message_id": message_id, "status": "sent" if success else "failed"}

class RateLimitService:
    """Ratelimit tekshirish"""

    MAX_ATTEMPTS = 5
    BLOCK_HOURS = 1

    @staticmethod
    def check_limit(phone_number):
        """
        Agar urinishlar MAX_ATTEMPTS dan ko'p bo'lsa, bloklaydi
        """
        from .models import PhoneNumberBlock, SMSAttempt
        attempts = SMSAttempt.objects.filter(phone_number=phone_number,
                                             created_at__gte=timezone.now() - timedelta(hours=1))
        if attempts.count() >= RateLimitService.MAX_ATTEMPTS:
            block_until = timezone.now() + timedelta(hours=RateLimitService.BLOCK_HOURS)
            PhoneNumberBlock.objects.update_or_create(
                phone_number=phone_number,
                defaults={"blocked_until": block_until, "attempt_count": attempts.count()}
            )
            return False
        return True
