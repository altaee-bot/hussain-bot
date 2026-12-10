"""
══════════════════════════════════════════════════════════════
  بوت تليكرام ازرار - النسخة 3
══════════════════════════════════════════════════════════════
الاقسام:
  📚 المواد (المحتوى)    : المطور يضيف الازرار والمحتوى
  ⭐ المفضلة             : كل مستخدم يحفظ الازرار اللي يريدها
  📝 مسوداتي             : ملاحظات خاصة بكل مستخدم (وتنربط بزر)
  🆕 اخر الاضافات        : اخر الازرار اللي انضافت
  🛠 الدعم الفني والمطور  : المطور يحدد محتواه
  ⚙️ لوحة المطور         : نسخ احتياطي، استرجاع، ترحيب، احصائيات

ترتيب الملف:
  1) الاعدادات        4) قاعدة البيانات      7) الاقسام
  2) الكلايش (النصوص) 5) النسخ الاحتياطي     8) الاوامر والازرار
  3) مساعدات عامة     6) لوحة المفاتيح       9) التشغيل

التثبيت:  pip install "python-telegram-bot>=21"
التشغيل:  python bot.py
"""
import os
from dotenv import load_dotenv
import asyncio
import html
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from telegram import Update, InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup
from telegram.constants import ParseMode
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    TypeHandler,
    filters,
)
load_dotenv()
# ══════════════════════════════════════════════════════════════
# 1) الاعدادات
# ══════════════════════════════════════════════════════════════
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("خطأ: لم يتم العثور على BOT_TOKEN في متغيرات البيئة!")

# تحويل النص المفصول بفواصل إلى مجموعة (set) من الأرقام الصحيحة (int)
raw_admins = os.getenv("ADMIN_IDS", "")
ADMIN_IDS = {int(x.strip()) for x in raw_admins.split(",") if x.strip().isdigit()}
BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "bot.db"            # قاعدة البيانات
BACKUP_DIR = BASE_DIR / "backups"        # مجلد النسخ الاحتياطية
RESTORE_FILE = BASE_DIR / "restore.db"   # حط النسخة بهذا الاسم واعد التشغيل = استرجاع تلقائي

AUTO_BACKUP_HOURS = 24         # ارسال نسخة تلقائية للمطور كل كم ساعة (0 = تعطيل)
KEEP_BACKUPS = 7               # عدد النسخ المحلية اللي يحتفظ بيها
SEND_BACKUP_ON_START = False   # ارسال نسخة للمطور عند كل تشغيل
NOTIFY_ABOUT_ADMINS = False    # True = يوصلك اشعار حتى لو انت دخلت (للتجربة)

TZ = timezone(timedelta(hours=3))  # توقيت العراق
NOTES_LIMIT = 40               # اقصى عدد مسودات تنعرض
LATEST_LIMIT = 10              # عدد عناصر (اخر الاضافات)
MAX_RESTORE_MB = 20            # حد تليكرام لتحميل الملفات للبوت

ROOT = 0       # جذر قائمة المواد
SUPPORT = -1   # صفحة الدعم الفني والمطور (محتوى فقط)

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s", level=logging.INFO
)
log = logging.getLogger("bot")
HTML = ParseMode.HTML


# ══════════════════════════════════════════════════════════════
# 2) الكلايش (كل النصوص هنا - عدّلها مثل ما تريد)
# ══════════════════════════════════════════════════════════════
DEFAULT_WELCOME = (
    "اهلاً بيك يا <b>{name}</b> 👋\n\n"
    "نورت البوت! من هنا توصل لكل المحتوى بسهولة:\n\n"
    "📚 <b>المواد</b> — كل المحتوى مرتب بقوائم\n"
    "⭐ <b>المفضلة</b> — احفظ الازرار اللي تحتاجها\n"
    "📝 <b>مسوداتي</b> — سجّل ملاحظاتك الخاصة\n"
    "🆕 <b>اخر الاضافات</b> — شوف الجديد\n\n"
    "اختار من الازرار تحت 👇"
)


class L:
    """عناوين الازرار المتكررة."""

    HOME = "🏠 الرئيسية"
    BACK = "🔙 رجوع"
    CANCEL = "❌ الغاء"
    DONE = "✅ تم"
    YES_DELETE = "✅ نعم احذف"
    NO = "❌ لا"
    FAV_ADD = "⭐ اضافة للمفضلة"
    FAV_DEL = "💔 ازالة من المفضلة"


class T:
    """الرسائل (الكلايش)."""

    # ── الرئيسية والمواد ──
    HOME = "📋 القائمة الرئيسية\n\nاختار من الازرار:"
    DEV_ON = "⚙️ وضع المطور شغال"
    NODE_EMPTY = "(ماكو محتوى بعد)"
    NODE_DEV_INFO = "⚙️ وضع المطور | عدد المحتويات: {n}"
    NODE_GONE = "⚠️ هذا الزر ما عاد موجود (انحذف)."
    NODE_GONE_ALERT = "هذا الزر ما عاد موجود"

    # ── المفضلة ──
    FAV_ADDED = "انضاف للمفضلة ⭐"
    FAV_REMOVED = "انحذف من المفضلة 💔"
    FAVS_HEAD = "⭐ المفضلة\n\nاضغط على الزر للوصول له مباشرة:"
    FAVS_EMPTY = (
        "⭐ المفضلة\n\nماكو شي بالمفضلة بعد.\n"
        "افتح اي زر من (المواد) واضغط ⭐ اضافة للمفضلة."
    )

    # ── اخر الاضافات ──
    LATEST_HEAD = "🆕 اخر الاضافات\n\nهذي اخر الازرار اللي انضافت:"
    LATEST_EMPTY = "🆕 اخر الاضافات\n\nماكو اضافات بعد."

    # ── المسودات ──
    NOTES_HEAD = "📝 مسوداتي"
    NOTES_NODE_HEAD = "📝 مسوداتي لزر «{title}»"
    NOTES_PICK = "اضغط على مسودة لعرضها:"
    NOTES_EMPTY = "ماكو مسودات بعد. اضغط ➕ لاضافة وحدة."
    NOTE_PROMPT = "✍️ اكتب مسودتك وارسلها:"
    NOTE_PROMPT_NODE = "✍️ اكتب مسودتك الخاصة بزر «{title}» وارسلها:"
    NOTE_EDIT_PROMPT = "✍️ ارسل النص الجديد للمسودة:"
    NOTE_VIEW = "📝 مسودتك\n{link}\n🕒 {date}\n\n{body}"
    NOTE_LINKED = "🔗 مرتبطة بزر: «{title}»"
    NOTE_LINKED_GONE = "🔗 مرتبطة بزر محذوف"
    NOTE_GENERAL = "🔗 مسودة عامة (غير مرتبطة بزر)"
    NOTE_DELETE_ASK = "⚠️ تريد تحذف هذي المسودة؟"
    NOTE_SAVED = "✅ انحفظت المسودة"
    NOTE_EDITED = "✅ تم التعديل"
    TEXT_ONLY = "ارسل نص فقط."

    # ── ادارة الازرار (المطور) ──
    ASK_NODE_NAME = "✍️ ارسل اسم الزر الجديد:"
    ASK_NEW_NAME = "✍️ ارسل الاسم الجديد للزر:"
    ASK_CONTENT = (
        "📎 ارسل المحتوى (نص / صورة / فيديو / ملف / صوت / ...)\n"
        "تكدر ترسل اكثر من محتوى، واضغط ✅ تم اذا خلصت."
    )
    ASK_NAME_AS_TEXT = "ارسل الاسم كنص."
    NODE_ADDED = "✅ انضاف الزر"
    NODE_RENAMED = "✅ تغير الاسم"
    CONTENT_ADDED = "✅ انضاف (المجموع: {n}). ارسل غيره او اضغط تم."
    CONTENT_UNSUPPORTED = "⚠️ هذا النوع غير مدعوم."
    DELETE_NODE_ASK = "⚠️ متأكد؟ راح ينحذف الزر وكل ازراره ومحتوياته."

    # ── لوحة المطور ──
    ADMIN_PANEL = "⚙️ لوحة المطور\n\nاختار شنو تريد:"
    STATS = (
        "📊 الاحصائيات\n\n"
        "👥 المستخدمين: {users}\n"
        "🆕 انضموا اليوم: {joined_today}\n"
        "🟢 نشطين اليوم: {active_today}\n\n"
        "📚 الازرار: {nodes}\n"
        "📎 المحتويات: {contents}\n"
        "📝 المسودات: {notes}\n"
        "⭐ المفضلات: {favs}"
    )

    # ── النسخ الاحتياطي ──
    BACKUP_TITLE = "💾 نسخة احتياطية"
    BACKUP_AUTO_TITLE = "💾 نسخة احتياطية تلقائية"
    BACKUP_CAPTION = (
        "{title}\n🕒 {time}\n\n"
        "👥 المستخدمين: {users}\n"
        "📚 الازرار: {nodes}\n"
        "📎 المحتويات: {contents}\n"
        "📝 المسودات: {notes}\n"
        "⭐ المفضلات: {favs}\n\n"
        "للاسترجاع: لوحة المطور ← ♻️ استرجاع نسخة\n"
        "او سمّي الملف restore.db وحطه جنب bot.py واعد التشغيل."
    )
    RESTORE_PROMPT = (
        "♻️ ارسل ملف النسخة الاحتياطية (.db)\n\n"
        "⚠️ راح تنستبدل كل البيانات الحالية (المحتوى + المستخدمين + "
        "المسودات + المفضلة + رسالة الترحيب).\n"
        "تنحفظ نسخة امان من القاعدة الحالية قبل الاستبدال.\n"
        "ملاحظة: النسخة تشتغل بس مع نفس توكن البوت."
    )
    RESTORE_BAD_FILE = "⚠️ ارسل ملف قاعدة البيانات بصيغة .db"
    RESTORE_TOO_BIG = "⚠️ الملف اكبر من {mb} ميغا، استخدم طريقة restore.db."
    RESTORE_INVALID = "❌ الملف غير صالح: {err}"
    RESTORE_WORKING = "⏳ جاري الاسترجاع..."
    RESTORE_DONE = (
        "✅ تم الاسترجاع بنجاح\n\n"
        "👥 المستخدمين: {users}\n"
        "📚 الازرار: {nodes}\n"
        "📎 المحتويات: {contents}\n"
        "📝 المسودات: {notes}\n"
        "⭐ المفضلات: {favs}"
    )
    NOT_A_DB = "الملف مو قاعدة بيانات SQLite صالحة"
    DB_CORRUPT = "القاعدة تالفة (فشل فحص السلامة)"
    DB_MISSING_TABLES = "ناقصها جداول اساسية: {tables}"

    # ── رسالة الترحيب ──
    WELCOME_PROMPT = (
        "✍️ ارسل نص رسالة الترحيب الجديدة.\n\n"
        "• اكتب {name} مكان اسم المستخدم.\n"
        "• تكدر تستخدم تنسيق تليكرام (عريض، مائل، روابط...).\n\n"
        "الرسالة الحالية بالمعاينة اللي تحت 👇"
    )
    WELCOME_SAVED = "✅ تم تحديث رسالة الترحيب. هذي معاينتها:"
    WELCOME_RESET = "✅ رجعت رسالة الترحيب للافتراضية."

    # ── اشعارات المطور ──
    NEW_USER = (
        "🔔 <b>عضو جديد دخل البوت</b>\n\n"
        "👤 الاسم: {name}\n"
        "🔗 المعرف: {username}\n"
        "🆔 الايدي: <code>{uid}</code>\n"
        "🌐 اللغة: {lang}\n"
        "🕒 الوقت: {time}\n\n"
        "👥 اجمالي الاعضاء: <b>{total}</b>"
    )
    STARTED = "🟢 البوت اشتغل\n🕒 {time}\n\n{stats}"
    EMPTY_DB_WARNING = (
        "⚠️ القاعدة فارغة!\n"
        "اذا هذي اول مرة تشغل البوت تجاهل الرسالة. اما اذا هذا بعد تحديث "
        "السيرفر، استرجع نسختك من لوحة المطور ← ♻️ استرجاع نسخة، "
        "او حطها باسم restore.db جنب bot.py واعد التشغيل."
    )
    AUTO_RESTORED = "♻️ تم استرجاع النسخة تلقائياً من restore.db\n\n{stats}"
    AUTO_RESTORE_FAILED = "❌ ملف restore.db غير صالح: {err}"


# ══════════════════════════════════════════════════════════════
# 3) مساعدات عامة
# ══════════════════════════════════════════════════════════════
def now_str():
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")


def stamp():
    return datetime.now(TZ).strftime("%Y-%m-%d_%H-%M-%S")


def esc(value):
    return html.escape(value or "")


def is_admin(user_id):
    return user_id in ADMIN_IDS


def edit_mode(user_id, ctx):
    return is_admin(user_id) and ctx.user_data.get("edit", False)


async def edit_or_send(ctx, chat_id, old_message, text, keyboard=None, parse_mode=None):
    """يعدل الرسالة الحالية، واذا ما كدر يرسل وحدة جديدة."""
    if old_message:
        try:
            await old_message.edit_text(
                text, reply_markup=keyboard, parse_mode=parse_mode
            )
            return
        except Exception as e:
            if "not modified" in str(e).lower():
                return
    await ctx.bot.send_message(
        chat_id, text, reply_markup=keyboard, parse_mode=parse_mode
    )


async def notify_admins(bot, text, parse_mode=None):
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text, parse_mode=parse_mode)
        except Exception as e:
            log.warning("تعذر ارسال اشعار للمطور %s: %s", admin_id, e)


# ══════════════════════════════════════════════════════════════
# 4) قاعدة البيانات
# ══════════════════════════════════════════════════════════════
db = sqlite3.connect(DB_FILE, check_same_thread=False)
db.row_factory = sqlite3.Row

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id INTEGER NOT NULL,
    ctype TEXT NOT NULL,
    file_id TEXT,
    text TEXT
);
CREATE TABLE IF NOT EXISTS favs (
    user_id INTEGER NOT NULL,
    node_id INTEGER NOT NULL,
    PRIMARY KEY (user_id, node_id)
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    node_id INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    username TEXT,
    language_code TEXT,
    joined_at TEXT,
    last_seen TEXT
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""

REQUIRED_TABLES = {"nodes", "contents"}


def init_schema():
    """ينشئ الجداول ويرقّي القواعد القديمة (يشتغل بعد كل استرجاع ايضاً)."""
    db.executescript(SCHEMA)
    cols = {r["name"] for r in db.execute("PRAGMA table_info(notes)")}
    if "node_id" not in cols:
        db.execute("ALTER TABLE notes ADD COLUMN node_id INTEGER NOT NULL DEFAULT 0")
    if "created_at" not in cols:
        db.execute("ALTER TABLE notes ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
    # مستخدمين قدامى (قبل جدول users) حتى ما يوصلك اشعار (عضو جديد) عنهم
    db.execute(
        "INSERT OR IGNORE INTO users (user_id, joined_at, last_seen) "
        "SELECT user_id, '', '' FROM "
        "(SELECT user_id FROM favs UNION SELECT user_id FROM notes)"
    )
    db.commit()


init_schema()


# ── الازرار والمحتوى ──
def get_node(node_id):
    return db.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()


def get_children(node_id):
    return db.execute(
        "SELECT * FROM nodes WHERE parent_id=? ORDER BY id", (node_id,)
    ).fetchall()


def get_contents(node_id):
    return db.execute(
        "SELECT * FROM contents WHERE node_id=? ORDER BY id", (node_id,)
    ).fetchall()


def delete_node_recursive(node_id):
    for child in get_children(node_id):
        delete_node_recursive(child["id"])
    db.execute("DELETE FROM contents WHERE node_id=?", (node_id,))
    db.execute("DELETE FROM favs WHERE node_id=?", (node_id,))
    db.execute("DELETE FROM nodes WHERE id=?", (node_id,))
    db.commit()


# ── المفضلة ──
def is_fav(user_id, node_id):
    return (
        db.execute(
            "SELECT 1 FROM favs WHERE user_id=? AND node_id=?", (user_id, node_id)
        ).fetchone()
        is not None
    )


# ── المسودات ──
def get_note(note_id, user_id):
    return db.execute(
        "SELECT * FROM notes WHERE id=? AND user_id=?", (note_id, user_id)
    ).fetchone()


def user_notes(user_id, node_id=None):
    if node_id is None:
        return db.execute(
            "SELECT * FROM notes WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, NOTES_LIMIT),
        ).fetchall()
    return db.execute(
        "SELECT * FROM notes WHERE user_id=? AND node_id=? ORDER BY id DESC LIMIT ?",
        (user_id, node_id, NOTES_LIMIT),
    ).fetchall()


def count_notes(user_id, node_id):
    return db.execute(
        "SELECT COUNT(*) FROM notes WHERE user_id=? AND node_id=?", (user_id, node_id)
    ).fetchone()[0]


# ── الاعدادات ──
def get_setting(key, default=None):
    row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(key, value):
    db.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    db.commit()


def del_setting(key):
    db.execute("DELETE FROM settings WHERE key=?", (key,))
    db.commit()


# ── المستخدمين ──
def upsert_user(u):
    """يحدّث معلومات المستخدم. يرجع True اذا هذا اول دخول له."""
    exists = db.execute("SELECT 1 FROM users WHERE user_id=?", (u.id,)).fetchone()
    now = now_str()
    if exists:
        db.execute(
            "UPDATE users SET first_name=?, last_name=?, username=?, "
            "language_code=?, last_seen=? WHERE user_id=?",
            (u.first_name, u.last_name, u.username, u.language_code, now, u.id),
        )
    else:
        db.execute(
            "INSERT INTO users (user_id, first_name, last_name, username, "
            "language_code, joined_at, last_seen) VALUES (?,?,?,?,?,?,?)",
            (u.id, u.first_name, u.last_name, u.username, u.language_code, now, now),
        )
    db.commit()
    return not exists


# ── احصائيات ──
def db_stats():
    def count(sql, *args):
        return db.execute(sql, args).fetchone()[0]

    today = now_str()[:10] + "%"
    return {
        "users": count("SELECT COUNT(*) FROM users"),
        "joined_today": count("SELECT COUNT(*) FROM users WHERE joined_at LIKE ?", today),
        "active_today": count("SELECT COUNT(*) FROM users WHERE last_seen LIKE ?", today),
        "nodes": count("SELECT COUNT(*) FROM nodes"),
        "contents": count("SELECT COUNT(*) FROM contents"),
        "notes": count("SELECT COUNT(*) FROM notes"),
        "favs": count("SELECT COUNT(*) FROM favs"),
    }


# ══════════════════════════════════════════════════════════════
# 5) النسخ الاحتياطي والاسترجاع
#    النسخة تشمل كل شي: الازرار، المحتوى، المستخدمين، المسودات،
#    المفضلة، رسالة الترحيب.
# ══════════════════════════════════════════════════════════════
def make_backup():
    """ينشئ نسخة متسقة من القاعدة ويرجع مسارها."""
    BACKUP_DIR.mkdir(exist_ok=True)
    path = BACKUP_DIR / f"bot_backup_{stamp()}.db"
    db.commit()
    dest = sqlite3.connect(path)
    try:
        db.backup(dest)
    finally:
        dest.close()
    for old in sorted(BACKUP_DIR.glob("bot_backup_*.db"))[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)
    return path


def validate_backup(path):
    """يفحص ملف النسخة. يرجع (صالح؟, سبب الخطأ)."""
    try:
        con = sqlite3.connect(path)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                return False, T.DB_CORRUPT
            tables = {
                r[0]
                for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
        finally:
            con.close()
    except sqlite3.DatabaseError:
        return False, T.NOT_A_DB
    missing = REQUIRED_TABLES - tables
    if missing:
        return False, T.DB_MISSING_TABLES.format(tables=", ".join(sorted(missing)))
    return True, ""


def restore_from(path):
    """يستبدل القاعدة الحالية بالنسخة (بعد حفظ نسخة امان). يرجع الاحصائيات."""
    BACKUP_DIR.mkdir(exist_ok=True)
    db.commit()
    safety = sqlite3.connect(BACKUP_DIR / f"pre_restore_{stamp()}.db")
    try:
        db.backup(safety)
    finally:
        safety.close()

    src = sqlite3.connect(path)
    try:
        src.backup(db)
    finally:
        src.close()
    init_schema()
    return db_stats()


STARTUP_NOTES = []  # رسائل تنرسل للمطور عند التشغيل


def auto_restore_on_start():
    """اذا موجود ملف restore.db جنب البوت، يسترجعه تلقائياً عند التشغيل."""
    if not RESTORE_FILE.exists():
        return
    ok, err = validate_backup(RESTORE_FILE)
    if not ok:
        STARTUP_NOTES.append(T.AUTO_RESTORE_FAILED.format(err=err))
        RESTORE_FILE.rename(RESTORE_FILE.with_name(f"restore_failed_{stamp()}.db"))
        return
    stats = restore_from(RESTORE_FILE)
    RESTORE_FILE.rename(RESTORE_FILE.with_name(f"restore_done_{stamp()}.db"))
    STARTUP_NOTES.append(T.AUTO_RESTORED.format(stats=format_stats_short(stats)))
    log.info("تم استرجاع القاعدة من restore.db")


def format_stats_short(s):
    return (
        f"👥 المستخدمين: {s['users']}\n"
        f"📚 الازرار: {s['nodes']}\n"
        f"📎 المحتويات: {s['contents']}\n"
        f"📝 المسودات: {s['notes']}\n"
        f"⭐ المفضلات: {s['favs']}"
    )


async def send_backup(bot, chat_id, title=T.BACKUP_TITLE):
    path = make_backup()
    caption = T.BACKUP_CAPTION.format(title=title, time=now_str(), **db_stats())
    with open(path, "rb") as f:
        await bot.send_document(chat_id, document=f, filename=path.name, caption=caption)


async def auto_backup_loop(app):
    while True:
        await asyncio.sleep(AUTO_BACKUP_HOURS * 3600)
        for admin_id in ADMIN_IDS:
            try:
                await send_backup(app.bot, admin_id, T.BACKUP_AUTO_TITLE)
            except Exception as e:
                log.warning("فشل ارسال النسخة التلقائية: %s", e)


# ══════════════════════════════════════════════════════════════
# 6) لوحات المفاتيح
# ══════════════════════════════════════════════════════════════
HOME_ROW = [Btn(L.HOME, callback_data="home:0")]


def main_keyboard(user_id):
    rows = [
        [Btn("📚 المواد (المحتوى)", callback_data="n:0")],
        [
            Btn("⭐ المفضلة", callback_data="favs:0"),
            Btn("📝 مسوداتي", callback_data="notes:0"),
        ],
        [Btn("🆕 اخر الاضافات", callback_data="latest:0")],
        [Btn("🛠 الدعم الفني والمطور", callback_data="n:-1")],
    ]
    if is_admin(user_id):
        rows.append([Btn("⚙️ لوحة المطور", callback_data="adm:0")])
    return Markup(rows)


def admin_keyboard(ctx):
    on = ctx.user_data.get("edit", False)
    return Markup(
        [
            [
                Btn(
                    f"✏️ وضع التعديل: {'شغال ✅' if on else 'مطفي ❌'}",
                    callback_data="adm_edit:0",
                )
            ],
            [
                Btn("💾 سحب نسخة احتياطية", callback_data="adm_backup:0"),
                Btn("♻️ استرجاع نسخة", callback_data="adm_restore:0"),
            ],
            [
                Btn("👋 رسالة الترحيب", callback_data="adm_welcome:0"),
                Btn("📊 الاحصائيات", callback_data="adm_stats:0"),
            ],
            HOME_ROW,
        ]
    )


def node_keyboard(node_id, user_id, admin_view):
    rows, row = [], []
    for child in get_children(node_id):
        row.append(Btn(child["title"], callback_data=f"n:{child['id']}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    # ازرار المستخدم (مفضلة + مسودات) على كل زر عادي
    if node_id > 0:
        rows.append(
            [
                Btn(
                    L.FAV_DEL if is_fav(user_id, node_id) else L.FAV_ADD,
                    callback_data=f"fav:{node_id}",
                )
            ]
        )
        note_row = [Btn("📝 اضافة مسودة", callback_data=f"newnote:{node_id}")]
        n = count_notes(user_id, node_id)
        if n:
            note_row.append(Btn(f"📂 مسوداتي هنا ({n})", callback_data=f"nnotes:{node_id}"))
        rows.append(note_row)

    # ازرار المطور
    if admin_view:
        top = []
        if node_id != SUPPORT:
            top.append(Btn("➕ زر جديد", callback_data=f"addnode:{node_id}"))
        top.append(Btn("📎 اضافة محتوى", callback_data=f"addc:{node_id}"))
        rows.append(top)
        if node_id > 0:
            rows.append(
                [
                    Btn("✏️ تغيير الاسم", callback_data=f"ren:{node_id}"),
                    Btn("🧹 مسح المحتوى", callback_data=f"clr:{node_id}"),
                ]
            )
            rows.append([Btn("🗑 حذف هذا الزر", callback_data=f"del:{node_id}")])
        elif node_id == SUPPORT:
            rows.append([Btn("🧹 مسح المحتوى", callback_data=f"clr:{node_id}")])

    # التنقل
    if node_id > 0:
        parent = get_node(node_id)["parent_id"]
        rows.append([Btn(L.BACK, callback_data=f"n:{parent}")] + HOME_ROW)
    else:
        rows.append(HOME_ROW)
    return Markup(rows)


# ══════════════════════════════════════════════════════════════
# 7) الاقسام (عرض الصفحات)
# ══════════════════════════════════════════════════════════════
def welcome_text(user):
    template = get_setting("welcome", DEFAULT_WELCOME)
    return template.replace("{name}", esc(user.first_name or ""))


async def show_home(ctx, user, chat_id, old_message=None, welcome=False):
    if welcome:
        try:
            await ctx.bot.send_message(
                chat_id,
                welcome_text(user),
                reply_markup=main_keyboard(user.id),
                parse_mode=HTML,
            )
            return
        except Exception as e:
            log.warning("فشل ارسال رسالة الترحيب المخصصة: %s", e)
    text = T.HOME
    if edit_mode(user.id, ctx):
        text += "\n\n" + T.DEV_ON
    await edit_or_send(ctx, chat_id, old_message, text, main_keyboard(user.id))


# ── المواد ──
async def send_content(bot, chat_id, c):
    ctype, file_id, text = c["ctype"], c["file_id"], c["text"]
    if ctype == "text":
        await bot.send_message(chat_id, text, parse_mode=HTML)
    else:
        sender = getattr(bot, f"send_{ctype}")
        await sender(chat_id, **{ctype: file_id}, caption=text, parse_mode=HTML)


async def show_node(ctx, user_id, chat_id, node_id, old_message=None):
    """يعرض القائمة، واذا الزر بيه محتوى يرسله اول."""
    node = get_node(node_id) if node_id > 0 else None
    if node_id > 0 and not node:
        await edit_or_send(ctx, chat_id, old_message, T.NODE_GONE, Markup([HOME_ROW]))
        return

    special = {ROOT: "📚 المواد (المحتوى)", SUPPORT: "🛠 الدعم الفني والمطور"}
    admin_view = edit_mode(user_id, ctx)
    title = node["title"] if node else special[node_id]
    contents = get_contents(node_id)
    children = get_children(node_id)

    if not contents and not children and not admin_view:
        title += "\n\n" + T.NODE_EMPTY
    if admin_view:
        title += "\n\n" + T.NODE_DEV_INFO.format(n=len(contents))

    keyboard = node_keyboard(node_id, user_id, admin_view)

    if contents:
        if old_message:
            try:
                await old_message.delete()
            except Exception:
                pass
        for c in contents:
            await send_content(ctx.bot, chat_id, c)
        await ctx.bot.send_message(chat_id, title, reply_markup=keyboard)
    else:
        await edit_or_send(ctx, chat_id, old_message, title, keyboard)


# ── المفضلة ──
async def show_favs(ctx, user_id, chat_id, old_message=None):
    rows = db.execute(
        "SELECT n.id, n.title FROM favs f JOIN nodes n ON n.id = f.node_id "
        "WHERE f.user_id=? ORDER BY f.rowid DESC",
        (user_id,),
    ).fetchall()
    kb = [[Btn(f"⭐ {r['title']}", callback_data=f"n:{r['id']}")] for r in rows]
    kb.append(HOME_ROW)
    await edit_or_send(
        ctx, chat_id, old_message, T.FAVS_HEAD if rows else T.FAVS_EMPTY, Markup(kb)
    )


# ── اخر الاضافات ──
async def show_latest(ctx, user_id, chat_id, old_message=None):
    rows = db.execute(
        "SELECT id, parent_id, title FROM nodes ORDER BY id DESC LIMIT ?",
        (LATEST_LIMIT,),
    ).fetchall()
    kb = []
    for r in rows:
        label = r["title"]
        parent = get_node(r["parent_id"]) if r["parent_id"] > 0 else None
        if parent:
            label = f"{parent['title']} › {label}"
        kb.append([Btn(f"🆕 {label}", callback_data=f"n:{r['id']}")])
    kb.append(HOME_ROW)
    await edit_or_send(
        ctx, chat_id, old_message, T.LATEST_HEAD if rows else T.LATEST_EMPTY, Markup(kb)
    )


# ── المسودات ──
def note_label(n, show_tag):
    preview = n["text"].strip().splitlines()[0][:25]
    if show_tag and n["node_id"] > 0:
        node = get_node(n["node_id"])
        tag = node["title"][:18] if node else "زر محذوف"
        return f"📝 [{tag}] {preview}"
    return f"📝 {preview}"


async def show_notes(ctx, user_id, chat_id, old_message=None, node_id=None):
    """node_id=None يعرض كل المسودات، وغير هيج يعرض مسودات زر معين."""
    node = get_node(node_id) if node_id else None
    if not node:
        node_id = None
    notes = user_notes(user_id, node_id)

    head = T.NOTES_NODE_HEAD.format(title=node["title"]) if node else T.NOTES_HEAD
    text = head + "\n\n" + (T.NOTES_PICK if notes else T.NOTES_EMPTY)

    kb = [
        [Btn(note_label(n, show_tag=node is None), callback_data=f"note:{n['id']}")]
        for n in notes
    ]
    if node:
        kb.append([Btn("➕ مسودة جديدة لهذا الزر", callback_data=f"newnote:{node_id}")])
        kb.append([Btn("🔙 رجوع للزر", callback_data=f"n:{node_id}")] + HOME_ROW)
    else:
        kb.append([Btn("➕ مسودة جديدة", callback_data="newnote:0")])
        kb.append(HOME_ROW)
    await edit_or_send(ctx, chat_id, old_message, text, Markup(kb))


async def show_note(ctx, user_id, chat_id, note_id, old_message=None):
    n = get_note(note_id, user_id)
    if not n:
        await show_notes(ctx, user_id, chat_id, old_message)
        return
    node = get_node(n["node_id"]) if n["node_id"] > 0 else None
    if node:
        link = T.NOTE_LINKED.format(title=node["title"])
    elif n["node_id"] > 0:
        link = T.NOTE_LINKED_GONE
    else:
        link = T.NOTE_GENERAL
    text = T.NOTE_VIEW.format(link=link, date=n["created_at"] or "—", body=n["text"])

    kb = [
        [
            Btn("✏️ تعديل", callback_data=f"editnote:{note_id}"),
            Btn("🗑 حذف", callback_data=f"delnote:{note_id}"),
        ]
    ]
    if node:
        kb.append([Btn("🔗 فتح الزر", callback_data=f"n:{node['id']}")])
    kb.append([Btn(L.BACK, callback_data="notes:0")] + HOME_ROW)
    await edit_or_send(ctx, chat_id, old_message, text, Markup(kb))


# ── لوحة المطور ──
async def show_admin_panel(ctx, chat_id, old_message=None):
    await edit_or_send(
        ctx, chat_id, old_message, T.ADMIN_PANEL, admin_keyboard(ctx)
    )


async def start_restore_prompt(ctx, chat_id, old_message=None):
    ctx.user_data["state"] = ("restore", 0)
    cancel = Markup([[Btn(L.CANCEL, callback_data="adm:0")]])
    await edit_or_send(ctx, chat_id, old_message, T.RESTORE_PROMPT, cancel)


# ══════════════════════════════════════════════════════════════
# 8) الاوامر والازرار والرسائل
# ══════════════════════════════════════════════════════════════
async def track_user(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """يسجل كل مستخدم، ويبلغ المطور اذا هذا اول دخول له."""
    user = update.effective_user
    if not user or user.is_bot:
        return
    try:
        is_new = upsert_user(user)
        if is_new and (NOTIFY_ABOUT_ADMINS or not is_admin(user.id)):
            name = " ".join(filter(None, [user.first_name, user.last_name])) or "بدون اسم"
            text = T.NEW_USER.format(
                name=f'<a href="tg://user?id={user.id}">{esc(name)}</a>',
                username=f"@{esc(user.username)}" if user.username else "لا يوجد",
                uid=user.id,
                lang=esc(user.language_code or "؟"),
                time=now_str(),
                total=db_stats()["users"],
            )
            await notify_admins(ctx.bot, text, HTML)
    except Exception:
        log.exception("فشل تسجيل المستخدم")


async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("state", None)
    await show_home(
        ctx, update.effective_user, update.effective_chat.id, welcome=True
    )


async def cmd_admin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if is_admin(update.effective_user.id):
        ctx.user_data.pop("state", None)
        await show_admin_panel(ctx, update.effective_chat.id)


async def cmd_backup(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if is_admin(update.effective_user.id):
        await send_backup(ctx.bot, update.effective_chat.id)


async def cmd_restore(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if is_admin(update.effective_user.id):
        await start_restore_prompt(ctx, update.effective_chat.id)


# ── الازرار ──
KEEP_STATE = {"addnode", "ren", "addc", "newnote", "editnote", "adm_restore", "adm_welcome"}


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    action, _, raw = q.data.partition(":")
    val = int(raw)
    user = q.from_user
    chat_id, msg = q.message.chat_id, q.message

    # المفضلة (تبديل بنفس الرسالة)
    if action == "fav":
        await toggle_fav(q, ctx, user.id, val)
        return

    await q.answer()
    if action not in KEEP_STATE:
        ctx.user_data.pop("state", None)

    if await public_actions(ctx, user, chat_id, msg, action, val):
        return
    if is_admin(user.id):
        await admin_actions(ctx, user, chat_id, msg, action, val)


async def toggle_fav(q, ctx, uid, node_id):
    if not get_node(node_id):
        await q.answer(T.NODE_GONE_ALERT, show_alert=True)
        return
    if is_fav(uid, node_id):
        db.execute("DELETE FROM favs WHERE user_id=? AND node_id=?", (uid, node_id))
        note = T.FAV_REMOVED
    else:
        db.execute("INSERT INTO favs (user_id, node_id) VALUES (?, ?)", (uid, node_id))
        note = T.FAV_ADDED
    db.commit()
    await q.answer(note)
    try:
        await q.message.edit_reply_markup(
            reply_markup=node_keyboard(node_id, uid, edit_mode(uid, ctx))
        )
    except Exception:
        pass


async def public_actions(ctx, user, chat_id, msg, action, val):
    """اجراءات متاحة للكل. ترجع True اذا تعرّفت على الاجراء."""
    uid = user.id

    if action == "home":
        await show_home(ctx, user, chat_id, msg)
    elif action == "n":
        await show_node(ctx, uid, chat_id, val, old_message=msg)
    elif action == "favs":
        await show_favs(ctx, uid, chat_id, msg)
    elif action == "latest":
        await show_latest(ctx, uid, chat_id, msg)
    elif action == "notes":
        await show_notes(ctx, uid, chat_id, msg)
    elif action == "nnotes":
        await show_notes(ctx, uid, chat_id, msg, node_id=val)
    elif action == "note":
        await show_note(ctx, uid, chat_id, val, msg)

    elif action == "newnote":
        node = get_node(val) if val > 0 else None
        node_id = val if node else 0
        ctx.user_data["state"] = ("note_new", node_id)
        if node:
            text = T.NOTE_PROMPT_NODE.format(title=node["title"])
            cancel_cb = f"n:{node_id}"
        else:
            text, cancel_cb = T.NOTE_PROMPT, "notes:0"
        await edit_or_send(
            ctx, chat_id, msg, text, Markup([[Btn(L.CANCEL, callback_data=cancel_cb)]])
        )

    elif action == "editnote":
        if get_note(val, uid):
            ctx.user_data["state"] = ("note_edit", val)
            cancel = Markup([[Btn(L.CANCEL, callback_data=f"note:{val}")]])
            await edit_or_send(ctx, chat_id, msg, T.NOTE_EDIT_PROMPT, cancel)

    elif action == "delnote":
        kb = Markup(
            [
                [
                    Btn(L.YES_DELETE, callback_data=f"delnoteok:{val}"),
                    Btn(L.NO, callback_data=f"note:{val}"),
                ]
            ]
        )
        await edit_or_send(ctx, chat_id, msg, T.NOTE_DELETE_ASK, kb)

    elif action == "delnoteok":
        db.execute("DELETE FROM notes WHERE id=? AND user_id=?", (val, uid))
        db.commit()
        await show_notes(ctx, uid, chat_id, msg)

    else:
        return False
    return True


async def admin_actions(ctx, user, chat_id, msg, action, val):
    """اجراءات المطور فقط."""
    uid = user.id
    cancel = Markup([[Btn(L.CANCEL, callback_data=f"n:{val}")]])

    # ── ادارة الازرار والمحتوى ──
    if action == "addnode":
        ctx.user_data["state"] = ("add_node", val)
        await edit_or_send(ctx, chat_id, msg, T.ASK_NODE_NAME, cancel)

    elif action == "ren":
        ctx.user_data["state"] = ("rename", val)
        await edit_or_send(ctx, chat_id, msg, T.ASK_NEW_NAME, cancel)

    elif action == "addc":
        ctx.user_data["state"] = ("add_content", val)
        done = Markup([[Btn(L.DONE, callback_data=f"n:{val}")]])
        await edit_or_send(ctx, chat_id, msg, T.ASK_CONTENT, done)

    elif action == "clr":
        db.execute("DELETE FROM contents WHERE node_id=?", (val,))
        db.commit()
        await show_node(ctx, uid, chat_id, val, old_message=msg)

    elif action == "del":
        confirm = Markup(
            [
                [
                    Btn(L.YES_DELETE, callback_data=f"delok:{val}"),
                    Btn(L.NO, callback_data=f"n:{val}"),
                ]
            ]
        )
        await edit_or_send(ctx, chat_id, msg, T.DELETE_NODE_ASK, confirm)

    elif action == "delok":
        node = get_node(val)
        parent = node["parent_id"] if node else 0
        delete_node_recursive(val)
        await show_node(ctx, uid, chat_id, parent, old_message=msg)

    # ── لوحة المطور ──
    elif action == "adm":
        await show_admin_panel(ctx, chat_id, msg)

    elif action == "adm_edit":
        ctx.user_data["edit"] = not ctx.user_data.get("edit", False)
        await show_admin_panel(ctx, chat_id, msg)

    elif action == "adm_backup":
        await send_backup(ctx.bot, chat_id)

    elif action == "adm_restore":
        await start_restore_prompt(ctx, chat_id, msg)

    elif action == "adm_stats":
        back = Markup([[Btn(L.BACK, callback_data="adm:0")]])
        await edit_or_send(ctx, chat_id, msg, T.STATS.format(**db_stats()), back)

    elif action == "adm_welcome":
        ctx.user_data["state"] = ("set_welcome", 0)
        kb = Markup(
            [
                [Btn("↩️ الرجوع للافتراضية", callback_data="adm_welcome_reset:0")],
                [Btn(L.CANCEL, callback_data="adm:0")],
            ]
        )
        await edit_or_send(ctx, chat_id, msg, T.WELCOME_PROMPT, kb)
        await ctx.bot.send_message(chat_id, welcome_text(user), parse_mode=HTML)

    elif action == "adm_welcome_reset":
        del_setting("welcome")
        await ctx.bot.send_message(chat_id, T.WELCOME_RESET)
        await show_admin_panel(ctx, chat_id, msg)


# ── الرسائل ──
def extract_content(m):
    if m.animation:
        return "animation", m.animation.file_id, m.caption_html
    if m.photo:
        return "photo", m.photo[-1].file_id, m.caption_html
    if m.video:
        return "video", m.video.file_id, m.caption_html
    if m.document:
        return "document", m.document.file_id, m.caption_html
    if m.audio:
        return "audio", m.audio.file_id, m.caption_html
    if m.voice:
        return "voice", m.voice.file_id, m.caption_html
    if m.text:
        return "text", None, m.text_html
    return None


USER_STATES = {"note_new", "note_edit"}  # حالات مسموحة لكل المستخدمين


async def on_message(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid = user.id
    state = ctx.user_data.get("state")
    if not state:
        return

    kind, ref = state
    if kind not in USER_STATES and not is_admin(uid):
        return

    m = update.message
    chat_id = update.effective_chat.id

    # ── المسودات (كل مستخدم) ──
    if kind == "note_new":
        if not m.text:
            await m.reply_text(T.TEXT_ONLY)
            return
        db.execute(
            "INSERT INTO notes (user_id, text, node_id, created_at) VALUES (?,?,?,?)",
            (uid, m.text[:3500], ref, now_str()),
        )
        db.commit()
        ctx.user_data.pop("state", None)
        await m.reply_text(T.NOTE_SAVED)
        await show_notes(ctx, uid, chat_id, node_id=ref if ref > 0 else None)

    elif kind == "note_edit":
        if not m.text:
            await m.reply_text(T.TEXT_ONLY)
            return
        db.execute(
            "UPDATE notes SET text=? WHERE id=? AND user_id=?",
            (m.text[:3500], ref, uid),
        )
        db.commit()
        ctx.user_data.pop("state", None)
        await m.reply_text(T.NOTE_EDITED)
        await show_note(ctx, uid, chat_id, ref)

    # ── المطور: الازرار والمحتوى ──
    elif kind == "add_node":
        if not m.text:
            await m.reply_text(T.ASK_NAME_AS_TEXT)
            return
        db.execute("INSERT INTO nodes (parent_id, title) VALUES (?, ?)", (ref, m.text))
        db.commit()
        ctx.user_data.pop("state", None)
        await m.reply_text(T.NODE_ADDED)
        await show_node(ctx, uid, chat_id, ref)

    elif kind == "rename":
        if not m.text:
            await m.reply_text(T.ASK_NAME_AS_TEXT)
            return
        db.execute("UPDATE nodes SET title=? WHERE id=?", (m.text, ref))
        db.commit()
        ctx.user_data.pop("state", None)
        await m.reply_text(T.NODE_RENAMED)
        await show_node(ctx, uid, chat_id, ref)

    elif kind == "add_content":
        data = extract_content(m)
        if not data:
            await m.reply_text(T.CONTENT_UNSUPPORTED)
            return
        db.execute(
            "INSERT INTO contents (node_id, ctype, file_id, text) VALUES (?,?,?,?)",
            (ref, *data),
        )
        db.commit()
        done = Markup([[Btn(L.DONE, callback_data=f"n:{ref}")]])
        await m.reply_text(
            T.CONTENT_ADDED.format(n=len(get_contents(ref))), reply_markup=done
        )

    # ── المطور: رسالة الترحيب ──
    elif kind == "set_welcome":
        if not m.text:
            await m.reply_text(T.TEXT_ONLY)
            return
        set_setting("welcome", m.text_html)
        ctx.user_data.pop("state", None)
        await m.reply_text(T.WELCOME_SAVED)
        await ctx.bot.send_message(chat_id, welcome_text(user), parse_mode=HTML)
        await show_admin_panel(ctx, chat_id)

    # ── المطور: استرجاع نسخة ──
    elif kind == "restore":
        await handle_restore_upload(ctx, m, chat_id)


async def handle_restore_upload(ctx, m, chat_id):
    doc = m.document
    name = (doc.file_name or "").lower() if doc else ""
    if not doc or not name.endswith((".db", ".sqlite", ".sqlite3")):
        await m.reply_text(T.RESTORE_BAD_FILE)
        return
    if doc.file_size and doc.file_size > MAX_RESTORE_MB * 1024 * 1024:
        await m.reply_text(T.RESTORE_TOO_BIG.format(mb=MAX_RESTORE_MB))
        return

    await m.reply_text(T.RESTORE_WORKING)
    BACKUP_DIR.mkdir(exist_ok=True)
    tmp = BACKUP_DIR / "_incoming.db"
    try:
        tg_file = await doc.get_file()
        await tg_file.download_to_drive(tmp)
        ok, err = validate_backup(tmp)
        if not ok:
            await m.reply_text(T.RESTORE_INVALID.format(err=err))
            return
        stats = restore_from(tmp)
    finally:
        tmp.unlink(missing_ok=True)

    ctx.user_data.pop("state", None)
    await m.reply_text(T.RESTORE_DONE.format(**stats))
    await show_admin_panel(ctx, chat_id)


# ══════════════════════════════════════════════════════════════
# 9) التشغيل
# ══════════════════════════════════════════════════════════════
async def on_error(update, ctx: ContextTypes.DEFAULT_TYPE):
    log.error("خطأ اثناء المعالجة", exc_info=ctx.error)


async def post_init(app):
    """يشتغل مرة وحدة عند تشغيل البوت."""
    stats = db_stats()
    notes = list(STARTUP_NOTES)
    if stats["nodes"] == 0 and stats["users"] == 0:
        notes.append(T.EMPTY_DB_WARNING)

    started = T.STARTED.format(time=now_str(), stats=format_stats_short(stats))
    await notify_admins(app.bot, "\n\n".join([started] + notes))

    if SEND_BACKUP_ON_START:
        for admin_id in ADMIN_IDS:
            try:
                await send_backup(app.bot, admin_id)
            except Exception as e:
                log.warning("فشل ارسال نسخة التشغيل: %s", e)

    if AUTO_BACKUP_HOURS > 0:
        app.create_task(auto_backup_loop(app))


def main():
    auto_restore_on_start()

    app = (
        ApplicationBuilder()
        .token(BOT_TOKEN)
        .connect_timeout(30)
        .read_timeout(30)
        .write_timeout(30)
        .pool_timeout(30)
        .post_init(post_init)
        .build()
    )
    app.add_handler(TypeHandler(Update, track_user), group=-1)
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("backup", cmd_backup))
    app.add_handler(CommandHandler("restore", cmd_restore))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(~filters.COMMAND, on_message))
    app.add_error_handler(on_error)

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
