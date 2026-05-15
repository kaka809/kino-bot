#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sqlite3
import logging
import re
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, ChatMember
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, ConversationHandler, filters, ContextTypes

# ========================
# SOZLAMALAR
# ========================
TOKEN = os.environ.get("TOKEN", "BU_YERGA_TOKEN")
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "123456789").split(",")]
KANAL = "@kinolar_olami_05i"

KINO_NOMI, KINO_YIL, KINO_JANR, KINO_REYTING, KINO_IZOH = range(5)
QIDIRISH = 10
KOD_QIDIRISH = 11

logging.basicConfig(level=logging.INFO)

# ========================
# DATABASE
# ========================
def db():
    conn = sqlite3.connect("kinolar.db")
    conn.row_factory = sqlite3.Row
    return conn

def db_yarat():
    c = db()
    c.execute("""CREATE TABLE IF NOT EXISTS kinolar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nomi TEXT, yil TEXT, janr TEXT,
        reyting TEXT, izoh TEXT,
        kanal_post_id INTEGER,
        kod TEXT UNIQUE
    )""")
    c.commit()
    c.close()

def admin(uid):
    return uid in ADMIN_IDS

# ========================
# OBUNA TEKSHIRISH
# ========================
async def obuna_tekshir(user_id, bot):
    try:
        member = await bot.get_chat_member(chat_id=KANAL, user_id=user_id)
        return member.status in [
            ChatMember.MEMBER,
            ChatMember.ADMINISTRATOR,
            ChatMember.OWNER
        ]
    except:
        return False

async def obuna_xabar(update: Update):
    btns = InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Kanalga obuna bo'lish", url="https://t.me/kinolar_olami_05i")],
        [InlineKeyboardButton("✅ Obuna bo'ldim", callback_data="obuna_tekshir")]
    ])
    await update.message.reply_text(
        "⚠️ *Botdan foydalanish uchun kanalga obuna bo'ling!*\n\n"
        "📢 Kanal: @kinolar_olami_05i\n\n"
        "Obuna bo'lgach '✅ Obuna bo'ldim' tugmasini bosing.",
        parse_mode="Markdown",
        reply_markup=btns
    )

async def obuna_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    if await obuna_tekshir(uid, ctx.bot):
        await q.edit_message_text("✅ Rahmat! Endi botdan foydalanishingiz mumkin!\n/start bosing.")
    else:
        await q.answer("❌ Siz hali obuna bo'lmadingiz!", show_alert=True)

async def obuna_filter(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if admin(uid):
        return True
    if not await obuna_tekshir(uid, ctx.bot):
        await obuna_xabar(update)
        return False
    return True

# ========================
# MENYULAR
# ========================
def asosiy():
    return ReplyKeyboardMarkup([
        ["🎬 Kod orqali kino", "🔍 Kino qidirish"],
        ["🎭 Janrlar", "⭐ Top kinolar"],
        ["📋 Barcha kinolar", "ℹ️ Yordam"]
    ], resize_keyboard=True)

def admin_m():
    return ReplyKeyboardMarkup([
        ["➕ Kino qosh", "🗑️ Ochirish"],
        ["🎬 Kod orqali kino", "🔍 Kino qidirish"],
        ["⭐ Top kinolar", "📋 Barcha kinolar"],
        ["📊 Statistika", "ℹ️ Yordam"]
    ], resize_keyboard=True)

def menyu(uid):
    return admin_m() if admin(uid) else asosiy()

# ========================
# START
# ========================
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    uid = u.id
    if not admin(uid):
        if not await obuna_tekshir(uid, ctx.bot):
            await obuna_xabar(update)
            return
    await update.message.reply_text(
        f"👋 Salom *{u.first_name}*!\n"
        f"🎬 *Kinolar Olami* botga xush kelibsiz!\n\n"
        f"📌 Kino olish uchun:\n"
        f"• *Kod* yozing (masalan: `1234`)\n"
        f"• Yoki '🎬 Kod orqali kino' tugmasini bosing",
        parse_mode="Markdown",
        reply_markup=menyu(uid)
    )

# ========================
# KOD ORQALI KINO
# ========================
async def kod_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_filter(update, ctx):
        return ConversationHandler.END
    await update.message.reply_text(
        "🎬 *Kino kodini yozing:*\n📌 Kod kanalda yozilgan bo'ladi",
        parse_mode="Markdown"
    )
    return KOD_QIDIRISH

async def kod_qidirish(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    matn = update.message.text.strip()
    c = db()
    kino = c.execute(
        "SELECT * FROM kinolar WHERE kod=? OR CAST(kanal_post_id AS TEXT)=?",
        (matn, matn)
    ).fetchone()
    c.close()
    if not kino:
        await update.message.reply_text(
            f"❌ *'{matn}'* kodi topilmadi.",
            parse_mode="Markdown",
            reply_markup=menyu(uid)
        )
        return ConversationHandler.END
    try:
        if kino["kanal_post_id"]:
            await ctx.bot.forward_message(
                chat_id=update.effective_chat.id,
                from_chat_id=KANAL,
                message_id=kino["kanal_post_id"]
            )
        await update.message.reply_text(
            f"✅ *{kino['nomi']}* — mana!",
            parse_mode="Markdown",
            reply_markup=menyu(uid)
        )
    except:
        await update.message.reply_text("⚠️ Yuborishda xato.", reply_markup=menyu(uid))
    return ConversationHandler.END

# ========================
# AVTOMATIK KOD
# ========================
async def auto_kod(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    matn = update.message.text.strip()
    uid = update.effective_user.id
    if not re.match(r'^\d{3,6}$', matn):
        return
    if not await obuna_filter(update, ctx):
        return
    c = db()
    kino = c.execute(
        "SELECT * FROM kinolar WHERE kod=? OR CAST(kanal_post_id AS TEXT)=?",
        (matn, matn)
    ).fetchone()
    c.close()
    if not kino:
        await update.message.reply_text(f"❌ *{matn}* kodi topilmadi.", parse_mode="Markdown")
        return
    try:
        if kino["kanal_post_id"]:
            await ctx.bot.forward_message(
                chat_id=update.effective_chat.id,
                from_chat_id=KANAL,
                message_id=kino["kanal_post_id"]
            )
        await update.message.reply_text(f"✅ *{kino['nomi']}* — mana!", parse_mode="Markdown", reply_markup=menyu(uid))
    except:
        await update.message.reply_text("⚠️ Yuborishda xato.", reply_markup=menyu(uid))

# ========================
# QIDIRISH
# ========================
async def qidirish_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_filter(update, ctx):
        return ConversationHandler.END
    await update.message.reply_text("🔍 Kino nomini yozing:")
    return QIDIRISH

async def qidirish_natija(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = update.message.text.strip()
    uid = update.effective_user.id
    c = db()
    kinolar = c.execute("SELECT * FROM kinolar WHERE nomi LIKE ?", (f"%{s}%",)).fetchall()
    c.close()
    if not kinolar:
        await update.message.reply_text(f"❌ '{s}' topilmadi.", reply_markup=menyu(uid))
        return ConversationHandler.END
    await update.message.reply_text(f"✅ {len(kinolar)} ta topildi:", reply_markup=menyu(uid))
    for k in kinolar:
        txt = (
            f"🎬 *{k['nomi']}*\n"
            f"📅 {k['yil']} | 🎭 {k['janr']} | ⭐ {k['reyting']}\n"
            f"📌 Kod: `{k['kod'] or k['kanal_post_id']}`"
        )
        btns = [[InlineKeyboardButton("🎬 Kinoni olish", callback_data=f"kino_{k['id']}")]]
        if admin(uid):
            btns.append([InlineKeyboardButton("🗑️ O'chir", callback_data=f"del_{k['id']}")])
        await update.message.reply_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(btns))
    return ConversationHandler.END

async def kino_yuborish_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    if not await obuna_tekshir(uid, ctx.bot):
        await q.answer("❌ Avval kanalga obuna bo'ling!", show_alert=True)
        return
    kid = int(q.data.replace("kino_", ""))
    c = db()
    k = c.execute("SELECT * FROM kinolar WHERE id=?", (kid,)).fetchone()
    c.close()
    if not k:
        await q.answer("❌ Kino topilmadi!", show_alert=True)
        return
    try:
        if k["kanal_post_id"]:
            await ctx.bot.forward_message(
                chat_id=q.message.chat_id,
                from_chat_id=KANAL,
                message_id=k["kanal_post_id"]
            )
        await q.message.reply_text(f"✅ *{k['nomi']}* — mana!", parse_mode="Markdown")
    except:
        await q.message.reply_text("⚠️ Yuborishda xato.")

# ========================
# JANRLAR
# ========================
async def janrlar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_filter(update, ctx):
        return
    btns = [
        [InlineKeyboardButton("🎬 Action", callback_data="j_Action"),
         InlineKeyboardButton("💕 Romantik", callback_data="j_Romantik")],
        [InlineKeyboardButton("😂 Komediya", callback_data="j_Komediya"),
         InlineKeyboardButton("😱 Triller", callback_data="j_Triller")],
        [InlineKeyboardButton("🧪 Fantastika", callback_data="j_Fantastika"),
         InlineKeyboardButton("🎭 Drama", callback_data="j_Drama")],
        [InlineKeyboardButton("🕵️ Detektiv", callback_data="j_Detektiv"),
         InlineKeyboardButton("👻 Qorqinchli", callback_data="j_Qorqinchli")],
    ]
    await update.message.reply_text("🎭 Janrni tanlang:", reply_markup=InlineKeyboardMarkup(btns))

async def janr_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    janr = q.data.replace("j_", "")
    c = db()
    kinolar = c.execute("SELECT * FROM kinolar WHERE janr LIKE ? ORDER BY CAST(reyting AS REAL) DESC", (f"%{janr}%",)).fetchall()
    c.close()
    if not kinolar:
        await q.edit_message_text(f"❌ {janr} janrida kino yo'q.")
        return
    await q.edit_message_text(f"🎭 *{janr}* — {len(kinolar)} ta kino:", parse_mode="Markdown")
    for k in kinolar:
        txt = f"🎬 *{k['nomi']}* ({k['yil']}) ⭐{k['reyting']}\n📌 Kod: `{k['kod'] or k['kanal_post_id']}`"
        btns = [[InlineKeyboardButton("🎬 Kinoni olish", callback_data=f"kino_{k['id']}")]]
        await q.message.reply_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(btns))

# ========================
# TOP KINOLAR
# ========================
async def top(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_filter(update, ctx):
        return
    c = db()
    kinolar = c.execute("SELECT * FROM kinolar ORDER BY CAST(reyting AS REAL) DESC LIMIT 10").fetchall()
    c.close()
    if not kinolar:
        await update.message.reply_text("📭 Hali kino yo'q.")
        return
    await update.message.reply_text("⭐ *TOP 10 kinolar:*", parse_mode="Markdown")
    for i, k in enumerate(kinolar, 1):
        txt = f"*{i}.* 🎬 *{k['nomi']}* ({k['yil']}) ⭐{k['reyting']}\n📌 Kod: `{k['kod'] or k['kanal_post_id']}`"
        btns = [[InlineKeyboardButton("🎬 Kinoni olish", callback_data=f"kino_{k['id']}")]]
        await update.message.reply_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(btns))

# ========================
# BARCHA KINOLAR
# ========================
async def barcha(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_filter(update, ctx):
        return
    c = db()
    kinolar = c.execute("SELECT * FROM kinolar ORDER BY id DESC LIMIT 30").fetchall()
    jami = c.execute("SELECT COUNT(*) as n FROM kinolar").fetchone()["n"]
    c.close()
    if not kinolar:
        await update.message.reply_text("📭 Hali kino yo'q.")
        return
    txt = f"📋 *Kinolar* (jami: {jami})\n━━━━━━━━━━\n"
    for k in kinolar:
        txt += f"• *{k['nomi']}* | Kod: `{k['kod'] or k['kanal_post_id']}`\n"
    await update.message.reply_text(txt, parse_mode="Markdown")

# ========================
# STATISTIKA
# ========================
async def stat(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id):
        await update.message.reply_text("⛔ Ruxsat yo'q!")
        return
    c = db()
    jami = c.execute("SELECT COUNT(*) as n FROM kinolar").fetchone()["n"]
    c.close()
    await update.message.reply_text(f"📊 *Statistika*\n🎬 Jami kinolar: *{jami} ta*", parse_mode="Markdown")

# ========================
# YORDAM
# ========================
async def yordam(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "ℹ️ *Yordam*\n━━━━━━━━━━\n"
        "🎬 *Kod orqali kino* — kanal kodini yozing\n"
        "🔢 To'g'ridan to'g'ri raqam yozsangiz ham ishlaydi\n"
        "🔍 *Qidirish* — kino nomi\n"
        "🎭 *Janrlar* — janr tanlash\n"
        "⭐ *Top kinolar* — eng yaxshilari\n\n"
        "📌 *Kanal:* @kinolar_olami_05i",
        parse_mode="Markdown"
    )

# ========================
# ADMIN: KINO QO'SHISH
# ========================
async def qosh_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id):
        await update.message.reply_text("⛔ Ruxsat yo'q!")
        return ConversationHandler.END
    ctx.user_data["k"] = {}
    await update.message.reply_text("🎬 Kino nomini yozing:")
    return KINO_NOMI

async def qosh_nomi(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["nomi"] = update.message.text
    await update.message.reply_text("📅 Yilini yozing (2024):")
    return KINO_YIL

async def qosh_yil(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["yil"] = update.message.text
    await update.message.reply_text("🎭 Janrini yozing:")
    return KINO_JANR

async def qosh_janr(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["janr"] = update.message.text
    await update.message.reply_text("⭐ Reytingini yozing (1-10):")
    return KINO_REYTING

async def qosh_reyting(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["reyting"] = update.message.text
    await update.message.reply_text(
        "📌 *Post ID va Kodni yozing:*\n\n"
        "Format: `POST_ID KOD`\n"
        "Masalan: `543 1234`\n\n"
        "Faqat kod: `0 1234`",
        parse_mode="Markdown"
    )
    return KINO_IZOH

async def qosh_izoh(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    k = ctx.user_data["k"]
    matn = update.message.text.strip().split()
    try:
        post_id = int(matn[0]) if matn[0] != "0" else None
        kod = matn[1] if len(matn) > 1 else None
    except:
        await update.message.reply_text("❌ Format xato! Qaytadan: `POST_ID KOD`", parse_mode="Markdown")
        return KINO_IZOH
    if kod:
        c = db()
        mavjud = c.execute("SELECT id FROM kinolar WHERE kod=?", (kod,)).fetchone()
        c.close()
        if mavjud:
            await update.message.reply_text(f"❌ *{kod}* kodi mavjud!", parse_mode="Markdown")
            return KINO_IZOH
    c = db()
    c.execute(
        "INSERT INTO kinolar (nomi,yil,janr,reyting,kanal_post_id,kod) VALUES (?,?,?,?,?,?)",
        (k["nomi"], k["yil"], k["janr"], k["reyting"], post_id, kod)
    )
    c.commit()
    c.close()
    await update.message.reply_text(
        f"✅ *'{k['nomi']}'* qo'shildi!\n"
        f"📌 Post ID: `{post_id or 'Yo\'q'}`\n"
        f"🔑 Kod: `{kod or 'Yo\'q'}`",
        parse_mode="Markdown",
        reply_markup=admin_m()
    )
    ctx.user_data.clear()
    return ConversationHandler.END

# ========================
# POST ID ANIQLASH
# ========================
async def post_id_aniqlash(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id):
        return
    if update.message.forward_from_chat:
        msg_id = update.message.forward_from_message_id
        await update.message.reply_text(
            f"📌 *Post ID:* `{msg_id}`\n\nKino qo'shishda ishlating!",
            parse_mode="Markdown"
        )

# ========================
# ADMIN: O'CHIRISH
# ========================
async def ochirish(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not admin(update.effective_user.id):
        await update.message.reply_text("⛔ Ruxsat yo'q!")
        return
    c = db()
    kinolar = c.execute("SELECT id, nomi, kod FROM kinolar ORDER BY id DESC LIMIT 20").fetchall()
    c.close()
    if not kinolar:
        await update.message.reply_text("📭 Kino yo'q.")
        return
    btns = [[InlineKeyboardButton(f"🗑️ {k['nomi']} (kod:{k['kod'] or '?'})", callback_data=f"del_{k['id']}")] for k in kinolar]
    await update.message.reply_text("Qaysi kinoni o'chirasiz?", reply_markup=InlineKeyboardMarkup(btns))

async def del_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not admin(q.from_user.id):
        return
    kid = int(q.data.replace("del_", ""))
    c = db()
    k = c.execute("SELECT nomi FROM kinolar WHERE id=?", (kid,)).fetchone()
    c.execute("DELETE FROM kinolar WHERE id=?", (kid,))
    c.commit()
    c.close()
    await q.edit_message_text(f"✅ *'{k['nomi']}'* o'chirildi!", parse_mode="Markdown")

# ========================
# MAIN
# ========================
def main():
    db_yarat()
    app = ApplicationBuilder().token(TOKEN).build()

    qosh = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^➕ Kino qosh$"), qosh_start)],
        states={
            KINO_NOMI: [MessageHandler(filters.TEXT & ~filters.COMMAND, qosh_nomi)],
            KINO_YIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, qosh_yil)],
            KINO_JANR: [MessageHandler(filters.TEXT & ~filters.COMMAND, qosh_janr)],
            KINO_REYTING: [MessageHandler(filters.TEXT & ~filters.COMMAND, qosh_reyting)],
            KINO_IZOH: [MessageHandler(filters.TEXT & ~filters.COMMAND, qosh_izoh)],
        },
        fallbacks=[CommandHandler("start", start)]
    )

    qid = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🔍 Kino qidirish$"), qidirish_start)],
        states={QIDIRISH: [MessageHandler(filters.TEXT & ~filters.COMMAND, qidirish_natija)]},
        fallbacks=[CommandHandler("start", start)]
    )

    kod_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("^🎬 Kod orqali kino$"), kod_start)],
        states={KOD_QIDIRISH: [MessageHandler(filters.TEXT & ~filters.COMMAND, kod_qidirish)]},
        fallbacks=[CommandHandler("start", start)]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(qosh)
    app.add_handler(qid)
    app.add_handler(kod_handler)
    app.add_handler(MessageHandler(filters.Regex("^🎭 Janrlar$"), janrlar))
    app.add_handler(MessageHandler(filters.Regex("^⭐ Top kinolar$"), top))
    app.add_handler(MessageHandler(filters.Regex("^📋 Barcha kinolar$"), barcha))
    app.add_handler(MessageHandler(filters.Regex("^🗑️ Ochirish$"), ochirish))
    app.add_handler(MessageHandler(filters.Regex("^📊 Statistika$"), stat))
    app.add_handler(MessageHandler(filters.Regex("^ℹ️ Yordam$"), yordam))
    app.add_handler(MessageHandler(filters.FORWARDED, post_id_aniqlash))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_kod))
    app.add_handler(CallbackQueryHandler(obuna_callback, pattern="^obuna_tekshir$"))
    app.add_handler(CallbackQueryHandler(janr_cb, pattern="^j_"))
    app.add_handler(CallbackQueryHandler(del_cb, pattern="^del_"))
    app.add_handler(CallbackQueryHandler(kino_yuborish_cb, pattern="^kino_"))

    print("✅ Bot ishlamoqda...")
    app.run_polling()

if __name__ == "__main__":
    main()
