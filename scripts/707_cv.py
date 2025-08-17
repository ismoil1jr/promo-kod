from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# ====== PDF fayl nomi (Windows mos formatda) ======
filename = "Fayzullaxon_Muhiddinov_CV.pdf"

# ====== PDF hujjat sozlamalari ======
doc = SimpleDocTemplate(filename, pagesize=A4)
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='Heading1Custom', fontSize=18, leading=22, textColor=colors.HexColor("#2E4053"), spaceAfter=10, spaceBefore=10))
styles.add(ParagraphStyle(name='Heading2Custom', fontSize=14, leading=18, textColor=colors.HexColor("#1A5276"), spaceAfter=6, spaceBefore=8))
styles.add(ParagraphStyle(name='NormalCustom', fontSize=11, leading=14))

# ====== Kontent ro‘yxati ======
content = []

# === Ism va kasb ===
content.append(Paragraph("Fayzullaxon Muhiddinov", styles['Heading1Custom']))
content.append(Paragraph("Full-Stack Developer | Python & Django Specialist", styles['NormalCustom']))
content.append(Paragraph("📍 Uzbekistan | 📞 Telegram: @CyberExpert_707", styles['NormalCustom']))
content.append(Spacer(1, 12))

# === Professional Summary ===
content.append(Paragraph("Professional Summary", styles['Heading2Custom']))
content.append(Paragraph(
    "Tajribali full-stack dasturchi bo‘lib, Python (Django & DRF), JavaScript, HTML/CSS, va C++ bo‘yicha chuqur bilimga ega. "
    "Zamonaviy texnologiyalar yordamida backend va frontend loyihalar ishlab chiqish bo‘yicha katta tajriba to‘plagan. "
    "Machine Learning va Data Analytics sohalarida ishlagan, Docker, Redis, Celery va API integratsiyalarida yuqori darajadagi malakaga ega.",
    styles['NormalCustom']
))
content.append(Spacer(1, 12))

# === Ko‘nikmalar jadvali ===
content.append(Paragraph("Asosiy Ko‘nikmalar", styles['Heading2Custom']))
skills = [
    ["Backend", "Python, Django, Django REST Framework, Celery, Redis, PostgreSQL"],
    ["Frontend", "HTML, CSS, JavaScript, Responsive Design"],
    ["Ma’lumotlar bazasi", "PostgreSQL, SQLite"],
    ["DevOps", "Docker, Linux server konfiguratsiyasi, API deployment"],
    ["Qo‘shimcha", "Machine Learning (scikit-learn), Web Scraping (BeautifulSoup), JWT Authentication, Swagger Documentation"],
    ["Til", "O‘zbek, Ingliz, Rus"]
]
table = Table(skills, colWidths=[120, 350])
table.setStyle(TableStyle([
    ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
    ('TEXTCOLOR', (0,0), (-1,0), colors.black),
    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
    ('FONTNAME', (0,0), (-1,-1), 'Helvetica'),
    ('FONTSIZE', (0,0), (-1,-1), 10),
    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
    ('GRID', (0,0), (-1,-1), 0.25, colors.grey)
]))
content.append(table)
content.append(Spacer(1, 12))

# === Ish tajribasi ===
content.append(Paragraph("Ish Tajribasi", styles['Heading2Custom']))
content.append(Paragraph("Full-Stack Developer – UzInfoCom (2023 – Hozirgi kungacha)", styles['NormalCustom']))
content.append(Paragraph(
    "• Python/Django asosida katta hajmli loyihalarni ishlab chiqish va qo‘llab-quvvatlash.<br/>"
    "• API’lar yaratish, autentifikatsiya tizimlari (JWT) integratsiyasi, admin panel ishlab chiqish.<br/>"
    "• Frontend qismi uchun responsive UI yaratish.<br/>"
    "• Redis + Celery yordamida asinxron vazifalar bajarish.",
    styles['NormalCustom']
))
content.append(Spacer(1, 6))

content.append(Paragraph("Loyihalar:", styles['NormalCustom']))
content.append(Paragraph(
    "• UzTravelGuide – Turistlar uchun O‘zbekiston bo‘ylab sayohat qo‘llanmasi (Full-stack ishlab chiqish).<br/>"
    "• Online Kurs Bozor API – Django REST API, JWT auth, Redis + Celery, Swagger dokumentatsiyasi.<br/>"
    "• Promo Code SMS Bot – SMS orqali promo kod tekshirish, admin statistikasi va bulk upload funksiyasi.<br/>"
    "• Telegram Bot for Aviator Prediction – ML modeli orqali Aviator o‘yin signalini bashorat qilish, foydalanuvchi monitoringi.",
    styles['NormalCustom']
))
content.append(Spacer(1, 12))

# === Ta’lim ===
content.append(Paragraph("Ta’lim", styles['Heading2Custom']))
content.append(Paragraph("• Frontend Development Sertifikati – Italiya", styles['NormalCustom']))
content.append(Paragraph("• Dasturlash bo‘yicha o‘z ustida mustaqil rivojlanish, professional kurslar va amaliy loyihalar.", styles['NormalCustom']))
content.append(Spacer(1, 12))

# === Texnologiyalar ===
content.append(Paragraph("Texnologiyalar", styles['Heading2Custom']))
content.append(Paragraph(
    "Python, Django, DRF, HTML5, CSS3, JavaScript, C++, Docker, Redis, Celery, PostgreSQL, Swagger, scikit-learn, BeautifulSoup",
    styles['NormalCustom']
))
content.append(Spacer(1, 12))

# === Shaxsiy xususiyatlar ===
content.append(Paragraph("Shaxsiy Xususiyatlar", styles['Heading2Custom']))
content.append(Paragraph(
    "• Muammolarni hal qilish qobiliyati yuqori<br/>"
    "• Tez o‘rganish va yangi texnologiyalarni o‘zlashtirish<br/>"
    "• Jamoa bilan samarali ishlash<br/>"
    "• Ishonchli va mas’uliyatli",
    styles['NormalCustom']
))

# ====== PDF yaratish ======
doc.build(content)
print(f"PDF tayyor bo‘ldi: {filename}")
