#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sqlite3
import logging
import re
import os
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, ChatMember
)
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler, filters, ContextTypes
)

# ========================
# SOZLAMALAR
# ========================
TOKEN = "TOKEN_BU_YERGA"          # BotFather dan token
ADMIN_IDS = [123456789]            # @userinfobot dan ID
KANAL = "@kinolar_olami_05i"       # Kanal username

logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)

# Conversation states
(NOMI, YIL, JANR, REYTING, POST_KOD) = range(5)
QIDIRISH_ST = 10
KOD_ST = 11

# ========================
# DATABASE
# ========================
def db():
    conn = sqlite3.connect("kinolar.db")
    conn.row_factory = sqlite3.Row
    return conn

def db_init():
    c = db()
    c.execute("""
        CREATE TABLE IF NOT EXISTS kinolar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nomi TEXT NOT NULL,
            yil TEXT,
            janr TEXT,
            reyting REAL DEFAULT 0,
            post_id INTEGER,
            kod TEXT UNIQUE,
            yuklangan TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS foydalanuvchilar (
            user_id INTEGER PRIMARY KEY,
            ism TEXT,
            username TEXT,
            birinchi_kirish TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.commit()
    c.close()

def foydalanuvchi_saqlash(user):
    try:
        c = db()
        c.execute("""
            INSERT OR IGNORE INTO foydalanuvchilar (user_id, ism, username)
            VALUES (?, ?, ?)
        """, (user.id, user.first_name, user.username))
        c.commit()
        c.close()
    except:
        pass

def is_admin(uid):
    return uid in ADMIN_IDS

# ========================
# OBUNA TEKSHIRISH
# ========================
async def obunami(uid, bot):
    try:
        m = await bot.get_chat_member(chat_id=KANAL, user_id=uid)
        return m.status in [
            ChatMember.MEMBER,
            ChatMember.ADMINISTRATOR,
            ChatMember.OWNER
        ]
    except:
        return False

async def obuna_talab(update: Update):
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "📢 Kanalga obuna bo'lish",
            url=f"https://t.me/{KANAL.replace('@','')}"
        )],
        [InlineKeyboardButton("✅ Tekshirish", callback_data="chk_obuna")]
    ])
    await update.message.reply_text(
        "⛔ *Botdan foydalanish uchun kanalga obuna bo'ling!*\n\n"
        f"📢 {KANAL}",
        parse_mode="Markdown",
        reply_markup=kb
    )

async def chk_obuna_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if await obunami(q.from_user.id, ctx.bot):
        await q.edit_message_text(
            "✅ Obuna tasdiqlandi! /start bosing."
        )
    else:
        await q.answer("❌ Hali obuna bo'lmadingiz!", show_alert=True)

async def obuna_check(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_admin(uid):
        return True
    if not await obunami(uid, ctx.bot):
        await obuna_talab(update)
        return False
    return True

# ========================
# MENYULAR
# ========================
def user_menu():
    return ReplyKeyboardMarkup([
        ["🎬 Kod orqali kino", "🔍 Kino qidirish"],
        ["🎭 Janrlar", "⭐ Top kinolar"],
        ["📋 Barcha kinolar", "ℹ️ Yordam"]
    ], resize_keyboard=True)

def admin_menu():
    return ReplyKeyboardMarkup([
        ["➕ Kino qosh", "🗑 Kino ochir"],
        ["🎬 Kod orqali kino", "🔍 Kino qidirish"],
        ["⭐ Top kinolar", "📋 Barcha kinolar"],
        ["👥 Foydalanuvchilar", "📊 Statistika"],
        ["ℹ️ Yordam"]
    ], resize_keyboard=True)

def get_menu(uid):
    return admin_menu() if is_admin(uid) else user_menu()

# ========================
# START
# ========================
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    foydalanuvchi_saqlash(u)

    if not is_admin(u.id):
        if not await obunami(u.id, ctx.bot):
            await obuna_talab(update)
            return

    await update.message.reply_text(
        f"👋 Salom, *{u.first_name}*!\n\n"
        "🎬 *Kinolar Olami* ga xush kelibsiz!\n\n"
        "📌 Kino olish uchun *kod* yozing\n"
        "🔍 Yoki qidirish tugmasini bosing",
        parse_mode="Markdown",
        reply_markup=get_menu(u.id)
    )

# ========================
# KOD ORQALI KINO
# ========================
async def kod_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_check(update, ctx):
        return ConversationHandler.END
    await update.message.reply_text(
        "🎬 *Kino kodini yozing:*\n\n"
        "📌 Kod kanalda har bir postda yozilgan bo'ladi",
        parse_mode="Markdown"
    )
    return KOD_ST

async def kod_yuborish(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    kod = update.message.text.strip()

    c = db()
    kino = c.execute(
        "SELECT * FROM kinolar WHERE kod=? OR CAST(post_id AS TEXT)=?",
        (kod, kod)
    ).fetchone()
    c.close()

    if not kino:
        await update.message.reply_text(
            f"❌ *{kod}* kodi topilmadi!\n\n"
            "📌 Kodni to'g'ri yozdingizmi?",
            parse_mode="Markdown",
            reply_markup=get_menu(uid)
        )
        return ConversationHandler.END

    await kino_yuborish_helper(update.message, ctx, kino, uid)
    return ConversationHandler.END

async def kino_yuborish_helper(message, ctx, kino, uid):
    try:
        if kino["post_id"]:
            await ctx.bot.forward_message(
                chat_id=message.chat_id,
                from_chat_id=KANAL,
                message_id=kino["post_id"]
            )
        await message.reply_text(
            f"✅ *{kino['nomi']}* topildi!\n"
            f"🎭 {kino['janr']} | ⭐ {kino['reyting']}",
            parse_mode="Markdown",
            reply_markup=get_menu(uid)
        )
    except Exception as e:
        await message.reply_text(
            "⚠️ Kino yuborishda xato. Admin bilan bog'laning.",
            reply_markup=get_menu(uid)
        )

# ========================
# AVTOMATIK KOD (to'g'ridan raqam yozsa)
# ========================
async def auto_kod(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    matn = update.message.text.strip()
    uid = update.effective_user.id

    if not re.match(r'^\d{2,6}$', matn):
        return

    if not await obuna_check(update, ctx):
        return

    c = db()
    kino = c.execute(
        "SELECT * FROM kinolar WHERE kod=? OR CAST(post_id AS TEXT)=?",
        (matn, matn)
    ).fetchone()
    c.close()

    if not kino:
        await update.message.reply_text(
            f"❌ *{matn}* kodi topilmadi!",
            parse_mode="Markdown"
        )
        return

    await kino_yuborish_helper(update.message, ctx, kino, uid)

# ========================
# FORWARD DAN POST ID OLISH
# ========================
async def forward_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    msg = update.message
    if msg.forward_from_chat:
        pid = msg.forward_from_message_id
        chat = msg.forward_from_chat.username or msg.forward_from_chat.id
        await msg.reply_text(
            f"📌 *Post ma'lumotlari:*\n\n"
            f"Kanal: `{chat}`\n"
            f"Post ID: `{pid}`\n\n"
            f"✅ Kino qo'shishda shu ID ni ishlating!",
            parse_mode="Markdown"
        )
    else:
        await msg.reply_text(
            "⚠️ Bu post kanaldan forward qilinmagan.\n"
            "Kanaldan forward qiling!"
        )

# ========================
# QIDIRISH
# ========================
async def qidirish_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_check(update, ctx):
        return ConversationHandler.END
    await update.message.reply_text("🔍 Kino nomini yozing:")
    return QIDIRISH_ST

async def qidirish_natija(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    s = update.message.text.strip()
    uid = update.effective_user.id
    c = db()
    kinolar = c.execute(
        "SELECT * FROM kinolar WHERE nomi LIKE ? OR janr LIKE ? ORDER BY reyting DESC LIMIT 10",
        (f"%{s}%", f"%{s}%")
    ).fetchall()
    c.close()

    if not kinolar:
        await update.message.reply_text(
            f"❌ *'{s}'* topilmadi.",
            parse_mode="Markdown",
            reply_markup=get_menu(uid)
        )
        return ConversationHandler.END

    await update.message.reply_text(
        f"✅ *{len(kinolar)} ta kino topildi:*",
        parse_mode="Markdown",
        reply_markup=get_menu(uid)
    )

    for k in kinolar:
        stars = "⭐" * int(k['reyting']) if k['reyting'] else ""
        txt = (
            f"🎬 *{k['nomi']}*\n"
            f"📅 {k['yil'] or '?'} | 🎭 {k['janr'] or '?'}\n"
            f"⭐ {k['reyting']} {stars}\n"
            f"📌 Kod: `{k['kod'] or k['post_id']}`"
        )
        btns = [[InlineKeyboardButton("🎬 Ko'rish", callback_data=f"watch_{k['id']}")]]
        if is_admin(uid):
            btns.append([InlineKeyboardButton("🗑 O'chir", callback_data=f"del_{k['id']}")])
        await update.message.reply_text(
            txt, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(btns)
        )
    return ConversationHandler.END

async def watch_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id

    if not await obunami(uid, ctx.bot):
        await q.answer("❌ Avval kanalga obuna bo'ling!", show_alert=True)
        return

    kid = int(q.data.replace("watch_", ""))
    c = db()
    k = c.execute("SELECT * FROM kinolar WHERE id=?", (kid,)).fetchone()
    c.close()

    if not k:
        await q.answer("❌ Topilmadi!", show_alert=True)
        return

    try:
        if k["post_id"]:
            await ctx.bot.forward_message(
                chat_id=q.message.chat_id,
                from_chat_id=KANAL,
                message_id=k["post_id"]
            )
        await q.message.reply_text(
            f"✅ *{k['nomi']}* — mana!",
            parse_mode="Markdown"
        )
    except:
        await q.message.reply_text("⚠️ Yuborishda xato.")

# ========================
# JANRLAR
# ========================
async def janrlar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_check(update, ctx):
        return
    btns = [
        [InlineKeyboardButton("🎬 Action", callback_data="j_Action"),
         InlineKeyboardButton("💕 Romantik", callback_data="j_Romantik")],
        [InlineKeyboardButton("😂 Komediya", callback_data="j_Komediya"),
         InlineKeyboardButton("😱 Triller", callback_data="j_Triller")],
        [InlineKeyboardButton("🧪 Fantastika", callback_data="j_Fantastika"),
         InlineKeyboardButton("🎭 Drama", callback_data="j_Drama")],
        [InlineKeyboardButton("🕵 Detektiv", callback_data="j_Detektiv"),
         InlineKeyboardButton("👻 Qorqinchli", callback_data="j_Qorqinchli")],
        [InlineKeyboardButton("🌍 Hujjatli", callback_data="j_Hujjatli"),
         InlineKeyboardButton("🎪 Multifilm", callback_data="j_Multifilm")],
        [InlineKeyboardButton("💥 Jangovar", callback_data="j_Jangovar"),
         InlineKeyboardButton("🏆 Sport", callback_data="j_Sport")],
    ]
    await update.message.reply_text(
        "🎭 *Janrni tanlang:*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(btns)
    )

async def janr_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    janr = q.data.replace("j_", "")
    c = db()
    kinolar = c.execute(
        "SELECT * FROM kinolar WHERE janr LIKE ? ORDER BY reyting DESC LIMIT 15",
        (f"%{janr}%",)
    ).fetchall()
    c.close()

    if not kinolar:
        await q.edit_message_text(f"❌ *{janr}* janrida kino yo'q.", parse_mode="Markdown")
        return

    await q.edit_message_text(
        f"🎭 *{janr}* — {len(kinolar)} ta kino:",
        parse_mode="Markdown"
    )
    for k in kinolar:
        txt = (
            f"🎬 *{k['nomi']}* ({k['yil'] or '?'})\n"
            f"⭐ {k['reyting']} | 📌 Kod: `{k['kod'] or k['post_id']}`"
        )
        btns = [[InlineKeyboardButton("🎬 Ko'rish", callback_data=f"watch_{k['id']}")]]
        await q.message.reply_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(btns))

# ========================
# TOP KINOLAR
# ========================
async def top(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_check(update, ctx):
        return
    c = db()
    kinolar = c.execute(
        "SELECT * FROM kinolar ORDER BY reyting DESC LIMIT 10"
    ).fetchall()
    c.close()

    if not kinolar:
        await update.message.reply_text("📭 Hali kino yo'q.")
        return

    await update.message.reply_text("⭐ *TOP 10 kinolar:*", parse_mode="Markdown")
    for i, k in enumerate(kinolar, 1):
        txt = (
            f"*{i}.* 🎬 *{k['nomi']}* ({k['yil'] or '?'})\n"
            f"🎭 {k['janr'] or '?'} | ⭐ {k['reyting']}\n"
            f"📌 Kod: `{k['kod'] or k['post_id']}`"
        )
        btns = [[InlineKeyboardButton("🎬 Ko'rish", callback_data=f"watch_{k['id']}")]]
        await update.message.reply_text(txt, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(btns))

# ========================
# BARCHA KINOLAR
# ========================
async def barcha(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await obuna_check(update, ctx):
        return
    c = db()
    kinolar = c.execute("SELECT * FROM kinolar ORDER BY id DESC LIMIT 50").fetchall()
    jami = c.execute("SELECT COUNT(*) as n FROM kinolar").fetchone()["n"]
    c.close()

    if not kinolar:
        await update.message.reply_text("📭 Hali kino yo'q.")
        return

    txt = f"📋 *Kinolar ro'yxati* (jami: {jami} ta)\n{'━'*20}\n"
    for k in kinolar:
        txt += f"• *{k['nomi']}* | `{k['kod'] or k['post_id']}`\n"

    # Telegram 4096 belgi chegarasi
    if len(txt) > 4000:
        txt = txt[:4000] + "\n..."

    await update.message.reply_text(txt, parse_mode="Markdown")

# ========================
# STATISTIKA
# ========================
async def statistika(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Faqat admin!")
        return
    c = db()
    kinolar_soni = c.execute("SELECT COUNT(*) as n FROM kinolar").fetchone()["n"]
    users_soni = c.execute("SELECT COUNT(*) as n FROM foydalanuvchilar").fetchone()["n"]
    eng_yaxshi = c.execute("SELECT nomi, reyting FROM kinolar ORDER BY reyting DESC LIMIT 1").fetchone()
    janr_top = c.execute(
        "SELECT janr, COUNT(*) as n FROM kinolar GROUP BY janr ORDER BY n DESC LIMIT 3"
    ).fetchall()
    c.close()

    txt = (
        f"📊 *Bot Statistikasi*\n{'━'*20}\n"
        f"🎬 Kinolar: *{kinolar_soni} ta*\n"
        f"👥 Foydalanuvchilar: *{users_soni} ta*\n"
    )
    if eng_yaxshi:
        txt += f"⭐ Eng yaxshi: *{eng_yaxshi['nomi']}* ({eng_yaxshi['reyting']})\n"
    if janr_top:
        txt += "\n🎭 *Top janrlar:*\n"
        for j in janr_top:
            txt += f"  • {j['janr'] or 'Nomalum'}: {j['n']} ta\n"

    await update.message.reply_text(txt, parse_mode="Markdown")

# ========================
# FOYDALANUVCHILAR
# ========================
async def foydalanuvchilar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Faqat admin!")
        return
    c = db()
    users = c.execute(
        "SELECT * FROM foydalanuvchilar ORDER BY birinchi_kirish DESC LIMIT 20"
    ).fetchall()
    jami = c.execute("SELECT COUNT(*) as n FROM foydalanuvchilar").fetchone()["n"]
    c.close()

    txt = f"👥 *Foydalanuvchilar* (jami: {jami})\n{'━'*20}\n"
    for u in users:
        username = f"@{u['username']}" if u['username'] else "—"
        txt += f"• {u['ism']} {username}\n"

    await update.message.reply_text(txt, parse_mode="Markdown")

# ========================
# YORDAM
# ========================
async def yordam(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    txt = (
        "ℹ️ *Yordam*\n{'━'*20}\n\n"
        "🎬 *Kod orqali kino* — kino kodini yozing\n"
        "🔢 Faqat raqam yozsangiz ham ishlaydi\n"
        "🔍 *Kino qidirish* — nom yoki janr\n"
        "🎭 *Janrlar* — janr bo'yicha\n"
        "⭐ *Top kinolar* — eng yaxshilari\n"
        "📋 *Barcha kinolar* — to'liq ro'yxat\n\n"
        f"📢 Kanal: {KANAL}"
    )
    if is_admin(uid):
        txt += (
            "\n\n👨‍💼 *Admin buyruqlari:*\n"
            "➕ Kino qosh — yangi kino qo'shish\n"
            "🗑 Kino ochir — kino o'chirish\n"
            "📊 Statistika — bot statistikasi\n"
            "👥 Foydalanuvchilar — ro'yxat\n\n"
            "📌 *Post ID olish:* kanaldan postni botga forward qiling"
        )
    await update.message.reply_text(txt, parse_mode="Markdown")

# ========================
# ADMIN: KINO QO'SHISH
# ========================
async def qosh_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Faqat admin!")
        return ConversationHandler.END
    ctx.user_data["k"] = {}
    await update.message.reply_text(
        "➕ *Yangi kino qo'shish*\n\n🎬 Kino nomini yozing:",
        parse_mode="Markdown"
    )
    return NOMI

async def q_nomi(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["nomi"] = update.message.text.strip()
    await update.message.reply_text("📅 Yilini yozing (masalan: 2024):")
    return YIL

async def q_yil(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["yil"] = update.message.text.strip()
    await update.message.reply_text(
        "🎭 Janrini yozing:\n"
        "(Action, Drama, Komediya, Romantik, Triller, Fantastika, Detektiv, Multifilm...)"
    )
    return JANR

async def q_janr(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["k"]["janr"] = update.message.text.strip()
    await update.message.reply_text("⭐ Reytingini yozing (1-10, masalan: 8.5):")
    return REYTING

async def q_reyting(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        r = float(update.message.text.strip())
        ctx.user_data["k"]["reyting"] = min(max(r, 0), 10)
    except:
        ctx.user_data["k"]["reyting"] = 0
    await update.message.reply_text(
        "📌 *Post ID va Kodni yozing:*\n\n"
        "Format: `POST_ID KOD`\n"
        "Masalan: `543 1001`\n\n"
        "⚠️ Post ID ni bilish uchun:\n"
        "Kanaldan postni botga forward qiling → bot IDni aytadi\n\n"
        "Faqat kod bo'lsa: `0 1001`",
        parse_mode="Markdown"
    )
    return POST_KOD

async def q_post_kod(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    k = ctx.user_data.get("k", {})
    parts = update.message.text.strip().split()

    try:
        post_id = int(parts[0]) if parts[0] != "0" else None
        kod = parts[1] if len(parts) > 1 else None
    except:
        await update.message.reply_text(
            "❌ Format xato!\nTo'g'ri: `POST_ID KOD`\nMasalan: `543 1001`",
            parse_mode="Markdown"
        )
        return POST_KOD

    if kod:
        c = db()
        mavjud = c.execute("SELECT id FROM kinolar WHERE kod=?", (kod,)).fetchone()
        c.close()
        if mavjud:
            await update.message.reply_text(
                f"❌ *{kod}* kodi allaqachon mavjud! Boshqa kod yozing.",
                parse_mode="Markdown"
            )
            return POST_KOD

    c = db()
    c.execute(
        "INSERT INTO kinolar (nomi, yil, janr, reyting, post_id, kod) VALUES (?,?,?,?,?,?)",
        (k.get("nomi"), k.get("yil"), k.get("janr"), k.get("reyting", 0), post_id, kod)
    )
    c.commit()
    c.close()

    await update.message.reply_text(
        f"✅ *'{k.get('nomi')}'* muvaffaqiyatli qo'shildi!\n\n"
        f"📌 Post ID: `{post_id or 'Yo\\'q'}`\n"
        f"🔑 Kod: `{kod or 'Yo\\'q'}`\n"
        f"🎭 Janr: {k.get('janr')}\n"
        f"⭐ Reyting: {k.get('reyting')}",
        parse_mode="Markdown",
        reply_markup=admin_menu()
    )
    ctx.user_data.clear()
    return ConversationHandler.END

# ========================
# ADMIN: KINO O'CHIRISH
# ========================
async def ochir_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Faqat admin!")
        return
    c = db()
    kinolar = c.execute("SELECT id, nomi, kod FROM kinolar ORDER BY id DESC LIMIT 20").fetchall()
    c.close()
    if not kinolar:
        await update.message.reply_text("📭 Kino yo'q.")
        return
    btns = [
        [InlineKeyboardButton(
            f"🗑 {k['nomi']} (kod: {k['kod'] or '?'})",
            callback_data=f"del_{k['id']}"
        )]
        for k in kinolar
    ]
    await update.message.reply_text(
        "🗑 *Qaysi kinoni o'chirmoqchisiz?*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(btns)
    )

async def del_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        return
    kid = int(q.data.replace("del_", ""))
    c = db()
    k = c.execute("SELECT nomi FROM kinolar WHERE id=?", (kid,)).fetchone()
    if k:
        c.execute("DELETE FROM kinolar WHERE id=?", (kid,))
        c.commit()
        await q.edit_message_text(f"✅ *'{k['nomi']}'* o'chirildi!", parse_mode="Markdown")
    c.close()

# ========================
# MAIN
# ========================
def main():
    db_init()

    app = ApplicationBuilder().token(TOKEN).build()

    # Kino qo'shish
    qosh_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("Kino qosh"), qosh_start)],
        states={
            NOMI: [MessageHandler(filters.TEXT & ~filters.COMMAND, q_nomi)],
            YIL: [MessageHandler(filters.TEXT & ~filters.COMMAND, q_yil)],
            JANR: [MessageHandler(filters.TEXT & ~filters.COMMAND, q_janr)],
            REYTING: [MessageHandler(filters.TEXT & ~filters.COMMAND, q_reyting)],
            POST_KOD: [MessageHandler(filters.TEXT & ~filters.COMMAND, q_post_kod)],
        },
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True
    )

    # Qidirish
    qidirish_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("Kino qidirish"), qidirish_start)],
        states={
            QIDIRISH_ST: [MessageHandler(filters.TEXT & ~filters.COMMAND, qidirish_natija)]
        },
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True
    )

    # Kod orqali
    kod_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex("Kod orqali kino"), kod_start)],
        states={
            KOD_ST: [MessageHandler(filters.TEXT & ~filters.COMMAND, kod_yuborish)]
        },
        fallbacks=[CommandHandler("start", start)],
        allow_reentry=True
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(qosh_handler)
    app.add_handler(qidirish_handler)
    app.add_handler(kod_handler)
    app.add_handler(MessageHandler(filters.Regex("Janrlar"), janrlar))
    app.add_handler(MessageHandler(filters.Regex("Top kinolar"), top))
    app.add_handler(MessageHandler(filters.Regex("Barcha kinolar"), barcha))
    app.add_handler(MessageHandler(filters.Regex("Kino ochir"), ochir_start))
    app.add_handler(MessageHandler(filters.Regex("Statistika"), statistika))
    app.add_handler(MessageHandler(filters.Regex("Foydalanuvchilar"), foydalanuvchilar))
    app.add_handler(MessageHandler(filters.Regex("Yordam"), yordam))
    app.add_handler(MessageHandler(filters.FORWARDED, forward_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_kod))
    app.add_handler(CallbackQueryHandler(chk_obuna_cb, pattern="^chk_obuna$"))
    app.add_handler(CallbackQueryHandler(janr_cb, pattern="^j_"))
    app.add_handler(CallbackQueryHandler(del_cb, pattern="^del_"))
    app.add_handler(CallbackQueryHandler(watch_cb, pattern="^watch_"))

    print("✅ Kino bot ishlamoqda...")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
