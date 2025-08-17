import httpx
import logging
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
from .models import PromoCode, PhoneNumberBlock

logger = logging.getLogger(__name__)

class SMSService:
    """SMS yuborish xizmati"""
    
    def __init__(self):
        self.api_url = settings.SMS_API_URL
        self.api_token = settings.SMS_API_TOKEN
        self.from_number = settings.SMS_FROM_NUMBER
    
    async def send_sms(self, phone_number, message):
        """SMS yuborish"""
        try:
            async with httpx.AsyncClient() as client:
                payload = {
                    'token': self.api_token,
                    'from': self.from_number,
                    'to': phone_number,
                    'text': message
                }
                
                response = await client.post(self.api_url, json=payload, timeout=10)
                
                if response.status_code == 200:
                    logger.info(f"SMS sent successfully to {phone_number}")
                    return True
                else:
                    logger.error(f"SMS sending failed: {response.status_code} - {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"SMS service error: {str(e)}")
            return False
    
    def send_sms_sync(self, phone_number, message):
        """Sinxron SMS yuborish"""
        try:
            with httpx.Client() as client:
                payload = {
                    'token': self.api_token,
                    'from': self.from_number,
                    'to': phone_number,
                    'text': message
                }
                
                response = client.post(self.api_url, json=payload, timeout=10)
                
                if response.status_code == 200:
                    logger.info(f"SMS sent successfully to {phone_number}")
                    return True
                else:
                    logger.error(f"SMS sending failed: {response.status_code} - {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"SMS service error: {str(e)}")
            return False

class RateLimitService:
    """Rate limiting xizmati"""
    
    def __init__(self):
        self.max_attempts = settings.MAX_ATTEMPTS_PER_PHONE
        self.block_period = settings.RATE_LIMIT_PERIOD
    
    def is_blocked(self, phone_number):
        """Telefon raqam bloklanganmi tekshirish"""
        try:
            block = PhoneNumberBlock.objects.filter(phone_number=phone_number).first()
            if block and block.is_blocked():
                return True
            return False
        except Exception as e:
            logger.error(f"Rate limit check error: {str(e)}")
            return False
    
    def increment_attempts(self, phone_number):
        """Urinishlar sonini oshirish"""
        try:
            block, created = PhoneNumberBlock.objects.get_or_create(
                phone_number=phone_number,
                defaults={
                    'attempt_count': 0,
                    'blocked_until': timezone.now()
                }
            )
            
            block.attempt_count += 1
            
            if block.attempt_count >= self.max_attempts:
                block.blocked_until = timezone.now() + timedelta(seconds=self.block_period)
                logger.warning(f"Phone {phone_number} blocked for {self.block_period} seconds")
            
            block.save()
            
        except Exception as e:
            logger.error(f"Increment attempts error: {str(e)}")
    
    def reset_attempts(self, phone_number):
        """Urinishlar sonini nolga tushirish"""
        try:
            PhoneNumberBlock.objects.filter(phone_number=phone_number).delete()
        except Exception as e:
            logger.error(f"Reset attempts error: {str(e)}")

class PromoCodeService:
    """Promo kod xizmati"""
    
    def validate_and_use_code(self, code, phone_number):
        """Promo kodni tekshirish va ishlatish"""
        try:
            # Kodni bazadan qidirish (case-insensitive)
            promo_code = PromoCode.objects.filter(code__iexact=code).first()
            
            if not promo_code:
                return {
                    'success': False,
                    'message': "Kod noto'g'ri, qayta urinib ko'ring."
                }
            
            # Kod allaqachon ishlatilganmi
            if promo_code.status == 'used':
                return {
                    'success': False,
                    'message': "Bu kod allaqachon ishlatilgan."
                }
            
            # Kod o'chirilganmi
            if promo_code.status == 'disabled':
                return {
                    'success': False,
                    'message': "Kod noto'g'ri, qayta urinib ko'ring."
                }
            
            # Kod muddati tugaganmi (faqat expires_at o'rnatilgan bo'lsa)
            if promo_code.expires_at and promo_code.expires_at < timezone.now():
                # Statusni yangilash
                promo_code.status = 'expired'
                promo_code.save()
                return {
                    'success': False,
                    'message': "Kod muddati tugagan."
                }
            
            # Kod faol va ishlatilishi mumkin
            if promo_code.status == 'active':
                # Kodni ishlatish
                promo_code.status = 'used'
                promo_code.used_at = timezone.now()
                promo_code.used_by = phone_number
                promo_code.save()
                
                return {
                    'success': True,
                    'message': "Tabriklaymiz! Siz ishtirokchiga aylandingiz!"
                }
            
            # Boshqa holatlar uchun
            return {
                'success': False,
                'message': "Kod faol emas."
            }
                
        except Exception as e:
            logger.error(f"Promo code validation error: {str(e)}")
            return {
                'success': False,
                'message': "Server xatoligi."
            }
    
    def get_code_statistics(self):
        """Kodlar statistikasi"""
        try:
            total = PromoCode.objects.count()
            used = PromoCode.objects.filter(status='used').count()
            active = PromoCode.objects.filter(status='active').count()
            expired = PromoCode.objects.filter(status='expired').count()
            
            return {
                'total': total,
                'used': used,
                'active': active,
                'expired': expired,
                'usage_rate': round((used / total * 100) if total > 0 else 0, 2)
            }
        except Exception as e:
            logger.error(f"Code statistics error: {str(e)}")
            return {}

