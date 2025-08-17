from django.db import models
from django.utils import timezone
from datetime import timedelta
import uuid
import re

class PromoCode(models.Model):
    STATUS_CHOICES = [
        ('active', 'Faol'),
        ('used', 'Ishlatilgan'),
        ('expired', 'Muddati tugagan'),
        ('disabled', 'O\'chirilgan'),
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
        """Promo kodning haqiqiyligini tekshirish"""
        # Agar status faol bo'lmasa
        if self.status != 'active':
            return False
        
        # Agar expires_at o'rnatilgan bo'lsa va vaqt tugagan bo'lsa
        if self.expires_at and self.expires_at < timezone.now():
            self.status = 'expired'
            self.save()
            return False
        
        # Agar expires_at o'rnatilmagan bo'lsa, kod abadiy faol
        return True
    
    def use_code(self, phone_number):
        """Promo koddan foydalanish"""
        if self.is_valid():
            self.status = 'used'
            self.used_at = timezone.now()
            self.used_by = phone_number
            self.save()
            return True
        return False

class SMSAttempt(models.Model):
    phone_number = models.CharField(max_length=20, verbose_name="Telefon raqam")
    promo_code = models.CharField(max_length=50, verbose_name="Yuborilgan kod")
    is_successful = models.BooleanField(default=False, verbose_name="Muvaffaqiyatli")
    response_message = models.TextField(verbose_name="Javob xabari")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yuborilgan vaqt")
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name="IP manzil")
    region = models.CharField(max_length=50, blank=True, verbose_name="Viloyat")
    
    class Meta:
        verbose_name = "SMS urinish"
        verbose_name_plural = "SMS urinishlar"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.phone_number} - {self.promo_code} - {'✅' if self.is_successful else '❌'}"
    
    def save(self, *args, **kwargs):
        # Viloyatni avtomatik aniqlash
        if not self.region and self.phone_number:
            self.region = self.detect_region(self.phone_number)
        super().save(*args, **kwargs)
    
    def detect_region(self, phone_number):
        """Telefon raqamdan viloyatni aniqlash"""
        # Raqamni tozalash
        clean_phone = re.sub(r'[^\d]', '', phone_number)
        
        # Viloyat kodlari
        region_codes = {
            # Toshkent
            '99890': 'Toshkent', '99891': 'Toshkent', '99893': 'Toshkent', 
            '99894': 'Toshkent', '99895': 'Toshkent', '99897': 'Toshkent',
            '99898': 'Toshkent', '99899': 'Toshkent',
            
            # Toshkent viloyati
            '99869': 'Toshkent viloyati',
            
            # Samarqand
            '99866': 'Samarqand',
            
            # Buxoro
            '99865': 'Buxoro',
            
            # Andijon
            '99874': 'Andijon',
            
            # Farg\'ona
            '99873': 'Farg\'ona',
            
            # Namangan
            '99869': 'Namangan',
            
            # Qashqadaryo
            '99875': 'Qashqadaryo',
            
            # Surxondaryo
            '99876': 'Surxondaryo',
            
            # Navoiy
            '99879': 'Navoiy',
            
            # Jizzax
            '99872': 'Jizzax',
            
            # Sirdaryo
            '99867': 'Sirdaryo',
            
            # Xorazm
            '99862': 'Xorazm',
            
            # Qoraqalpog\'iston
            '99861': 'Qoraqalpog\'iston',
        }
        
        # Kod bo'yicha viloyat aniqlash
        for code, region in region_codes.items():
            if clean_phone.startswith(code):
                return region
        
        return 'Noma\'lum'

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
        """Raqam hali ham bloklanganmi tekshirish"""
        return timezone.now() < self.blocked_until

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
    message_id = models.CharField(max_length=50, unique=True)
    originator = models.CharField(max_length=10)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.recipient} - {self.text[:20]}"
