import random
import string
from django.utils import timezone
from promo_app.models import PromoCode


class PromoCodeService:
    @staticmethod
    def generate_random_code(length=8):
        """
        0, O, 1, I, B, 8 belgilarini ishlatmaymiz.
        """
        allowed_chars = ''.join(
            ch for ch in string.ascii_uppercase + string.digits
            if ch not in ['0', 'O', '1', 'I', 'B', '8']
        )
        return ''.join(random.choice(allowed_chars) for _ in range(length))

    @staticmethod
    def create_codes(quantity=1, length=8, created_by=None):
        """
        Bir nechta promo kod yaratib DB ga yozadi.
        """
        codes = []
        for _ in range(quantity):
            code_str = PromoCodeService.generate_random_code(length)
            promo = PromoCode.objects.create(
                code=code_str,
                is_used=False,
                created_by=created_by,
                created_at=timezone.now()
            )
            codes.append(promo)
        return codes

    @staticmethod
    def validate_code(code):
        try:
            promo = PromoCode.objects.get(code=code)
            if promo.is_used:
                return False, "Kod allaqachon ishlatilgan."
            return True, "Kod yaroqli."
        except PromoCode.DoesNotExist:
            return False, "Kod topilmadi."

    @staticmethod
    def mark_as_used(code, used_by=None):
        """
        Kod ishlatilgan deb belgilaydi.
        """
        try:
            promo = PromoCode.objects.get(code=code)
            if not promo.is_used:
                promo.is_used = True
                promo.used_by = used_by
                promo.used_at = timezone.now()
                promo.save()
                return True, "Kod muvaffaqiyatli ishlatildi."
            return False, "Kod allaqachon ishlatilgan."
        except PromoCode.DoesNotExist:
            return False, "Kod topilmadi."
