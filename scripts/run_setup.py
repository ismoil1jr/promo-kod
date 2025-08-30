#!/usr/bin/env python
"""
Tizimni to'liq sozlash skripti
"""
import os
import sys
import django
from datetime import datetime, timedelta
import random
import string

# Django sozlamalarini yuklash
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sms_promo_bot.settings')
django.setup()

from django.core.management import execute_from_command_line
from promo_app.models import PromoCode, SystemSettings

def run_migrations():
    """Migration'larni ishga tushirish"""
    print("🔄 Migration'lar ishga tushirilmoqda...")
    execute_from_command_line(['manage.py', 'makemigrations'])
    execute_from_command_line(['manage.py', 'migrate'])
    print("✅ Migration'lar muvaffaqiyatli bajarildi!")

def create_sample_data():
    """Namuna ma'lumotlarni yaratish"""
    print("📊 Namuna ma'lumotlar yaratilmoqda...")
    
    # Sample promo codes
    sample_codes = [
        'WELCOME2024', 'PROMO123', 'WIN100', 'LUCKY777', 'BONUS50',
        'SALE2024', 'DISCOUNT25', 'GIFT100', 'SPECIAL99', 'MEGA50'
    ]
    
    created_count = 0
    for code in sample_codes:
        if not PromoCode.objects.filter(code=code).exists():
            PromoCode.objects.create(
                code=code,
                status='active',
                description=f'Sample promo code: {code}'
            )
            created_count += 1
    
    print(f"✅ {created_count} ta namuna promo kod yaratildi!")

def setup_system_settings():
    """Tizim sozlamalarini o'rnatish"""
    print("⚙️ Tizim sozlamalari o'rnatilmoqda...")
    
    default_settings = [
        ('sms_api_url', 'https://api.sms.uz/api/v1/send', 'SMS API URL'),
        ('sms_api_token', 'your-api-token-here', 'SMS API Token'),
        ('sms_from_number', '1005', 'SMS yuboruvchi raqam'),
        ('max_attempts_per_phone', '5', 'Maksimal urinishlar soni'),
        ('rate_limit_period', '3600', 'Rate limit muddati (soniya)'),
        ('success_message', 'Tabriklaymiz, sizning kodingiz tastiqlandi!', 'Muvaffaqiyatli xabar'),
        ('invalid_code_message', ' Kod noto\'g\'ri, qayta urinib ko\'ring.', 'Noto\'g\'ri kod xabari'),
        ('used_code_message', '🔁 Bu kod ishlatilgan.', 'Ishlatilgan kod xabari'),
        ('expired_code_message', '⏰ Kod muddati tugagan.', 'Muddati tugagan kod xabari'),
        ('rate_limit_message', '⚠️ Ko\'p urinish, keyinroq urinib ko\'ring.', 'Rate limit xabari'),
    ]
    
    created_count = 0
    for key, value, description in default_settings:
        setting, created = SystemSettings.objects.get_or_create(
            key=key,
            defaults={'value': value, 'description': description}
        )
        if created:
            created_count += 1
    
    print(f"✅ {created_count} ta tizim sozlamasi yaratildi!")

def create_superuser():
    """Superuser yaratish"""
    print("👤 Superuser yaratilmoqda...")
    try:
        execute_from_command_line(['manage.py', 'createsuperuser', '--noinput', '--username', 'admin', '--email', 'admin@example.com'])
        print("✅ Superuser yaratildi! (Username: admin)")
    except:
        print("ℹ️ Superuser allaqachon mavjud yoki yaratishda xatolik")

def main():
    """Asosiy setup funksiyasi"""
    print("🚀 SMS Promo Bot tizimi sozlanmoqda...")
    print("=" * 50)
    
    try:
        # 1. Migration'larni ishga tushirish
        run_migrations()
        
        # 2. Namuna ma'lumotlarni yaratish
        create_sample_data()
        
        # 3. Tizim sozlamalarini o'rnatish
        setup_system_settings()
        
        # 4. Superuser yaratish
        create_superuser()
        
        print("\n" + "=" * 50)
        print("🎉 Tizim muvaffaqiyatli sozlandi!")
        print("\n📋 Keyingi qadamlar:")
        print("1. .env faylini sozlang")
        print("2. SMS API ma'lumotlarini kiriting")
        print("3. python manage.py runserver - serverni ishga tushiring")
        print("4. http://localhost:8000/api/admin/ - admin panelga kiring")
        print("\n🔐 Admin ma'lumotlari:")
        print("   Username: admin")
        print("   Password: admin123 (o'zgartirishni unutmang!)")
        
    except Exception as e:
        print(f" Xatolik: {str(e)}")
        return False
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
