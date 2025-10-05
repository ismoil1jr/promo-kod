from promo_app.models import SMSAttempt, PromoCode
from datetime import datetime, timedelta
import random

# 10 ta test telefon raqami
test_phones = [
    '998901234567', '998902345678', '998903456789', 
    '998904567890', '998905678901', '998906789012',
    '998907890123', '998908901234', '998909012345',
    '998910123456'
]

test_codes = ['TEST123', 'TEST456', 'TEST789', 'PROMO001', 'PROMO002']

print('Test ma\'lumotlar qo\'shilmoqda...')

# Promo kodlarni yaratish
for code in test_codes:
    obj, created = PromoCode.objects.get_or_create(
        code=code,
        defaults={'status': 'active', 'description': f'Test kod - {code}'}
    )
    if created:
        print(f'Promo kod: {code}')

# SMS urinishlarini yaratish
start_date = datetime(2025, 9, 18)
count = 0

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
        count += 1

print(f'{count} ta test SMS yaratildi')
print(f'{len(test_phones)} ta test raqam qo\'shildi')

# Tekshirish
total = SMSAttempt.objects.filter(is_successful=True).count()
unique = SMSAttempt.objects.filter(is_successful=True).values('phone_number').distinct().count()
print(f'Jami muvaffaqiyatli urinishlar: {total}')
print(f'Noyob raqamlar: {unique}')