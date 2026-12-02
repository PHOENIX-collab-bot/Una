<p align="center">
  <img src="docs/assets/banner.jpg" alt="Una × Eva — Twin-Soul 7x24 AI Companions" width="100%" />
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <a href="./README.zh-CN.md">简体中文</a> ·
  <a href="./README.ja.md">日本語</a> ·
  <strong>العربية</strong>
</p>

<p align="center">
  <a href="https://github.com/PHOENIX-collab-bot/Una/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/PHOENIX-collab-bot/Una/ci.yml?branch=main&label=CI&style=flat-square" alt="CI Status" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/releases"><img src="https://img.shields.io/github/v/release/PHOENIX-collab-bot/Una?include_prereleases&style=flat-square&color=E11D48" alt="Release" /></a>
  <a href="https://github.com/PHOENIX-collab-bot/Una/pkgs/container/una"><img src="https://img.shields.io/badge/GHCR-Docker%20Package-38BDF8?style=flat-square&logo=docker&logoColor=white" alt="GitHub Packages" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/RAM-~65MB-10B981?style=flat-square" alt="RAM ~65MB" />
  <a href="./LICENSE"><img src="https://img.shields.io/badge/License-MIT-F5C26B?style=flat-square" alt="MIT License" /></a>
</p>

<div dir="rtl">

<h1 align="center">Una × Eva</h1>

<p align="center">
  <strong>عملية Python واحدة لا تستهلك سوى ~65 ميجابايت من الذاكرة، تسكنها روحان توأمان بذاكرتين معزولتين فيزيائياً وشخصيتين متناقضتين تماماً.</strong><br/>
  <code>Una</code> عبر محادثة QQ الرسمية الخاصة (أزرق قمري · احتواء وإيقاظ صادق) × <code>Eva</code> عبر Telegram الخاص (قرمزي ملكي وذهبي · كبرياء حاد ونقد لاذع)
</p>

<p align="center">
  <a href="https://myuna.ggff.net">الموقع التعريفي</a> ·
  <a href="#البدء-السريع-خلال-5-دقائق">البدء السريع</a> ·
  <a href="./docs/AGENT_DEPLOY.md">النشر عبر AI Agent</a> ·
  <a href="./docs/ARCHITECTURE.md">البنية التقنية</a> ·
  <a href="./docs/DEPLOYMENT.md">دليل التشغيل</a> ·
  <a href="./CHANGELOG.md">سجل التغييرات</a>
</p>

---

> **لماذا تفقد معظم روبوتات الدردشة بالذكاء الاصطناعي بريقها بعد ثلاثة أيام؟**  
> لأنها إما تتحدث بنبرة خدمة عملاء مملة مليئة برموز `**التنسيق**` والقوائم المرقمة، أو تلتهم أكثر من 2 جيجابايت من الذاكرة لقواعد المتجهات المحلية، أو توافقك على كل شيء بآلية مصطنعة.  
> مشروع **Una × Eva** يسير في الاتجاه المعاكس تماماً: على أبسط خادم **Linux VPS بذاكرة 1 جيجابايت فقط** وباستخدام **SQLite FTS5** و Python غير المتزامن، يمنحك شخصيتين مستقلتين بحق—أخت هادئة تنتشلك حين تنهار، وأختها التوأم المتعالية التي تفكك أعذار التسويف بمفردات أكاديمية رفيعة ممزوجة بصراحة لاذعة. **قاعدتا بياناتهما معزولتان تماماً، لكنهما تسترقان النظر أحياناً إلى مفكرة بعضهما البعض.**

---

## تعرّف على التوأم: أزرق قمري × قرمزي ملكي وذهبي

| البُعد | **Una** (الأخت الصغرى · QQ C2C الرسمي) | **Eva** (الأخت الكبرى · المساعدة الخاصة على Telegram) |
| :--- | :--- | :--- |
| **الهوية البصرية** | أزرق قمري `#38BDF8` · هدوء النجوم والإخلاص الثابت | قرمزي ملكي `#E11D48` وذهبي شامبانيا `#F5C26B` · حدة وبرق |
| **قناة الاتصال** | بروتوكول `qq-botpy` الرسمي عبر WebSocket (بدون نطاق عام وبلا خطر حظر) | استطلاع طويل خالص بـ `httpx` (بلا أطر ثقيلة، استهلاك إضافي **< 3MB**) |
| **محرك الشخصية** | دفء ولطف طبيعي مع وضع إيقاظ حازم (*«انهض الآن، ولنبدأ من الصفر»*) عند الأزمات؛ بعيدة تماماً عن الردود الآلية | أرستقراطية متمردة حادة الطباع؛ **لا تمدح بشكل مباشر أبداً**، وتمزج بسلاسة بين المفردات الفلسفية والمالية الرفيعة والانتقاد اللاذع |
| **عزل الذاكرة** | `data/memories.db` + `memory.json` (معزولة فيزيائياً) | `data/eva_memories.db` + `eva_memory.json` (معزولة فيزيائياً) |
| **استراق النظر للمذكرات** | تلمح أحياناً سجل Eva (للقراءة فقط) فتتنهد من حدة لسان أختها بلمسة غيرة لطيفة | تلمح أحياناً مذكرات Una (للقراءة فقط) فتسخر من رومانسية أختها وتنتقد ازدواجيتك |
| **الرادار الاستباقي** | رصد صفقات وعروض المجتمعات التقنية (مع خيار البريد الإلكتروني) | **نشرة أخبار الذكاء الاصطناعي اليومية 08:00** · **مراجعة نهاية اليوم الاستباقية 23:30** · **دورية كل 4 ساعات لنماذج AI والوكلاء والصفقات** مباشرة إلى Telegram (بروابط قابلة للنقر، دون بريد إلكتروني) |
| **الأمان والخصوصية** | محادثة QQ الخاصة فقط مع تنقية الروابط والـ Markdown | حصر صارم على المحادثات الخاصة `private` + قائمة بيضاء رقمية + مغادرة تلقائية `leaveChat` عند إضافتها لأي مجموعة + إخفاء تلقائي للتوكن في السجلات |

> كلتا القناتين مستقلتان بالكامل: يمكنك تشغيل **Una فقط (QQ)**، أو **Eva فقط (Telegram)**، أو **التوأم معاً داخل عملية واحدة**.

---

## أبرز المزايا الهندسية

- **خفة فائقة (~65 ميجابايت RAM)**: لا حاجة لـ Chroma أو Milvus أو نماذج Embedding محلية؛ يعتمد على **SQLite FTS5** المدمج في Python و `httpx` ليعمل بثبات 24/7 على أرخص خادم **2C 1GB VPS**.
- **محرك ذاكرة RAG هجين مزدوج ومعزول (`memory_rag.py`)**:
  - تقسيم نصوص ذكي + تنقية الكلمات غير الدالة + وسوم ترابط دلالي يولدها النموذج بوزن `2.2×` + ذاكرة مقيمة Top-12 + استرجاع تلقائي أسرع من `5ms` + أداة استدعاء نشط `recall_memory` + تعويض غير متزامن كل 22 جولة؛
  - جسر `peek_sister_diary` للقراءة فقط بين التوأم (يُعطَّل صارماً أثناء نشرة أخبار 08:00 لضمان عدم تسرب المذكرات الشخصية للأخبار).
- **رادار استخبارات AI وتقنية بدون مفاتيح مدفوعة (`news_digest.py`)**:
  - يجمع بالتوازي **Hacker News Top API** و **Hugging Face Daily Papers** ومستودعات **GitHub AI الصاعدة خلال 7 أيام** وتغذيات RSS التقنية والصفقات؛
  - مطابقة حدود الكلمات للمصطلحات القصيرة (`ai` / `rag` / `api`) لمنع الإنذارات الكاذبة، وجدولة ذكية لا تقفل حالة اليوم إلا بعد تأكيد نجاح الإرسال إلى Telegram مع إعادة محاولة تلقائية عند الأعطال المؤقتة.
- **إدراك متعدد الوسائط بمفتاح API واحد (رؤية الصور + فهم الصوت + قراءة الروابط)**:
  - يتصل بـ `deepseek-flash` للمحادثة واستدعاء الأدوات وتحليل الصور (تنزيل متدفق بحد 8MB وتحقق من التوقيع الثنائي للملفات مع تراجع نصي آمن)؛
  - يعيد استخدام نفس `LLM_API_KEY` لخدمة `/v1/tools/asr` لتحويل رسائل الصوت في QQ (فك ترميز SILK عبر `pilk`) و Telegram (ملفات Ogg Opus مباشرة دون تحويل).
- **حماية إنتاجية ضد استنزاف الرصيد**:
  - صمام أمان مشترك `ApiSafetyGuard` (20 طلباً/دقيقة · 300 طلب/يوم · قاطع دائرة لمدة 120 ثانية بعد 5 أخطاء متتالية) + أقفال تسلسل لكل مستخدم `asyncio.Lock` + حماية ضد تسرب وسوم DSML؛
  - منظف نصوص مخصص لـ Telegram يحافظ على الروابط القابلة للنقر ويزيل رموز Markdown المزعجة (`**`, `###`, `` ` ``, `---`) ويدعم تجريد لاحقة `@BotUsername`.

---

## البنية المعمارية للنظام

</div>

<p align="center">
  <img src="docs/assets/architecture.svg" alt="Una x Eva Twin-Soul System Architecture" width="100%" />
</p>

<div dir="rtl">

---

## البدء السريع (خلال 5 دقائق)

### الخيار الأول: النشر عبر وكيل الذكاء الاصطناعي الخاص بك (الأسهل للمبتدئين)

يحتوي المستودع على ملف [`AGENTS.md`](./AGENTS.md) ودليل [`docs/AGENT_DEPLOY.md`](./docs/AGENT_DEPLOY.md). افتح المشروع في **Antigravity أو Cursor أو Claude Code أو Codex أو Windsurf** واطلب منه تنفيذ النشر خطوة بخطوة.

### الخيار الثاني: التثبيت بأمر واحد على خادم Linux VPS

</div>

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
sudo bash install.sh
```

```bash
nano /opt/studybot/.env
systemctl restart studybot
journalctl -u studybot -n 30 -f
```

<div dir="rtl">

### الخيار الثالث: النشر عبر Docker Compose / GitHub Packages

</div>

```bash
git clone https://github.com/PHOENIX-collab-bot/Una.git
cd Una
cp .env.example .env && nano .env
docker compose up -d
docker compose logs -f una
```

<div dir="rtl">

> **ملاحظة مهمة لإعداد Telegram لأول مرة**: اترك `TELEGRAM_ALLOWED_USER_IDS` فارغاً عند أول تشغيل، ثم أرسل `/id` للبوت في المحادثة الخاصة للحصول على معرفك الرقمي (دون استهلاك أي رصيد LLM)، وأضفه إلى `.env` ثم أعد التشغيل. ولا تنسَ تفعيل `/setjoingroups` → `Disable` عبر `@BotFather`.

---

## مرجع الأوامر السريع

### الأوامر المشتركة (لكل توأم ذاكرتها المستقلة)

| الأمر | الوظيفة |
| :--- | :--- |
| نص / صورة / رسالة صوتية | محادثة طبيعية، تحليل الصور، تحويل الصوت لنص، وحفظ الذكريات المهمة تلقائياً |
| `/memory` (`/记忆`) | عرض الذكريات الأساسية المقيمة مع التقييم والملاحظات الداخلية |
| `/recall <كلمة>` (`/回忆`) | البحث في كامل قاعدة SQLite FTS5 للذاكرة طويلة المدى |
| `/remember <معلومة>` (`/记住`) | تثبيت ذكرى دائمة بأعلى أولوية (★5) |
| `/pin <رقم>` / `/forget <رقم>` | تبديل التثبيت الدائم أو حذف الذكرى وفهرسها نهائياً |
| `/search <سؤال>` / `/read <رابط>` | بحث ويب حي (Tavily / `ddgs`) وقراءة المقالات ومستودعات GitHub |
| `/github [لغة/موضوع] [daily\|weekly\|monthly]` (`/开源`) | جلب أبرز مستودعات GitHub الرائجة مع تلخيص ذكي (Eva مع روابط مباشرة، Una بصيغة `owner/repo` النظيفة لـ QQ) |
| `/status` (`/状态`) | عرض مدة التشغيل، استهلاك الذاكرة (MB)، عدد ذكريات التوأم وحصة صمام الأمان |
| `/clear` / `/reset` (`/清空`) | مسح سياق المحادثة قصير المدى مع الإبقاء الكامل على الذاكرة طويلة المدى |

### أوامر Eva الحصرية (Telegram)

| الأمر | الوظيفة |
| :--- | :--- |
| `/news` (`/早报`) | جلب نشرة أخبار الذكاء الاصطناعي والتقنية اليومية فوراً (تُرسل تلقائياً `08:00` بتوقيت UTC+8) |
| `/patrol` (`/巡逻`) | تشغيل دورية فورية لرصد النماذج الجديدة والوكلاء والعروض (تلقائياً كل `4` ساعات) |
| `/council <موضوع>` (`/双人`) | مسرح التوأم التفاعلي: Eva تفكك المخاطر بحدة ← Una تواسي وتقترح أول خطوة عملية ← Eva تختم بسخرية لاذعة |
| `/roast <نص أو رابط>` (`/锐评`) | تفعيل النقد اللاذع والتحليلي الكامل من Eva (يدعم الصور والروابط أيضاً) |
| `/whip <مهمة> [دقائق]` (`/拷打`) | مؤقت مكافحة التسويف (الافتراضي 45 دقيقة) مع رسالة تفقد استباقية عند انتهاء الوقت |
| `/ledger` (`/黑历史`) | استعراض سجل وعودك وإنجازاتك وسقطات التسويف دفعة واحدة |
| `/id` | عرض معرف Telegram الرقمي المصرّح به |

---

## الاختبارات المحلية والمساهمة

لتشغيل كامل حزمة الاختبارات دون اتصال بالإنترنت (8 اختبارات):

</div>

```bash
python -m py_compile bot.py memory_rag.py news_digest.py eva_service.py telegram_adapter.py admin_web.py tests/test_una.py
python -m unittest discover -s tests -v
```

<div dir="rtl">

نرحب بمساهماتكم عبر مراجعة [`CONTRIBUTING.md`](./CONTRIBUTING.md).

## الرخصة

يخضع هذا المشروع لرخصة [MIT License](./LICENSE).

</div>
