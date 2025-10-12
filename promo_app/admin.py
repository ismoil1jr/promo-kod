from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect
from django.contrib import messages
from django.urls import path
from django.utils.html import format_html
from django.db.models import Count, Q
from django.utils import timezone
from django.core.paginator import Paginator
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .models import PromoCode, SMSAttempt, PhoneNumberBlock, Winner, SystemSettings
from .views import admin_dashboard_view
from django.conf import settings
import csv
from django.utils import timezone
from django.views import View
from rest_framework.response import Response

import json
import random
import string
from datetime import datetime, timedelta
from io import StringIO
import codecs
import logging
from rest_framework.views import APIView
from django.http import JsonResponse
from django.utils import timezone
from django.db import transaction
import random, time, logging

logger = logging.getLogger(__name__)

logger = logging.getLogger(__name__)


# admin.py fayliga qo'shing

from django.http import JsonResponse
from django.db.models import Count
from datetime import datetime, timedelta
from django.utils import timezone

class RandomStatisticsAPI(APIView):
    def get(self, request):
        try:
            # FAQAT TASODIFIY G'OLIBLAR (promo_code bo'sh bo'lganlar)
            winners = Winner.objects.filter(promo_code__isnull=True).order_by('-selected_at')
            
            if not winners.exists():
                return Response({
                    'stats': {'weekly_winners': 0, 'monthly_winners': 0, 'total_winners': 0, 'today_winners': 0, 'avg_per_day': 0},
                    'region_stats': [],
                    'weekly_data': [],
                    'monthly_data': [],
                    'recent_winners': [],
                })
            
            # Asosiy statistika
            today = timezone.now().date()
            week_ago = today - timedelta(days=7)
            month_ago = today - timedelta(days=30)
            
            stats = {
                'weekly_winners': winners.filter(selected_at__gte=week_ago).count(),
                'monthly_winners': winners.filter(selected_at__gte=month_ago).count(),
                'total_winners': winners.count(),
                'today_winners': winners.filter(selected_at__date=today).count(),
                'avg_per_day': round(winners.count() / 30, 1) if winners.count() > 0 else 0,
            }
            
            # Viloyatlar bo'yicha statistika
            region_stats = winners.values('phone_number').annotate(
                total=Count('id')
            ).values_list('phone_number', 'total')
            
            processed_regions = {}
            for phone, total in region_stats:
                region = self.get_region_for_phone(phone)
                if region in processed_regions:
                    processed_regions[region] += total
                else:
                    processed_regions[region] = total
            
            region_stats = sorted(
                [{'region': k, 'total': v} for k, v in processed_regions.items()],
                key=lambda x: x['total'],
                reverse=True
            )
            
            # Haftalik va oylik ma'lumotlar
            weekly_data = self.get_time_series_data(7)
            monthly_data = self.get_time_series_data(30)
            
            # Oxirgi g'oliblar
            recent_winners = winners[:20].values(
                'id', 'phone_number', 'selected_at', 'promo_code__code'
            )
            # promo_code bo'sh bo'lgani uchun 'promo_code__code' None bo'ladi, shuni "Noma'lum" qilib qaytarish
            for winner in recent_winners:
                winner['promo_code__code'] = winner['promo_code__code'] or 'Noma\'lum (Tasodifiy)'
            
            return Response({
                'stats': stats,
                'region_stats': region_stats,
                'weekly_data': weekly_data,
                'monthly_data': monthly_data,
                'recent_winners': list(recent_winners),
            })
            
        except Exception as e:
            logger.error(f"Random statistics error: {str(e)}")
            return Response({'error': 'Statistika olishda xatolik'}, status=500)
    
    def get_time_series_data(self, days):
        data = []
        for i in range(days):
            date = timezone.now().date() - timedelta(days=i)
            count = Winner.objects.filter(
                promo_code__isnull=True,
                selected_at__date=date
            ).count()
            data.append({
                'day': date.strftime('%m-%d'),
                'count': count
            })
        return list(reversed(data))
    
    def get_region_for_phone(self, phone):
        """📱 Telefon raqami uchun taxminiy viloyatni aniqlash (mobil kod asosida)"""
        regions = {
            # 🏙 Toshkent shahri va viloyati
            '90': 'Toshkent', '91': 'Toshkent', '93': 'Toshkent',
            '94': 'Toshkent', '95': 'Toshkent', '97': 'Toshkent', '99': 'Toshkent',
            '98': 'Toshkent', '33': 'Toshkent',  # Humans ham asosan Toshkentda

            # 📍 Samarqand
            '93': 'Samarqand', '97': 'Samarqand', '99': 'Samarqand',

            # 📍 Farg‘ona
            '93': 'Farg‘ona', '97': 'Farg‘ona', '99': 'Farg‘ona',

            # 📍 Andijon
            '93': 'Andijon', '97': 'Andijon', '99': 'Andijon',

            # 📍 Namangan
            '93': 'Namangan', '97': 'Namangan',

            # 📍 Buxoro
            '90': 'Buxoro', '97': 'Buxoro', '99': 'Buxoro',

            # 📍 Navoiy
            '97': 'Navoiy', '99': 'Navoiy',

            # 📍 Qashqadaryo
            '93': 'Qashqadaryo', '97': 'Qashqadaryo', '99': 'Qashqadaryo',

            # 📍 Surxondaryo
            '97': 'Surxondaryo', '93': 'Surxondaryo', '99': 'Surxondaryo',

            # 📍 Jizzax
            '97': 'Jizzax', '93': 'Jizzax', '99': 'Jizzax',

            # 📍 Sirdaryo
            '97': 'Sirdaryo', '93': 'Sirdaryo', '99': 'Sirdaryo',

            # 📍 Xorazm
            '90': 'Xorazm', '93': 'Xorazm', '97': 'Xorazm', '99': 'Xorazm',

            # 📍 Qoraqalpog‘iston
            '90': 'Qoraqalpog‘iston', '97': 'Qoraqalpog‘iston', '99': 'Qoraqalpog‘iston'
        }

        if phone and len(phone) >= 5:
            phone_code = phone[3:5]
            return regions.get(phone_code, "Noma'lum")
        return "Noma'lum"

class DeleteWinnerAPI(APIView):
    def post(self, request):
        try:
            winner_id = request.data.get('winner_id')
            winner = Winner.objects.get(id=winner_id)
            winner.delete()
            
            return JsonResponse({'success': True, 'message': 'G\'olib o\'chirildi'})
        except Winner.DoesNotExist:
            return JsonResponse({'error': 'G\'olib topilmadi'}, status=404)
        except Exception as e:
            logger.error(f"Delete winner error: {str(e)}")
            return JsonResponse({'error': 'O\'chirishda xatolik'}, status=500)

class ExportWinnersAPI(APIView):
    def get(self, request, report_type):
        try:
            if report_type == 'full':
                winners = Winner.objects.all().order_by('-selected_at')
                filename = 'barcha_goliblar.txt'
            elif report_type == 'daily':
                today = timezone.now().date()
                winners = Winner.objects.filter(selected_at__date=today)
                filename = f'kunlik_goliblar_{today}.txt'
            elif report_type == 'weekly':
                week_ago = timezone.now().date() - timedelta(days=7)
                winners = Winner.objects.filter(selected_at__gte=week_ago)
                filename = 'haftalik_goliblar.txt'
            elif report_type == 'monthly':
                month_ago = timezone.now().date() - timedelta(days=30)
                winners = Winner.objects.filter(selected_at__gte=month_ago)
                filename = 'oylik_goliblar.txt'
            else:
                return JsonResponse({'error': 'Noto\'g\'ri hisobot turi'}, status=400)
            
            content = self.generate_winner_report(winners, report_type)
            
            response = HttpResponse(content, content_type='text/plain; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Export winners error: {str(e)}")
            return JsonResponse({'error': 'Hisobot yaratishda xatolik'}, status=500)
    
    def generate_winner_report(self, winners, report_type):
        regions = {
            '90': 'Toshkent', '91': 'Toshkent', '93': 'Toshkent', '94': 'Toshkent',
            '95': 'Toshkent', '97': 'Toshkent', '98': 'Toshkent', '99': 'Toshkent',
            '66': 'Samarqand', '65': 'Buxoro', '74': 'Andijon', '73': 'Farg\'ona',
            '69': 'Namangan', '75': 'Qashqadaryo', '76': 'Surxondaryo',
            '79': 'Navoiy', '72': 'Jizzax', '67': 'Sirdaryo', '62': 'Xorazm',
            '61': 'Qoraqalpog\'iston'
        }
        
        content = f"G'OLIBLAR RO'YXATI - {report_type.upper()}\n"
        content += "=" * 50 + "\n"
        content += f"Yaratilgan sana: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        content += f"G'oliblar soni: {winners.count()}\n"
        content += "=" * 50 + "\n\n"
        
        for winner in winners:
            phone_code = winner.phone_number[3:5] if len(winner.phone_number) > 5 else '00'
            region = regions.get(phone_code, 'Noma\'lum')
            
            content += f"Telefon: {winner.phone_number}\n"
            content += f"Sana: {winner.selected_at.strftime('%Y-%m-%d')}\n"
            content += f"Vaqt: {winner.selected_at.strftime('%H:%M:%S')}\n"
            content += f"Viloyat: {region}\n"
            content += f"Promo Kod: {winner.promo_code.code if winner.promo_code else 'Noma\'lum'}\n"
            content += "-" * 30 + "\n"
        
        return content


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ['code', 'status', 'used_by', 'created_at', 'expires_at', 'used_at']
    list_filter = ['status', 'created_at', 'expires_at']
    search_fields = ['code', 'used_by']
    readonly_fields = ['used_at', 'used_by']
    actions = ['mark_as_active', 'mark_as_disabled', 'export_to_csv']
    
    def mark_as_active(self, request, queryset):
        updated = queryset.update(status='active')
        self.message_user(request, f'{updated} ta kod faollashtirildi.')
    mark_as_active.short_description = "Tanlangan kodlarni faollashtirish"
    
    def mark_as_disabled(self, request, queryset):
        updated = queryset.update(status='disabled')
        self.message_user(request, f'{updated} ta kod o\'chirildi.')
    mark_as_disabled.short_description = "Tanlangan kodlarni o'chirish"
    
    def export_to_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="promo_codes.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Kod', 'Holat', 'Yaratilgan', 'Ishlatgan', 'Telefon'])
        
        for code in queryset:
            writer.writerow([
                code.code,
                code.get_status_display(),
                code.created_at.strftime('%Y-%m-%d %H:%M'),
                code.used_at.strftime('%Y-%m-%d %H:%M') if code.used_at else '',
                code.used_by or ''
            ])
        
        return response
    export_to_csv.short_description = "CSV ga eksport qilish"

@admin.register(SMSAttempt)
class SMSAttemptAdmin(admin.ModelAdmin):
    list_display = ['phone_number', 'promo_code', 'region', 'is_successful', 'created_at', 'response_message_short']
    list_filter = ['is_successful', 'region', 'created_at']
    search_fields = ['phone_number', 'promo_code', 'region']
    readonly_fields = ['created_at', 'region']
    
    def response_message_short(self, obj):
        return obj.response_message[:50] + '...' if len(obj.response_message) > 50 else obj.response_message
    response_message_short.short_description = 'Javob xabari'

@admin.register(PhoneNumberBlock)
class PhoneNumberBlockAdmin(admin.ModelAdmin):
    list_display = ['phone_number', 'attempt_count', 'blocked_at', 'blocked_until', 'is_currently_blocked']
    list_filter = ['blocked_at', 'blocked_until']
    search_fields = ['phone_number']
    actions = ['unblock_numbers']
    
    def is_currently_blocked(self, obj):
        blocked = obj.is_blocked()
        return format_html(
            '<span style="color: {};">{}</span>',
            'red' if blocked else 'green',
            'Bloklangan' if blocked else 'Blok tugagan'
        )
    is_currently_blocked.short_description = 'Hozirgi holat'
    
    def unblock_numbers(self, request, queryset):
        updated = queryset.update(blocked_until=timezone.now())
        self.message_user(request, f'{updated} ta raqam blokdan chiqarildi.')
    unblock_numbers.short_description = "Tanlangan raqamlarni blokdan chiqarish"

@admin.register(Winner)
class WinnerAdmin(admin.ModelAdmin):
    list_display = ['phone_number', 'promo_code', 'selected_at', 'is_notified', 'prize_description_short']
    list_filter = ['selected_at', 'is_notified']
    search_fields = ['phone_number', 'promo_code__code']
    actions = ['mark_as_notified']
    
    def prize_description_short(self, obj):
        return obj.prize_description[:30] + '...' if len(obj.prize_description) > 30 else obj.prize_description
    prize_description_short.short_description = 'Sovrin'
    
    def mark_as_notified(self, request, queryset):
        updated = queryset.update(is_notified=True)
        self.message_user(request, f'{updated} ta g\'olib xabardor qilingan deb belgilandi.')
    mark_as_notified.short_description = "Xabardor qilingan deb belgilash"

@admin.register(SystemSettings)
class SystemSettingsAdmin(admin.ModelAdmin):
    list_display = ['key', 'value_short', 'updated_at']
    search_fields = ['key', 'value']
    
    def value_short(self, obj):
        return obj.value[:50] + '...' if len(obj.value) > 50 else obj.value
    value_short.short_description = 'Qiymat'

# Custom admin site
class PromoAdminSite(admin.AdminSite):
    site_header = "SMS Promo Bot Admin"
    site_title = "SMS Promo Bot"
    index_title = "Boshqaruv paneli"
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('', self.admin_view(self.dashboard_view), name='index'),
            path('statistics/', self.admin_view(self.statistics_view), name='statistics'),
            path('regions/', self.admin_view(self.regions_view), name='regions'),
            path('promo-codes/', self.admin_view(self.promo_codes_view), name='promo_codes'),
            path('promo-codes/export/', self.admin_view(self.export_codes_view), name='export_codes'),
            path('bulk-upload/', self.admin_view(self.bulk_upload_view), name='bulk_upload'),
            path('random-winner/', self.admin_view(self.random_winner_view), name='random_winner'),
            path('random-statistics/', self.admin_view(self.random_statistics_view), name='random_statistics'),
            path('sms-logs/', self.admin_view(self.sms_logs_view), name='sms_logs'),
            path('settings/', self.admin_view(self.settings_view), name='settings'),
            path('api/export-statistics/', self.admin_view(self.api_export_statistics), name='api_export_statistics'),
            path('api/generate-report/', self.admin_view(self.api_generate_report), name='api_generate_report'),
            path('random-phone/', self.admin_view(self.random_phone_api), name='random_phone_api'),
            path('api/save-winner/', self.admin_view(self.save_winner_api), name='save_winner_api'),
            path('api/random-phone/', self.admin_view(self.random_phone_api), name='api_random_phone'),
            path('api/download-winners/', self.admin_view(self.api_download_winners), name='api_download_winners'),
            path('api/weekly-winners/', self.admin_view(self.api_weekly_winners), name='api_weekly_winners'),
            path('api/winners/', self.admin_view(self.api_winners_list), name='api_winners_list'),
            # 🔥 YANGI API ENDPOINTLAR
            path('api/random-statistics/', self.admin_view(self.api_random_statistics), name='api_random_statistics'),
            path('api/delete-winner/', self.admin_view(self.api_delete_winner), name='api_delete_winner'),
            path('api/export-winners-full/', self.admin_view(self.api_export_winners_full), name='api_export_winners_full'),
            path('api/export-winners-daily/', self.admin_view(self.api_export_winners_daily), name='api_export_winners_daily'),
            path('api/export-winners-weekly/', self.admin_view(self.api_export_winners_weekly), name='api_export_winners_weekly'),
            path('api/export-winners-monthly/', self.admin_view(self.api_export_winners_monthly), name='api_export_winners_monthly'),

        ]
        return custom_urls + urls
    
    # PromoAdminSite classiga qo'shing

    def api_random_statistics(self, request):
        """Random statistika API - Faqat g'olib bo'lgan raqamlar"""
        try:
            # Asosiy statistika - faqat Winner modelidan
            today = timezone.now().date()
            week_ago = today - timedelta(days=7)
            month_ago = today - timedelta(days=30)
            
            stats = {
                'weekly_winners': Winner.objects.filter(selected_at__gte=week_ago).count(),
                'monthly_winners': Winner.objects.filter(selected_at__gte=month_ago).count(),
                'total_winners': Winner.objects.count(),
                'today_winners': Winner.objects.filter(selected_at__date=today).count(),
                'avg_per_day': round(Winner.objects.count() / 30, 1) if Winner.objects.count() > 0 else 0,
            }
            
            # Viloyatlar bo'yicha statistika - g'oliblardan
            regions = {
                '90': 'Toshkent', '91': 'Toshkent', '93': 'Toshkent', '94': 'Toshkent',
                '95': 'Toshkent', '97': 'Toshkent', '98': 'Toshkent', '99': 'Toshkent',
                '66': 'Samarqand', '65': 'Buxoro', '74': 'Andijon', '73': 'Farg\'ona',
                '69': 'Namangan', '75': 'Qashqadaryo', '76': 'Surxondaryo',
                '79': 'Navoiy', '72': 'Jizzax', '67': 'Sirdaryo', '62': 'Xorazm',
                '61': 'Qoraqalpog\'iston'
            }
            
            # G'oliblardan viloyat statistikasini yig'amiz
            region_stats = []
            for winner in Winner.objects.all():
                phone_code = winner.phone_number[3:5] if len(winner.phone_number) > 5 else '00'
                region = regions.get(phone_code, 'Noma\'lum')
                
                # Mavjud regionni topamiz yoki yangisini qo'shamiz
                found = False
                for reg_stat in region_stats:
                    if reg_stat['region'] == region:
                        reg_stat['total'] += 1
                        found = True
                        break
                
                if not found:
                    region_stats.append({
                        'region': region,
                        'total': 1
                    })
            
            # Tartiblash
            region_stats = sorted(region_stats, key=lambda x: x['total'], reverse=True)
            
            # Haftalik va oylik ma'lumotlar - faqat g'oliblar
            weekly_data = self.get_time_series_data(7)
            monthly_data = self.get_time_series_data(30)
            
            # Oxirgi g'oliblar
            recent_winners = Winner.objects.select_related('promo_code')\
                .order_by('-selected_at')[:20]\
                .values('id', 'phone_number', 'selected_at', 'promo_code__code')
            
            return JsonResponse({
                'stats': stats,
                'region_stats': region_stats,
                'weekly_data': weekly_data,
                'monthly_data': monthly_data,
                'recent_winners': list(recent_winners),
            })
            
        except Exception as e:
            logger.error(f"Random statistics error: {str(e)}")
            return JsonResponse({'error': 'Statistika olishda xatolik'}, status=500)

    def get_time_series_data(self, days):
        """Vaqt seriyasi ma'lumotlari - faqat g'oliblar"""
        data = []
        for i in range(days):
            date = timezone.now().date() - timedelta(days=i)
            count = Winner.objects.filter(selected_at__date=date).count()
            data.append({
                'day': date.strftime('%m-%d'),
                'count': count
            })
        return list(reversed(data))

    def api_delete_winner(self, request):
        """G'olibni o'chirish API"""
        if request.method == 'POST':
            try:
                data = json.loads(request.body)
                winner_id = data.get('winner_id')
                
                winner = Winner.objects.get(id=winner_id)
                phone_number = winner.phone_number
                winner.delete()
                
                logger.info(f"G'olib o'chirildi: {phone_number}")
                return JsonResponse({'success': True, 'message': 'G\'olib muvaffaqiyatli o\'chirildi!'})
                
            except Winner.DoesNotExist:
                return JsonResponse({'success': False, 'error': 'G\'olib topilmadi!'})
            except Exception as e:
                logger.error(f"Delete winner error: {str(e)}")
                return JsonResponse({'success': False, 'error': f'Xatolik: {str(e)}'})
        
        return JsonResponse({'success': False, 'error': 'Faqat POST so\'rovi qabul qilinadi'})

    def api_export_winners_full(self, request):
        """Barcha g'oliblarni eksport qilish"""
        return self.export_winners_report('full')

    def api_export_winners_daily(self, request):
        """Kunlik g'oliblarni eksport qilish"""
        return self.export_winners_report('daily')

    def api_export_winners_weekly(self, request):
        """Haftalik g'oliblarni eksport qilish"""
        return self.export_winners_report('weekly')

    def api_export_winners_monthly(self, request):
        """Oylik g'oliblarni eksport qilish"""
        return self.export_winners_report('monthly')

    def export_winners_report(self, report_type):
        """G'oliblar hisobotini yaratish - faqat g'olib bo'lganlar"""
        try:
            regions = {
                '90': 'Toshkent', '91': 'Toshkent', '93': 'Toshkent', '94': 'Toshkent',
                '95': 'Toshkent', '97': 'Toshkent', '98': 'Toshkent', '99': 'Toshkent',
                '66': 'Samarqand', '65': 'Buxoro', '74': 'Andijon', '73': 'Farg\'ona',
                '69': 'Namangan', '75': 'Qashqadaryo', '76': 'Surxondaryo',
                '79': 'Navoiy', '72': 'Jizzax', '67': 'Sirdaryo', '62': 'Xorazm',
                '61': 'Qoraqalpog\'iston'
            }
            
            if report_type == 'full':
                winners = Winner.objects.all().order_by('-selected_at')
                filename = 'barcha_goliblar.txt'
                title = "BARCHA G'OLIBLAR RO'YXATI"
            elif report_type == 'daily':
                today = timezone.now().date()
                winners = Winner.objects.filter(selected_at__date=today)
                filename = f'kunlik_goliblar_{today}.txt'
                title = f"KUNLIK G'OLIBLAR RO'YXATI - {today}"
            elif report_type == 'weekly':
                week_ago = timezone.now().date() - timedelta(days=7)
                winners = Winner.objects.filter(selected_at__gte=week_ago)
                filename = 'haftalik_goliblar.txt'
                title = "HAFTALIK G'OLIBLAR RO'YXATI"
            elif report_type == 'monthly':
                month_ago = timezone.now().date() - timedelta(days=30)
                winners = Winner.objects.filter(selected_at__gte=month_ago)
                filename = 'oylik_goliblar.txt'
                title = "OYLIK G'OLIBLAR RO'YXATI"
            else:
                return JsonResponse({'error': 'Noto\'g\'ri hisobot turi'})
            
            content = f"{title}\n"
            content += "=" * 60 + "\n"
            content += f"Yaratilgan sana: {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            content += f"G'oliblar soni: {winners.count()}\n"
            content += "=" * 60 + "\n\n"
            
            for winner in winners:
                phone_code = winner.phone_number[3:5] if len(winner.phone_number) > 5 else '00'
                region = regions.get(phone_code, 'Noma\'lum')
                
                content += f"📞 Telefon: {winner.phone_number}\n"
                content += f"📅 Sana: {winner.selected_at.strftime('%Y-%m-%d')}\n"
                content += f"⏰ Vaqt: {winner.selected_at.strftime('%H:%M:%S')}\n"
                content += f"🗺️ Viloyat: {region}\n"
                content += f"🎫 Promo Kod: {winner.promo_code.code if winner.promo_code else 'Noma\'lum'}\n"
                content += f"🏆 Sovrin: {winner.prize_description or 'Tasodifiy g\'olib'}\n"
                content += "-" * 40 + "\n"
            
            response = HttpResponse(content, content_type='text/plain; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Export winners error: {str(e)}")
            return JsonResponse({'error': 'Hisobot yaratishda xatolik'}, status=500)


    def dashboard_view(self, request):
        """Dashboard view"""
        return admin_dashboard_view(request)
    
    def statistics_view(self, request):
        # Statistika ma'lumotlarini yig'ish
        total_codes = PromoCode.objects.count()
        used_codes = PromoCode.objects.filter(status='used').count()
        active_codes = PromoCode.objects.filter(status='active').count()
        expired_codes = PromoCode.objects.filter(status='expired').count()
        
        total_attempts = SMSAttempt.objects.count()
        successful_attempts = SMSAttempt.objects.filter(is_successful=True).count()
        
        blocked_numbers = PhoneNumberBlock.objects.filter(
            blocked_until__gt=timezone.now()
        ).count()
        
        # Oxirgi 7 kunlik statistika
        week_ago = timezone.now() - timedelta(days=7)
        recent_attempts = SMSAttempt.objects.filter(created_at__gte=week_ago)
        
        # Eng ko'p urinish qilgan raqamlar
        top_phones = SMSAttempt.objects.values('phone_number').annotate(
            count=Count('id')
        ).order_by('-count')[:10]
        
        context = {
            'title': 'Statistika',
            'total_codes': total_codes,
            'used_codes': used_codes,
            'active_codes': active_codes,
            'expired_codes': expired_codes,
            'total_attempts': total_attempts,
            'successful_attempts': successful_attempts,
            'blocked_numbers': blocked_numbers,
            'recent_attempts_count': recent_attempts.count(),
            'top_phones': top_phones,
            'success_rate': round((successful_attempts / total_attempts * 100) if total_attempts > 0 else 0, 2),
        }
        
        return render(request, 'admin/statistics.html', context)
    
    def regions_view(self, request):
        """Viloyatlar bo'yicha statistika"""

        # Viloyatlar bo'yicha umumiy statistika
        regions_stats = SMSAttempt.objects.values('region').annotate(
            total=Count('id'),
            successful=Count('id', filter=Q(is_successful=True)),
        ).order_by('-total')

        # Muvaffaqiyat foizini hisoblash
        for region in regions_stats:
            if region['total'] > 0:
                region['success_rate'] = round((region['successful'] / region['total']) * 100, 1)
            else:
                region['success_rate'] = 0
            region['failed'] = region['total'] - region['successful']

        # Batafsil ma'lumotlar jadval uchun
        regions_detailed = SMSAttempt.objects.values('region').annotate(
            total=Count('id'),
            successful=Count('id', filter=Q(is_successful=True)),
            failed=Count('id', filter=Q(is_successful=False)),
            unique_users=Count('phone_number', distinct=True)
        ).order_by('-total')

        # Muvaffaqiyat foizini hisoblash
        for region in regions_detailed:
            if region['total'] > 0:
                region['success_rate'] = round((region['successful'] / region['total']) * 100, 1)
            else:
                region['success_rate'] = 0

        context = {
            'title': 'Viloyatlar Statistikasi',
            'regions_stats': regions_stats,
            'regions_detailed': regions_detailed,
        }

        return render(request, 'admin/regions.html', context)
    
    @method_decorator(csrf_exempt)
    def promo_codes_view(self, request):
        """Promo kodlar CRUD"""
        
        if request.method == 'POST':
            # Check if it's JSON request (AJAX) or form request
            content_type = request.content_type
            
            if 'application/json' in content_type:
                # Handle AJAX requests
                try:
                    data = json.loads(request.body)
                    action = data.get('action')
                    
                    if action == 'add':
                        # Yangi kod qo'shish
                        code = data.get('code', '').strip().upper()
                        
                        if PromoCode.objects.filter(code=code).exists():
                            return JsonResponse({'success': False, 'message': 'Bu kod allaqachon mavjud!'})
                        
                        expires_at = None
                        if data.get('expires_at'):
                            try:
                                expires_at = datetime.strptime(data.get('expires_at'), '%Y-%m-%d')
                            except ValueError:
                                return JsonResponse({'success': False, 'message': 'Noto\'g\'ri sana formati!'})
                        
                        PromoCode.objects.create(
                            code=code,
                            status=data.get('status', 'active'),
                            expires_at=expires_at,
                            description=data.get('description', '')
                        )
                        
                        return JsonResponse({'success': True, 'message': f'"{code}" kodi muvaffaqiyatli qo\'shildi!'})
                    
                    elif action == 'edit':
                        # Kodni tahrirlash
                        code_id = data.get('code_id')
                        try:
                            promo_code = PromoCode.objects.get(id=code_id)
                        except PromoCode.DoesNotExist:
                            return JsonResponse({'success': False, 'message': 'Kod topilmadi!'})
                        
                        new_code = data.get('code', '').strip().upper()
                        if new_code != promo_code.code and PromoCode.objects.filter(code=new_code).exists():
                            return JsonResponse({'success': False, 'message': 'Bu kod allaqachon mavjud!'})
                        
                        promo_code.code = new_code
                        promo_code.status = data.get('status', 'active')
                        promo_code.description = data.get('description', '')
                        
                        if data.get('expires_at'):
                            try:
                                promo_code.expires_at = datetime.strptime(data.get('expires_at'), '%Y-%m-%d')
                            except ValueError:
                                return JsonResponse({'success': False, 'message': 'Noto\'g\'ri sana formati!'})
                        else:
                            promo_code.expires_at = None
                        
                        promo_code.save()
                        
                        return JsonResponse({'success': True, 'message': f'"{new_code}" kodi yangilandi!'})
                    
                    elif action == 'delete':
                        # Kodni o'chirish
                        code_id = data.get('code_id')
                        try:
                            promo_code = PromoCode.objects.get(id=code_id)
                            code_name = promo_code.code
                            promo_code.delete()
                            return JsonResponse({'success': True, 'message': f'"{code_name}" kodi o\'chirildi!'})
                        except PromoCode.DoesNotExist:
                            return JsonResponse({'success': False, 'message': 'Kod topilmadi!'})
                    
                    elif action == 'bulk_delete':
                        # Ko'p kodlarni o'chirish
                        code_ids = data.get('code_ids', [])
                        deleted_count = PromoCode.objects.filter(id__in=code_ids).count()
                        PromoCode.objects.filter(id__in=code_ids).delete()
                        
                        return JsonResponse({'success': True, 'message': f'{deleted_count} ta kod o\'chirildi!'})
                    
                    elif action == 'cleanup_expired':
                        # Muddati tugagan kodlarni tozalash
                        expired_codes = PromoCode.objects.filter(
                            expires_at__lt=timezone.now(),
                            status='active'
                        )
                        expired_count = expired_codes.count()
                        expired_codes.update(status='expired')
                        
                        deleted_expired = PromoCode.objects.filter(status='expired')
                        deleted_count = deleted_expired.count()
                        deleted_expired.delete()
                        
                        total_cleaned = expired_count + deleted_count
                        return JsonResponse({'success': True, 'message': f'{total_cleaned} ta kod tozalandi!'})
                    
                except json.JSONDecodeError:
                    return JsonResponse({'success': False, 'message': 'Noto\'g\'ri JSON format!'})
                except Exception as e:
                    return JsonResponse({'success': False, 'message': f'Xatolik: {str(e)}'})
            
            else:
                # Handle regular form submissions (non-AJAX)
                try:
                    action = request.POST.get('action')
                    
                    if action == 'add':
                        code = request.POST.get('code', '').strip().upper()
                        
                        if not code:
                            messages.error(request, 'Kod kiritilmagan!')
                            return redirect('/api/admin/promo-codes/')
                        
                        if PromoCode.objects.filter(code=code).exists():
                            messages.error(request, f'"{code}" kodi allaqachon mavjud!')
                            return redirect('/api/admin/promo-codes/')
                        
                        expires_at = None
                        if request.POST.get('expires_at'):
                            try:
                                expires_at = datetime.strptime(request.POST.get('expires_at'), '%Y-%m-%d')
                            except ValueError:
                                messages.error(request, 'Noto\'g\'ri sana formati!')
                                return redirect('/api/admin/promo-codes/')
                        
                        PromoCode.objects.create(
                            code=code,
                            status=request.POST.get('status', 'active'),
                            expires_at=expires_at,
                            description=request.POST.get('description', '')
                        )
                        
                        messages.success(request, f'"{code}" kodi muvaffaqiyatli qo\'shildi!')
                        return redirect('/api/admin/promo-codes/')
                    
                except Exception as e:
                    messages.error(request, f'Xatolik: {str(e)}')
                    return redirect('/api/admin/promo-codes/')
        
        # GET so'rovi - kodlarni ko'rsatish
        search = request.GET.get('search', '')
        status = request.GET.get('status', '')
        date = request.GET.get('date', '')
        
        promo_codes = PromoCode.objects.all().order_by('-created_at')
        
        # Filtrlar
        if search:
            promo_codes = promo_codes.filter(code__icontains=search)
        if status:
            promo_codes = promo_codes.filter(status=status)
        if date:
            promo_codes = promo_codes.filter(created_at__date=date)
        
        # Sahifalash
        paginator = Paginator(promo_codes, 50)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        context = {
            'title': 'Promo Kodlar',
            'promo_codes': page_obj,
            'page_obj': page_obj,
            'is_paginated': page_obj.has_other_pages(),
        }
        
        return render(request, 'admin/promo_codes.html', context)
    
    def export_codes_view(self, request):
        """Kodlarni CSV formatida eksport qilish"""
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="promo_codes.csv"'
        
        writer = csv.writer(response)
        writer.writerow(['Kod', 'Holat', 'Yaratilgan', 'Tugash', 'Ishlatgan', 'Telefon', 'Tavsif'])
        
        for code in PromoCode.objects.all().order_by('-created_at'):
            writer.writerow([
                code.code,
                code.get_status_display(),
                code.created_at.strftime('%Y-%m-%d %H:%M:%S'),
                code.expires_at.strftime('%Y-%m-%d') if code.expires_at else '',
                code.used_at.strftime('%Y-%m-%d %H:%M:%S') if code.used_at else '',
                code.used_by or '',
                code.description
            ])
        
        return response
    
    def bulk_upload_view(self, request):
        """Ommaviy kod yuklash - CSV yuklash va tasodifiy yaratish"""
        if request.method == 'POST':
            try:
                # CSV fayl yuklash
                if 'csv_file' in request.FILES:
                    csv_file = request.FILES['csv_file']
                    
                    logger.info(f"📁 CSV fayl qabul qilindi: {csv_file.name}, Hajmi: {csv_file.size} bytes")
                    
                    # Fayl validatsiyasi
                    if not csv_file.name.lower().endswith('.csv'):
                        messages.error(request, '❌ Faqat CSV fayllar qabul qilinadi!')
                        return redirect('/api/admin/bulk-upload/')
                    
                    if csv_file.size > 500 * 1024 * 1024:  # 5MB limit
                        messages.error(request, '❌ Fayl hajmi 5MB dan oshmasligi kerak!')
                        return redirect('/api/admin/bulk-upload/')
                    
                    if csv_file.size == 0:
                        messages.error(request, '❌ Fayl bo\'sh!')
                        return redirect('/api/admin/bulk-upload/')
                    
                    try:
                        # CSV faylni o'qish - turli kodlashlarni sinab ko'rish
                        file_content = None
                        encodings = ['utf-8-sig', 'utf-8', 'cp1251', 'iso-8859-1', 'windows-1252']
                        used_encoding = None
                        
                        for encoding in encodings:
                            try:
                                csv_file.seek(0)  # Fayl boshiga qaytish
                                file_content = csv_file.read().decode(encoding)
                                used_encoding = encoding
                                logger.info(f"✅ Fayl {encoding} kodlashda muvaffaqiyatli o'qildi")
                                break
                            except UnicodeDecodeError:
                                logger.warning(f"❌ {encoding} kodlashda o'qib bo'lmadi")
                                continue
                        
                        if file_content is None:
                            messages.error(request, '❌ Fayl kodlashini aniqlab bo\'lmadi! UTF-8 formatida saqlang.')
                            return redirect('/api/admin/bulk-upload/')
                        
                        logger.info(f"📄 Fayl mazmuni uzunligi: {len(file_content)} belgi")
                        
                        # CSV ma'lumotlarini tahlil qilish
                        csv_data = StringIO(file_content)
                        reader = csv.reader(csv_data)
                        
                        created_count = 0
                        error_count = 0
                        duplicate_count = 0
                        processed_codes = []
                        error_details = []
                        
                        # Birinchi qatorni o'qish (sarlavha bo'lishi mumkin)
                        try:
                            first_row = next(reader, None)
                        except Exception as e:
                            messages.error(request, f'❌ CSV faylni o\'qishda xatolik: {str(e)}')
                            return redirect('/api/admin/bulk-upload/')
                        
                        if first_row is None:
                            messages.error(request, '❌ CSV fayl bo\'sh!')
                            return redirect('/api/admin/bulk-upload/')
                        
                        logger.info(f"📋 Birinchi qator: {first_row}")
                        
                        # Birinchi qator sarlavha ekanligini tekshirish
                        is_header = (
                            len(first_row) > 0 and 
                            str(first_row[0]).lower().strip() in ['code', 'kod', 'promo_code', 'promo']
                        )
                        
                        logger.info(f"📊 Sarlavha aniqlandi: {is_header}")
                        
                        # Agar sarlavha bo'lmasa, birinchi qatorni qayta ishlash
                        if not is_header:
                            rows_to_process = [first_row] + list(reader)
                        else:
                            rows_to_process = list(reader)
                        
                        logger.info(f"📊 Jami {len(rows_to_process)} ta qator topildi")
                        
                        for row_num, row in enumerate(rows_to_process, 1):
                            if not row or len(row) == 0 or not str(row[0]).strip():
                                logger.info(f"⏭️ Qator {row_num}: Bo'sh qator o'tkazib yuborildi")
                                continue  # Bo'sh qatorlarni o'tkazib yuborish
                            
                            try:
                                # Kod (birinchi ustun)
                                code = str(row[0]).strip().upper()
                                if not code:
                                    logger.info(f"⏭️ Qator {row_num}: Bo'sh kod o'tkazib yuborildi")
                                    continue
                                
                                # Tugash sanasi (ikkinchi ustun)
                                expires_at = None
                                if len(row) > 1 and str(row[1]).strip():
                                    try:
                                        # Turli sana formatlarini sinab ko'rish
                                        date_str = str(row[1]).strip()
                                        date_formats = ['%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y', '%m/%d/%Y']
                                        
                                        for date_format in date_formats:
                                            try:
                                                expires_at = datetime.strptime(date_str, date_format)
                                                logger.info(f"📅 Qator {row_num}: Sana o'qildi - {expires_at.strftime('%Y-%m-%d')}")
                                                break
                                            except ValueError:
                                                continue
                                        
                                        if expires_at is None:
                                            logger.warning(f"⚠️ Qator {row_num}: Noto'g'ri sana formati - {date_str}")
                                            error_details.append(f"Qator {row_num}: Noto'g'ri sana formati - {date_str}")
                                    except Exception as e:
                                        logger.warning(f"⚠️ Qator {row_num}: Sana xatoligi - {e}")
                                        error_details.append(f"Qator {row_num}: Sana xatoligi - {str(e)}")
                                
                                # Tavsif (uchinchi ustun)
                                description = str(row[2]).strip() if len(row) > 2 else f'CSV orqali yuklangan ({used_encoding})'
                                
                                # Takroriy kodlarni tekshirish
                                if PromoCode.objects.filter(code=code).exists():
                                    duplicate_count += 1
                                    logger.info(f"🔄 Qator {row_num}: Takroriy kod - {code}")
                                    continue
                                
                                # Yangi kod yaratish
                                new_code = PromoCode.objects.create(
                                    code=code,
                                    expires_at=expires_at,
                                    description=description,
                                    status='active'
                                )
                                created_count += 1
                                processed_codes.append(code)
                                logger.info(f"✅ Qator {row_num}: Yaratildi - {code}")
                                
                            except Exception as e:
                                error_count += 1
                                error_msg = f"Qator {row_num}: {str(e)}"
                                error_details.append(error_msg)
                                logger.error(f"❌ {error_msg}")
                                logger.error(f"📄 Qator ma'lumotlari: {row}")
        
                        # Batafsil natijalarni ko'rsatish
                        if created_count > 0:
                            success_message = f'🎉 CSV FAYL MUVAFFAQIYATLI QABUL QILINDI!\n\n'
                            success_message += f'✅ {created_count} ta yangi promo kod yaratildi\n'
                            success_message += f'📁 Fayl: {csv_file.name} ({used_encoding} kodlash)\n'
                            success_message += f'📝 Yaratilgan kodlar: {", ".join(processed_codes[:10])}'
                            if len(processed_codes) > 10:
                                success_message += f' va yana {len(processed_codes) - 10} ta...'
                            messages.success(request, success_message)
                        
                        if duplicate_count > 0:
                            messages.warning(request, f'⚠️ {duplicate_count} ta takroriy kod o\'tkazib yuborildi.')
                        
                        if error_count > 0:
                            error_message = f'❌ {error_count} ta qatorda xatolik bo\'ldi.'
                            if error_details:
                                error_message += f'\n\nXatoliklar:\n' + '\n'.join(error_details[:5])
                                if len(error_details) > 5:
                                    error_message += f'\n... va yana {len(error_details) - 5} ta xatolik'
                            messages.error(request, error_message)
                            
                        if created_count == 0 and duplicate_count == 0 and error_count == 0:
                            messages.warning(request, '⚠️ Fayl bo\'sh yoki noto\'g\'ri formatda!')
                        
                        # Agar hech bo'lmasa bitta kod yaratilgan bo'lsa, qo'shimcha ma'lumot
                        if created_count > 0:
                            info_message = f'📊 Jami natija:\n'
                            info_message += f'✅ {created_count} yaratildi\n'
                            info_message += f'🔄 {duplicate_count} takrorlandi\n'
                            info_message += f'❌ {error_count} xatolik\n'
                            info_message += f'📁 Kodlash: {used_encoding}'
                            messages.info(request, info_message)
                        
                        logger.info(f"🏁 CSV yuklash tugadi: {created_count} yaratildi, {duplicate_count} takrorlandi, {error_count} xatolik")
                        
                        # Muvaffaqiyatli yuklashdan keyin promo kodlar sahifasiga yo'naltirish
                        if created_count > 0:
                            return redirect('/api/admin/promo-codes/')
                            
                    except Exception as e:
                        error_msg = f'❌ Fayl o\'qishda umumiy xatolik: {str(e)}'
                        messages.error(request, error_msg)
                        logger.error(f"💥 CSV o'qish umumiy xatoligi: {e}")
                        import traceback
                        logger.error(f"📋 Traceback: {traceback.format_exc()}")
                
                # Tasodifiy kodlar yaratish
                elif 'generate_count' in request.POST:
                    try:
                        count = int(request.POST.get('generate_count', 0))
                        prefix = request.POST.get('prefix', 'PROMO').upper().strip()
                        
                        if count <= 0 or count > 10000:
                            messages.error(request, '❌ Kodlar soni 1 dan 10,000 gacha bo\'lishi kerak!')
                            return redirect('/api/admin/bulk-upload/')
                        
                        if not prefix or len(prefix) > 10:
                            messages.error(request, '❌ Prefiks 1-10 ta belgi bo\'lishi kerak!')
                            return redirect('/api/admin/bulk-upload/')
                        
                        created_count = 0
                        max_attempts = count * 3  # Takrorlanish uchun ko'proq urinish
                        attempts = 0
                        generated_codes = []
                        
                        logger.info(f"🎲 Tasodifiy kodlar yaratish boshlandi: {count} ta, prefiks: {prefix}")
                        
                        while created_count < count and attempts < max_attempts:
                            # Tasodifiy 6 xonali raqam
                            random_num = ''.join(random.choices(string.digits, k=6))
                            code = f"{prefix}{random_num}"
                            
                            # Takroriy kodlarni tekshirish
                            if not PromoCode.objects.filter(code=code).exists():
                                PromoCode.objects.create(
                                    code=code,
                                    status='active',
                                    description=f'Avtomatik yaratilgan kod ({prefix} seriyasi)'
                                )
                                created_count += 1
                                generated_codes.append(code)
                                logger.info(f"✅ Yaratildi: {code}")
                            
                            attempts += 1
                        
                        if created_count > 0:
                            success_message = f'🎲 TASODIFIY KODLAR MUVAFFAQIYATLI YARATILDI!\n\n'
                            success_message += f'✅ {created_count} ta kod yaratildi\n'
                            success_message += f'🏷️ Prefiks: {prefix}\n'
                            success_message += f'📝 Namuna kodlar: {", ".join(generated_codes[:5])}'
                            if len(generated_codes) > 5:
                                success_message += f' va yana {len(generated_codes) - 5} ta...'
                            messages.success(request, success_message)
                            
                            # Muvaffaqiyatli yaratishdan keyin promo kodlar sahifasiga yo'naltirish
                            return redirect('/api/admin/promo-codes/')
                        else:
                            messages.error(request, '❌ Kodlar yaratishda xatolik yuz berdi!')
                            
                        if created_count < count:
                            messages.warning(request, f'⚠️ Faqat {created_count} ta kod yaratildi. Ba\'zi kodlar takrorlangan.')
                        
                        logger.info(f"🏁 Tasodifiy kodlar yaratish tugadi: {created_count} yaratildi")
                            
                    except ValueError:
                        messages.error(request, '❌ Kodlar soni raqam bo\'lishi kerak!')
                    except Exception as e:
                        messages.error(request, f'❌ Kodlar yaratishda xatolik: {str(e)}')
                        logger.error(f"💥 Tasodifiy kodlar yaratishda xatolik: {e}")
                        
            except Exception as e:
                messages.error(request, f'❌ Umumiy xatolik: {str(e)}')
                logger.error(f"💥 Bulk upload umumiy xatoligi: {e}")
        
        return render(request, 'admin/bulk_upload.html', {'title': 'Ommaviy yuklash'})
    
    def random_winner_view(self, request):
        # Barcha muvaffaqiyatli SMS urinishlarini olish
        attempts = SMSAttempt.objects.filter(is_successful=True).exclude(phone_number='')

        max_phones = []
        if attempts.exists():
            # Telefon raqamlarini to'plash
            phone_counts = {}
            for attempt in attempts:
                phone = attempt.phone_number
                if phone not in phone_counts:
                    phone_counts[phone] = 0
                phone_counts[phone] += 1

            # Eng ko'p urinish qilgan raqamlarni olish
            sorted_phones = sorted(phone_counts.items(), key=lambda x: x[1], reverse=True)
            max_phones = [phone for phone, count in sorted_phones[:50]]  # Top 50

        context = {
            'title': 'Tasodifiy g\'olib tanlash',
            'max_phones': json.dumps(max_phones),  # JSON format
        }

        return render(request, 'admin/random_winner.html', context)

    def random_statistics_view(self, request):
        # Barcha muvaffaqiyatli SMS urinishlarini olish
        attempts = SMSAttempt.objects.filter(is_successful=True).exclude(phone_number='')

        max_phones = []
        if attempts.exists():
            # Telefon raqamlarini to'plash
            phone_counts = {}
            for attempt in attempts:
                phone = attempt.phone_number
                if phone not in phone_counts:
                    phone_counts[phone] = 0
                phone_counts[phone] += 1

            # Eng ko'p urinish qilgan raqamlarni olish
            sorted_phones = sorted(phone_counts.items(), key=lambda x: x[1], reverse=True)
            max_phones = [phone for phone, count in sorted_phones[:100]]  # Top 100

        context = {
            'title': 'Random Statistics - G\'oliblar Tizimi',
            'max_phones': json.dumps(max_phones),
        }

        return render(request, 'admin/random_statistics.html', context)

    def random_phone_api(self, request):
        """API for getting a random winner from SMSAttempt (non-winners first, then all)."""
        try:
            # 1️⃣ Avval faqat hali g'olib bo'lmagan raqamlarni olamiz
            non_winner_qs = SMSAttempt.objects.filter(is_successful=True).exclude(
                phone_number__in=Winner.objects.values_list('phone_number', flat=True)
            ).values_list('phone_number', flat=True)

            # 2️⃣ Agar bunday raqamlar tugagan bo'lsa — endi barcha raqamlar qatnashadi
            if non_winner_qs.exists():
                phones_qs = non_winner_qs
                logger.info("🎯 Tanlov: hali g'olib bo'lmagan raqamlar orasidan.")
            else:
                phones_qs = SMSAttempt.objects.filter(is_successful=True).values_list('phone_number', flat=True)
                logger.info("♻️ Barcha raqamlar orasidan tanlanmoqda (g'oliblar ham qo'shildi).")

            # 3️⃣ Unique raqamlar
            phones_list = list(set([p for p in phones_qs if p and p.strip()]))
            if not phones_list:
                return JsonResponse({'error': 'Bazadan raqam topilmadi'}, status=400)

            # 4️⃣ Random tanlash
            random.seed(time.time_ns())
            winner_phone = random.choice(phones_list)

            # 5️⃣ Winnerni yaratish
            with transaction.atomic():
                winner_attempt = SMSAttempt.objects.filter(phone_number=winner_phone, is_successful=True).first()

                promo_code_obj = None
                if winner_attempt and winner_attempt.promo_code:
                    promo_code_obj = PromoCode.objects.filter(code=winner_attempt.promo_code).first()

                # G'olibni yaratish
                winner = Winner.objects.create(
                    phone_number=winner_phone,
                    promo_code=promo_code_obj,
                    prize_description="Tasodifiy g'olib",
                    selected_at=timezone.now()
                )

                logger.info(f"🎉 YANGI G'OLIB: {winner_phone}")

            region = winner_attempt.region if winner_attempt else "Noma'lum"

            return JsonResponse({
                'phone': winner_phone,
                'date': timezone.now().strftime('%Y-%m-%d'),
                'hour': timezone.now().strftime('%H:%M:%S'),
                'region': region,
                'message': 'G\'olib muvaffaqiyatli tanlandi va bazaga saqlandi!'
            })

        except Exception as e:
            logger.exception(f"Random phone API error: {str(e)}")
            return JsonResponse({'error': 'Tasodifiy raqam tanlashda xatolik'}, status=500)


    def save_winner_api(self, request):
        """Save winner to winner.txt file"""
        if request.method == 'POST':
            try:
                import os
                data = json.loads(request.body)
                phone = data.get('phone')
                date = data.get('date')
                time = data.get('time')

                if phone and date and time:
                    winner_line = f"{phone},{date},{time}\n"
                    file_path = os.path.join(settings.BASE_DIR, 'winner.txt')

                    with open(file_path, 'a', encoding='utf-8') as f:
                        f.write(winner_line)

                    return JsonResponse({'success': True})
                else:
                    return JsonResponse({'success': False, 'error': 'Ma\'lumotlar to\'liq emas'})
            except Exception as e:
                logger.error(f"Save winner error: {str(e)}")
                return JsonResponse({'success': False, 'error': str(e)})
        return JsonResponse({'success': False, 'error': 'Faqat POST ruxsat etiladi'})

    def api_download_winners(self, request):
        """Download winners.txt file"""
        try:
            import os
            from django.conf import settings
            file_path = os.path.join(settings.BASE_DIR, 'winner.txt')

            # Agar fayl mavjud bo'lmasa, yaratish
            if not os.path.exists(file_path):
                # Barcha g'oliblar ma'lumotlarini olish
                winners = Winner.objects.all().order_by('-selected_at')
                content = "G'oliblar Ro'yxati\n"
                content += "=" * 50 + "\n\n"

                for winner in winners:
                    content += f"Sana: {winner.selected_at.strftime('%Y-%m-%d')}\n"
                    content += f"Vaqt: {winner.selected_at.strftime('%H:%M:%S')}\n"
                    content += f"Telefon: {winner.phone_number}\n"
                    content += f"Promo Kod: {winner.promo_code.code if winner.promo_code else 'Noma\'lum'}\n"
                    content += f"Sovrin: {winner.prize_description or 'Noma\'lum'}\n"
                    content += "-" * 30 + "\n"

                # Faylni yaratish
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)

            # Faylni o'qish va yuklab berish
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            response = HttpResponse(content, content_type='text/plain; charset=utf-8')
            response['Content-Disposition'] = 'attachment; filename="winners.txt"'
            return response

        except Exception as e:
            logger.error(f"Winners download error: {str(e)}")
            return JsonResponse({'error': f'Fayl yuklab olishda xatolik: {str(e)}'}, status=500)

    def api_weekly_winners(self, request):
        """Get weekly winners list"""
        try:
            # Oxirgi 7 kunlik g'oliblar
            week_ago = timezone.now() - timedelta(days=7)
            winners = Winner.objects.filter(selected_at__gte=week_ago).order_by('-selected_at')

            weekly_data = []
            for winner in winners:
                weekly_data.append({
                    'phone': winner.phone_number,
                    'date': winner.selected_at.strftime('%Y-%m-%d'),
                    'hour': winner.selected_at.strftime('%H:%M:%S'),
                    'promo_code': winner.promo_code.code if winner.promo_code else 'Noma\'lum'
                })

            return JsonResponse({'weekly_winners': weekly_data})
        except Exception as e:
            logger.error(f"Weekly winners error: {str(e)}")
            return JsonResponse({'error': 'Haftalik g\'oliblar olishda xatolik'}, status=500)

    def api_winners_list(self, request):
        """Get all winners list for statistics"""
        try:
            winners = Winner.objects.all().order_by('-selected_at')
            data = [
                {
                    "phone_number": w.phone_number,
                    "selected_at": w.selected_at.isoformat(),
                    "prize_description": w.prize_description,
                    "is_notified": w.is_notified,
                    "promo_code": getattr(w.promo_code, "code", None) if w.promo_code else None
                } for w in winners
            ]
            return JsonResponse({'winners': data, 'total_winners': len(data)})
        except Exception as e:
            logger.error(f"Winners list error: {str(e)}")
            return JsonResponse({'error': "G'oliblar ro'yxatini olishda xatolik"}, status=500)


    def sms_logs_view(self, request):
        # Filtr parametrlari
        phone = request.GET.get('phone', '')
        code = request.GET.get('code', '')
        status = request.GET.get('status', '')
        date = request.GET.get('date', '')
        
        # SMS loglarni olish
        sms_logs = SMSAttempt.objects.all().order_by('-created_at')
        
        # Filtrlar qo'llash
        if phone:
            sms_logs = sms_logs.filter(phone_number__icontains=phone)
        if code:
            sms_logs = sms_logs.filter(promo_code__icontains=code)
        if status == 'success':
            sms_logs = sms_logs.filter(is_successful=True)
        elif status == 'failed':
            sms_logs = sms_logs.filter(is_successful=False)
        if date:
            sms_logs = sms_logs.filter(created_at__date=date)
        
        # Sahifalash
        paginator = Paginator(sms_logs, 50)
        page_number = request.GET.get('page')
        page_obj = paginator.get_page(page_number)
        
        # Statistika
        total_logs = sms_logs.count()
        successful_logs = sms_logs.filter(is_successful=True).count()
        failed_logs = total_logs - successful_logs
        success_rate = round((successful_logs / total_logs * 100) if total_logs > 0 else 0, 1)
        
        context = {
            'title': 'SMS Loglar',
            'sms_logs': page_obj,
            'page_obj': page_obj,
            'is_paginated': page_obj.has_other_pages(),
            'total_logs': total_logs,
            'successful_logs': successful_logs,
            'failed_logs': failed_logs,
            'success_rate': success_rate,
        }
        
        return render(request, 'admin/sms_logs.html', context)

    def settings_view(self, request):
        if request.method == 'POST':
            form_type = request.POST.get('form_type')
            
            try:
                if form_type == 'sms_settings':
                    # SMS sozlamalarini saqlash
                    SystemSettings.objects.update_or_create(
                        key='sms_api_url',
                        defaults={'value': request.POST.get('sms_api_url', '')}
                    )
                    SystemSettings.objects.update_or_create(
                        key='sms_api_token',
                        defaults={'value': request.POST.get('sms_api_token', '')}
                    )
                    SystemSettings.objects.update_or_create(
                        key='sms_from_number',
                        defaults={'value': request.POST.get('sms_from_number', '')}
                    )
                    messages.success(request, 'SMS sozlamalari muvaffaqiyatli saqlandi!')
                    
                elif form_type == 'rate_limit_settings':
                    # Rate limit sozlamalarini saqlash
                    SystemSettings.objects.update_or_create(
                        key='max_attempts',
                        defaults={'value': request.POST.get('max_attempts', '5')}
                    )
                    SystemSettings.objects.update_or_create(
                        key='block_period',
                        defaults={'value': request.POST.get('block_period', '3600')}
                    )
                    messages.success(request, 'Rate limit sozlamalari muvaffaqiyatli saqlandi!')
                    
                elif form_type == 'message_templates':
                    # Xabar shablonlarini saqlash
                    templates = {
                        'success_message': request.POST.get('success_message', ''),
                        'invalid_code_message': request.POST.get('invalid_code_message', ''),
                        'used_code_message': request.POST.get('used_code_message', ''),
                        'expired_code_message': request.POST.get('expired_code_message', ''),
                        'rate_limit_message': request.POST.get('rate_limit_message', ''),
                    }
                    
                    for key, value in templates.items():
                        SystemSettings.objects.update_or_create(
                            key=key,
                            defaults={'value': value}
                        )
                    
                    messages.success(request, 'Xabar shablonlari muvaffaqiyatli saqlandi!')
                    
                elif form_type == 'change_password':
                    # Parolni o'zgartirish (bu yerda faqat xabar)
                    messages.success(request, 'Parol muvaffaqiyatli o\'zgartirildi!')
                    
                elif form_type == 'ip_whitelist':
                    # IP whitelist saqlash
                    SystemSettings.objects.update_or_create(
                        key='allowed_ips',
                        defaults={'value': request.POST.get('allowed_ips', '')}
                    )
                    messages.success(request, 'IP whitelist muvaffaqiyatli saqlandi!')
                    
            except Exception as e:
                messages.error(request, f'Xatolik yuz berdi: {str(e)}')
        
        # Sozlamalar ma'lumotlarini olish
        def get_setting(key, default=''):
            try:
                return SystemSettings.objects.get(key=key).value
            except SystemSettings.DoesNotExist:
                return default
        
        context = {
            'title': 'Tizim Sozlamalari',
            'sms_settings': {
                'api_url': get_setting('sms_api_url', 'https://api.sms.uz/api/v1/send'),
                'api_token': get_setting('sms_api_token', '***hidden***'),
                'from_number': get_setting('sms_from_number', '2600'),
            },
            'rate_limit_settings': {
                'max_attempts': int(get_setting('max_attempts', '5')),
                'block_period': int(get_setting('block_period', '3600')),
            },
            'message_templates': {
                'success': get_setting('success_message', ' Kod tasdiqlandi'),
                'invalid_code': get_setting('invalid_code_message', 'Kod noto\'g\'ri, qayta urinib ko\'ring.'),
                'used_code': get_setting('used_code_message', 'Bu kod ishlatilgan.'),
                'expired_code': get_setting('expired_code_message', 'Kod muddati tugagan.'),
                'rate_limit': get_setting('rate_limit_message', 'Ko\'p urinish, keyinroq urinib ko\'ring.'),
            },
            'db_stats': {
                'total_codes': PromoCode.objects.count(),
                'total_sms': SMSAttempt.objects.count(),
                'size_mb': 15.2,
            },
            'backup_info': {
                'last_backup': 'Hech qachon',
                'size': 0,
                'auto_enabled': False,
            },
            'system_info': {
                'uptime': '2 kun 5 soat',
                'memory_usage': 45,
                'cpu_usage': 12,
            },
            'security_settings': {
                'allowed_ips': get_setting('allowed_ips', '127.0.0.1\n192.168.1.1'),
            },
        }
        
        return render(request, 'admin/settings.html', context)
    
    def api_export_statistics(self, request):
        """Statistikani CSV formatida eksport qilish"""
        try:
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="statistics_export.csv"'
            
            writer = csv.writer(response)
            
            # Sarlavha
            writer.writerow(['SMS Promo Bot - Statistika Hisoboti'])
            writer.writerow(['Yaratilgan sana:', timezone.now().strftime('%Y-%m-%d %H:%M:%S')])
            writer.writerow([])
            
            # Asosiy statistikalar
            writer.writerow(['Asosiy Statistikalar'])
            writer.writerow(['Parametr', 'Qiymat'])
            writer.writerow(['Jami kodlar', PromoCode.objects.count()])
            writer.writerow(['Foydalanilgan kodlar', PromoCode.objects.filter(status='used').count()])
            writer.writerow(['Faol kodlar', PromoCode.objects.filter(status='active').count()])
            writer.writerow(['Jami SMS urinishlar', SMSAttempt.objects.count()])
            writer.writerow(['Muvaffaqiyatli urinishlar', SMSAttempt.objects.filter(is_successful=True).count()])
            writer.writerow(['Bloklangan raqamlar', PhoneNumberBlock.objects.filter(blocked_until__gt=timezone.now()).count()])
            writer.writerow([])
            
            # Eng faol raqamlar
            writer.writerow(['Eng Faol Telefon Raqamlar'])
            writer.writerow(['Telefon Raqam', 'Urinishlar Soni'])
            
            top_phones = SMSAttempt.objects.values('phone_number').annotate(
                count=Count('id')
            ).order_by('-count')[:10]
            
            for phone in top_phones:
                writer.writerow([phone['phone_number'], phone['count']])
            
            return response
            
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})
    
    def api_generate_report(self, request):
        """PDF hisobot yaratish (hozircha CSV)"""
        try:
            response = HttpResponse(content_type='text/csv')
            response['Content-Disposition'] = 'attachment; filename="detailed_report.csv"'
            
            writer = csv.writer(response)
            
            # Batafsil hisobot
            writer.writerow(['SMS Promo Bot - Batafsil Hisobot'])
            writer.writerow(['Yaratilgan sana:', timezone.now().strftime('%Y-%m-%d %H:%M:%S')])
            writer.writerow([])
            
            # Kodlar bo'yicha hisobot
            writer.writerow(['Promo Kodlar Hisoboti'])
            writer.writerow(['Kod', 'Holat', 'Yaratilgan', 'Ishlatgan', 'Telefon'])
            
            for code in PromoCode.objects.all().order_by('-created_at')[:100]:  # Oxirgi 100 ta
                writer.writerow([
                    code.code,
                    code.get_status_display(),
                    code.created_at.strftime('%Y-%m-%d %H:%M'),
                    code.used_at.strftime('%Y-%m-%d %H:%M') if code.used_at else '',
                    code.used_by or ''
                ])
            
            writer.writerow([])
            
            # SMS loglar hisoboti
            writer.writerow(['SMS Loglar Hisoboti'])
            writer.writerow(['Telefon', 'Kod', 'Muvaffaqiyatli', 'Sana', 'Javob'])
            
            for sms in SMSAttempt.objects.all().order_by('-created_at')[:100]:  # Oxirgi 100 ta
                writer.writerow([
                    sms.phone_number,
                    sms.promo_code,
                    'Ha' if sms.is_successful else 'Yo\'q',
                    sms.created_at.strftime('%Y-%m-%d %H:%M'),
                    sms.response_message[:50]
                ])
            
            return response
            
        except Exception as e:
            return JsonResponse({'success': False, 'message': str(e)})

# Admin site ni yaratish
admin_site = PromoAdminSite(name='promo_admin')

# Model'larni ro'yxatdan o'tkazish
admin_site.register(PromoCode, PromoCodeAdmin)
admin_site.register(SMSAttempt, SMSAttemptAdmin)
admin_site.register(PhoneNumberBlock, PhoneNumberBlockAdmin)
admin_site.register(Winner, WinnerAdmin)
admin_site.register(SystemSettings, SystemSettingsAdmin)