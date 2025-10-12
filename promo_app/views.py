# views.py (TO'LIQ YANGILANGAN)

import json
import uuid
import logging
import re
from datetime import timedelta
import random
import requests
import xml.etree.ElementTree as ET
import xmltodict
from django.utils import timezone

from django.conf import settings
from django.db.models import Count
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .send_sms import send_sms

from .models import (
    PromoCode,
    SMSAttempt,
    PhoneNumberBlock,
    Winner,
    SystemSettings,
    OutgoingSMS,
)

logger = logging.getLogger(__name__)

# --- YORDAMCHI FUNKSIYALAR ---

def _parse_incoming_request(body: bytes, content_type: str) -> list[dict]:
    """
    Kiruvchi so'rovdan xabar(lar)ni universal formatga ajratib beradi:
    [
      {
        "msisdn": "...",
        "operator": "...",
        "service_number": "...",
        "submit_date": "...",
        "content": "...."
      },
      ...
    ]
    formatlar qo'llab-quvvatlanadi:
      - JSON: {"msisdn": "...", "content": "..."} yoki {"received_messages":[{...}]}
      - XML:  <sms-request><message ...><content>...</content></message></sms-request>
    """
    messages = []

    # 1) JSON harakat
    if "application/json" in content_type.lower():
        try:
            data = json.loads(body.decode("utf-8"))
            if isinstance(data, dict):
                if "received_messages" in data and isinstance(data["received_messages"], list):
                    # oldindan sen ko'rsatgan format
                    for m in data["received_messages"]:
                        messages.append({
                            "msisdn": _normalize_phone(m.get("msisdn")),
                            "operator": m.get("operator"),
                            "service_number": m.get("service_number"),
                            "submit_date": m.get("submit_date"),
                            "content": (m.get("content") or "").strip(),
                        })
                else:
                    # yakkalik format: {"msisdn": "...", "content": "...", ...}
                    messages.append({
                        "msisdn": _normalize_phone(data.get("msisdn")),
                        "operator": data.get("operator"),
                        "service_number": data.get("service_number"),
                        "submit_date": data.get("submit_date"),
                        "content": (data.get("content") or "").strip(),
                    })
            return [m for m in messages if m.get("msisdn") and m.get("content")]
        except Exception:
            # JSON bo'lmasa — XML ga tushamiz
            pass

    # 2) XML harakat
    try:
        # Ko‘rsatilgan XML: <sms-request><message ...><content>...</content></message></sms-request>
        root = ET.fromstring(body.decode("utf-8"))
        # ildiz nomi turli bo'lishi mumkin — "sms-request" yoki "request"
        tag = root.tag.lower()
        if tag.endswith("sms-request") or tag.endswith("request") or tag == "sms-request":
            for msg in root.findall(".//message"):
                msisdn = msg.attrib.get("msisdn")
                operator = msg.attrib.get("operator")
                service_number = msg.attrib.get("service-number") or msg.attrib.get("service_number")
                submit_date = msg.attrib.get("submit-date") or msg.attrib.get("submit_date")
                content_el = msg.find("content")
                content_text = content_el.text.strip() if content_el is not None and content_el.text else ""
                messages.append({
                    "msisdn": _normalize_phone(msisdn),
                    "operator": operator,
                    "service_number": service_number,
                    "submit_date": submit_date,
                    "content": content_text,
                })
        else:
            # muqobil XML format (xmltodict bilan)
            d = xmltodict.parse(body)
            # {"request":{"phone":"...","code":"..."}}
            req = d.get("request") or d.get("sms-request")
            if req:
                phone = req.get("phone") or req.get("msisdn")
                code = req.get("code") or req.get("content")
                messages.append({
                    "msisdn": _normalize_phone(phone),
                    "operator": req.get("operator"),
                    "service_number": req.get("originator") or req.get("service_number"),
                    "submit_date": req.get("timestamp"),
                    "content": (code or "").strip(),
                })
    except Exception:
        # umuman parse bo'lmasa, bo'sh qaytamiz
        return []

    return [m for m in messages if m.get("msisdn") and m.get("content")]

# --- TEST SMS (ixtiyoriy) ---

def _parse_incoming_request(body, content_type):
    """
    Kiruvchi requestni JSON yoki XML sifatida parse qilish.
    Har doim list qaytaradi.
    """
    items = []

    if "application/json" in content_type:
        data = json.loads(body.decode("utf-8"))
        if "messages" in data:
            for m in data["messages"]:
                items.append({
                    "msisdn": m.get("recipient"),
                    "content": m.get("sms", {}).get("content", {}).get("text"),
                    "service_number": m.get("sms", {}).get("originator"),
                })
    else:  # XML
        root = ET.fromstring(body.decode("utf-8"))
        for msg in root.findall("message"):
            items.append({
                "msisdn": msg.get("msisdn"),
                "content": msg.findtext("content"),
                "service_number": msg.get("service-number"),
            })

    return items



def _pm_send_sms(msisdn, text):
    """
    PlayMobile API orqali SMS yuborish (soddalashtirilgan).
    Hozircha faqat log qilib qo'yamiz.
    """
    logger.info(f"SMS yuborildi → {msisdn}: {text}")
    return {"ok": True}


logger = logging.getLogger(__name__)

def _normalize_phone(msisdn: str) -> str:
    if not msisdn:
        return ""
    digits = "".join(filter(str.isdigit, msisdn))
    if digits.startswith("998"):
        return digits
    if len(digits) == 9 and digits.startswith("9"):
        return "998" + digits
    return digits

@method_decorator(csrf_exempt, name="dispatch")
class SMSWebhookForwardView(View):
    """
    Kiruvchi SMS/XML/JSON requestni o'qib, 
    uni avtomatik SMSxabar API-ga yuboradi va JSON qaytaradi.
    """
    def post(self, request, *args, **kwargs):
        try:
            raw_body = request.body
            content_type = request.content_type.lower()

            # 1. XML bo'lsa, JSON shaklida forward qilish uchun dictga o'girib qo'yish
            payload = None
            if "xml" in content_type:
                root = ET.fromstring(raw_body)
                messages_list = []
                for msg in root.findall("message"):
                    msisdn = _normalize_phone(msg.attrib.get("msisdn"))
                    content_el = msg.find("content")
                    text = content_el.text.strip() if content_el is not None else ""
                    service_number = msg.attrib.get("service-number")
                    messages_list.append({
                        "msisdn": msisdn,
                        "content": text,
                        "service_number": service_number,
                        "original_attrs": msg.attrib
                    })
                    # log DB
                    SMSAttempt.objects.create(
                        phone_number=msisdn,
                        promo_code=text,
                        is_successful=None,
                        response_message="Forwarded",
                        received_at=timezone.now(),
                        originator=service_number
                    )
                payload = {"messages": messages_list}

            elif "json" in content_type:
                payload = json.loads(raw_body)
                # log DB
                for m in payload.get("messages", []):
                    SMSAttempt.objects.create(
                        phone_number=_normalize_phone(m.get("recipient") or m.get("msisdn")),
                        promo_code=m.get("sms", {}).get("content", {}).get("text", ""),
                        is_successful=None,
                        response_message="Forwarded",
                        received_at=timezone.now(),
                        originator=m.get("sms", {}).get("originator")
                    )

            else:
                # content-type boshqacha bo'lsa ham raw yuborish
                payload = {"raw_body": raw_body.decode("utf-8")}

            # 2. Forward qilish
            resp = requests.post(
                "https://send.smsxabar.uz/broker-api/send",
                json=payload,
                timeout=10
            )
            try:
                resp_json = resp.json()
            except Exception:
                resp_json = {"status": "error", "text": resp.text}

            # 3. JSON formatida qaytarish
            return JsonResponse({"status": "ok", "forward_response": resp_json})

        except Exception as e:
            logger.error(f"SMSWebhookForwardView error: {e}")
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
def _build_reply_for_code(promo, msisdn):
    if not promo.is_valid():
        return "Kod muddati o'tgan yoki ishlatilgan.", False
    if not promo.use_code(phone_number=msisdn):
        return "Kod allaqachon ishlatilgan.", False
    Winner.objects.create(phone_number=msisdn, promo_code=promo)
    return "Kod tasdiqlandi!", True

@method_decorator(csrf_exempt, name='dispatch')
class XMLtoJSONWebhookView(View):
    """
    Kiruvchi XML qabul qiladi va har doim JSON javob beradi.
    """

    def post(self, request, *args, **kwargs):
        try:
            body = request.body.decode("utf-8")
            root = ET.fromstring(body)
            results = []

            for msg in root.findall("message"):
                msisdn = _normalize_phone(msg.attrib.get("msisdn"))
                message_id = msg.attrib.get("id")
                content_el = msg.find("content")
                content = (content_el.text or "").strip().upper() if content_el is not None else ""

                # SMSAttempt log
                attempt = SMSAttempt.objects.create(
                    phone_number=msisdn,
                    promo_code=content,
                    is_successful=False,
                    response_message="Initial",
                    received_at=timezone.now(),
                    originator=msg.attrib.get("service-number")
                )

                # Promo tekshirish
                reply_text = ""
                status_text = "error"
                try:
                    promo = PromoCode.objects.get(code=content)
                    reply_text, success = _build_reply_for_code(promo, msisdn)
                    if success:
                        status_text = "success"
                except PromoCode.DoesNotExist:
                    reply_text = "Kod noto‘g‘ri"

                # Attempt yangilash
                attempt.is_successful = (status_text == "success")
                attempt.response_message = reply_text
                attempt.save()

                results.append({
                    "msisdn": msisdn,
                    "message_id": message_id,
                    "status": status_text,
                    "reply": reply_text
                })

            # JSON javob
            return JsonResponse({"status": "ok", "results": results})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=400)
        
@method_decorator(csrf_exempt, name='dispatch')
class UniversalSMSWebhookView(View):
    """
    Kiruvchi SMS XML qabul qiladi va JSON javob beradi.
    """

    def post(self, request, *args, **kwargs):
        try:
            body = request.body.decode("utf-8")
            root = ET.fromstring(body)

            results = []

            for msg in root.findall("message"):
                msisdn = _normalize_phone(msg.attrib.get("msisdn"))
                message_id = msg.attrib.get("id")
                content_el = msg.find("content")
                content = (content_el.text or "").strip().upper() if content_el is not None else ""

                # SMSAttempt log
                attempt = SMSAttempt.objects.create(
                    phone_number=msisdn,
                    promo_code=content,
                    is_successful=False,
                    response_message="Initial",
                    received_at=timezone.now(),
                    originator=msg.attrib.get("service-number")
                )

                # Promo tekshirish
                reply_text = ""
                status_text = "error"
                try:
                    promo = PromoCode.objects.get(code=content)
                    reply_text, success = _build_reply_for_code(promo, msisdn)
                    if success:
                        status_text = "success"
                except PromoCode.DoesNotExist:
                    reply_text = "Kod noto‘g‘ri"

                # Attempt yangilash
                attempt.is_successful = (status_text == "success")
                attempt.response_message = reply_text
                attempt.save()

                results.append({
                    "msisdn": msisdn,
                    "message_id": message_id,
                    "status": status_text,
                    "reply": reply_text
                })

            return JsonResponse({"status": "ok", "results": results})

        except Exception as e:
            logger.error(f"SMSWebhook error: {str(e)}")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

@method_decorator(csrf_exempt, name="dispatch")
class SMSWebhookView(View):
    """
    XML kiruvchi requestni qabul qiladi, 
    har bir xabarni tekshiradi va JSON ok javob qaytaradi.
    """
    def post(self, request, *args, **kwargs):
        try:
            body = request.body.decode("utf-8")
            root = ET.fromstring(body)
            
            for msg in root.findall("message"):
                msisdn = _normalize_phone(msg.attrib.get("msisdn"))
                content_el = msg.find("content")
                content = (content_el.text or "").strip().upper() if content_el is not None else ""

                if not msisdn or not content:
                    continue  # bo‘sh qiymat bo‘lsa e’tiborga olmaymiz

                # 1. SMSAttempt log
                attempt = SMSAttempt.objects.create(
                    phone_number=msisdn,
                    promo_code=content,
                    is_successful=False,
                    response_message="Initial",
                    is_valid=False,
                    received_at=timezone.now(),
                    originator=msg.attrib.get("service-number")
                )

                # 2. Promo tekshirish
                try:
                    promo = PromoCode.objects.get(code=content)
                    reply_text, success = _build_reply_for_code(promo, msisdn)
                except PromoCode.DoesNotExist:
                    reply_text = "Kod noto‘g‘ri. Iltimos, qaytadan urinib ko‘ring."
                    success = False

                # 3. Attempt yangilash
                attempt.is_successful = success
                attempt.response_message = reply_text
                attempt.is_valid = success
                attempt.save()

                # 4. SMS yuborish/log
                res = send_sms(msisdn, reply_text)
                logger.error(f"sending sms data to user: {res}")

            # 5. Har doim JSON ok qaytarish
            return JsonResponse({"status": "ok"})

        except Exception as e:
            logger.error(f"SMSWebhookView error: {e}")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

SMS_GATEWAY_URL = "https://send.smsxabar.uz/broker-api/send"
LOGIN = "superbaraban"
PASSWORD = "oC%1Xq*№.)|*8q"
ORIGINATOR = "2600"  # sizning xizmat raqamingiz

@csrf_exempt
def sms_webhook(request):
    if request.method != "POST":
        return JsonResponse({"status": "error", "message": "Faqat POST ruxsat etiladi"})

    try:
        data = json.loads(request.body.decode("utf-8"))
        phone = data.get("msisdn")
        message = data.get("content", "").strip().upper()
        originator = data.get("service-number", "2600")

        # 🔒 Telefon bloklanganmi?
        blocked = PhoneNumberBlock.objects.filter(phone_number=phone).first()
        if blocked and blocked.is_blocked():
            reply = "Siz vaqtincha bloklangansiz. Keyinroq urinib ko‘ring."
            SMSAttempt.from_request(phone, message, originator, reply, False)
            return JsonResponse({"status": "error", "message": reply})

        # 🔎 Promo kodni tekshiramiz
        try:
            promo = PromoCode.objects.get(code=message)
        except PromoCode.DoesNotExist:
            reply = "Kod noto‘g‘ri. Iltimos, qaytadan urinib ko‘ring."
            SMSAttempt.from_request(phone, message, originator, reply, False)
            # bloklash hisobini oshirish
            if blocked:
                blocked.register_attempt()
            else:
                PhoneNumberBlock.objects.create(
                    phone_number=phone,
                    blocked_until=timezone.now(),
                    attempt_count=1
                )
            return JsonResponse({"status": "error", "message": reply})

        # ✅ Kod to‘g‘ri va hali ishlatilmaganmi?
        if promo.check_and_use(phone):
            reply = f"Tabriklaymiz! {promo.code} muvaffaqiyatli tasdiqlandi."
            SMSAttempt.from_request(phone, promo.code, originator, reply, True)
            # Javobni qaytarish
            return JsonResponse({"status": "success", "message": reply})

        else:
            reply = "Bu kod allaqachon ishlatilgan yoki muddati tugagan."
            SMSAttempt.from_request(phone, promo.code, originator, reply, False)
            return JsonResponse({"status": "error", "message": reply})

    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)})
    

def test_sms(request):
    """
    Tezkor test: serverdan o'zimizga SMS yuborish.
    GET ?to=9989xxxxxxx&text=Salom
    """
    to = _normalize_phone(request.GET.get("to", "998901234567"))
    text = request.GET.get("text", "Test xabar")
    res = _pm_send_sms(to, text)
    return JsonResponse({"to": to, "text": text, "result": res})

class StatisticsView(APIView):
    def get(self, request):
        try:
            total_codes = PromoCode.objects.count()
            used_codes = PromoCode.objects.filter(status='used').count() if hasattr(PromoCode, "status") else PromoCode.objects.filter(is_used=True).count()
            active_codes = PromoCode.objects.filter(status='active').count() if hasattr(PromoCode, "status") else PromoCode.objects.filter(is_used=False).count()

            total_attempts = SMSAttempt.objects.count()
            successful_attempts = SMSAttempt.objects.filter(is_successful=True).count()

            last_24h = timezone.now() - timedelta(hours=24)
            recent_attempts = SMSAttempt.objects.filter(created_at__gte=last_24h).count()
            recent_successful = SMSAttempt.objects.filter(created_at__gte=last_24h, is_successful=True).count()

            top_phones = SMSAttempt.objects.values('phone_number').annotate(count=Count('id')).order_by('-count')[:5]
            blocked_count = PhoneNumberBlock.objects.filter(blocked_until__gt=timezone.now()).count()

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
            return Response({'error': 'Statistika olishda xatolik'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class WinnersListView(APIView):
    def get(self, request):
        try:
            winners = Winner.objects.all().order_by('-selected_at')
            data = [
                {
                    "phone_number": w.phone_number,
                    "promo_code": getattr(w.promo_code, "code", str(w.promo_code_id)),
                    "selected_at": w.selected_at.isoformat(),
                    "prize_description": w.prize_description,
                    "is_notified": w.is_notified,
                    # Tanlov turini aniqlash (agar mavjud bo'lsa)
                    "selection_type": getattr(w, 'selection_type', 'yangi_golib')
                } for w in winners
            ]
            return Response({'winners': data, 'total_winners': len(data)})
        except Exception as e:
            logger.error(f"Winners list error: {str(e)}")
            return Response({'error': "G'oliblar ro'yxatini olishda xatolik"}, status=500)

class HealthCheckView(APIView):
    def get(self, request):
        return Response({'status': 'healthy', 'timestamp': timezone.now(), 'version': '1.0.0'})

class WinnersDownloadView(APIView):
    def get(self, request):
        try:
            import os
            file_type = request.GET.get('type', 'week')  # 'week' or 'month'

            if file_type == 'week':
                file_path = os.path.join(settings.BASE_DIR, '1_week.txt')
                filename = '1_week.txt'
            elif file_type == 'month':
                file_path = os.path.join(settings.BASE_DIR, '1_month.txt')
                filename = '1_month.txt'
            else:
                return Response({'error': 'Noto\'g\'ri fayl turi'}, status=400)

            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                response = HttpResponse(content, content_type='text/plain; charset=utf-8')
                response['Content-Disposition'] = f'attachment; filename="{filename}"'
                return response
            else:
                return Response({'error': f'{filename} fayli topilmadi'}, status=404)
        except Exception as e:
            logger.error(f"Winners download error: {str(e)}")
            return Response({'error': 'Fayl yuklab olishda xatolik'}, status=500)

class WeeklyWinnersView(APIView):
    def get(self, request):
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

            return Response({'weekly_winners': weekly_data})
        except Exception as e:
            logger.error(f"Weekly winners error: {str(e)}")
            return Response({'error': 'Haftalik g\'oliblar olishda xatolik'}, status=500)

class RandomPhoneView(APIView):
    # Hech qachon tanlanmasligi kerak bo'lgan raqamlar
    PERMANENT_BLACKLIST = {
        '998939659612',  # 93 965 96 12
        '998950021276',  # 95 002 12 76
        '998978441102',  # 97 844 11 02
        '998935608775',  # 93 560 87 75
        '998990903992',  # 99 090 39 92
    }

    def get(self, request):
        try:
            from datetime import date
            from django.utils import timezone

            # 📅 Sana filtri
            start_date = date(2025, 9, 30)
            today = timezone.now().date()

            # ✅ Faqat to'g'ri promo kod yuborganlar
            successful_attempts = SMSAttempt.objects.filter(
                is_successful=True,
                created_at__date__gte=start_date,
                created_at__date__lte=today
            ).exclude(phone_number='').exclude(phone_number__isnull=True)

            if not successful_attempts.exists():
                return Response({'error': "Hech qanday to'g'ri promo kod yuborgan raqam topilmadi"}, status=400)

            # 🔢 Barcha muvaffaqiyatli raqamlar
            all_successful_phones = list(set([
                a.phone_number for a in successful_attempts 
                if a.phone_number not in self.PERMANENT_BLACKLIST
            ]))

            if not all_successful_phones:
                return Response({'error': 'Bazadan mos raqam topilmadi'}, status=400)

            # 🏆 Hali g'olib bo'lmagan raqamlarni topish
            existing_winners = Winner.objects.values_list('phone_number', flat=True)
            non_winner_phones = [phone for phone in all_successful_phones if phone not in existing_winners]

            # 🎲 ASOSIY TANLOV LOGIKASI
            if non_winner_phones:
                # 1. Avval hali g'olib bo'lmaganlardan tanlash
                selected_phone = random.choice(non_winner_phones)
                selection_type = "yangi_golib"
                print(f"YANGI G'OLIB: {selected_phone} ({len(non_winner_phones)} ta yangi nomzod qoldi)")
                
                # Yangi g'olibni bazaga qo'shish
                default_promo, _ = PromoCode.objects.get_or_create(
                    code='RANDOM_WINNER',
                    defaults={'status': 'used', 'description': "Tasodifiy g'olib uchun"}
                )

                winner = Winner.objects.create(
                    phone_number=selected_phone,
                    promo_code=default_promo,
                    prize_description="Tasodifiy g'olib",
                    selected_at=timezone.now()
                )
                
            else:
                # 2. Hammasi allaqachon g'olib bo'lgan, shu g'oliblardan tasodifiy tanlash
                selected_phone = random.choice(all_successful_phones)
                selection_type = "qayta_golib"
                print(f"QAYTA G'OLIB: {selected_phone} (barcha {len(all_successful_phones)} ta allaqachon g'olib)")

            # 📊 Ma'lumotlarni tayyorlash
            region = self.get_region_for_phone(selected_phone)
            now = timezone.now()
            date_str = now.strftime('%Y-%m-%d')
            hour_str = now.strftime('%H:%M:%S')

            # 💾 Faylga saqlash
            self.save_winner_to_file(selected_phone, date_str, hour_str, region, selection_type)

            return Response({
                'phone': selected_phone,
                'date': date_str,
                'hour': hour_str,
                'region': region,
                'selection_type': selection_type,
                'total_candidates': len(all_successful_phones),
                'remaining_new_candidates': len(non_winner_phones),
                'message': 'Yangi g\'olib tanlandi' if selection_type == 'yangi_golib' else 'Qayta g\'olib tanlandi'
            })

        except Exception as e:
            logger.error(f"Random phone selection error: {str(e)}")
            return Response({'error': 'Tasodifiy raqam tanlashda xatolik'}, status=500)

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

    def save_winner_to_file(self, phone, date, time, region, selection_type):
        """G'olib ma'lumotlarini faylga saqlash"""
        try:
            import os
            winner_data = f"{phone},{date},{time},{region},{selection_type}\n"

            # 1_week.txt va 1_month.txt ga saqlash
            week_file = os.path.join(settings.BASE_DIR, '1_week.txt')
            month_file = os.path.join(settings.BASE_DIR, '1_month.txt')
            
            with open(week_file, 'a', encoding='utf-8') as f:
                f.write(winner_data)
            with open(month_file, 'a', encoding='utf-8') as f:
                f.write(winner_data)

            logger.info(f"G'olib saqlandi: {phone} - {selection_type}")
        except Exception as e:
            logger.error(f"Winner file save error: {str(e)}")

    def reset_promo_codes(self, winner_phone):
        """Tanlangan g'olibning barcha promo kodlarini 0 ga tushirish"""
        try:
            if winner_phone:
                # Bu raqamga tegishli barcha faol promo kodlarni topish
                used_codes = PromoCode.objects.filter(
                    used_by=winner_phone,
                    status='active'
                )

                if used_codes.exists():
                    # Kodlarni ishlatilgan deb belgilash
                    updated_count = used_codes.update(status='used')
                    logger.info(f"✅ G'olib {winner_phone} ning {updated_count} ta promo kodi 0 ga tushirildi")
                else:
                    logger.info(f"ℹ️ G'olib {winner_phone} da faol promo kod topilmadi")
        except Exception as e:
            logger.error(f"❌ Promo codes reset error: {str(e)}")

# --- KIRUVCHI SMS WEBHOOK ---


class RandomStatisticsAPI(APIView):
    def get(self, request):
        try:
            # Asosiy statistika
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
            
            # Viloyatlar bo'yicha statistika
            region_stats = SMSAttempt.objects.filter(is_successful=True)\
                .values('region')\
                .annotate(total=Count('id'))\
                .order_by('-total')
            
            # Haftalik va oylik ma'lumotlar
            weekly_data = self.get_time_series_data(7)
            monthly_data = self.get_time_series_data(30)
            
            # Oxirgi g'oliblar
            recent_winners = Winner.objects.select_related('promo_code')\
                .order_by('-selected_at')[:20]\
                .values('id', 'phone_number', 'selected_at', 'promo_code__code')
            
            return Response({
                'stats': stats,
                'region_stats': list(region_stats),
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
            count = Winner.objects.filter(selected_at__date=date).count()
            data.append({
                'day': date.strftime('%m-%d'),
                'count': count
            })
        return list(reversed(data))

class DeleteWinnerAPI(APIView):
    def post(self, request):
        try:
            winner_id = request.data.get('winner_id')
            winner = Winner.objects.get(id=winner_id)
            winner.delete()
            
            return Response({'success': True, 'message': 'G\'olib o\'chirildi'})
        except Winner.DoesNotExist:
            return Response({'error': 'G\'olib topilmadi'}, status=404)
        except Exception as e:
            logger.error(f"Delete winner error: {str(e)}")
            return Response({'error': 'O\'chirishda xatolik'}, status=500)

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
                return Response({'error': 'Noto\'g\'ri hisobot turi'}, status=400)
            
            content = self.generate_winner_report(winners, report_type)
            
            response = HttpResponse(content, content_type='text/plain; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
            
        except Exception as e:
            logger.error(f"Export winners error: {str(e)}")
            return Response({'error': 'Hisobot yaratishda xatolik'}, status=500)
    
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




@method_decorator(csrf_exempt, name='dispatch')
class SMSReceiveView(View):
    def post(self, request, *args, **kwargs):
        try:
            data = json.loads(request.body)
            recipient = data.get("recipient")
            message_id = data.get("message-id")
            sms_content = data.get("sms", {}).get("content", {}).get("text")

            if not recipient or not sms_content:
                return JsonResponse({"status": "error", "message": "Recipient yoki text yo'q"})

            # SMS urinishini yozib qo'yish (dastlab muvaffaqiyatsiz)
            attempt = SMSAttempt.objects.create(
                phone_number=recipient,
                promo_code=sms_content,
                is_successful=False,
                response_message="Invalid or already used code."
            )

            try:
                promo = PromoCode.objects.get(code=sms_content)
            except PromoCode.DoesNotExist:
                return JsonResponse({"status": "error", "message": "Yaroqsiz kod."})

            # Kod tekshirish
            if not promo.is_valid():
                return JsonResponse({"status": "error", "message": "Kod muddati o'tgan yoki ishlatilgan."})

            # Koddan foydalanish
            if not promo.use_code(phone_number=recipient):
                return JsonResponse({"status": "error", "message": "Kod allaqachon ishlatilgan."})

            # Muvaffaqiyatli bo'lsa
            attempt.is_successful = True
            attempt.response_message = "Promo-kod qabul qilindi."
            attempt.save()

            Winner.objects.create(
                phone_number=recipient,
                promo_code=promo,
            )

            return JsonResponse({"status": "ok"})

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)})

# --- PLAY MOBILE STATUS (DLR) CALLBACK ---

@method_decorator(csrf_exempt, name="dispatch")
class PlayMobileStatusView(View):
    """
    Play Mobile /status push: ular yuborishadi:
    {
      "messages":[
        {"message-id":"...", "channel":"sms","status":"DELIVERED","status-date":"...","operator":"...", "message-parts":"1"}
      ]
    }
    """
    def post(self, request, *args, **kwargs):
        try:
            # JSON expected. Agar XML kelsa, kerak bo'lsa xuddi webhookdagidek parse qilsa bo'ladi.
            data = json.loads(request.body.decode("utf-8"))
            messages = data.get("messages", []) if isinstance(data, dict) else []
            # hozir loglash yoki kerak bo'lsa SMSAttempt bilan bog'lab qo'yish mumkin
            logger.info(f"PlayMobile DLR: {messages}")
            return JsonResponse({"status": "ok"})
        except Exception as e:
            logger.error(f"DLR parse error: {e}")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)


# --- ADMIN DASHBOARD (sening kodin saqlab qo'ydim) ---

def admin_dashboard_view(request):
    stats = {
        'total_codes': PromoCode.objects.count(),
        'used_codes': PromoCode.objects.filter(status='used').count() if hasattr(PromoCode, "status") else PromoCode.objects.filter(is_used=True).count(),
        'active_codes': PromoCode.objects.filter(status='active').count() if hasattr(PromoCode, "status") else PromoCode.objects.filter(is_used=False).count(),
        'expired_codes': PromoCode.objects.filter(status='expired').count() if hasattr(PromoCode, "status") else 0,
        'total_attempts': SMSAttempt.objects.count(),
        'successful_attempts': SMSAttempt.objects.filter(is_successful=True).count(),
        'unique_phones': SMSAttempt.objects.values('phone_number').distinct().count(),
        'blocked_phones': PhoneNumberBlock.objects.filter(blocked_until__gt=timezone.now()).count(),
        'winners_count': Winner.objects.count(),
    }

    today = timezone.now().date()
    stats['today_attempts'] = SMSAttempt.objects.filter(created_at__date=today).count()
    stats['today_winners'] = Winner.objects.filter(selected_at__date=today).count()
    stats['active_phones'] = stats['unique_phones'] - stats['blocked_phones']
    stats['total_winners'] = stats['winners_count']

    if stats['total_attempts'] > 0:
        stats['success_rate'] = round((stats['successful_attempts'] / stats['total_attempts']) * 100, 1)
    else:
        stats['success_rate'] = 0

    recent_sms = SMSAttempt.objects.order_by('-created_at')[:15]
    recent_winners = Winner.objects.order_by('-selected_at')[:5]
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
        'system_load': 25,
    }
    return render(request, 'admin/index.html', context)
 