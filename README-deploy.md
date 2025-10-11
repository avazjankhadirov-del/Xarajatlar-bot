Avazjon Expense Bot - Deployment & Quick Start
=============================================
Bu paket Telegram uchun ovozli va matnli harajatlarni qabul qiluvchi botning boshlang'ich versiyasini o'z ichiga oladi.
Iltimos, xavfsizlik sababli BotFather orqali mavjud tokenni bekor qilib (revoke) yangisini yarating va yangi tokenni .env fayliga joylang.

Fayllar:
- main.py              : Botning asosiy kodi (soddalashtirilgan)
- requirements.txt     : Python kutubxonalar ro'yxati
- Dockerfile           : Docker image yaratish uchun
- docker-compose.yml   : Docker compose konfiguratsiyasi
- .env.sample          : Muhit o'zgaruvchilari namunasi (TOKEN shu yerga)
- model_README.txt     : Vosk model haqida ko'rsatma
- helpers/             : yordamchi skriptlar (bo'sh yoki minimal)

Qisqa qadamlar (Docker bilan)
-----------------------------
1) Serverga fayllarni yuklang:
   scp avazjon_expense_bot.zip user@your.server:/home/user/
   ssh user@your.server
   unzip avazjon_expense_bot.zip
2) .env faylni tahrirlash:
   cp .env.sample .env
   nano .env
   TG_BOT_TOKEN=123456:ABC-...    # BU YERGA yangi tokenni joylang
   VOSK_MODEL_PATH=/app/model
   DATABASE_URL=sqlite:///data/expenses.db
3) Vosk modelini yuklash:
   model_README.txt da ko'rsatmalar bor. model papkasini ./model ga yuklang.
4) Docker bilan ishga tushirish:
   docker-compose up -d --build
5) Loglarni tekshirish:
   docker-compose logs -f
6) Test:
   Telegram orqali botga ovozli xabar yuboring va /today, /export komandalarini sinab ko'ring.

Agar siz xohlasangiz, men SSH public keyingizni yuboraman va siz serverga public key qo'shasiz — shundan so'ng men deploy-ni amalga oshiraman.
