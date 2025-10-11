import os
import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import Message
from dotenv import load_dotenv
from vosk import Model, KaldiRecognizer
import wave, json, subprocess, tempfile, datetime
from sqlalchemy import create_engine, Column, Integer, String, Date, Text, Float
from sqlalchemy.orm import declarative_base, sessionmaker
import pandas as pd
from apscheduler.schedulers.asyncio import AsyncIOScheduler

load_dotenv()
TOKEN = os.getenv("TG_BOT_TOKEN")
VOSK_MODEL_PATH = os.getenv("VOSK_MODEL_PATH", "model")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/expenses.db")

if not TOKEN:
    raise SystemExit("TG_BOT_TOKEN muhit o'zgaruvchisi belgilanmagan. .env faylni to'ldiring.")

bot = Bot(token=TOKEN)
dp = Dispatcher()

# DB setup
Base = declarative_base()
engine = create_engine(DATABASE_URL, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine)

class Expense(Base):
    __tablename__ = "expenses"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True, nullable=False)
    date = Column(Date, nullable=False)
    category = Column(String(64))
    amount = Column(Float, nullable=False)
    note = Column(Text)

Base.metadata.create_all(bind=engine)

# Vosk model
if not os.path.exists(VOSK_MODEL_PATH):
    print("Vosk modeli topilmadi:", VOSK_MODEL_PATH)
    model = None
else:
    model = Model(VOSK_MODEL_PATH)

def ogg_to_wav(ogg_bytes: bytes, out_path: str):
    with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
        tmp.write(ogg_bytes)
        tmp.flush()
        tmp_name = tmp.name
    cmd = ["ffmpeg", "-y", "-i", tmp_name, "-ar", "16000", "-ac", "1", out_path]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(tmp_name)

def transcribe_wav(path: str) -> str:
    if model is None:
        return ""
    wf = wave.open(path, "rb")
    rec = KaldiRecognizer(model, wf.getframerate())
    res_parts = []
    while True:
        data = wf.readframes(4000)
        if len(data) == 0:
            break
        if rec.AcceptWaveform(data):
            out = rec.Result()
            res_parts.append(json.loads(out)['text'])
    final = rec.FinalResult()
    res_parts.append(json.loads(final)['text'])
    return " ".join([p for p in res_parts if p])

def parse_expense_from_text(text: str):
    import re
    text_l = text.lower()
    # summa qidirish (raqamlar guruhini topish)
    m = re.search(r"(\d{3,9})", text_l.replace(" ", ""))
    amount = None
    if m:
        try:
            amount = float(m.group(1))
        except:
            amount = None
    cats = ["oziq", "transport", "uy", "internet", "kiyim", "sog'liq", "tibbiyot", "ko'ngilochar", "other"]
    category = "other"
    for c in cats:
        if c in text_l:
            category = c
            break
    note = text
    return amount, category, note

@dp.message(Command(commands=["start"]))
async def cmd_start(message: Message):
    await message.answer("Salom! Men — Avazjon uchun Harajat Bot. Ovozli yoki yozma xabar bilan harajat kiriting. /help ni bosing.")

@dp.message(Command(commands=["help"]))
async def cmd_help(message: Message):
    text = "/add - matn orqali qo'shish\n/voice - ovoz orqali kiritish (shunchaki ovoz yuboring)\n/today - bugungi harajatlar\n/month - joriy oy hisobot\n/export - Excel fayl"
    await message.answer(text)

@dp.message(lambda m: m.content_type == "voice" or m.content_type == "audio")
async def handle_voice(message: Message):
    file = await bot.get_file(message.voice.file_id if message.voice else message.audio.file_id)
    b = await bot.download_file(file.file_path)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as out:
        out_path = out.name
    ogg_to_wav(b.getvalue(), out_path)
    text = transcribe_wav(out_path)
    os.unlink(out_path)
    if not text:
        await message.answer("Ovozni tushunmadim. Iltimos, qisqaroq yoki aniqlik bilan ayting.")
        return
    await message.answer(f"Taniqlgan matn: {text}")
    amount, category, note = parse_expense_from_text(text)
    if not amount:
        await message.answer("Summani aniqlay olmadim. Iltimos, summani raqam bilan qayta yuboring (masalan: 35000).")
        return
    sess = SessionLocal()
    exp = Expense(user_id=message.from_user.id, date=datetime.date.today(), category=category, amount=amount, note=note)
    sess.add(exp)
    sess.commit()
    sess.close()
    await message.answer(f"Qabul qilindi: {int(amount)} so'm — {category}.")

@dp.message(Command(commands=["today"]))
async def cmd_today(message: Message):
    sess = SessionLocal()
    today = datetime.date.today()
    rows = sess.query(Expense).filter(Expense.user_id==message.from_user.id, Expense.date==today).all()
    if not rows:
        await message.answer("Bugun hech qanday harajat yo'q.")
        return
    txt = "Bugungi harajatlar:\n"
    tot = 0
    for r in rows:
        txt += f"- {r.category}: {int(r.amount)} so'm ({r.note})\n"
        tot += r.amount
    txt += f"\nJami: {int(tot)} so'm"
    await message.answer(txt)

@dp.message(Command(commands=["export"]))
async def cmd_export(message: Message):
    sess = SessionLocal()
    rows = sess.query(Expense).filter(Expense.user_id==message.from_user.id).order_by(Expense.date).all()
    df = pd.DataFrame([{"date": r.date, "category": r.category, "amount": r.amount, "note": r.note} for r in rows])
    out_path = f"export_{message.from_user.id}.xlsx"
    df.to_excel(out_path, index=False)
    await message.answer_document(types.InputFile(out_path))
    os.remove(out_path)

async def scheduled_monthly_report():
    sess = SessionLocal()
    today = datetime.date.today()
    first_day_prev = (today.replace(day=1) - datetime.timedelta(days=1)).replace(day=1)
    last_day_prev = today.replace(day=1) - datetime.timedelta(days=1)
    rows = sess.query(Expense).filter(Expense.date >= first_day_prev, Expense.date <= last_day_prev).all()
    if not rows:
        print("No expenses for last month")
        return
    df = pd.DataFrame([{"user_id": r.user_id, "date": r.date, "category": r.category, "amount": r.amount, "note": r.note} for r in rows])
    summary = df.groupby(["user_id", "category"]).sum().reset_index()
    out = f"/app/data/report_{first_day_prev.strftime('%Y_%m')}.xlsx"
    df.to_excel(out, index=False)
    print("Monthly report saved:", out)

if __name__ == "__main__":
    scheduler = AsyncIOScheduler()
    scheduler.add_job(scheduled_monthly_report, "cron", day=1, hour=2, minute=0)
    scheduler.start()
    try:
        import asyncio
        asyncio.run(dp.start_polling(bot))
    finally:
        asyncio.run(bot.session.close())
