<div align="center">

<img src="assets/logo.svg" width="88" alt="Rakez logo" />

# Rakez ركّز
**نظام إنتاجية شخصي كامل: بومودورو عائم + مهام ومشاريع + مدرب ذكي + مزامنة تلقائية مع Joplin وGoogle Tasks وNotion.**

[![Release](https://img.shields.io/github/v/release/mostafa-elwakil/lifebot?label=latest&color=7aa2f7)](https://github.com/mostafa-elwakil/lifebot/releases/latest)
[![Build](https://github.com/mostafa-elwakil/lifebot/actions/workflows/build-windows.yml/badge.svg)](https://github.com/mostafa-elwakil/lifebot/actions/workflows/build-windows.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-9ece6a)](#-التنزيل)

**🌐 [العربية](README.ar.md) · [English](README.md)**

[التنزيل](#-التنزيل) · [المميزات](#-المميزات) · [الموقع](#-الموقع) · [الأسئلة الشائعة](#-استكشاف-الأخطاء)

</div>

---

## ✨ المميزات | Features

### ⏱️ بومودورو عائم فوق كل البرامج
- مؤقت Always-on-Top بتصاميم متعددة: **Glass Pill / Neon Card / Split Flip / Typewriter**.
- فترات تركيز + بريك قصير/طويل تلقائي (كل 4 دورات)، أصوات تنبيه، إشعارات، ونسبة تقدم حية.
- تشغيل/إيقاف، إعادة ضبط، تبديل المهمة من داخل الودجت نفسه.

### 🖥️ وضع النوتش + حافظة النصوص + رفيق الهاتف
- **وضع النوتش (Notch)**: يحوّل الودجت إلى شريط رفيع أعلى منتصف الشاشة يتوسّع عند مرور المؤشر عليه ليعرض بطاقة المؤقت كاملة والإضافة السريعة والتنبيهات. فعّله من **Settings → Floating widget**.
- **اختصارات عامة**: `Ctrl+Alt+N` يفتح الإضافة السريعة و`Ctrl+Alt+V` يفتح سجل الحافظة من أي برنامج على ويندوز؛ يمكن تخصيصهما أو تعطيلهما من **Settings → General**. الاختصارات داخل التطبيق تعمل دائمًا، ويظهر تحذير إذا كان الاختصار محجوزًا من ويندوز أو برنامج آخر.
- **سجل حافظة مشفّر**: سجل محلي قابل للبحث مع التثبيت و**Clear unpinned**. على ويندوز يُشفَّر النص أثناء التخزين بمفتاح DPAPI الخاص بحساب المستخدم، وتُتجاهل النسخ التي تضعها برامج كلمات المرور.
- **رفيق الهاتف عبر Wi-Fi**: اضغط **📱 Phone** في الأعلى (أو من قائمة النظام)، امسح رمز QR بهاتفك، ثم أضف المهام أو أتمّها أو شاهد إحصاءات التركيز وشغّل/أوقف/صفّر المؤقت من المتصفح — بدون تطبيق ولا حساب. كل رابط يحمل توكن جلسة عشوائيًا، والسيرفر يتوقف عند إغلاق النافذة.
- **شريط الحالة الحيّ (Ticker)**: أرسل رسالة سطر واحد إلى الودجت/النوتش من سكربت أو CI أو الـ API وتختفي تلقائيًا.

### 🕳️ Rakez Notch — واجهة نوتش مستقلة بأسلوب NotchPixel
- تطبيق منفصل لويندوز (`run_rakez_notch.py` ويُبنى إلى `dist/RakezNotch/RakezNotch.exe`) يعيش كشريط نوتش/آيلاند أعلى منتصف الشاشة على غرار NotchPixel: بطاقة داكنة بعرض 400 بكسل مع بطاقة موسيقى بخلفية ضبابية من غلاف الألبوم، وشريط أدوات علوي من **11 تبويبًا** (الموسيقى، الويب، الإشعارات، الرف، الحافظة، البطاقات، **ركّز**، التحكم، المشغّل، لوحة الهاتف، المكالمات) وزر ترس يفتح **نافذة إعدادات منفصلة 800×740** تضم 16 صفحة (عام، إمكانية الوصول، المظهر، الآيلاند، شريط المهام، اللوحات، البطاقات، ركّز، الخلفية، المكالمات، البث، الألعاب، وكلاء الذكاء الاصطناعي، الأدوات، الاختصارات، حول) مع معاينة حية وبحث.
- **الموسيقى**: المشغّل الحالي من جلسات وسائط ويندوز (SMTC) مع الغلاف وتلوين البطاقة بضبابية لون الألبوم والتنقل والصوت. **الويب**: مواقع سريعة ولوحة ركّز. **الإشعارات**: إشعارات ويندوز الحية مع مسح الكل. **الرف**: اسحب الملفات إلى النوتش أو ارفعها من هاتفك عبر صفحة محمية بتوكن ورمز QR.
- **الحافظة**: سجل نصوص قابل للبحث مع مقاطع محفوظة وتبديل العرض شبكي/قائمة. **البطاقات**: التقويم، مؤقت التركيز (مشترك مع مؤقت ركّز الرئيسي)، الطقس وإحصاءات المعالج/كرت الشاشة/الذاكرة الحية. **التحكم**: أشرطة السطوع والصوت، بطاقات Wi-Fi/Bluetooth/الإضاءة الليلية/التركيز/كتم الصوت/البطارية ومبدّل وضع الطاقة.
- **المشغّل**: لقطة شاشة وقص وتسجيل الشاشة مع اختصارات تطبيقات قابلة للتخصيص. **لوحة الهاتف**: لوحة تحكم من الهاتف مع QR. **المكالمات**: كتم الميكروفون وأجهزة الصوت ومعاينة الكاميرا وإعدادات المكالمات.
- **ركّز مدمج بالكامل**: تبويب النجمة يضم كل مزايا ركّز داخل النوتش — **المهام** (إضافة سريعة بتصنيف وأولوية ومشروع، تحديد المهمة الحالية، إتمام، مسح المكتملة، حذف)، **المشاريع** (إنشاء وحذف مع تقدم حي)، **التركيز** (مؤقت بومودورو داخلي مع ضبط المدد وعدّاد الدورات وتسجيل الجلسات تلقائيًا)، **المدرب** (خطة الصباح، المراجعة اليومية، حل التعثر عبر Gemini أو دون اتصال)، **الإحصائيات** (بطاقات اليوم، مخطط التركيز لآخر 7 أيام، التصنيفات، آخر الجلسات)، **التذكيرات** (إضافة، تأجيل 5 دقائق، إتمام، حذف)، و**المزامنة** (حالة مدرب Gemini وJoplin وNotion وGoogle Tasks وTelegram وسحابة ركّز، مزامنة يدوية، واختصارات لوحة التحكم والإعدادات). اختصار `rakez` في تبويب الويب وقائمة الصينية يفتحان هذا التبويب مباشرة، وصفحة **الإعدادات ← ركّز** تضم مفتاح Gemini ومدد التركيز وبيانات المزامنة وخيارات الكبسولة.
- **الكبسولة المطوية**: كبسولة سوداء صغيرة أعلى الشاشة تتمدد عند المرور عليها إلى البطاقة الكاملة؛ وفي وضع الإخفاء يبقى الإطار شفافًا تمامًا ويمرر النقرات حتى يتوقف الماوس على المنطقة الصغيرة في منتصف الحافة العليا تحت الكاميرا (مفعّل افتراضيًا). ويمكنها أيضًا عرض العدّ التنازلي لمؤقت التركيز والمهمة الحالية بالتنقل بين المهام المفتوحة كل بضع ثوانٍ (**الإعدادات ← ركّز**).
- ستة ثيمات (`black`، `glass`، `graphite`، `ocean`، `rose`، `sand`)، نمطا notch/island، قواعد لكل تطبيق، وضع شريط الألعاب بملء الشاشة، اختصارات عامة، شريط مهام مخصص اختياري وأيقونة في صينية النظام.
- API محلي (`--api`، المنفذ `8773`) وأوامر CLI: `python -m cli.app notch status|tile|clear-tiles|notify|ticker|remind|reminders|run`.

### 📁 مشاريع ومهام بنسبة إنجاز
- أنشئ **مشاريع** وضع فيها المهام، ويُحسب التقدم تلقائيًا: `2/5 (40%)`.
- تجميع المهام تحت عنوان كل مشروع + قسم للمهام غير المصنفة.
- نقل مهمة موجودة لمشروع، أو إنشاء مشروع جديد مباشرة من الحوار.
- حذف مشروع لا يحذف مهامه — تصبح غير مصنفة.

### 🧠 Hermes AI Coach
- خطة صباحية، حل الأعذار، ومراجعة يومية.
- يعمل مع **Gemini** عند إضافة المفتاح، وبدونه يقدّم وضع **Offline** مفيدًا بدون إنترنت.

### 🔄 مزامنة ثنائية الاتجاه مع Joplin وGoogle Tasks وNotion
- **إجراء واحد لكل الخدمات**: إضافة المهمة أو تعديلها أو إتمامها أو إعادة فتحها أو حذفها يُحدّث كل خدمة متصلة في الخلفية — من الواجهة أو الودجت العائم أو سطر الأوامر أو الـ API المحلي.
- **والعكس صحيح**: أتمّ المهمة من Google Tasks أو Joplin أو Notion فيعلّمها ركّز مكتملة محليًا، ثم يُبلّغ بقية الخدمات (يُفحص كل دقيقتين، وعند التشغيل، وعند **Sync now**).
- **Joplin**: مهامك تظهر فورًا في `Projects/Lifebot/Tasks` مع tags وموعد استحقاق، وسحب مهام Joplin للبرنامج (زر Pull + تلقائي عند التشغيل). أمر `dedupe` لتنظيف التكرار.
- **Google Tasks**: كل مهمة تُرسل تلقائيًا (بدون نسخ مكررة)، والإتمام وإعادة الفتح والحذف ينتقلان في الاتجاهين.
- **Notion**: قاعدة بيانات تختارها تستقبل المهام مع خصائص `Done` و`Category` و`Priority` و`Project` و`Completed at`، ويُنشئ ركّز الخصائص الناقصة عند أول مزامنة. تعليم `Done` في Notion يُتمّ المهمة في ركّز.
- **Google Calendar**: تسجيل جلسات التركيز المنتهية كأحداث تلقائيًا.
- **Sync now** يسحب المهام المكتملة من الخدمات ويزامن كل المهام دفعة واحدة، و**Test connection** يتحقق فعليًا من الصلاحيات برسائل واضحة.
- تفضّل التحكم اليدوي؟ أوقف **المزامنة ثنائية الاتجاه** من **Settings → Integrations**.

### ☁️ مزامنة سحابية اختيارية (ركّز السحابي)
- **محلي افتراضيًا ويعمل أوفلاين تمامًا**: ركّز لا يحتاج حسابًا أبدًا — يستخدم قاعدته المحلية، وتسجيل الدخول اختيار تشغّله أو توقفه وقتما تريد.
- سجّل الدخول بـ**Google أو GitHub** من **Settings → ☁️ Cloud** لمزامنة المهام والمشاريع وسجل التركيز بين أجهزتك.
- **السيرفر مرفق داخل المستودع**: `server/` لا يحتاج أي مكتبات خارجية، ومعه `Dockerfile` و`docker-compose.yml` ودليل كامل لـVPS في [`docs/CLOUD.md`](docs/CLOUD.md).
- حل التعارضات بآخر تعديل مع سجلات الحذف (tombstones)، فحذف مهمة من جهاز لا يلغيها من جهاز آخر، وبدون تكرار في سجل التركيز.

### 📊 تحليلات وتقدّم
- دقائق التركيز خلال 7 أيام، توزيع الدقائق حسب التصنيف، الأيام المتتالية (Streak)، المهام المنجزة.

### 🎨 مظهر فاتح وداكن
- ثيم **Dark (Tokyo Night)** و**Light (Paper)** للنافذة والودجت.
- تخصيص لون التمييز، حجم الودجت، شفافيته، وخلفيته (بما فيها خلفيات فاتحة).

### ⬆️ تحديثات بضغطة واحدة
- البرنامج يفحص GitHub Releases عند التشغيل، ثم زر **Download & Install update** ينزّل المثبّت ويعرض نسبة التقدم ويثبّت ويغلق البرنامج تلقائيًا — بدون فتح صفحة الإصدارات.

### 💻 CLI + Local API
- كل شيء متاح من الطرفية (إضافة/إتمام/إحصاءات/مشاريع/مزامنة).
- HTTP API محلي للتكامل مع أدوات خارجية، محمي بتوكن Bearer ويُشغَّل من **Settings → 🌐 API**.

### 🌐 واجهة عربية وإنجليزية
- بدّل اللغة من **Settings → ⚙️ General** — النافذة والودجت وكل الرسائل تتغير فورًا بدون إعادة تشغيل.
- الإنجليزية هي الافتراضية، ويمكن اختيار العربية يدويًا أو تلقائيًا حسب لغة النظام عند أول تشغيل.
- نفس الخيار في الطرفية: `python -m cli.app --lang ar projects`.

### ✈️ بوت تلجرام
- **تقارير جاهزة**: ما أُنجز اليوم + المهام المتبقية + نسبة كل مشروع + دقائق التركيز.
- **تقرير يومي تلقائي** في الساعة التي تختارها (افتراضيًا 8 مساءً).
- **إشعار فوري** عند إنجاز أي مهمة من البرنامج أو من الودجت العائم.
- **إدارة كاملة من الهاتف**: `/add عنوان` لإضافة مهمة، `/done 3` لإنهاء المهمة الثالثة، `/tasks` و`/projects` و`/report`.
- أي رسالة عادية للبوت تُضاف كمهمة جديدة — ويمكن إضافة المهمة داخل مشروع بـ `/add عنوان | مشروع`.
- يعمل البوت في خلفية البرنامج (Long polling) فلا يتجمد أو يتأخر أي شيء.

---

## 📥 التنزيل | Download

> **Windows 10/11** — لا يحتاج Python.

[**⬇️ تحميل أحدث نسخة (Rakez-Setup.exe)**](https://github.com/mostafa-elwakil/lifebot/releases/latest)

1. حمّل المثبّت وشغّله (اختر اختصار سطح المكتب إن أردت).
2. افتح Rakez — بياناتك تُحفظ في `%APPDATA%\Rakez\data`.
3. التحديثات القادمة بضغطة واحدة من: **Settings → Check for updates → Download & Install**.

> ملاحظة: المثبّت موقّع بتوقيع Authenticode باسم **Mostafa Elwakil** بشهادة ذاتية التوقيع، لذا قد يعرض SmartScreen رسالة "Unknown publisher" على جهاز لم يثق بالشهادة. اضغط **More info → Run anyway**، ويمكنك التحقق من التوقيع من خصائص الملف (التبويب **Digital Signatures**). التفاصيل في `packaging/SIGNING.md`.

### 🐧 لينكس

كل إصدار يوفّر أيضًا `Rakez-<version>-linux-x86_64.tar.gz` و`rakez_<version>_amd64.deb` (معمارية x86_64).

```bash
# دبيان / أوبنتو
sudo apt install ./rakez_<version>_amd64.deb
rakez

# الحزمة المحمولة
tar -xzf Rakez-<version>-linux-x86_64.tar.gz
cd Rakez-<version>-linux-x86_64
./install.sh        # أو شغّل ./Rakez مباشرة
```

يحتاج Qt 6 إلى `libxcb-cursor0` (مع مكتبات X11/Wayland المعتادة). البيانات تُحفظ في
`~/.local/share/Rakez/data`. وللبناء بنفسك: `bash packaging/build_linux.sh && bash packaging/package_linux.sh`.

---

## 🌐 الموقع

الموقع التسويقي (GitHub Pages): **https://mostafa-elwakil.github.io/lifebot/ar/** — ونسخته الإنجليزية: **/**

المصدر داخل مجلد [`website/`](website) — صفحة إنجليزية في الجذر وصفحة عربية RTL تحت `ar/`، مع زر تبديل لغة، وتصميم هادئ بالكريمي والأخضر المريمية (عناوين بخطوط سيريف، صورة بغلاف قوسي، وبطاقات زجاجية)، وتحميل تلقائي لأحدث إصدار.

---

## 🚀 التشغيل من المصدر | Quickstart

```bash
git clone https://github.com/mostafa-elwakil/lifebot.git
cd lifebot
pip install -r requirements.txt
cp .env.example .env        # اختياري — املأ ما تحتاجه
python run_lifebot.py       # الواجهة الرسومية
python run_rakez_notch.py   # Rakez Notch (واجهة نوتش مستقلة بأسلوب NotchPixel)
```

جرّب من الطرفية:

```bash
python -m cli.app list
python -m cli.app add "تصميم الصفحة" --project Website --priority high
python -m cli.app projects
python -m cli.app stats --days 7
python -m cli.app google-test          # فحص ربط Google
python -m pytest tests -q              # 176 اختبارًا
```

---

## ⚙️ الإعداد | Configuration

### متغيرات `.env` (كلها اختيارية)

```env
GEMINI_API_KEY=            # مدرب Hermes أونلاين (بدونه وضع Offline)
JOPLIN_TOKEN=              # Joplin Desktop → Settings → Web Clipper
JOPLIN_BASE_URL=http://127.0.0.1:41184
GOOGLE_CLIENT_ID=          # من Google Cloud Console (Desktop app)
GOOGLE_CLIENT_SECRET=
API_TOKEN=                 # لحماية الـ HTTP API المحلي (Bearer)
TELEGRAM_BOT_TOKEN=        # توكن بوت من @BotFather (اختياري)
TELEGRAM_CHAT_ID=          # معرّف محادثتك في تلجرام (اختياري)
NOTION_TOKEN=              # Internal Integration Secret (اختياري)
NOTION_DATABASE_ID=        # قاعدة بيانات Notion المستهدفة (اختياري)
```

### `config/config.yaml`

```yaml
joplin:
  base_url: "http://127.0.0.1:41184"
  token: "YOUR_JOPLIN_TOKEN"
  folder_name: "Projects/Lifebot/Tasks"   # يدعم المسارات المتداخلة وينشئ الناقص
  tags: "task,lifebot"                    # تاجز لوحات Kanban
```

> Joplin يحتاج **Joplin Desktop مفتوحًا** (Web Clipper على المنفذ `41184`). زر Synchronise غير مطلوب للإضافة.

### ربط Google (Calendar + Tasks)

1. [Google Cloud Console](https://console.cloud.google.com) → مشروع جديد.
2. فعّل **Google Calendar API** و **Google Tasks API**.
3. **OAuth consent screen** → External → أضف بريدك في **Test users**.
4. **Credentials → Create OAuth client ID → Desktop app** → انسخ Client ID + Secret.
5. داخل Rakez → **Settings → 🌐 API**: الصق القيمتين → **💾 Save settings**، ثم افتح **Integrations → 🔓 Authorize** → **🔌 Test connection**.

> ⚠️ إن ظهرت رسالة **"Access blocked: Rakez has not completed verification"** فمعناها أن حسابك ليس Test user. أضفه من OAuth consent screen → Test users. البرنامج يعرض لك هذه الخطوات تلقائيًا.
>
> في وضع Testing تنتهي صلاحية التوكن كل 7 أيام. للحل الدائم: **Publish app** → In production (تظل شاشة "unverified" طبيعية لتطبيق شخصي).

### ربط تلجرام (تقارير + إدارة مهام من الهاتف)

1. افتح [@BotFather](https://t.me/BotFather) في تلجرام → `/newbot` → انسخ **Token**.
2. في Rakez → **Settings → 🌐 API**: الصق الـ Token → **💾 Save settings**.
3. من تلجرام أرسل `/start` للبوت، ثم من **Settings → 🔗 Integrations** اضغط **🔎 Detect chat ID** (أو أرسل `/id` وانسخ الرقم).
4. اضغط **🔌 Test** — ستصل رسالة تجريبية — ثم **📊 Send report now**.
5. اختياريًا: فعّل **Notify me when a task is completed** و**Daily report at 20:00**.

أوامر البوت: `/report` · `/tasks` · `/done N` · `/done id` · `/add عنوان | مشروع` · `/projects` · `/id` · `/help`.

### ربط Notion (قاعدة بيانات المهام)

1. افتح [notion.so/my-integrations](https://www.notion.so/my-integrations) → **New integration** → انسخ **Internal Integration Secret**.
2. في Rakez → **Settings → 🌐 API**: الصق التوكن → **💾 Save settings**.
3. من Notion افتح قاعدة البيانات المطلوبة → **⋯ → Connections → أضف التكامل** (بدون هذه الخطوة يعيد الـ API الخطأ 404).
4. انسخ معرّف الـ 32 حرفًا من رابط قاعدة البيانات والصقه في **Settings → 🔗 Integrations → 🗂️ Notion**.
5. اضغط **🔌 Test** — يتحقق ركّز من قاعدة البيانات ويضيف الخصائص التي يحتاجها (`Rakez ID` و`Done` و`Category` و`Priority` و`Project` و`Completed at`).
6. اضغط **🔄 Sync now** لإرسال المهام الحالية، وبعدها تُرسل المهام الجديدة تلقائيًا.

> عنوان الصفحة يُحفظ في خاصية العنوان الموجودة أصلًا في القاعدة، لذلك تصلح أي قاعدة. وإتمام المهمة في ركّز يعلّم `Done` في Notion أيضًا.

### ربط سيرفر ركّز السحابي (اختياري)

1. على السيرفر: اضبط `RAKEZ_CLOUD_PUBLIC_URL` ثم تطبيق **Google** OAuth و/أو **GitHub** OAuth (روابط العودة في [`server/README.md`](server/README.md)).
2. في ركّز ← **Settings → ☁️ Cloud**: الصق عنوان السيرفر ← **🔍 فحص السيرفر** (يعرض خيارات الدخول المتاحة).
3. اضغط **🔐 الدخول بحساب Google** أو **🐙 الدخول بحساب GitHub** — يُفتح المتصفح، ويحفظ التطبيق التوكن في `cloud.json` بعد إكمال الدخول.
4. فعّل **المزامنة التلقائية** (كل دقيقتين) أو اضغط **🔄 مزامنة الآن** وقتما تريد.
5. **تسجيل الخروج** متاح دائمًا: بياناتك المحلية تبقى كما هي ويعود التطبيق للوضع المحلي.

> ملف التوكن خاص بكل جهاز: سجّل الدخول مرة على كل جهاز. ولإلغاء جهاز من جهة السيرفر، سجّل الخروج منه — يحذف السيرفر الجلسة المشفّرة.

---

## 🖥️ الاستخدام | Usage

### الواجهة الرسومية

| التبويب | الوظيفة |
|---|---|
| ⏱️ Pomodoro | اختر مهمة ومدة → أرسلها للودجت العائم وابدأ |
| 📋 Tasks | إضافة/إتمام/حذف، مشاريع ونسبة إنجاز، مزامنة تلقائية مع Joplin وGoogle Tasks وNotion |
| 🧠 Hermes | خطة صباحية / حل عذر / مراجعة يومية |
| 📊 Analytics | إحصاءات التركيز والتصنيفات وStreak |
| ⚙️ Settings | أقسام جانبية: عام، المظهر، الودجت العائم، التكاملات، **API** (كل المفاتيح + خادم HTTP المحلي)، التحديثات |

اختصارات: `Enter` لإضافة مهمة، `double-click` لإتمامها. الاختصارات العامة: `Ctrl+Alt+N` للإضافة السريعة و`Ctrl+Alt+V` لسجل الحافظة (قابلة للتخصيص من **Settings → General**).

يحتفظ سجل الحافظة افتراضيًا بأحدث 200 سطر غير مثبّت، ويستمع رفيق الهاتف على المنفذ `8770`؛ يمكن تغيير القيمتين من `settings.json` (`clipboard_limit` و`share_port`).

### سطر الأوامر

```bash
python -m cli.app list                          # المهام المفتوحة
python -m cli.app add "مهمة" -p Website        # إضافة داخل مشروع (ينشئه إن لزم)
python -m cli.app projects                      # المشاريع وتقدمها
python -m cli.app assign "مهمة" "مشروع"        # نقل مهمة إلى مشروع
python -m cli.app done <id|title>
python -m cli.app rm <id|title>
python -m cli.app stats --days 7
python -m cli.app plan | python -m cli.app review
python -m cli.app dedupe [--apply]
python -m cli.app google-test [--authorize]
python -m cli.app notion-test                  # فحص توكن Notion وقاعدة البيانات
python -m cli.app sync                         # سحب المكتمل من الخدمات ثم إرسال الكل
python -m cli.app telegram-test                # فحص التوكن + رسالة تجريبية
python -m cli.app telegram-chat-id             # اكتشاف معرّف المحادثة
python -m cli.app telegram-report [--no-send]  # التقرير (وإرساله إلى تلجرام)
python -m cli.app telegram-poll                # تشغيل البوت في الطرفية
python -m cli.app ticker "Build passed" --seconds 10  # شريط حالة حيّ
python -m cli.app ticker --clear               # إزالة شريط الحالة
python -m cli.app serve --port 8765
```

---

## 🔌 الـ HTTP API المحلي

شغّله من **Settings → 🌐 API** (**المنفذ**، **توكن API** اختياري، **▶ تشغيل**، **🧪 اختبار**، **📋 نسخ الرابط**) أو من الطرفية:

```bash
python -m cli.app serve --port 8765
# API_TOKEN=secret python -m cli.app serve    # يتطلب Authorization: Bearer <token>
```

| الطلب | الوصف |
|---|---|
| `GET /health` | فحص الحالة |
| `GET /tasks` · `POST /tasks` | قائمة/إنشاء `{title, category?, priority?, estimate?, project_id?}` |
| `PUT /tasks/<id-or-title>` | تحديث `{completed?, title?, category?, priority?, project_id?}` |
| `DELETE /tasks/<id-or-title>` | حذف مهمة |
| `GET /projects` | المشاريع مع `total/done/pct` |
| `POST /projects` | إنشاء مشروع `{name}` |
| `DELETE /projects/<id-or-name>` | حذف مشروع (المهام تبقى غير مصنفة) |
| `GET /projects/<id>/tasks` | مهام مشروع (و`_NO_PROJECT_` لغير المصنفة) |
| `GET /sessions` · `POST /sessions` | جلسات التركيز |
| `GET /stats?days=7` | الإحصاءات |
| `POST /ticker` | عرض شريط حالة على الودجت/النوتش `{text, seconds?, source?}` |
| `GET /ticker` | رسالة الشريط النشطة أو `null` |

---

## ☁️ مزامنة سحابية اختيارية (ركّز السحابي)

ركّز محلي أولًا: التطبيق يعمل بدون حساب وبدون إنترنت وبدون سيرفر. المزامنة
السحابية **اختيارية** تشارك المهام والمشاريع وسجل التركيز بين أجهزتك.

**من التطبيق:** **Settings → ☁️ Cloud** ← أدخل عنوان السيرفر ← **فحص السيرفر**
← **تسجيل الدخول بـGoogle** أو **بـGitHub** (يُفتح المتصفح ويُكمل التطبيق وحده)
← فعّل **المزامنة التلقائية** (كل دقيقتين، وعند التشغيل، وعند **مزامنة الآن**).

**من الطرفية:**

```bash
python -m cli.app cloud-login --url https://cloud.example.com --provider google
python -m cli.app cloud-status
python -m cli.app cloud-sync
python -m cli.app cloud-logout
```

**شغّل سيرفرك الخاص** (بدون مكتبات خارجية، ومع Docker):

```bash
cp server/.env.example server/.env     # رابط HTTPS العام + بيانات OAuth
docker compose up -d
curl https://cloud.example.com/health
```

الدليل الكامل — تطبيقات OAuth، بروكسي HTTPS، النسخ الاحتياطي، وحل المشاكل:
[`docs/CLOUD.md`](docs/CLOUD.md) و[`server/README.md`](server/README.md).

---

## 🧪 التطوير والبناء

```bash
python -m pytest tests -q          # 176 اختبارًا

python packaging/build_windows.py  # dist/Rakez.exe
python packaging/build_notch.py    # dist/RakezNotch/RakezNotch.exe (أضف --onefile لملف تنفيذي واحد محمول)
iscc packaging/Rakez.iss           # dist/Rakez-Setup-<version>.exe

# اختياري: توقيع الملفين بشهادة Mostafa Elwakil
powershell -ExecutionPolicy Bypass -File packaging\sign_windows.ps1 -Path dist\Rakez.exe,dist\Rakez-Setup-*.exe
```

- الإصدار الحالي يُحدَّد في: `core/updater.py` (`APP_VERSION`)، `packaging/Rakez.iss`، `packaging/version_info.txt`؛ وRakez Notch في `notch/__init__.py` و`packaging/version_info_notch.txt`.
- **GitHub Actions** يبني ويختبر المثبّت على كل **tag** جديد (`v*`)، ويوقّعه عند وجود الأسرار
  `SIGNING_PFX_BASE64` و`SIGNING_PFX_PASSWORD`، ثم ينشره في Releases.
- صفحات الموقع تُنشر تلقائيًا من `website/` عبر GitHub Pages.
- تفاصيل التوقيع: `packaging/SIGNING.md`.

### هيكل المشروع

```
run_lifebot.py        الواجهة الرسومية (PyQt6) + الودجت العائم
run_rakez_notch.py    مشغّل Rakez Notch (واجهة نوتش مستقلة بأسلوب NotchPixel)
notch/                Rakez Notch: الخدمات، تبويبات الواجهة، السيرفرات، CLI
core/
  models.py           نماذج المهمة
  storage.py          SQLite + المشاريع + الهجرة من JSON
  coach.py            Hermes (Gemini + Offline)
  joplin.py           عميل Joplin Web Clipper
  google_sync.py      Calendar + Tasks (OAuth2)
  notion.py           عميل مزامنة Notion
  sync.py             محرك المزامنة الموحّد (Joplin / Google / Notion)
  telegram.py         بوت تلجرام (تقارير + أوامر)
  updater.py          فحص/تنزيل/تثبيت التحديثات
  api.py              HTTP API محلي
  cloud.py            عميل ركّز السحابي (دخول + مزامنة) — اختياري
  clipboard.py        سجل حافظة مشفّر + مراقب Qt
  hotkeys.py          محلل الاختصارات + مدير اختصارات ويندوز العامة
  share_server.py     سيرفر رفيق الهاتف المحمي بالتوكن + QR
  ticker.py           شريط الحالة الحيّ عبر ملف
  settings.py         الإعدادات والثيمات
gui/tools.py          حوارات الإضافة السريعة وسجل الحافظة ورفيق الهاتف
cli/app.py            أوامر Typer
server/               سيرفر المزامنة الاختياري (بايثون قياسي + Docker)
docs/                 دليل النشر CLOUD.md
config/               config.yaml + prompt.py
website/              الموقع التسويقي (GitHub Pages)
packaging/            PyInstaller + Inno Setup + Linux
tests/                176 اختبارًا
```

---

## 🩺 استكشاف الأخطاء

| الحالة | الحل |
|---|---|
| `Joplin busy — wait and retry` | Joplin يعمل Sync — انتظر ثوانٍ وأعد المحاولة |
| `Joplin not configured` | أضف `JOPLIN_TOKEN` أو الصقه في Settings |
| Pull لا يجد مهام | يجب أن تكون **New to-do** داخل نفس الـ notebook |
| `access_denied` من Google | أضف بريدك في Test users (الرسالة داخل البرنامج تشرح الخطوات) |
| `invalid_client` | أعد نسخ Client ID/Secret وتأكد أن النوع **Desktop app** |
| تحديث لا يظهر | تأكد من وجود اتصال، أو حمّل المثبّت يدويًا من Releases |
| اختفاء البيانات بعد تحديث | بياناتك في `%APPDATA%\Rakez\data` ولا تُمسح بالتحديث |

---

<div align="center">

صُنع بـ ❤️ بواسطة **Mostafa Elwakil**

⭐ لو أعجبك المشروع، اعمله Star على GitHub

</div>
