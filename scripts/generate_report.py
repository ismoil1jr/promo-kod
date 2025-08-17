#!/usr/bin/env python
"""
Hisobot yaratish skripti
"""
import os
import sys
import django
from datetime import datetime, timedelta
import csv

# Django sozlamalarini yuklash
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sms_promo_bot.settings')
django.setup()

from promo_app.models import PromoCode, SMSAttempt, Winner
from django.db.models import Count, Q
from django.utils import timezone

def generate_daily_report():
    """Kunlik hisobot yaratish"""
    today = timezone.now().date()
    yesterday = today - timedelta(days=1)
    
    print(f"📊 {yesterday} kunlik hisobot yaratilmoqda...")
    
    # Kecha yaratilgan kodlar
    codes_created = PromoCode.objects.filter(
        created_at__date=yesterday
    ).count()
    
    # Kecha ishlatilgan kodlar
    codes_used = PromoCode.objects.filter(
        used_at__date=yesterday
    ).count()
    
    # Kecha SMS urinishlar
    attempts_yesterday = SMSAttempt.objects.filter(
        created_at__date=yesterday
    )
    
    total_attempts = attempts_yesterday.count()
    successful_attempts = attempts_yesterday.filter(is_successful=True).count()
    
    # Eng faol raqamlar
    top_phones = attempts_yesterday.values('phone_number').annotate(
        count=Count('id')
    ).order_by('-count')[:5]
    
    # G'oliblar
    winners_yesterday = Winner.objects.filter(
        selected_at__date=yesterday
    ).count()
    
    # Hisobotni chop etish
    print(f"\n📅 {yesterday} KUNLIK HISOBOT")
    print("=" * 50)
    print(f"🎫 Yaratilgan kodlar: {codes_created}")
    print(f"✅ Ishlatilgan kodlar: {codes_used}")
    print(f"📱 Jami SMS urinishlar: {total_attempts}")
    print(f"🎯 Muvaffaqiyatli urinishlar: {successful_attempts}")
    
    if total_attempts > 0:
        success_rate = (successful_attempts / total_attempts) * 100
        print(f"📈 Muvaffaqiyat darajasi: {success_rate:.1f}%")
    
    print(f"🏆 Tanlangan g'oliblar: {winners_yesterday}")
    
    if top_phones:
        print(f"\n📞 Eng faol telefon raqamlar:")
        for i, phone in enumerate(top_phones, 1):
            print(f"   {i}. {phone['phone_number']} - {phone['count']} urinish")
    
    # CSV hisobotni yaratish
    report_filename = f"reports/daily_report_{yesterday.strftime('%Y%m%d')}.csv"
    os.makedirs('reports', exist_ok=True)
    
    with open(report_filename, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Parametr', 'Qiymat'])
        writer.writerow(['Sana', yesterday])
        writer.writerow(['Yaratilgan kodlar', codes_created])
        writer.writerow(['Ishlatilgan kodlar', codes_used])
        writer.writerow(['Jami SMS urinishlar', total_attempts])
        writer.writerow(['Muvaffaqiyatli urinishlar', successful_attempts])
        writer.writerow(['Muvaffaqiyat darajasi (%)', f"{success_rate:.1f}" if total_attempts > 0 else "0"])
        writer.writerow(['Tanlangan g\'oliblar', winners_yesterday])
        
        writer.writerow([])
        writer.writerow(['Eng faol raqamlar', 'Urinishlar soni'])
        for phone in top_phones:
            writer.writerow([phone['phone_number'], phone['count']])
    
    print(f"\n💾 CSV hisobot saqlandi: {report_filename}")

def generate_weekly_report():
    """Haftalik hisobot yaratish"""
    today = timezone.now().date()
    week_ago = today - timedelta(days=7)
    
    print(f"\n📊 Oxirgi 7 kun hisoboti ({week_ago} - {today})")
    print("=" * 50)
    
    # Haftalik statistikalar
    week_attempts = SMSAttempt.objects.filter(
        created_at__date__gte=week_ago
    )
    
    total_attempts = week_attempts.count()
    successful_attempts = week_attempts.filter(is_successful=True).count()
    unique_phones = week_attempts.values('phone_number').distinct().count()
    
    codes_used_week = PromoCode.objects.filter(
        used_at__date__gte=week_ago
    ).count()
    
    winners_week = Winner.objects.filter(
        selected_at__date__gte=week_ago
    ).count()
    
    print(f"📱 Jami SMS urinishlar: {total_attempts}")
    print(f"🎯 Muvaffaqiyatli urinishlar: {successful_attempts}")
    print(f"📞 Noyob telefon raqamlar: {unique_phones}")
    print(f"✅ Ishlatilgan kodlar: {codes_used_week}")
    print(f"🏆 Tanlangan g'oliblar: {winners_week}")
    
    if total_attempts > 0:
        success_rate = (successful_attempts / total_attempts) * 100
        print(f"📈 Haftalik muvaffaqiyat darajasi: {success_rate:.1f}%")

if __name__ == "__main__":
    generate_daily_report()
    generate_weekly_report()
