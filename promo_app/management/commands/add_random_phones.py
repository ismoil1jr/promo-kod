import random
from django.core.management.base import BaseCommand
from promo_app.models import SMSAttempt, PromoCode

class Command(BaseCommand):
    help = 'Add random phone numbers for testing random winner'

    def handle(self, *args, **options):
        # Test promo kodini yaratish
        promo, created = PromoCode.objects.get_or_create(
            code='TEST123',
            defaults={
                'status': 'active',
                'description': 'Test promo code for random winner'
            }
        )

        phones = [
            '998901234567',
            '998902345678',
            '998903456789',
            '998904567890',
            '998905678901',
            '998906789012',
            '998907890123',
            '998908901234',
            '998909012345',
            '998910123456',
            '998911234567',
            '998912345678',
            '998913456789',
            '998914567890',
            '998915678901',
        ]

        total_attempts = 0
        for phone in phones:
            # Har bir raqam uchun 1-15 ta muvaffaqiyatli urinish yaratish
            attempts = random.randint(1, 15)
            for _ in range(attempts):
                SMSAttempt.objects.create(
                    phone_number=phone,
                    promo_code='TEST123',
                    is_successful=True,
                    response_message='Test successful',
                    region=self.get_region(phone)
                )
            total_attempts += attempts

        self.stdout.write(self.style.SUCCESS(
            f'Successfully added test data:\n'
            f'Phones: {len(phones)}\n'
            f'Total attempts: {total_attempts}\n'
            f'Ready for random winner testing!'
        ))

    def get_region(self, phone):
        # Viloyatlarni real taqsimot bilan
        regions = [
            'Toshkent', 'Toshkent', 'Toshkent',  # 30% Toshkent
            'Samarqand', 'Buxoro', 'Andijon',    # 20% boshqa
            'Farg\'ona', 'Namangan', 'Qashqadaryo',
            'Surxondaryo', 'Navoiy', 'Jizzax',
            'Sirdaryo', 'Xorazm', 'Qoraqalpog\'iston'
        ]
        return random.choice(regions)