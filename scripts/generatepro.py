import secrets
import string
import csv
from datetime import datetime

# --- SOZLAMALAR ---
COUNT = 100      # nechta kod kerak (default 100)
LENGTH = 8       # har bir kod uzunligi (default 8)
OUT_FILE = "promo_codes.csv"

# Taqiqlangan belgilar: 0, O, 1, I, B, 8 (chunki ular chalkashlik tug'diradi)
FORBIDDEN = set("0O1IB8")

# Yaratiladigan belgilar majmuasi: katta harflar va raqamlar, lekin FORBIDDEN chiqarib tashlanadi
ALPHAS = [c for c in string.ascii_uppercase if c not in FORBIDDEN]
DIGITS = [c for c in string.digits if c not in FORBIDDEN]
ALLOWED = ALPHAS + DIGITS

if not ALLOWED:
    raise SystemExit("Hech qanday belgilar qolmadi — FORBIDDEN ro'yxatini tekshiring.")

def generate_code(length: int) -> str:
    """Xavfsiz tasodifiy promokod yaratadi."""
    return ''.join(secrets.choice(ALLOWED) for _ in range(length))

def generate_unique_codes(count: int, length: int):
    """Noyob kodlar to'plamini qaytaradi."""
    codes = set()
    attempts = 0
    max_attempts = count * 10_000  # haddan tashqari takroriy urinishlarga to'siq
    while len(codes) < count and attempts < max_attempts:
        codes.add(generate_code(length))
        attempts += 1
    if len(codes) < count:
        raise RuntimeError("Yetarli noyob kodlar yaratilmadi. LENGTH yoki ALLOWED ni tekshiring.")
    return list(codes)

def save_to_csv(codes, filename: str):
    """Kodlarni CSV ga yozadi. Hech qanday expiry (tugash sanasi) maydoni yo'q."""
    now_iso = datetime.utcnow().isoformat() + "Z"
    with open(filename, "w", newline='', encoding="utf-8") as f:
        writer = csv.writer(f)
        # Sarlavha: code va created_at (expiry YO'Q)
        writer.writerow(["code", "created_at_utc"])
        for code in codes:
            writer.writerow([code, now_iso])

def main():
    print(f"Promokodlar soni: {COUNT}, uzunligi: {LENGTH}")
    codes = generate_unique_codes(COUNT, LENGTH)
    save_to_csv(codes, OUT_FILE)
    print(f"{len(codes)} ta noyob promokod yaratildi va '{OUT_FILE}' fayliga yozildi.")
    print("Namuna (5 ta):")
    for c in codes[:5]:
        print(" -", c)

if __name__ == "__main__":
    main()