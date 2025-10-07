from django.db import models
from django.utils import timezone
import re, requests, uuid

class PromoCode(models.Model):
    STATUS_CHOICES = [
        ('active', 'Faol'),
        ('used', 'Ishlatilgan'),
        ('expired', 'Muddati tugagan'),
        ('disabled', 'O‘chirilgan'),
    ]

    code = models.CharField(max_length=50, unique=True, verbose_name="Promo kod")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name="Holat")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan vaqt")
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name="Tugash vaqti")
    used_at = models.DateTimeField(null=True, blank=True, verbose_name="Ishlatilgan vaqt")
    used_by = models.CharField(max_length=20, null=True, blank=True, verbose_name="Ishlatgan telefon")
    description = models.TextField(blank=True, verbose_name="Tavsif")

    class Meta:
        verbose_name = "Promo kod"
        verbose_name_plural = "Promo kodlar"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.code} - {self.get_status_display()}"

    def is_valid(self):
        """Kod hali ishlatilmagan va muddati tugamaganligini tekshiradi"""
        if self.status != 'active':
            return False
        if self.expires_at and self.expires_at < timezone.now():
            self.status = 'expired'
            self.save(update_fields=["status"])
            return False
        return True

    def use_code(self, phone_number: str) -> bool:
        """
        Kodni ishlatadi agar u faol bo'lsa.
        Agar allaqachon ishlatilgan bo'lsa yoki muddati tugagan bo'lsa False qaytaradi.
        """
        if self.is_valid():
            self.status = 'used'
            self.used_at = timezone.now()
            self.used_by = phone_number
            self.save(update_fields=["status", "used_at", "used_by"])
            return True
        return False

    def check_and_use(self, phone_number: str) -> bool:
        """
        Kodni tekshiradi va ishlatadi (eski usul uchun moslik).
        """
        return self.use_code(phone_number)


class SMSAttempt(models.Model):
    phone_number = models.CharField(max_length=20)
    promo_code = models.CharField(max_length=50)
    is_successful = models.BooleanField(default=False)
    response_message = models.TextField()
    is_valid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    region = models.CharField(max_length=50, blank=True)
    message_id = models.CharField(max_length=100, blank=True, null=True)
    originator = models.CharField(max_length=50, blank=True, null=True)
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "SMS urinish"
        verbose_name_plural = "SMS urinishlar"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.phone_number} - {self.promo_code} - {'' if self.is_successful else ''}"

    def save(self, *args, **kwargs):
        if not self.region and self.phone_number:
            self.region = self.detect_region(self.phone_number)
        super().save(*args, **kwargs)

    @classmethod
    def from_request(cls, phone, code, originator, reply, success):
        """Webhookdan kelgan SMSni loglash"""
        return cls.objects.create(
            phone_number=phone,
            promo_code=code,
            is_successful=success,
            response_message=reply,
            is_valid=success,
            originator=originator,
            received_at=timezone.now(),
        )

    def detect_region(self, phone_number):
        clean_phone = re.sub(r'[^\d]', '', phone_number)
        region_codes = {
            '99890': 'Toshkent', '99891': 'Toshkent', '99893': 'Toshkent',
            '99894': 'Toshkent', '99895': 'Toshkent', '99897': 'Toshkent',
            '99898': 'Toshkent', '99899': 'Toshkent',
            '99866': 'Samarqand', '99865': 'Buxoro', '99874': 'Andijon',
            '99873': "Farg'ona", '99869': 'Namangan', '99875': 'Qashqadaryo',
            '99876': 'Surxondaryo', '99879': 'Navoiy', '99872': 'Jizzax',
            '99867': 'Sirdaryo', '99862': 'Xorazm', '99861': "Qoraqalpog'iston",
        }
        for code, region in region_codes.items():
            if clean_phone.startswith(code):
                return region
        return "Noma'lum"


class PhoneNumberBlock(models.Model):
    phone_number = models.CharField(max_length=20, unique=True, verbose_name="Telefon raqam")
    blocked_at = models.DateTimeField(auto_now_add=True, verbose_name="Bloklangan vaqt")
    blocked_until = models.DateTimeField(verbose_name="Blok tugash vaqti")
    attempt_count = models.IntegerField(default=0, verbose_name="Urinishlar soni")

    class Meta:
        verbose_name = "Bloklangan raqam"
        verbose_name_plural = "Bloklangan raqamlar"
        ordering = ['-blocked_at']

    def __str__(self):
        return f"{self.phone_number} - {self.attempt_count} urinish"

    def is_blocked(self):
        return timezone.now() < self.blocked_until

    def register_attempt(self, max_attempts=5, block_minutes=10):
        """Noto‘g‘ri urinishlarni hisoblash va bloklash"""
        self.attempt_count += 1
        if self.attempt_count >= max_attempts:
            self.blocked_until = timezone.now() + timezone.timedelta(minutes=block_minutes)
            self.attempt_count = 0
        self.save()


class Winner(models.Model):
    phone_number = models.CharField(max_length=20, verbose_name="G'olib telefon raqami")
    promo_code = models.ForeignKey(PromoCode, on_delete=models.CASCADE, verbose_name="Promo kod")
    selected_at = models.DateTimeField(auto_now_add=True, verbose_name="Tanlangan vaqt")
    prize_description = models.TextField(blank=True, verbose_name="Sovrin tavsifi")
    is_notified = models.BooleanField(default=False, verbose_name="Xabardor qilinganmi")

    class Meta:
        verbose_name = "G'olib"
        verbose_name_plural = "G'oliblar"
        ordering = ['-selected_at']

    def __str__(self):
        return f"{self.phone_number} - {self.promo_code.code}"


class SystemSettings(models.Model):
    key = models.CharField(max_length=100, unique=True, verbose_name="Kalit")
    value = models.TextField(verbose_name="Qiymat")
    description = models.TextField(blank=True, verbose_name="Tavsif")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Yangilangan vaqt")

    class Meta:
        verbose_name = "Tizim sozlamasi"
        verbose_name_plural = "Tizim sozlamalari"

    def __str__(self):
        return f"{self.key}: {self.value[:50]}"


class OutgoingSMS(models.Model):
    recipient = models.CharField(max_length=15)
    message_id = models.CharField(max_length=50, unique=True, default=uuid.uuid4)
    originator = models.CharField(max_length=10, default="2600")
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Chiquvchi SMS"
        verbose_name_plural = "Chiquvchi SMSlar"

    def __str__(self):
        return f"{self.recipient} - {self.text[:20]}"

    def send_to_gateway(self, login, password):
        """SMSni SMSXabar API orqali yuborish"""
        payload = {
            "messages": [
                {
                    "recipient": self.recipient,
                    "message-id": str(self.message_id),
                    "sms": {
                        "originator": self.originator,
                        "content": {"text": self.text}
                    }
                }
            ]
        }
        url = "https://send.smsxabar.uz/broker-api/send"
        return requests.post(url, json=payload, auth=(login, password))
