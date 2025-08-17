#!/usr/bin/env python
"""
Muddati tugagan kodlarni tozalash skripti
"""
import os
import sys
import django
from datetime import datetime

# Django sozlamalarini yuklash
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sms_promo_bot.settings')
django.setup()

from promo_app.models import PromoCode
from django.utils import timezone

def cleanup_expired_codes():
    """Muddati tugagan kodlarni tozalash"""
    print("🧹 Muddati tugagan kodlar tozalanmoqda...")
    
    # Muddati tugagan kodlarni topish
    expired_codes = PromoCode.objects.filter(
        expires_at__lt=timezone.now(),
        status='active'
    )
    
    expired_count = expired_codes.count()
    
    if expired_count > 0:
        # Holatni 'expired' ga o'zgartirish
        expired_codes.update(status='expired')
        print(f"✅ {expired_count} ta kod 'expired' holatiga o'tkazildi")
        
        # Batafsil ma'lumot
        for code in expired_codes[:10]:  # Faqat birinchi 10 tasini ko'rsatish
            print(f"   - {code.code} (tugagan: {code.expires_at})")
        
        if expired_count > 10:
            print(f"   ... va yana {expired_count - 10} ta kod")
    else:
        print("✅ Muddati tugagan kodlar topilmadi")
    
    # Statistika
    total_codes = PromoCode.objects.count()
    active_codes = PromoCode.objects.filter(status='active').count()
    expired_codes_total = PromoCode.objects.filter(status='expired').count()
    used_codes = PromoCode.objects.filter(status='used').count()
    
    print(f"\n📊 Hozirgi statistika:")
    print(f"   Jami kodlar: {total_codes}")
    print(f"   Faol kodlar: {active_codes}")
    print(f"   Muddati tugagan: {expired_codes_total}")
    print(f"   Ishlatilgan: {used_codes}")

if __name__ == "__main__":
    cleanup_expired_codes()
