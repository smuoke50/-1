# مَرسى

متجر عربي لتطبيقات الآيفون **مفتوحة المصدر فقط**. يعمل موقعاً ثابتاً على GitHub Pages، ويوفّر مصدراً لـ SideStore وAltStore.

لا يضم المتجر نسخاً معدّلة أو مقرصنة. كل تطبيق مشروع مفتوح المصدر، وملفاته تُسحب من صفحة إصدارات المشروع نفسه.

## كيف يحمي المستخدم

| الحماية | التنفيذ |
|---|---|
| مصدر الملف | رابط IPA يجب أن يبدأ بـ `https://github.com/<المشروع>/releases/download/`، وأي رابط آخر يُرفض |
| سلامة الملف | يُحمَّل كل IPA وتُحسب بصمة SHA-256، ويُقارن حجمه بما يعلنه GitHub |
| فترة تريّث | لا يُقبل إصدار عمره أقل من `minReleaseAgeDays` (٣ أيام افتراضياً) |
| إصدارات مستقرة | الإصدارات التجريبية والمسودات مستبعدة |
| الشفافية | معرّف الحزمة والإصدار وأقل iOS والصلاحيات تُقرأ من `Info.plist` داخل الملف وتُعرض للمستخدم |
| الموقع نفسه | سياسة CSP صارمة، بلا سكربتات خارجية ولا تتبع ولا ملفات تعريف، وكل النصوص تُدرج بـ `textContent` |

## بنية المشروع

```
data/catalog.json      القائمة المختارة يدوياً (تعدّلها أنت)
data/apps.json         ناتج المزامنة الذي تقرؤه الواجهة (لا تعدّله يدوياً)
altstore/source.json   مصدر SideStore / AltStore (ناتج آلي)
scripts/sync.py        المزامنة: إصدارات GitHub، البصمات، Info.plist، بحث App Store
scripts/validate.py    فحوص الأمان على القائمة والملفات الناتجة
tests/                 اختبارات المزامنة بملف IPA وهمي
index.html, assets/    الواجهة
```

## التشغيل

1. في إعدادات المستودع: **Settings ← Pages ← Source: GitHub Actions**.
2. ادمج هذا الفرع في `main`. يعمل workflow «Sync releases and deploy store» عند كل دفع إلى `main`، وكل يوم اثنين، أو يدوياً من تبويب Actions.
3. المتجر على `https://smuoke50.github.io/-1/`، ورابط المصدر `https://smuoke50.github.io/-1/altstore/source.json`.

إن تغيّر عنوان الموقع، فعدّل `store.url` في `data/catalog.json`.

## إضافة تطبيق

أضف عنصراً إلى `apps` في `data/catalog.json`:

```json
{
  "id": "my-app",
  "name": "My App",
  "developer": "اسم المطوّر",
  "category": "tools",
  "subtitle": "سطر واحد",
  "description": "وصف قصير",
  "repo": "owner/repo",
  "license": "MIT",
  "ipa": { "assetPattern": "\\.ipa$" },
  "appStore": { "match": "My App" }
}
```

- `ipa`: نمط اسم ملف IPA في إصدارات GitHub، أو `null` إن لم يكن للمشروع ملفات IPA.
- `appStore`: اسم التطبيق كما يظهر في App Store للحصول على الرابط والأيقونة الرسمية، أو `null`.
- يجب أن يكون التطبيق مفتوح المصدر، وأن يسمح ترخيصه بإعادة التوزيع.

ثم شغّل:

```sh
python3 scripts/validate.py
python3 -m unittest discover -s tests
python3 scripts/sync.py            # يحتاج اتصالاً بـ GitHub وApple
python3 scripts/sync.py --offline  # يعيد بناء الملفات دون شبكة
python3 -m http.server             # معاينة على http://localhost:8000
```

## ملاحظات

- التطبيقات التي تُثبَّت بحساب Apple مجاني تحتاج تجديداً كل ٧ أيام، ويتولاه SideStore.
- AltStore 2 قد يرفض تطبيقاً لا يعلن مصدرُه كل صلاحياته (entitlements). الملف الناتج يعلن صلاحيات الخصوصية من `Info.plist` فقط، لذلك SideStore هو الخيار الأساسي.
- بعض المشاريع لا تنشر ملفات IPA على GitHub، فتظهر بشارة «بانتظار التحقق» أو بزر App Store فقط.
