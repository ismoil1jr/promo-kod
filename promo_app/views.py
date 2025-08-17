from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.conf import settings
from django.db.models import Count
from django_ratelimit.decorators import ratelimit
from django.utils.decorators import method_decorator
from django.shortcuts import render
from datetime import timedelta
import json
import uuid
import requests
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import OutgoingSMS
import httpx
import logging
import re

from .models import PromoCode, SMSAttempt, PhoneNumberBlock, Winner
from .serializers import SMSRequestSerializer, SMSAttemptSerializer, WinnerSerializer
from .services import SMSService, RateLimitService, PromoCodeService
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

class SMSWebhookView(APIView):
    """SMS provider dan kelgan webhook so'rovlarini qayta ishlash"""
    
    @method_decorator(ratelimit(key='ip', rate='100/m', method='POST'))
    def post(self, request):
        try:
            # SMS provider dan kelgan ma'lumotlarni olish
            phone_number = request.data.get('from', '').strip()
            message = request.data.get('text', '').strip()
            
            if not phone_number or not message:
                return Response({
                    'error': 'Telefon raqam yoki xabar yo\'q'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            # Telefon raqamni tozalash
            phone_number = self.clean_phone_number(phone_number)
            
            # Rate limiting tekshirish
            rate_limit_service = RateLimitService()
            if rate_limit_service.is_blocked(phone_number):
                response_message = "⚠️ Ko'p urinish, keyinroq urinib ko'ring."
                self.log_attempt(phone_number, message, False, response_message, request)
                self.send_sms_response(phone_number, response_message)
                return Response({'message': 'Blocked'})
            
            # Promo kodni ajratib olish
            promo_code = self.extract_promo_code(message)
            if not promo_code:
                response_message = "❌ Kod noto'g'ri formatda, qayta urinib ko'ring."
                self.log_attempt(phone_number, message, False, response_message, request)
                rate_limit_service.increment_attempts(phone_number)
                self.send_sms_response(phone_number, response_message)
                return Response({'message': 'Invalid format'})
            
            # Promo kodni tekshirish va ishlatish
            promo_service = PromoCodeService()
            result = promo_service.validate_and_use_code(promo_code, phone_number)
            
            # Natijaga qarab javob tayyorlash
            if result['success']:
                response_message = "✅ Tabriklaymiz, siz ishtirokchisiz!"
                rate_limit_service.reset_attempts(phone_number)
                
                # G'olibni qo'shish (agar kerak bo'lsa)
                try:
                    used_promo = PromoCode.objects.get(code=promo_code, status='used')
                    Winner.objects.get_or_create(
                        phone_number=phone_number,
                        promo_code=used_promo,
                        defaults={
                            'prize_description': 'Ishtirokchi',
                            'is_notified': True
                        }
                    )
                except PromoCode.DoesNotExist:
                    pass
                    
            else:
                response_message = f"❌ {result['message']}"
                rate_limit_service.increment_attempts(phone_number)
            
            # Urinishni loglash
            self.log_attempt(phone_number, promo_code, result['success'], response_message, request)
            
            # SMS javob yuborish
            self.send_sms_response(phone_number, response_message)
            
            return Response({
                'success': result['success'],
                'message': response_message
            })
            
        except Exception as e:
            logger.error(f"SMS webhook error: {str(e)}")
            return Response({
                'error': 'Server xatoligi'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def clean_phone_number(self, phone):
        """Telefon raqamni tozalash"""
        phone = re.sub(r'[^\d+]', '', phone)
        if phone.startswith('998'):
            phone = '+' + phone
        elif phone.startswith('8') and len(phone) == 10:
            phone = '+998' + phone[1:]
        return phone
    
    def extract_promo_code(self, message):
        """Xabardan promo kodni ajratib olish"""
        # Faqat harflar va raqamlarni qoldirish
        code = re.sub(r'[^A-Za-z0-9]', '', message.upper())
        return code if len(code) >= 4 else None
    
    def log_attempt(self, phone, code, success, response, request):
        """Urinishni bazaga yozish"""
        SMSAttempt.objects.create(
            phone_number=phone,
            promo_code=code,
            is_successful=success,
            response_message=response,
            ip_address=self.get_client_ip(request)
        )
    
    def get_client_ip(self, request):
        """Mijozning IP manzilini olish"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
    
    def send_sms_response(self, phone_number, message):
        """SMS javob yuborish"""
        sms_service = SMSService()
        sms_service.send_sms_sync(phone_number, message)
@csrf_exempt
@require_POST
def send_sms(request):
    try:
        data = json.loads(request.body)
        # JSON ichidagi ma'lumotlarni ajratish
        message = data.get("messages", [])[0]
        phone = message.get("recipient")
        text = message.get("sms", {}).get("content", {}).get("text")

        if not phone or not text:
            return JsonResponse({"error": "Telefon raqam yoki xabar yo'q"}, status=400)

        # Shu yerda promo kod tekshirish logikasi bo'ladi
        return JsonResponse({
            "status": "success",
            "phone": phone,
            "text": text
        })

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


class StatisticsView(APIView):
    """Statistika ma'lumotlarini olish"""
    
    def get(self, request):
        try:
            # Asosiy statistikalar
            total_codes = PromoCode.objects.count()
            used_codes = PromoCode.objects.filter(status='used').count()
            active_codes = PromoCode.objects.filter(status='active').count()
            
            total_attempts = SMSAttempt.objects.count()
            successful_attempts = SMSAttempt.objects.filter(is_successful=True).count()
            
            # Oxirgi 24 soat statistikasi
            last_24h = timezone.now() - timedelta(hours=24)
            recent_attempts = SMSAttempt.objects.filter(created_at__gte=last_24h).count()
            recent_successful = SMSAttempt.objects.filter(
                created_at__gte=last_24h, 
                is_successful=True
            ).count()
            
            # Eng faol raqamlar
            top_phones = SMSAttempt.objects.values('phone_number').annotate(
                count=Count('id')
            ).order_by('-count')[:5]
            
            # Bloklangan raqamlar
            blocked_count = PhoneNumberBlock.objects.filter(
                blocked_until__gt=timezone.now()
            ).count()
            
            return Response({
                'total_codes': total_codes,
                'used_codes': used_codes,
                'active_codes': active_codes,
                'usage_rate': round((used_codes / total_codes * 100) if total_codes > 0 else 0, 2),
                'total_attempts': total_attempts,
                'successful_attempts': successful_attempts,
                'success_rate': round((successful_attempts / total_attempts * 100) if total_attempts > 0 else 0, 2),
                'recent_24h_attempts': recent_attempts,
                'recent_24h_successful': recent_successful,
                'blocked_numbers': blocked_count,
                'top_active_phones': list(top_phones),
            })
            
        except Exception as e:
            logger.error(f"Statistics error: {str(e)}")
            return Response({
                'error': 'Statistika olishda xatolik'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class WinnersListView(APIView):
    """G'oliblar ro'yxati"""
    
    def get(self, request):
        try:
            winners = Winner.objects.all().order_by('-selected_at')
            serializer = WinnerSerializer(winners, many=True)
            return Response({
                'winners': serializer.data,
                'total_winners': winners.count()
            })
        except Exception as e:
            logger.error(f"Winners list error: {str(e)}")
            return Response({
                'error': 'G\'oliblar ro\'yxatini olishda xatolik'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class HealthCheckView(APIView):
    """Tizim holatini tekshirish"""
    
    def get(self, request):
        return Response({
            'status': 'healthy',
            'timestamp': timezone.now(),
            'version': '1.0.0'
        })

# Admin dashboard view
def admin_dashboard_view(request):
    """Admin dashboard uchun ma'lumotlar"""
    
    # Statistikalar
    stats = {
        'total_codes': PromoCode.objects.count(),
        'used_codes': PromoCode.objects.filter(status='used').count(),
        'active_codes': PromoCode.objects.filter(status='active').count(),
        'expired_codes': PromoCode.objects.filter(status='expired').count(),
        'total_attempts': SMSAttempt.objects.count(),
        'successful_attempts': SMSAttempt.objects.filter(is_successful=True).count(),
        'unique_phones': SMSAttempt.objects.values('phone_number').distinct().count(),
        'blocked_phones': PhoneNumberBlock.objects.filter(blocked_until__gt=timezone.now()).count(),
        'winners_count': Winner.objects.count(),
    }
    
    # Bugungi statistika
    today = timezone.now().date()
    stats['today_attempts'] = SMSAttempt.objects.filter(created_at__date=today).count()
    stats['today_winners'] = Winner.objects.filter(selected_at__date=today).count()
    stats['active_phones'] = stats['unique_phones'] - stats['blocked_phones']
    stats['total_winners'] = stats['winners_count']
    
    # Muvaffaqiyat darajasi
    if stats['total_attempts'] > 0:
        stats['success_rate'] = round((stats['successful_attempts'] / stats['total_attempts']) * 100, 1)
    else:
        stats['success_rate'] = 0
    
    # So'nggi SMS'lar
    recent_sms = SMSAttempt.objects.order_by('-created_at')[:10]
    
    # So'nggi g'oliblar
    recent_winners = Winner.objects.order_by('-selected_at')[:5]
    
    # Haftalik statistika (dummy data)
    weekly_stats = [
        {'day': 'Du', 'count': 45, 'height': 45},
        {'day': 'Se', 'count': 67, 'height': 67},
        {'day': 'Ch', 'count': 23, 'height': 23},
        {'day': 'Pa', 'count': 89, 'height': 89},
        {'day': 'Ju', 'count': 56, 'height': 56},
        {'day': 'Sh', 'count': 78, 'height': 78},
        {'day': 'Ya', 'count': 34, 'height': 34},
    ]
    
    context = {
        'title': 'Boshqaruv Paneli',
        'stats': stats,
        'recent_sms': recent_sms,
        'recent_winners': recent_winners,
        'weekly_stats': weekly_stats,
        'system_load': 25,  # dummy data
    }
    
    return render(request, 'admin/index.html', context)
