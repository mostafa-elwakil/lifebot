"""Bilingual UI strings for Rakez (English source → Arabic).

The English text is the key: everything the app builds stays readable and
`t("...")` simply returns the Arabic version when Arabic is active. Unknown
strings fall through unchanged, so a missing translation never breaks the UI.

Only the GUI imports Qt; the CLI can use :func:`t` without Qt installed.
"""
from __future__ import annotations

LANGUAGES = {"English": "en", "العربية": "ar"}
DEFAULT_LANGUAGE = "en"

_state = {"lang": DEFAULT_LANGUAGE}


def set_language(code: str) -> str:
    """Switch the active language ('en' or 'ar'). Returns the applied code."""
    _state["lang"] = code if code in ("en", "ar") else DEFAULT_LANGUAGE
    return _state["lang"]


def get_language() -> str:
    return _state["lang"]


def is_arabic() -> bool:
    return _state["lang"] == "ar"


def t(text):
    """Translate one UI string. Non-strings and unknown text pass through."""
    if not isinstance(text, str) or _state["lang"] != "ar":
        return text
    return AR.get(text, text)


def tf(template: str, **kwargs):
    """Translate a template that contains ``{placeholders}``, then format it."""
    text = t(template)
    try:
        return text.format(**kwargs)
    except (KeyError, IndexError, ValueError):
        return text


def detect_language() -> str:
    """Best-effort first-run language: Arabic system locale → Arabic."""
    try:
        import locale
        loc = (locale.getlocale()[0] or "").lower()
        if loc.startswith("ar"):
            return "ar"
    except Exception:
        pass
    try:
        import os
        if (os.environ.get("LANG") or "").lower().startswith("ar"):
            return "ar"
    except Exception:
        pass
    return DEFAULT_LANGUAGE


def _translate_prop(widget, getter, setter, role: str) -> None:
    """Remember the English source once, then always render from it.

    Each role (window title, tooltip, text, placeholder) keeps its own memo so
    the same widget can carry several translated strings.
    """
    src_key = f"i18nSrc:{role}"
    last_key = f"i18nLast:{role}"
    try:
        src = widget.property(src_key)
        current = getter()
        if src is not None:
            # the app replaced the text itself (new task title, timer, ...):
            # forget the memo instead of overwriting the new value
            last = widget.property(last_key)
            if current not in (last, src):
                widget.setProperty(src_key, None)
                widget.setProperty(last_key, None)
                src = None
        if src is None:
            if not isinstance(current, str) or current not in AR:
                return
            widget.setProperty(src_key, current)
            src = current
        target = t(src)
        if current != target:
            setter(target)
        widget.setProperty(last_key, target)
    except Exception:
        pass


def translate_tree(root) -> None:
    """Translate every static label/button/tooltip under ``root``.

    Idempotent and reversible: the English original is cached on each widget,
    so switching back to English restores it. Combo boxes are skipped on
    purpose — their text keys map to stored values (theme, design, category).
    """
    if root is None:
        return
    try:
        from PyQt6.QtWidgets import (QAbstractButton, QGroupBox, QLabel,
                                     QLineEdit, QTabWidget, QTextEdit, QWidget)
    except Exception:
        return

    widgets = [root]
    try:
        widgets += root.findChildren(QWidget)
    except Exception:
        return

    for w in widgets:
        _translate_prop(w, w.windowTitle, w.setWindowTitle, "title")
        _translate_prop(w, w.toolTip, w.setToolTip, "tip")
        if isinstance(w, QLabel):
            _translate_prop(w, w.text, w.setText, "text")
        elif isinstance(w, QAbstractButton):
            _translate_prop(w, w.text, w.setText, "text")
        elif isinstance(w, (QLineEdit, QTextEdit)):
            _translate_prop(w, w.placeholderText, w.setPlaceholderText, "text")
        elif isinstance(w, QGroupBox):
            _translate_prop(w, w.title, w.setTitle, "text")
        if isinstance(w, QTabWidget):
            try:
                sources = getattr(w, "_i18n_tabs", None)
                if sources is None:
                    sources = [w.tabText(i) for i in range(w.count())]
                    w._i18n_tabs = sources
                for i, src in enumerate(sources):
                    if i < w.count():
                        target = t(src)
                        if w.tabText(i) != target:
                            w.setTabText(i, target)
            except Exception:
                pass



# ---------------------------------------------------------------------------
# Arabic dictionary (keys are the exact English strings used in the UI)
# ---------------------------------------------------------------------------
AR = {
    # ---- floating widget ----
    "Select a Task": "اختر مهمة",
    "Deep Work": "عمل عميق",
    "Drag to resize": "اسحب لتغيير الحجم",
    "Task title... (Enter to add)": "عنوان المهمة... (Enter للإضافة)",
    "Add": "إضافة",
    "Close": "إغلاق",
    "Click to switch task": "اضغط لتبديل المهمة",
    "Start/Pause": "تشغيل/إيقاف",
    "Open dashboard": "فتح اللوحة",
    "Quick add task": "إضافة سريعة",
    "Start short break": "بدء بريك قصير",
    "Reset timer": "إعادة ضبط المؤقت",
    "Quit Rakez completely": "إغلاق ركّز نهائيًا",
    "Mark current task as done": "إنهاء المهمة الحالية",
    "🎯 FOCUS": "🎯 تركيز",
    "☕ SHORT BREAK": "☕ بريك قصير",
    "🌴 LONG BREAK": "🌴 بريك طويل",
    "DONE!": "انتهى!",
    "{n_done}/{total} done": "{n_done}/{total} منجز",
    "no tasks yet": "لا مهام بعد",
    "PHASE: {cat}": "المرحلة: {cat}",
    "(no open tasks)": "(لا مهام مفتوحة)",
    "No task selected — pick one first.": "لم تختر مهمة — اختر واحدة أولًا.",
    "⚠ Could not complete '{name}'.": "⚠ تعذّر إنجاز '{name}'.",
    "✓ '{name}' completed!": "✓ تم إنجاز '{name}'!",
    "short": "قصير",
    "long": "طويل",
    "Yes": "نعم",
    "No": "لا",

    # ---- dashboard chrome ----
    "Rakez ركّز - AI Coach & Pomodoro": "ركّز - مدرب ذكي وبومودورو",
    "🤖 Rakez ركّز Productivity System": "🤖 ركّز — نظام الإنتاجية",
    "📌 Show/Hide Floating": "📌 إظهار/إخفاء الودجت",
    "🟢 Gemini AI": "🟢 Gemini متصل",
    "🟡 Offline coach (set GEMINI_API_KEY)": "🟡 مدرب محلي (أضف GEMINI_API_KEY)",
    "🟡 Offline coach": "🟡 مدرب محلي",
    "⏱️ Pomodoro": "⏱️ بومودورو",
    "📋 Tasks": "📋 المهام",
    "🧠 Hermes AI Coach": "🧠 مدرب Hermes",
    "📊 Analytics": "📊 التحليلات",
    "⚙️ Settings": "⚙️ الإعدادات",

    # ---- pomodoro tab ----
    "Select a Task for this Focus Session:": "اختر مهمة لجلسة التركيز:",
    "Focus (min):": "تركيز (دقيقة):",
    "Break (min):": "بريك (دقيقة):",
    "Cycles completed: 0 (long break every 4)":
        "الدورات المكتملة: 0 (بريك طويل كل 4)",
    "Cycles completed: {n} (long break every 4)":
        "الدورات المكتملة: {n} (بريك طويل كل 4)",
    "📅 Log finished focus to Google Calendar":
        "📅 تسجيل جلسات التركيز في Google Calendar",
    "Creates a calendar event when a focus session completes":
        "ينشئ حدثًا في التقويم عند انتهاء جلسة تركيز",
    "🚀 Send Task to Floating Widget & Start": "🚀 أرسل المهمة للودجت وابدأ",

    # ---- tasks tab ----
    "Show:": "عرض:",
    "completed": "المنجزة",
    "📁 New Project": "📁 مشروع جديد",
    "Create a project, then add tasks to it": "أنشئ مشروعًا ثم أضف المهام إليه",
    "🗑 Delete Project": "🗑 حذف مشروع",
    "Deletes the selected project header (tasks become unassigned)":
        "يحذف المشروع المحدد (تبقى مهامه غير مصنّفة)",
    "📁 Move to Project": "📁 نقل إلى مشروع",
    "Assign the selected task to a project": "نقل المهمة المحددة إلى مشروع",
    "New task title... (Enter to add)": "عنوان مهمة جديد... (Enter للإضافة)",
    "low": "منخفضة",
    "medium": "متوسطة",
    "high": "عالية",
    "➕ Add": "➕ إضافة",
    "✓ Toggle Done (double-click)": "✓ إنجاز/إلغاء (نقر مزدوج)",
    "🗑 Delete": "🗑 حذف",
    "🧹 Clear completed": "🧹 حذف المنجزة",
    "⬆ Sync all to Joplin All-Tasks": "⬆ مزامنة الكل إلى Joplin",
    "Push every open task to the Joplin notebook (skips existing)":
        "يرسل كل مهمة مفتوحة إلى دفتر Joplin (يتجاهل الموجود)",
    "⬇ Pull from Joplin": "⬇ سحب من Joplin",
    "Import todos created in Joplin into Rakez (skips existing)":
        "يستورد مهام Joplin إلى ركّز (يتجاهل الموجود)",
    "📤 Selected → Google Tasks": "📤 إرسال المحددة إلى Google Tasks",
    "Push the selected task to Google Tasks": "يرسل المهمة المحددة إلى Google Tasks",
    "📥 Google Tasks → Rakez": "📥 استيراد من Google Tasks",
    "Import open Google Tasks (skips existing)":
        "يستورد مهام Google المفتوحة (يتجاهل الموجود)",

    # ---- coach tab ----
    "🌅 Morning Plan": "🌅 خطة الصباح",
    "🛡️ Resolve Snag / Excuse": "🛡️ حل عائق/عذر",
    "📊 Daily Review": "📊 مراجعة اليوم",
    "Hermes coach output will appear here...": "سيظهر ردّ المدرب هنا...",
    "Hermes is thinking... ⏳": "Hermes يفكّر... ⏳",
    "Resolve Snag": "حل عائق",
    "What obstacle or excuse are you facing?": "ما العائق أو العذر الذي تواجهه؟",
    "🔄 Refresh": "🔄 تحديث",

    # ---- settings tab ----
    "🌐 Language:": "🌐 اللغة:",
    "English": "الإنجليزية",
    "🎨 Theme:": "🎨 المظهر:",
    "Applies to the dashboard and the floating widget.":
        "يُطبَّق على اللوحة والودجت العائم.",
    "📐 Floating widget size:": "📐 حجم الودجت العائم:",
    "Width:": "العرض:",
    "Height:": "الارتفاع:",
    "Apply size": "تطبيق الحجم",
    "🎨 Accent color:": "🎨 لون التمييز:",
    "🖌️ Widget design & background:": "🖌️ تصميم الودجت والخلفية:",
    "Design:": "التصميم:",
    "Background:": "الخلفية:",
    "Style:": "النمط:",
    "Color:": "اللون:",
    "Style sets the shape; color sets the background.":
        "النمط يحدد الشكل، واللون يحدد الخلفية.",
    "🔆 Widget transparency:": "🔆 شفافية الودجت:",
    "Opacity:": "الشفافية:",
    "🔔 Notification sound:": "🔔 صوت التنبيه:",
    "🔊 Test": "🔊 تجربة",
    "Preview the selected sound": "سماع الصوت المحدد",
    "🔑 API keys (saved locally, applied instantly):":
        "🔑 مفاتيح API (تُحفظ محليًا وتُطبَّق فورًا):",
    "GEMINI_API_KEY (empty = offline coach)": "GEMINI_API_KEY (فارغ = مدرب محلي)",
    "JOPLIN_TOKEN (Joplin → Web Clipper)": "JOPLIN_TOKEN (من Joplin → Web Clipper)",
    "Base:": "العنوان:",
    "Folder:": "المجلد:",
    "Tags:": "الوسوم:",
    "📅 Google Calendar + Tasks (OAuth client from Google Cloud Console):":
        "📅 Google Calendar + Tasks (عميل OAuth من Google Cloud Console):",
    "Client ID:": "معرّف العميل:",
    "Secret:": "السر:",
    "🔓 Authorize": "🔓 تفويض",
    "Open browser once to grant access": "افتح المتصفح مرة واحدة لمنح الوصول",
    "🔌 Test connection": "🔌 اختبار الاتصال",
    "Real API check: Google Tasks list + Calendar events access":
        "فحص حقيقي: قراءة مهام Tasks وأحداث التقويم",
    "⬆️ Updates:": "⬆️ التحديثات:",
    "🔄 Check for updates": "🔄 التحقق من التحديثات",
    "Compare this version against the latest GitHub release":
        "مقارنة النسخة بأحدث إصدار على GitHub",
    "⬇️ Download & Install update": "⬇️ تنزيل وتثبيت التحديث",
    "Download the new installer and install it automatically":
        "ينزّل المثبّت الجديد ويثبّته تلقائيًا",
    "Current version: {v}": "النسخة الحالية: {v}",
    "💾 Save settings": "💾 حفظ الإعدادات",
    "Theme, sound and widget changes save instantly. Save stores keys and service fields.":
        "تُحفظ تغييرات المظهر والصوت والودجت فورًا. زر الحفظ يحفظ "
        "المفاتيح وحقول الخدمات.",
    "Theme, sound and widget apply live. Keys and service fields need Save.":
        "المظهر والصوت والودجت تُطبَّق فورًا. المفاتيح وحقول الخدمات تحتاج الحفظ.",
    "✓ saved to settings.json": "✓ تم الحفظ في settings.json",
    "⚠ save failed": "⚠ فشل الحفظ",

    # ---- settings: sidebar sections ----
    "Settings": "الإعدادات",
    "⚙️ General": "⚙️ عام",
    "🎨 Appearance": "🎨 المظهر",
    "🔳 Floating widget": "🔳 الودجت العائم",
    "🔗 Integrations": "🔗 التكاملات",
    "🌐 API": "🌐 API",
    "🌐 API keys": "🌐 مفاتيح API",
    "⬆️ Updates": "⬆️ التحديثات",
    "Language and notification sound for the whole app.":
        "اللغة وصوت التنبيه لكل البرنامج.",
    "The interface and the floating widget switch instantly.":
        "تتغيّر الواجهة والودجت العائم فورًا.",
    "Dashboard theme and the highlight color used across Rakez.":
        "مظهر اللوحة ولون التمييز المستخدم في كل ركّز.",
    "Shape, size, and transparency of the always-on-top timer. Changes preview immediately.":
        "شكل وحجم وشفافية المؤقت الدائم فوق النوافذ. التغييرات تُعرض فورًا.",
    "Shape, size and transparency of the always-on-top timer. Changes preview and save immediately.":
        "شكل وحجم وشفافية المؤقت الدائم فوق النوافذ. التغييرات تُعرض وتُحفظ فورًا.",
    "Connect Rakez to the services you already use. Tokens and client credentials live under API.":
        "اربط ركّز بالخدمات التي تستخدمها. التوكنات وبيانات العميل في قسم API.",
    "Connect the services you use — all optional.\n"
    "1. Save credentials under API.   2. Connect below.   3. Sync.":
        "اربط الخدمات التي تستخدمها — كلها اختيارية.\n"
        "1. احفظ بيانات الاعتماد في قسم API.   2. اربط من الأسفل.   3. زامن.",
    "🔑 Edit API keys": "🔑 تعديل مفاتيح API",
    "🔑 Open API key settings": "🔑 فتح إعدادات مفاتيح API",
    "Jump to the API section to paste tokens and keys":
        "الانتقال إلى قسم API للصق التوكنات والمفاتيح",
    "🗒️ Joplin": "🗒️ Joplin",
    "Base URL and notebook used when syncing tasks.":
        "عنوان الخادم والدفتر المستخدمان عند مزامنة المهام.",
    "📅 Google Calendar + Tasks": "📅 تقويم ومهام Google",
    "Save the OAuth client ID and secret under API first, then authorize once here.":
        "احفظ معرّف وسر عميل OAuth في قسم API أولًا ثم فوّض مرة واحدة هنا.",
    "Save the OAuth client ID and secret under API first, then authorize "
    "once here.\nNew tasks are pushed to Google Tasks automatically.":
        "احفظ معرّف وسر عميل OAuth في قسم API أولًا ثم فوّض مرة واحدة هنا.\n"
        "تُرسل المهام الجديدة إلى Google Tasks تلقائيًا.",
    "✈️ Telegram": "✈️ تلجرام",
    "The bot token is stored under API. Any message you send to the bot becomes a task.":
        "توكن البوت محفوظ في قسم API. أي رسالة ترسلها للبوت تُضاف كمهمة.",
    "Rakez checks GitHub releases and can install a new version for you.":
        "يتحقق ركّز من إصدارات GitHub ويمكنه تثبيت نسخة جديدة لك.",

    # ---- settings: API section ----
    "API keys": "مفاتيح API",
    "Stored locally in settings.json. Press Save settings to apply them.":
        "تُحفظ محليًا في settings.json. اضغط حفظ الإعدادات لتطبيقها.",
    "🤖 Gemini API key": "🤖 مفتاح Gemini API",
    "🗒️ Joplin token": "🗒️ توكن Joplin",
    "📅 Google OAuth client": "📅 عميل Google OAuth",
    "✈️ Telegram bot token": "✈️ توكن بوت تلجرام",
    "Local HTTP API": "خادم HTTP المحلي",
    "Local HTTP API (advanced)": "خادم HTTP المحلي (متقدم)",
    "A small server on this computer lets other apps read and add your tasks. It listens on 127.0.0.1 only, so nothing is exposed to the network.":
        "خادم صغير على هذا الجهاز يتيح لبرامج أخرى قراءة وإضافة مهامك. "
        "يستمع على 127.0.0.1 فقط، فلا شيء مكشوف للشبكة.",
    "Port:": "المنفذ:",
    "API token (optional)": "توكن API (اختياري)",
    "Leave empty for open local access": "اتركه فارغًا لوصول محلي مفتوح",
    "If a token is set, clients must send: Authorization: Bearer <token>":
        "إذا حُدد توكن، يجب أن يرسل العميل: Authorization: Bearer <token>",
    "▶ Start": "▶ تشغيل",
    "⏹ Stop": "⏹ إيقاف",
    "Start the local HTTP server": "تشغيل خادم HTTP المحلي",
    "Stop the local HTTP server": "إيقاف خادم HTTP المحلي",
    "🧪 Test": "🧪 اختبار",
    "Call /health and show the response": "استدعاء /health وعرض الرد",
    "📋 Copy URL": "📋 نسخ الرابط",
    "Copy the API base URL": "نسخ عنوان الـ API الأساسي",
    "Endpoints: GET /health · GET|POST /tasks · PUT|DELETE /tasks/<id> · GET|POST /projects · GET|POST /sessions · GET /stats":
        "المسارات: GET /health · GET|POST /tasks · PUT|DELETE /tasks/<id> · "
        "GET|POST /projects · GET|POST /sessions · GET /stats",
    "Status: stopped": "الحالة: متوقف",
    "Status: running on {url}": "الحالة: يعمل على {url}",
    "✓ API is healthy: {app}": "✓ الـ API يعمل: {app}",
    "⚠ API test failed: {err}": "⚠ فشل اختبار API: {err}",
    "Local API is not running.": "خادم API المحلي لا يعمل.",
    "Could not start the local API server: {err}":
        "تعذّر تشغيل خادم API المحلي: {err}",
    "✓ Copied: {url}": "✓ نُسخ: {url}",

    # ---- updates ----
    "⏳ Checking...": "⏳ جارٍ الفحص...",
    "Checking GitHub for updates...": "جارٍ التحقق من GitHub...",
    "Unknown error": "خطأ غير معروف",
    "⚠ Update check failed: {msg}": "⚠ فشل فحص التحديثات: {msg}",
    "🆕 New version available: {latest} (you have {cur})":
        "🆕 إصدار جديد: {latest} (لديك {cur})",
    "✓ Up to date — {cur} is the latest release": "✓ لديك أحدث إصدار — {cur}",
    "Updates": "التحديثات",
    "You are on the latest version ({cur}).": "أنت على أحدث إصدار ({cur}).",
    "new version": "إصدار جديد",
    "This release has no installer file attached.\n"
    "Ask the publisher to attach Rakez-Setup-*.exe to the GitHub release.":
        "هذا الإصدار لا يحتوي على ملف مثبّت.\n"
        "اطلب من الناشر إرفاق Rakez-Setup-*.exe في صفحة الإصدار.",
    "Install update": "تثبيت التحديث",
    "⬇️ Download update": "⬇️ تنزيل التحديث",
    "New version {latest} is ready — open Settings and press Download.":
        "الإصدار {latest} جاهز — افتح الإعدادات واضغط تنزيل.",
    "New version {latest} is ready — open Settings and press Download & Install.":
        "الإصدار {latest} جاهز — افتح الإعدادات واضغط تنزيل وتثبيت.",
    "Download Rakez {latest}{detail}?\n\n"
    "Extract the archive and replace the Rakez binary "
    "(or install the .deb), then restart.":
        "تنزيل ركّز {latest}{detail}؟\n\n"
        "فُكّ الأرشيف واستبدل ملف Rakez التنفيذي "
        "(أو ثبّت حزمة .deb)، ثم أعد التشغيل.",
    "✓ Update downloaded": "✓ تم تنزيل التحديث",
    "Update downloaded": "تم تنزيل التحديث",
    "Saved to:\n{path}\n\nExtract the archive and replace the "
    "Rakez binary (or install the .deb), then restart.":
        "حُفظ في:\n{path}\n\nفُكّ الأرشيف واستبدل ملف Rakez التنفيذي "
        "(أو ثبّت حزمة .deb)، ثم أعد التشغيل.",
    "New version {latest} is available, but the release has no installer attached.":
        "الإصدار {latest} متاح، لكن صفحة الإصدار لا تحتوي على ملف مثبّت.",
    "Download and install Rakez {latest}{detail}?\n\n"
    "The installer will run silently and Rakez will close to finish.\n"
    "Your tasks and settings are kept.":
        "تنزيل وتثبيت ركّز {latest}{detail}؟\n\n"
        "سيعمل المثبّت بصمت ويُغلق ركّز لإكمال التثبيت.\n"
        "مهامك وإعداداتك محفوظة.",
    "⏳ Downloading…": "⏳ جارٍ التنزيل...",
    "⏳ Downloading… {pct}%": "⏳ جارٍ التنزيل... {pct}%",
    "Downloading Rakez {latest}…": "جارٍ تنزيل ركّز {latest}...",
    "⚠ Download failed: {err}": "⚠ فشل التنزيل: {err}",
    "Update failed": "فشل التحديث",
    "Could not download the update:\n\n{err}": "تعذّر تنزيل التحديث:\n\n{err}",
    "✓ Downloaded — installing and restarting…": "✓ تم التنزيل — جارٍ التثبيت وإعادة التشغيل...",
    "⚠ Could not start the installer": "⚠ تعذّر تشغيل المثبّت",
    "Update": "تحديث",
    "The installer could not be started.\n\nYou can run it manually:\n{path}":
        "تعذّر تشغيل المثبّت.\n\nيمكنك تشغيله يدويًا:\n{path}",
    "Installing update": "تثبيت التحديث",
    "Rakez will close now and the installer will finish the update.\n"
    "Open Rakez again after a few seconds.":
        "سيُغلق ركّز الآن ويكمل المثبّت التحديث.\n"
        "افتح ركّز مرة أخرى بعد ثوانٍ.",
    "Rakez": "ركّز",

    # ---- tray ----
    "Show Dashboard": "إظهار اللوحة",
    "Quit": "خروج",
    "Rakez ركّز": "ركّز",

    # ---- projects / tasks dialogs ----
    "New Project": "مشروع جديد",
    "Project name:": "اسم المشروع:",
    "Delete Project": "حذف مشروع",
    "Select a project header row first (📁 row).": "اختر صف مشروع أولًا (صف 📁).",
    "Delete project '{name}'?\nIts tasks stay but become ungrouped.":
        "حذف مشروع '{name}'؟\nستبقى مهامه لكن غير مصنّفة.",
    "Move to Project": "نقل إلى مشروع",
    "Select a task row first (not a project header).":
        "اختر صف مهمة أولًا (وليس صف مشروع).",
    "Choose project (it stays selected after):": "اختر المشروع (يبقى محددًا بعدها):",
    "📁 (No project)": "📁 (بدون مشروع)",
    "📂 Ungrouped — {n} open": "📂 غير مصنّفة — {n} مفتوحة",
    "Warning": "تنبيه",
    "Please select a task first!": "اختر مهمة أولًا!",
    "Cleared": "تم الحذف",
    "Removed {n} completed tasks.": "تم حذف {n} مهمة منجزة.",

    # ---- joplin ----
    "⚠ Joplin not configured — set JOPLIN_TOKEN":
        "⚠ Joplin غير مُهيّأ — أضف JOPLIN_TOKEN",
    "Joplin is not configured.\nSet JOPLIN_TOKEN in your .env file.":
        "Joplin غير مُهيّأ.\nأضف JOPLIN_TOKEN في ملف .env.",
    "⏳ syncing to Joplin...": "⏳ جارٍ المزامنة مع Joplin...",
    "✓ {created} added, {updated} fixed, {skipped} ok":
        "✓ أُضيفت {created}، صُلحت {updated}، سليمة {skipped}",
    "Joplin Sync": "مزامنة Joplin",
    "Added {created} task(s), fixed {updated} (tags/due date).\n"
    "{skipped} already fine.\n"
    "Check the Joplin notebook + All-Tasks board.":
        "أُضيفت {created} مهمة، وصُلحت {updated} (الوسوم/الموعد).\n"
        "{skipped} كانت سليمة بالفعل.\n"
        "راجع دفتر Joplin ولوحة All-Tasks.",
    "Sync failed:\n{err}": "فشلت المزامنة:\n{err}",
    "✓ everything already in All-Tasks ({n})": "✓ كل شيء موجود في All-Tasks ({n})",
    "⏳ pulling from Joplin...": "⏳ جارٍ السحب من Joplin...",
    "✓ Joplin has {n} todos in '{folder}' — pulled {added} ({skipped} already here)":
        "✓ لدى Joplin {n} مهمة في '{folder}' — سُحبت {added} ({skipped} موجودة بالفعل)",
    "Joplin Pull": "سحب من Joplin",
    "Imported {n} task(s) from Joplin.": "تم استيراد {n} مهمة من Joplin.",
    "No to-dos found in Joplin notebook '{folder}'.\n"
    "Make sure the to-do is inside that notebook\n"
    "(not in another notebook) and press Synchronise in Joplin first.":
        "لا توجد مهام في دفتر Joplin '{folder}'.\n"
        "تأكد أن المهمة داخل هذا الدفتر\n"
        "(وليس دفترًا آخر) واضغط Synchronise في Joplin أولًا.",
    "⚠ Joplin pull: {err}": "⚠ سحب Joplin: {err}",
    "✓ in Joplin All-Tasks": "✓ في All-Tasks",
    "⚠ Joplin: {err}": "⚠ Joplin: {err}",

    # ---- google ----
    "Google": "Google",
    "Google Test": "اختبار Google",
    "Client ID and Client Secret are required.\n\n"
    "Google Cloud Console → APIs & Services → Credentials →\n"
    "Create OAuth client ID → Desktop app → copy both values here.":
        "معرّف العميل والسر مطلوبان.\n\n"
        "Google Cloud Console → APIs & Services → Credentials →\n"
        "Create OAuth client ID → Desktop app → انسخ القيمتين هنا.",
    "⏳ opening browser for Google authorization...":
        "⏳ فتح المتصفح للتفويض مع Google...",
    "✓ Google connected": "✓ تم ربط Google",
    "Connected! Tokens saved locally.": "تم الاتصال! حُفظت بيانات الدخول محليًا.",
    "⚠ Google: {err}": "⚠ Google: {err}",
    "Authorization failed:\n{err}": "فشل التفويض:\n{err}",
    "⏳ testing Google connection...": "⏳ اختبار اتصال Google...",
    "Connection OK\n\n{msg}": "الاتصال سليم\n\n{msg}",
    "{msg}\n\nAuthorize now?": "{msg}\n\nهل تريد التفويض الآن؟",
    "Connection failed:\n\n{msg}": "فشل الاتصال:\n\n{msg}",
    "✓ in Google Tasks": "✓ في Google Tasks",
    "✓ Google has {n} open — pulled {added}":
        "✓ لدى Google {n} مهمة مفتوحة — سُحبت {added}",

    # ---- sessions / analytics ----
    "Session '{task}' recorded ({min}m).": "تم تسجيل الجلسة '{task}' ({min} دقيقة).",
    "Logged to Google Calendar 📅": "سُجّلت في Google Calendar 📅",
    "🎉 Focus '{task}' logged! Long break started.":
        "🎉 سُجّلت جلسة التركيز '{task}'! بدأ البريك الطويل.",
    "🎉 Session '{task}' recorded! Start {min}-min break?":
        "🎉 سُجّلت الجلسة '{task}'! تبدأ بريك {min} دقيقة؟",
    "☕ Break finished! Ready for next focus?":
        "☕ انتهى البريك! جاهز للتركيز التالي؟",
    "Total sessions: {total} | Last 7d: {recent}":
        "إجمالي الجلسات: {total} | آخر 7 أيام: {recent}",
    "Focus minutes (7d): {minutes}": "دقائق التركيز (7 أيام): {minutes}",
    "Tasks: {done}/{total} done | Open: {open} | Streak: {streak}d":
        "المهام: {done}/{total} منجزة | مفتوحة: {open} | الاستمرار: {streak} يوم",
    "Minutes by category (7d):": "الدقائق حسب التصنيف (7 أيام):",
    "(no focus sessions yet)": "(لا جلسات تركيز بعد)",

    # ---- command line (python -m cli.app) ----
    "Rakez focus system": "نظام تركيز ركّز",
    "Title must not be empty": "العنوان مطلوب",
    "Estimate must be >= 1": "التقدير يجب أن يكون 1 أو أكثر",
    "Added:": "أُضيفت:",
    "Assigned:": "نُقلت:",
    "Rakez Projects": "مشاريع ركّز",
    "Rakez Tasks": "مهام ركّز",
    "ID": "المعرف",
    "Name": "الاسم",
    "Progress": "التقدم",
    "Tasks": "المهام",
    "Title": "العنوان",
    "Cat": "التصنيف",
    "Pri": "الأولوية",
    "Done": "المنجز",
    "Category": "التصنيف",
    "Min": "دقيقة",
    "Task not found": "المهمة غير موجودة",
    "Not found": "غير موجود",
    "Done x": "تم الإنجاز",
    "Deleted": "حُذفت",
    "Sessions: {total} (last {days}d: {recent})":
        "الجلسات: {total} (آخر {days} يوم: {recent})",
    "Focus minutes (last {days}d): {minutes}":
        "دقائق التركيز (آخر {days} يوم): {minutes}",
    "Tasks: {done}/{total} done | streak: {streak}d":
        "المهام: {done}/{total} منجزة | الاستمرار: {streak} يوم",
    "Minutes by category ({days}d)": "الدقائق حسب التصنيف ({days} يوم)",
    "Opening browser for Google authorization...":
        "جارٍ فتح المتصفح للتفويض مع Google...",
    "Authorization failed:": "فشل التفويض:",
    "Authorized.": "تم التفويض.",
    "Token saved to data/google_token.json":
        "حُفظت بيانات الدخول في data/google_token.json",
    "Joplin not configured (set JOPLIN_TOKEN)":
        "Joplin غير مُهيّأ (أضف JOPLIN_TOKEN)",
    "Duplicate groups: {groups} ({notes} notes)":
        "مجموعات مكررة: {groups} ({notes} ملاحظة)",
    "Dry run — nothing deleted. Re-run with --apply to clean.":
        "تجربة فقط — لم يُحذف شيء. أعد التشغيل مع --apply للتنظيف.",
    "Deleted {n} duplicates (see Joplin Trash).":
        "حُذفت {n} نسخة مكررة (انظر سلة Joplin).",

    # ---- Telegram ----
    "Telegram": "تلجرام",
    "not configured": "غير مُهيّأ",
    "chat ID missing": "معرّف المحادثة ناقص",
    "ready": "جاهز",
    "listening for commands": "يستمع للأوامر",
    "task list updated from Telegram": "حُدّثت المهام من تلجرام",
    "Telegram token missing": "رمز بوت تلجرام مطلوب",
    "Telegram chat ID missing": "معرّف محادثة تلجرام مطلوب",
    "No data store available.": "لا يوجد مخزن بيانات متاح.",
    "📊 Rakez report — {date}": "📊 تقرير ركّز — {date}",
    "✅ Done today ({n})": "✅ أُنجز اليوم ({n})",
    "Nothing completed yet today.": "لم تُنجز أي مهمة اليوم بعد.",
    "📋 Remaining tasks ({n})": "📋 المهام المتبقية ({n})",
    "Complete one with: /done N (or /done id)":
        "أنجز واحدة بـ: /done رقم (أو /done المعرف)",
    "All clear — nothing left to do. 🎉": "كل شيء منجز — لا مهام متبقية. 🎉",
    "📁 Projects": "📁 المشاريع",
    "🔥 Focus today: {n} min": "🔥 تركيز اليوم: {n} دقيقة",
    "🤖 Rakez bot": "🤖 بوت ركّز",
    "Your chat ID is {id}.": "معرّف محادثتك هو {id}.",
    "Save it in Settings → 🌐 API to receive reports.":
        "احفظه في الإعدادات ← 🌐 API لتصلك التقارير.",
    "/report — done today + remaining tasks":
        "/report — ما أُنجز اليوم + المهام المتبقية",
    "/tasks — numbered list of open tasks":
        "/tasks — قائمة مرقّمة بالمهام المفتوحة",
    "/done N — complete task number N":
        "/done رقم — إنهاء المهمة رقم N",
    "/done id — complete by id or exact title":
        "/done معرف — الإنهاء بالمعرف أو العنوان بالضبط",
    "/add title — add a task": "/add عنوان — إضافة مهمة",
    "/add title | project — add it inside a project":
        "/add عنوان | مشروع — إضافتها داخل مشروع",
    "/projects — projects and their progress":
        "/projects — المشاريع ونسبة تقدمها",
    "/id — show this chat's ID": "/id — إظهار معرّف هذه المحادثة",
    "Any plain message is added as a new task.":
        "أي رسالة عادية تُضاف كمهمة جديدة.",
    "No projects yet. Add one from the app or with /add title | project.":
        "لا مشاريع بعد. أضف واحدًا من البرنامج أو بـ /add عنوان | مشروع.",
    "No task number {n}. Send /tasks to see the list.":
        "لا توجد مهمة رقم {n}. أرسل /tasks لعرض القائمة.",
    "Task not found: {name}": "المهمة غير موجودة: {name}",
    "Already done: {name}": "منجزة بالفعل: {name}",
    "✅ Done: {name}\n📋 {n} task(s) left.":
        "✅ تم الإنجاز: {name}\n📋 باقي {n} مهمة.",
    "⚠ Could not complete: {name}": "⚠ تعذّر إنجاز: {name}",
    "Usage: /add task title  (optionally: /add title | project)":
        "الاستخدام: /add عنوان المهمة  (اختياريًا: /add عنوان | مشروع)",
    "⚠ Could not use project '{name}': {err}":
        "⚠ تعذّر استخدام المشروع '{name}': {err}",
    "⚠ Could not add the task: {err}": "⚠ تعذّرت إضافة المهمة: {err}",
    "➕ Added: {name}{where}": "➕ أُضيفت: {name}{where}",
    "⚠ Error: {err}": "⚠ خطأ: {err}",

    # Telegram — settings row
    "✈️ Telegram (reports + add/complete tasks from your phone):":
        "✈️ تلجرام (تقارير + إضافة وإنهاء المهام من هاتفك):",
    "Bot token from @BotFather": "رمز البوت من @BotFather",
    "Chat ID:": "معرّف المحادثة:",
    "Send /start to the bot, then Detect": "أرسل /start للبوت ثم اضغط اكتشاف",
    "🔌 Test": "🔌 اختبار",
    "Check the token and send a test message":
        "تحقّق من الرمز وأرسل رسالة تجريبية",
    "🔎 Detect chat ID": "🔎 اكتشاف معرّف المحادثة",
    "Read the latest message sent to the bot":
        "قراءة آخر رسالة أُرسلت إلى البوت",
    "📊 Send report now": "📊 إرسال التقرير الآن",
    "Send done-today + remaining tasks to Telegram":
        "إرسال ما أُنجز اليوم والمهام المتبقية إلى تلجرام",
    "Notify me when a task is completed": "أشعرني عند إنجاز مهمة",
    "Daily report at": "تقرير يومي الساعة",
    "Telegram: {status}": "تلجرام: {status}",
    "Paste the bot token from @BotFather first.":
        "الصق رمز البوت من @BotFather أولًا.",
    "⏳ testing Telegram...": "⏳ جارٍ اختبار تلجرام...",
    "⚠ Telegram: {err}": "⚠ تلجرام: {err}",
    "Token check failed:\n{err}": "فشل التحقق من الرمز:\n{err}",
    "✓ @{name} — send /start to the bot, then press Detect chat ID":
        "✓ @{name} — أرسل /start للبوت ثم اضغط اكتشاف معرّف المحادثة",
    "Token OK (@{name}).\n\nOpen Telegram, send /start to the bot, "
    "then press 🔎 Detect chat ID.":
        "الرمز صحيح (@{name}).\n\nافتح تلجرام وأرسل /start للبوت "
        "ثم اضغط 🔎 اكتشاف معرّف المحادثة.",
    "✅ Rakez is connected to Telegram.\nBot: @{name}":
        "✅ تم ربط ركّز بتلجرام.\nالبوت: @{name}",
    "✓ connected to @{name}": "✓ متصل بـ @{name}",
    "Connection OK — a test message was sent to your chat.\n"
    "Bot: @{name}":
        "الاتصال سليم — أُرسلت رسالة تجريبية إلى محادثتك.\n"
        "البوت: @{name}",
    "Could not send the test message:\n{err}\n\n"
    "Check the Chat ID (press Detect chat ID).":
        "تعذّر إرسال الرسالة التجريبية:\n{err}\n\n"
        "تحقّق من معرّف المحادثة (اضغط اكتشاف).",
    "⏳ reading the latest message...": "⏳ جارٍ قراءة آخر رسالة...",
    "⚠ no messages found": "⚠ لا رسائل موجودة",
    "No messages found.\n\nOpen Telegram, send /start to your bot, "
    "then press Detect chat ID again.":
        "لا رسائل موجودة.\n\nافتح تلجرام وأرسل /start للبوت "
        "ثم اضغط اكتشاف معرّف المحادثة مرة أخرى.",
    "✓ chat ID {id}": "✓ معرّف المحادثة {id}",
    "Chat ID saved: {id}": "حُفظ معرّف المحادثة: {id}",
    "Set the bot token and chat ID first.\n"
    "Send /start to your bot, then press Detect chat ID.":
        "أضف رمز البوت ومعرّف المحادثة أولًا.\n"
        "أرسل /start للبوت ثم اضغط اكتشاف معرّف المحادثة.",
    "⏳ sending the report...": "⏳ جارٍ إرسال التقرير...",
    "✓ report sent": "✓ أُرسل التقرير",
    "Could not send the report:\n{err}": "تعذّر إرسال التقرير:\n{err}",

    # Telegram — CLI
    "Telegram token missing (Settings → API)":
        "رمز بوت تلجرام مطلوب (الإعدادات ← API)",
    "Telegram error: {err}": "خطأ تلجرام: {err}",
    "Connected as @{name}": "متصل كـ @{name}",
    "No chat ID yet — send /start to the bot, then run telegram-chat-id":
        "لا معرّف محادثة بعد — أرسل /start للبوت ثم شغّل telegram-chat-id",
    "Test message sent": "أُرسلت الرسالة التجريبية",
    "Send failed: {err}": "فشل الإرسال: {err}",
    "Chat ID: {id}": "معرّف المحادثة: {id}",
    "Save it in Settings → 🔗 Integrations (Chat ID) to receive reports.":
        "احفظه في الإعدادات ← 🔗 Integrations (معرّف المحادثة) لتصلك التقارير.",
    "No messages found — send /start to your bot and try again.":
        "لا رسائل موجودة — أرسل /start للبوت وحاول مرة أخرى.",
    "Token or chat ID missing — report not sent.":
        "الرمز أو معرّف المحادثة ناقص — لم يُرسل التقرير.",
    "Report sent to Telegram": "أُرسل التقرير إلى تلجرام",
    "Listening for Telegram commands… Ctrl+C to stop":
        "يستمع لأوامر تلجرام… اضغط Ctrl+C للإيقاف",
    "Stopped": "تم الإيقاف",

    # ---- Notion + automatic task sync ----
    "🗂️ Notion integration token": "🗂️ رمز تكامل Notion",
    "Internal Integration Secret (notion.so/my-integrations)":
        "Internal Integration Secret من notion.so/my-integrations",
    "Two-way sync with Google Tasks, Joplin and Notion":
        "مزامنة ثنائية الاتجاه مع Google Tasks وJoplin وNotion",
    "Push every task change to the connected services and pull back "
    "tasks completed there (checked every 2 minutes)":
        "أرسل كل تغيير في المهام إلى الخدمات المتصلة، واسحب المهام "
        "المكتملة منها (يُفحص كل دقيقتين)",
    "🗂️ Notion": "🗂️ Notion",
    "Paste the integration token under API, share the database with "
    "your integration in Notion (⋯ → Connections), then paste its ID "
    "here. Rakez adds the properties it needs automatically.":
        "ضع رمز التكامل في قسم API، وشارك قاعدة البيانات مع التكامل من "
        "Notion (⋯ ← Connections)، ثم الصق معرّفها هنا. يضيف ركّز "
        "الخصائص التي يحتاجها تلقائيًا.",
    "Paste the integration token under API.\nShare the database with "
    "your integration in Notion (⋯ → Connections).\nPaste its ID here "
    "— Rakez adds the properties it needs automatically.":
        "ضع رمز التكامل في قسم API.\nشارك قاعدة البيانات مع التكامل من "
        "Notion (⋯ ← Connections).\nالصق معرّفها هنا — يضيف ركّز "
        "الخصائص التي يحتاجها تلقائيًا.",
    "Database ID:": "معرّف قاعدة البيانات:",
    "32-character ID from the database URL":
        "معرّف من 32 حرفًا من رابط قاعدة البيانات",
    "🔄 Sync now": "🔄 مزامنة الآن",
    "Pull tasks completed in Google Tasks, Joplin or Notion, then push "
    "every task to all of them":
        "اسحب المهام المكتملة من Google Tasks وJoplin وNotion، ثم أرسل "
        "كل المهام إليها جميعًا",
    "⏳ testing Notion...": "⏳ اختبار Notion...",
    "Notion Test": "اختبار Notion",
    "⚠ Notion: {err}": "⚠ Notion: {err}",
    "⏳ syncing tasks...": "⏳ جارٍ مزامنة المهام...",
    "Joplin: {c} added, {u} updated, {d} completed":
        "Joplin: أُضيفت {c}، حُدّثت {u}، اكتملت {d}",
    "Google Tasks: {n} pushed": "Google Tasks: أُرسلت {n} مهمة",
    "Notion: {c} created, {u} updated":
        "Notion: أُنشئت {c}، حُدّثت {u}",
    "No integrations configured yet.": "لا تكاملات مُعدّة بعد.",
    "Sync": "مزامنة",
    "✓ tasks synced to Notion": "✓ تمت مزامنة المهام مع Notion",
    "✓ sync finished": "✓ انتهت المزامنة",
    "✓ {n} task(s) completed from other services":
        "✓ اكتملت {n} مهمة من الخدمات الأخرى",
    "⚠ {err}": "⚠ {err}",
    "Save the OAuth client ID and secret under API first, "
    "then authorize once here. New tasks are pushed to Google Tasks "
    "automatically.":
        "احفظ معرّف عميل OAuth وسرّه في قسم API أولًا، ثم فوّض مرة واحدة "
        "هنا. تُرسل المهام الجديدة إلى Google Tasks تلقائيًا.",
    "☁️ Rakez Cloud (optional)": "☁️ ركّز السحابي (اختياري)",
    "☁️ Cloud (optional)": "☁️ السحابة (اختياري)",
    "Rakez runs offline by default - nothing leaves this computer. Sign in to a Rakez Cloud server (yours or your team's) to keep tasks, projects and focus history in sync across devices.": "ركّز يعمل محليًا بشكل افتراضي — لا تغادر بياناتك هذا الجهاز. سجّل الدخول إلى سيرفر ركّز السحابي (سيرفرك أو سيرفر فريقك) لمزامنة المهام والمشاريع وسجل التركيز بين أجهزتك.",
    "Server URL": "عنوان السيرفر",
    "🔍 Check server": "🔍 فحص السيرفر",
    "Call /health and see which sign-in options it offers": "استدعاء /health ومعرفة خيارات تسجيل الدخول المتاحة",
    "🔐 Sign in with Google": "🔐 الدخول بحساب Google",
    "🐙 Sign in with GitHub": "🐙 الدخول بحساب GitHub",
    "Sign out": "تسجيل الخروج",
    "Sync with Rakez Cloud automatically": "المزامنة التلقائية مع ركّز السحابي",
    "Merge with the server in both directions right now": "دمج التغييرات مع السيرفر في الاتجاهين الآن",
    "Self-hosting": "الاستضافة الذاتية",
    "The server is included in this repository: `python -m server` or `docker compose up -d`. It needs a Google and/or GitHub OAuth app and an HTTPS domain. See server/README.md for the full guide.": "السيرفر مرفق داخل هذا المستودع: `python -m server` أو `docker compose up -d`. يحتاج تطبيق OAuth من Google و/أو GitHub ودومينًا يعمل بـHTTPS. راجع server/README.md للدليل الكامل.",
    "● Signed in as {who}": "● مسجّل الدخول باسم {who}",
    "○ Local mode - not signed in": "○ الوضع المحلي — لم تسجّل الدخول",
    "your account": "حسابك",
    "Last sync: {when}": "آخر مزامنة: {when}",
    "Never synced": "لم تتم أي مزامنة بعد",
    "⏳ checking the server...": "⏳ جارٍ فحص السيرفر...",
    "✓ Server reachable · sign-in: {providers}": "✓ السيرفر متاح · تسجيل الدخول: {providers}",
    "none": "لا شيء",
    "⚠ Server unreachable: {err}": "⚠ تعذّر الوصول للسيرفر: {err}",
    "Enter the address of your Rakez Cloud server first.": "أدخل عنوان سيرفر ركّز السحابي أولًا.",
    "You are already signed in. Press Sync now.": "أنت مسجّل الدخول بالفعل. اضغط مزامنة الآن.",
    "🌐 opening your browser to sign in...": "🌐 جارٍ فتح المتصفح لتسجيل الدخول...",
    "🌐 browser opened - finish sign-in there, Rakez is waiting...": "🌐 فُتح المتصفح — أكمل تسجيل الدخول هناك، وركّز في انتظارك...",
    "⚠ Sign-in failed: {err}": "⚠ فشل تسجيل الدخول: {err}",
    "Could not sign in:\n\n{err}": "تعذّر تسجيل الدخول:\n\n{err}",
    "✓ Signed in as {who} - syncing...": "✓ تم الدخول باسم {who} — جارٍ المزامنة...",
    "Sign-in cancelled": "أُلغي تسجيل الدخول",
    "Sign in first to turn on automatic sync.": "سجّل الدخول أولًا لتشغيل المزامنة التلقائية.",
    "Auto-sync on - every 2 minutes": "المزامنة التلقائية مفعّلة — كل دقيقتين",
    "Auto-sync off - local mode": "المزامنة التلقائية متوقفة — الوضع المحلي",
    "🔄 syncing...": "🔄 جارٍ المزامنة...",
    "⚠ Sync failed: {err}": "⚠ فشلت المزامنة: {err}",
    "✓ Synced · {when} · {tasks} task update(s), {projects} project update(s)": "✓ تمت المزامنة · {when} · {tasks} تحديث مهمة، {projects} تحديث مشروع",
    "Signed out - local mode": "تم تسجيل الخروج — الوضع المحلي",
    "Rakez Cloud": "ركّز السحابي",
    "Unknown provider": "مزوّد غير معروف",
    "Open this URL in your browser": "افتح هذا الرابط في المتصفح",
    "The sign-in link expired": "انتهت صلاحية رابط تسجيل الدخول",
    "Timed out waiting for the browser": "انتهت المهلة في انتظار المتصفح",
    "Signed in as": "تم الدخول باسم",
    "Local mode - not signed in": "الوضع المحلي — لم تسجّل الدخول",
    "Server": "السيرفر",
    "Account": "الحساب",
    "Server status": "حالة السيرفر",
    "online": "متصل",
    "unreachable": "غير متاح",
    "Auto-sync": "المزامنة التلقائية",
    "on": "مفعّلة",
    "off": "متوقفة",
    "Last sync": "آخر مزامنة",
    "task(s)": "مهمة",
    "project(s)": "مشروع",
    "deleted": "محذوف",
    "Synced": "تمت المزامنة",
    "☁️ Cloud": "☁️ السحابة",
    "Sign-in failed": "فشل تسجيل الدخول",
    "Sync failed": "فشلت المزامنة",
    # ---- settings section headings ----
    "General": "عام",
    "Appearance": "المظهر",
    "Floating widget": "الودجت العائم",
    "Integrations": "التكاملات",
    # ---- settings option names ----
    "Default beep": "صفير افتراضي",
    "Chime": "رنين",
    "Alert": "تنبيه",
    "Silent": "صامت",
    "Dark (Tokyo Night)": "داكن (طوكيو نايت)",
    "Light (Paper)": "فاتح (ورقي)",
    "Tokyo Blue": "أزرق طوكيو",
    "Focus Green": "أخضر التركيز",
    "Calm Purple": "بنفسجي هادئ",
    "Alert Red": "أحمر التنبيه",
    "Warm Orange": "برتقالي دافئ",
    "Glass Pill": "كبسولة زجاجية",
    "Neon Card": "بطاقة نيون",
    "Split Flip": "بطاقة منقسمة",
    "Typewriter": "آلة كاتبة",
    "Tokyo Night": "طوكيو نايت",
    "Pure Black": "أسود صامت",
    "Deep Navy": "كحلي داكن",
    "Slate": "رمادي حجري",
    "Paper": "ورقي",
    "Warm Paper": "ورقي دافئ",
    "Mist": "ضبابي",
    # ---- status bar ----
    "🟢 Gemini AI": "🟢 مدرب Gemini",
    "🟡 Offline coach (set GEMINI_API_KEY)": "🟡 مدرب محلي (أضف GEMINI_API_KEY)",
    "🟡 Offline coach": "🟡 مدرب محلي",
    "connected": "متصل",
    "not configured (set JOPLIN_TOKEN)": "غير مهيأ (أضف JOPLIN_TOKEN)",
    "requests not installed": "مكتبة requests غير مثبتة",
    "unreachable (is Joplin clipper running on :41184?)":
        "غير متاح (هل يعمل Joplin Web Clipper على المنفذ 41184؟)",
    # ---- NotchPixel-inspired tools ----
    "Notch mode": "وضع النوتش",
    "Notch mode (top center, expands on hover)":
        "وضع النوتش (أعلى المنتصف، يتوسّع عند المرور بالمؤشر)",
    "A slim bar at the top of the screen: rest the pointer on it to open the timer card.":
        "شريط رفيع أعلى الشاشة: مرّر المؤشر عليه لفتح بطاقة المؤقت.",
    "📋 Clipboard history": "📋 سجل الحافظة",
    "Save clipboard history (skips password managers)":
        "حفظ سجل الحافظة (يتجاهل مديري كلمات المرور)",
    "Copied text is kept locally and encrypted on Windows. Pinned lines stay forever.":
        "النصوص المنسوخة تُحفظ محليًا ومشفّرة على ويندوز. السطور المثبّتة تبقى للأبد.",
    "Open clipboard history": "فتح سجل الحافظة",
    "Clear unpinned": "مسح غير المثبّت",
    "⌨️ Global shortcuts": "⌨️ اختصارات عامة",
    "Enable global shortcuts": "تفعيل الاختصارات العامة",
    "Quick add task:": "إضافة مهمة سريعة:",
    "Clipboard history:": "سجل الحافظة:",
    "Shortcuts work from any app (Windows). In-app they always work.":
        "الاختصارات تعمل من أي برنامج (ويندوز). وداخل التطبيق تعمل دائمًا.",
    "Quick add task": "إضافة مهمة سريعة",
    "Quick add": "إضافة سريعة",
    "Task title... (Enter to add)": "عنوان المهمة... (Enter للإضافة)",
    "Enter to add · Esc to close": "Enter للإضافة · Esc للإغلاق",
    "📱 Phone": "📱 الهاتف",
    "Share to phone": "المشاركة مع الهاتف",
    "Phone companion": "رفيق الهاتف",
    "Scan with your phone camera": "امسح الرمز بكاميرا هاتفك",
    "Same Wi-Fi, no app and no account needed.":
        "نفس شبكة الواي فاي، بدون تطبيق وبدون حساب.",
    "The page stops when this window closes.":
        "تتوقف الصفحة عند إغلاق هذه النافذة.",
    "Stop sharing": "إيقاف المشاركة",
    "Start sharing": "بدء المشاركة",
    "Copy link": "نسخ الرابط",
    "✓ Link copied": "✓ تم نسخ الرابط",
    "Could not start the phone share server: {err}":
        "تعذّر تشغيل خادم المشاركة مع الهاتف: {err}",
    "Search clipboard...": "ابحث في الحافظة...",
    "Copy": "نسخ",
    "Pin": "تثبيت",
    "Unpin": "إلغاء التثبيت",
    "Delete": "حذف",
    "Pin selected": "تثبيت المحدد",
    "Unpin selected": "إلغاء تثبيت المحدد",
    "Delete selected": "حذف المحدد",
    "No clipboard items yet": "لا توجد عناصر في الحافظة بعد",
    "No matches": "لا توجد نتائج",
    "Copied": "تم النسخ",
    "Cleared unpinned clipboard items": "تم مسح عناصر الحافظة غير المثبّتة",
    "Clipboard history is off — turn it on in Settings → General.":
        "سجل الحافظة متوقف — فعّله من الإعدادات ← عام.",
    "Ticker cleared": "تم مسح الشريط",
    "Ticker sent ({seconds}s): {text}": "تم إرسال الشريط ({seconds} ث): {text}",
    "Status line": "سطر الحالة",
    "Next: {title}": "التالي: {title}",
    "⚡ {text}": "⚡ {text}",
    "📋 Clipboard": "📋 الحافظة",
    "Added: {title}": "تمت الإضافة: {title}",
    "{n} item(s)": "{n} عنصر",
    "⚠ Invalid shortcut ignored: {key}": "⚠ تم تجاهل اختصار غير صالح: {key}",
    "⚠ Global shortcut unavailable (used by another app): {keys}. In-app still works.":
        "⚠ اختصار عام غير متاح (يستخدمه برنامج آخر): {keys}. ويعمل داخل التطبيق.",
}
