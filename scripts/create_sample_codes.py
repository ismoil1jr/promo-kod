#!/usr/bin/env python
"""
Namuna promo kodlar yaratish skripti
"""

import os
import sys
import django
import random
import string
from datetime import datetime, timedelta

# Django sozlamalarini yuklash
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sms_promo_bot.settings')
django.setup()

from promo_app.models import PromoCode
from django.utils import timezone

def generate_promo_codes(count=100, prefix="SUPER", length=6):
    """Promo kodlar yaratish"""
    
    print(f"🚀 {count} ta promo kod yaratilmoqda...")
    
    # Mavjud kodlarni olish
    existing_codes = set(PromoCode.objects.values_list('code', flat=True))
    
    created_codes = []
    attempts = 0
    max_attempts = count * 10  # Cheksiz tsikldan qochish uchun
    
    while len(created_codes) < count and attempts < max_attempts:
        attempts += 1
        
        # Tasodifiy kod yaratish
        random_part = ''.join(random.choices(string.digits, k=length))
        code = f"{prefix}{random_part}"
        
        # Kod mavjud emasligini tekshirish
        if code not in existing_codes and code not in [c.code for c in created_codes]:
            # Yangi promo kod yaratish (expires_at ni o'rnatmaslik - abadiy faol)
            promo_code = PromoCode(
                code=code,
                status='active',
                description=f"Avtomatik yaratilgan kod - {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                # expires_at ni o'rnatmaslik - kod abadiy faol bo'ladi
            )
            created_codes.append(promo_code)
    
    # Kodlarni bazaga saqlash
    if created_codes:
        PromoCode.objects.bulk_create(created_codes)
        print(f"✅ {len(created_codes)} ta promo kod muvaffaqiyatli yaratildi!")
        
        # Namuna kodlarni ko'rsatish
        print("\n📋 Yaratilgan kodlardan namunalar:")
        for i, code in enumerate(created_codes[:10]):
            print(f"   {i+1}. {code.code}")
        
        if len(created_codes) > 10:
            print(f"   ... va yana {len(created_codes) - 10} ta kod")
    else:
        print("❌ Hech qanday kod yaratilmadi!")

def create_test_codes():
    """Test uchun maxsus kodlar yaratish"""
    
    test_codes = [
        {'code': 'TEST001', 'description': 'Test kodi 1'},
        {'code': 'TEST002', 'description': 'Test kodi 2'},
        {'code': 'TEST003', 'description': 'Test kodi 3'},
        {'code': 'DEMO123', 'description': 'Demo kod'},
        {'code': 'SAMPLE1', 'description': 'Namuna kod 1'},
    ]
    
    print("\n🧪 Test kodlari yaratilmoqda...")
    
    created_count = 0
    for test_code in test_codes:
        # Kod mavjud emasligini tekshirish
        if not PromoCode.objects.filter(code=test_code['code']).exists():
            PromoCode.objects.create(
                code=test_code['code'],
                status='active',
                description=test_code['description']
                # expires_at o'rnatilmagan - abadiy faol
            )
            created_count += 1
            print(f"   ✅ {test_code['code']} yaratildi")
        else:
            print(f"   ⚠️  {test_code['code']} allaqachon mavjud")
    
    print(f"\n✅ {created_count} ta test kod yaratildi!")

def show_statistics():
    """Kodlar statistikasini ko'rsatish"""
    
    total = PromoCode.objects.count()
    active = PromoCode.objects.filter(status='active').count()
    used = PromoCode.objects.filter(status='used').count()
    expired = PromoCode.objects.filter(status='expired').count()
    disabled = PromoCode.objects.filter(status='disabled').count()
    
    print(f"\n📊 Promo kodlar statistikasi:")
    print(f"   📦 Jami kodlar: {total}")
    print(f"   ✅ Faol kodlar: {active}")
    print(f"   🎯 Ishlatilgan: {used}")
    print(f"   ⏰ Muddati tugagan: {expired}")
    print(f"   🚫 O'chirilgan: {disabled}")
    
    if total > 0:
        usage_rate = (used / total) * 100
        print(f"   📈 Foydalanish darajasi: {usage_rate:.1f}%")

if __name__ == "__main__":
    print("🎯 Super Baraban Shou - Promo Kodlar Yaratish")
    print("=" * 50)
    
    # Joriy statistikani ko'rsatish
    show_statistics()
    
    # Foydalanuvchidan so'rash
    try:
        count = input("\n🔢 Nechta kod yaratmoqchisiz? (default: 50): ").strip()
        count = int(count) if count else 50
        
        if count <= 0:
            print("❌ Kod soni 0 dan katta bo'lishi kerak!")
            sys.exit(1)
        
        if count > 10000:
            print("⚠️  Juda ko'p kod! Maksimal 10,000 ta kod yaratish mumkin.")
            count = 10000
        
        # Kodlarni yaratish
        generate_promo_codes(count)
        
        # Test kodlarini yaratish
        create_test = input("\n🧪 Test kodlarini ham yaratishni xohlaysizmi? (y/n): ").strip().lower()
        if create_test in ['y', 'yes', 'ha', 'h']:
            create_test_codes()
        
        # Yangi statistikani ko'rsatish
        show_statistics()
        
        print(f"\n🎉 Jarayon tugallandi!")
        
    except KeyboardInterrupt:
        print("\n\n⚠️  Jarayon to'xtatildi!")
        sys.exit(0)
    except ValueError:
        print("❌ Noto'g'ri raqam kiritildi!")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Xatolik yuz berdi: {str(e)}")
        sys.exit(1)
