# 📱 SMS Promo Code Bot

Bu loyiha foydalanuvchilar tomonidan yuborilgan promo kodlarni tekshirish va SMS orqali javob berish uchun mo'ljallangan.

## 🚀 Xususiyatlar

- **SMS Webhook**: SMS provider dan kelgan xabarlarni qayta ishlash
- **Promo kod tekshirish**: Kodlarning haqiqiyligini va holatini tekshirish
- **Rate limiting**: Har bir telefon raqam uchun urinishlar sonini cheklash
- **Admin panel**: Kodlarni boshqarish va statistikani ko'rish
- **Tasodifiy g'olib tanlash**: Ishtirokchilar orasidan g'olib tanlash
- **Statistika**: To'liq hisobotlar va tahlillar
- **Ommaviy yuklash**: CSV orqali ko'p miqdorda kod yuklash

## 📋 Talablar

- Python 3.8+
- Django 4.2+
- SQLite (yoki PostgreSQL)
- SMS Provider API

## 🛠 O'rnatish

1. **Loyihani klonlash:**
\`\`\`bash
git clone <repository-url>
cd sms-promo-bot
\`\`\`

2. **Virtual muhit yaratish:**
\`\`\`bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# yoki
venv\Scripts\activate  # Windows
\`\`\`

3. **Bog'liqliklarni o'rnatish:**
\`\`\`bash
pip install -r requirements.txt
\`\`\`

4. **Muhit o'zgaruvchilarini sozlash:**
\`\`\`bash
cp .env.example .env
# .env faylini tahrirlang
\`\`\`

5. **Ma'lumotlar bazasini yaratish:**
\`\`\`bash
python manage.py makemigrations
python manage.py migrate
\`\`\`

6. **Superuser yaratish:**
\`\`\`bash
python manage.py createsuperuser
\`\`\`

7. **Serverni ishga tushirish:**
\`\`\`bash
python manage.py runserver
\`\`\`

## 🔧 Sozlash

### SMS Provider sozlash

`.env` faylida quyidagi parametrlarni sozlang:

\`\`\`env
SMS_API_URL=https://your-sms-provider.com/api/send
SMS_API_TOKEN=your-api-token
SMS_FROM_NUMBER=1005
\`\`\`

### Webhook sozlash

SMS provider da webhook URL ni sozlang:
\`\`\`
https://your-domain.com/api/sms-webhook/
\`\`\`

## 📊 API Endpoints

- `POST /api/sms-webhook/` - SMS webhook
- `GET /api/statistics/` - Statistika
- `GET /api/winners/` - G'oliblar ro'yxati
- `GET /api/health/` - Tizim holati

## 👨‍💼 Admin Panel

Admin panelga kirish: `http://localhost:8000/api/admin/`

### Asosiy funksiyalar:

1. **Promo kodlar boshqaruvi**
   - Yangi kodlar yaratish
   - Mavjud kodlarni tahrirlash
   - Kodlar holatini o'zgartirish

2. **Statistika ko'rish**
   - Umumiy statistikalar
   - Eng faol foydalanuvchilar
   - Muvaffaqiyat darajasi

3. **Ommaviy operatsiyalar**
   - CSV orqali kodlar yuklash
   - Tasodifiy kodlar yaratish
   - Kodlarni eksport qilish

4. **G'oliblar tizimi**
   - Tasodifiy g'olib tanlash
   - G'oliblar ro'yxati
   - Sovrinlar boshqaruvi

## 🔒 Xavfsizlik

- Rate limiting: 5 urinish/soat har bir raqam uchun
- IP asosida cheklash
- Admin panel parol himoyasi
- SQL injection himoyasi

## 📱 SMS Formatlar

### Foydalanuvchi yuboradi:
\`\`\`
PROMO123
\`\`\`

### Tizim javoblari:
- ✅ `Tabriklaymiz, siz ishtirokchisiz!`
- ❌ `Kod noto'g'ri, qayta urinib ko'ring.`
- ⚠️ `Ko'p urinish, keyinroq urinib ko'ring.`
- 🔁 `Bu kod ishlatilgan.`

## 🗄 Ma'lumotlar bazasi

### Asosiy jadvallar:
- `PromoCode` - Promo kodlar
- `SMSAttempt` - SMS urinishlar
- `PhoneNumberBlock` - Bloklangan raqamlar
- `Winner` - G'oliblar
- `SystemSettings` - Tizim sozlamalari

## 🚀 Production uchun

1. **DEBUG=False** qiling
2. **ALLOWED_HOSTS** ni sozlang
3. **PostgreSQL** ishlatishni tavsiya etamiz
4. **Nginx/Apache** bilan ishlatish
5. **SSL sertifikat** o'rnating

## 📞 Yordam

Savollar yoki muammolar bo'lsa, quyidagi ma'lumotlar orqali bog'laning:

- Email: support@yourcompany.com
- Telegram: @yoursupport

## 📄 Litsenziya

MIT License - batafsil ma'lumot uchun LICENSE faylini ko'ring.
