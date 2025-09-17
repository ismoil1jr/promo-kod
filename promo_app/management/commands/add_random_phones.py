import random
from django.core.management.base import BaseCommand
from promo_app.models import Winner, PromoCode


class Command(BaseCommand):
    help = 'Bazaga 20 ta random telefon raqam qo\'shish'

    def handle(self, *args, **options):
        # Avval bitta dummy promo kod yaratish (Winner modeli uchun kerak)
        dummy_promo, created = PromoCode.objects.get_or_create(
            code='DUMMY_FOR_PHONES',
            defaults={
                'description': 'Random telefon raqamlar uchun dummy kod',
                'status': 'active'
            }
        )
        
        # O'zbekiston telefon raqamlari uchun prefixlar
        prefixes = [
            '99890', '99891', '99893', '99894', '99895', '99897', '99898', '99899',  # Toshkent
            '99866',  # Samarqand
            '99865',  # Buxoro
            '99874',  # Andijon
            '99873',  # Farg'ona
            '99869',  # Namangan
            '99875',  # Qashqadaryo
            '99876',  # Surxondaryo
            '99879',  # Navoiy
            '99872',  # Jizzax
            '99867',  # Sirdaryo
            '99862',  # Xorazm
            '99861',  # Qoraqalpog'iston
        ]
        
        created_count = 0
        attempts = 0
        max_attempts = 100
        
        while created_count < 20 and attempts < max_attempts:
            attempts += 1
            
            # Random prefix tanlash
            prefix = random.choice(prefixes)
            
            # Qolgan 4 ta raqamni random yaratish
            remaining_digits = ''.join([str(random.randint(0, 9)) for _ in range(4)])
            
            # To'liq telefon raqam
            phone_number = prefix + remaining_digits
            
            # Agar bunday raqam allaqachon mavjud bo'lmasa, qo'shish
            if not Winner.objects.filter(phone_number=phone_number).exists():
                Winner.objects.create(
                    phone_number=phone_number,
                    promo_code=dummy_promo,
                    prize_description=f'Random yaratilgan telefon raqam #{created_count + 1}'
                )
                created_count += 1
                self.stdout.write(
                    self.style.SUCCESS(f'{created_count}. {phone_number} qo\'shildi')
                )
        
        if created_count == 20:
            self.stdout.write(
                self.style.SUCCESS(f'Muvaffaqiyatli! {created_count} ta telefon raqam bazaga qo\'shildi.')
            )
        else:
            self.stdout.write(
                self.style.WARNING(f'Faqat {created_count} ta raqam qo\'shildi. {attempts} ta urinish amalga oshirildi.')
            )