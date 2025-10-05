from django.core.management.base import BaseCommand
from promo_app.models import SMSAttempt, PromoCode
from datetime import datetime, timedelta
import random

class Command(BaseCommand):
    help = 'Add test phone numbers and SMS attempts for testing'

    def add_arguments(self, parser):
        parser.add_argument(
            '--count',
            type=int,
            default=10,
            help='Number of test phone numbers to add'
        )

    def handle(self, *args, **options):
        count = options['count']

        # Test telefon raqamlari
        test_phones = []
        for i in range(count):
            # Random Uzbek phone number
            operator_codes = ['90', '91', '93', '94', '95', '97', '98', '99']
            operator = random.choice(operator_codes)
            number = f"998{operator}{random.randint(100000, 999999)}"
            test_phones.append(number)

        test_codes = ['TEST123', 'TEST456', 'TEST789', 'PROMO001', 'PROMO002']

        self.stdout.write('Test ma\'lumotlar qo\'shilmoqda...')

        # Promo kodlarni yaratish
        for code in test_codes:
            obj, created = PromoCode.objects.get_or_create(
                code=code,
                defaults={'status': 'active', 'description': f'Test kod - {code}'}
            )
            if created:
                self.stdout.write(f'Promo kod: {code}')

        # SMS urinishlarini yaratish
        start_date = datetime(2025, 9, 18)
        total_attempts = 0

        for phone in test_phones:
            num_attempts = random.randint(2, 4)
            for i in range(num_attempts):
                days_ago = random.randint(0, 30)
                attempt_date = start_date + timedelta(days=days_ago)

                SMSAttempt.objects.create(
                    phone_number=phone,
                    promo_code=random.choice(test_codes),
                    is_successful=True,
                    response_message="Test - kod tasdiqlandi",
                    is_valid=True,
                    created_at=attempt_date,
                    region=random.choice(['Toshkent', 'Samarqand', 'Buxoro', 'Andijon'])
                )
                total_attempts += 1

        # Tekshirish
        total = SMSAttempt.objects.filter(is_successful=True).count()
        unique = SMSAttempt.objects.filter(is_successful=True).values('phone_number').distinct().count()

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully added test data:\n'
                f'Phones: {len(test_phones)}\n'
                f'Total attempts: {total_attempts}\n'
                f'Total in DB: {total}\n'
                f'Unique phones: {unique}'
            )
        )