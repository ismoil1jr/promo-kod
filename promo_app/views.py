# views.py (TO'LIQ YANGILANGAN)

import json
import uuid
import logging
import re
from datetime import timedelta

import requests
import xml.etree.ElementTree as ET
import xmltodict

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

def _normalize_phone(msisdn: str) -> str:
    """Raqamni '9989XXXXXXXX' ko'rinishida tozalash."""
    if not msisdn:
        return msisdn
    digits = re.sub(r"[^\d]", "", msisdn)
    if digits.startswith("998"):
        return digits
    # Agar 9xx... bo'lsa, oldiga 998 qo'shamiz
    if len(digits) == 9 and digits.startswith("9"):
        return f"998{digits}"
    # +998 bilan kelsa
    if digits.startswith("998") and len(digits) == 12:
        return digits
    return digits


def _pm_send_sms(recipient: str, text: str, message_id: str | None = None, ttl_seconds: int = 300) -> dict:
    """
    Play Mobile API orqali SMS yuborish.
    Docs: POST {BASE}/send  (Basic Auth)
    """
    base = getattr(settings, "PLAYMOBILE_BASE_URL", "https://send.smsxabar.uz/broker-api")
    username = getattr(settings, "PLAYMOBILE_USERNAME", "")
    password = getattr(settings, "PLAYMOBILE_PASSWORD", "")
    originator = getattr(settings, "SERVICE_ORIGINATOR", "2600")

    if not message_id:
        message_id = f"app-{uuid.uuid4().hex[:12]}"

    payload = {
        # umumiy sms sozlamalari (xohlasang umumiy "sms" bo'limini ham berish mumkin)
        "messages": [
            {
                "recipient": recipient,
                "message-id": message_id,
                "sms": {
                    "originator": originator,
                    "ttl": str(ttl_seconds),
                    "content": {"text": text},
                },
            }
        ]
    }

    url = f"{base}/send"
    try:
        r = requests.post(url, auth=(username, password), json=payload, timeout=15)
        r.raise_for_status()
        # Play Mobile “Request is received.” matnini body’da qaytaradi
        try:
            data = r.json()
        except Exception:
            data = {"raw": r.text}
        # Outgoing log
        try:
            OutgoingSMS.objects.create(
                recipient=recipient,
                message_id=message_id,
                originator=originator,
                text=text,
            )
        except Exception as e:
            logger.warning(f"OutgoingSMS log yozilmadi: {e}")

        return {"ok": True, "pm_response": data}
    except requests.RequestException as e:
        logger.error(f"PlayMobile send error: {e}")
        return {"ok": False, "error": str(e)}


def _build_reply_for_code(promo: PromoCode, phone: str) -> tuple[str, bool]:
    """
    PromoCode ga qarab foydalanuvchiga yuboriladigan matn va success flagini qaytaradi.
    """
    # Muddati tugagan bo'lsa, modeldagi is_valid() o'zi 'expired' ga o'zgartiradi
    if not promo.is_valid():
        return "Kechirasiz, kod muddati tugagan yoki faol emas.", False

    # Koddan foydalanish (lock)
    if not promo.use_code(phone_number=phone):
        return "Kechirasiz, kod allaqachon ishlatilgan.", False

    # Winner yozamiz
    try:
        Winner.objects.create(phone_number=phone, promo_code=promo)
    except Exception as e:
        logger.warning(f"Winner yaratishda xatolik: {e}")

    return "Tabriklaymiz! Promo-kod qabul qilindi. Siz g'oliblar ro'yxatiga qo'shildingiz.", True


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
                    "selected_at": w.selected_at,
                    "prize_description": w.prize_description,
                    "is_notified": w.is_notified,
                } for w in winners
            ]
            return Response({'winners': data, 'total_winners': len(data)})
        except Exception as e:
            logger.error(f"Winners list error: {str(e)}")
            return Response({'error': "G'oliblar ro'yxatini olishda xatolik"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class HealthCheckView(APIView):
    def get(self, request):
        return Response({'status': 'healthy', 'timestamp': timezone.now(), 'version': '1.0.0'})

# --- KIRUVCHI SMS WEBHOOK ---

@method_decorator(csrf_exempt, name="dispatch")
class SMSWebhookView(View):
    """
    Provider foydalanuvchi yuborgan SMS'ni shu URL'ga POST qiladi.
    JSON ham, XML ham qabul qilamiz.
    Qabul qilingach, promo-kodni tekshiramiz va FOYDALANUVCHIGA JAVOB SMS yuboramiz.
    """
    def post(self, request, *args, **kwargs):
        try:
            content_type = request.META.get("CONTENT_TYPE", "")
            body = request.body or b""
            incoming = _parse_incoming_request(body, content_type)

            processed = []
            for item in incoming:
                msisdn = item.get("msisdn")
                content = (item.get("content") or "").strip().upper()

                # SMSAttempt log — hozircha muvaffaqiyatsiz deb belgilaymiz, keyin yangilaymiz
                attempt = SMSAttempt.objects.create(
                    phone_number=msisdn,
                    promo_code=content,
                    is_successful=False,
                    response_message="Initial",
                    is_valid=False,
                    received_at=timezone.now(),
                    originator=item.get("service_number"),
                )

                # Promo tekshiruv
                reply_text = ""
                success = False
                try:
                    promo = PromoCode.objects.get(code=content)
                    reply_text, success = _build_reply_for_code(promo, msisdn)
                except PromoCode.DoesNotExist:
                    reply_text = "Kiritilgan promo-kod topilmadi. Iltimos, kodni tekshirib qaytadan yuboring."

                # Javob SMS yuborish
                send_res = _pm_send_sms(msisdn, reply_text)

                # Attempt yangilash
                attempt.is_successful = bool(success)
                attempt.response_message = reply_text
                attempt.is_valid = bool(success)
                attempt.save()

                processed.append({
                    "msisdn": msisdn,
                    "content": content,
                    "reply_text": reply_text,
                    "sent_ok": send_res.get("ok", False),
                })

            return JsonResponse({"status": "success", "processed": processed})

        except Exception as e:
            logger.exception("SMSWebhookView error")
            return JsonResponse({"status": "error", "message": str(e)}, status=400)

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
            attempt.response_message = "Promo-kod qabul qilindi. Siz g'olibsiz!"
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
