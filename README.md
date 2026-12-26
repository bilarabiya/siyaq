<div align="center" dir="rtl">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/header-dark.png">
  <img alt="سياق" width="420" src="images/header-light.png">
</picture>

### مدقق إملائي يقرأ الجملة

<p align="center" dir="rtl">
<a href="https://github.com/bilarabiya/siyaq/releases/latest"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/version-dark.svg"><img alt="الإصدار" src="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/version-light.svg"></picture></a>
<a href="https://github.com/bilarabiya/siyaq/actions/workflows/test.yml"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/tests-dark.svg"><img alt="الاختبارات" src="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/tests-light.svg"></picture></a>
<a href="https://github.com/bilarabiya/siyaq/blob/main/LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/license-dark.svg"><img alt="الرخصة" src="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/license-light.svg"></picture></a>
<a href="https://bilarabiya.github.io/projects/siyaq/"><picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/page-dark.svg"><img alt="الشرح في الموقع" src="https://raw.githubusercontent.com/bilarabiya/.github/main/badges/siyaq/page-light.svg"></picture></a>
</p>

</div>

<div dir="rtl">

يكتشف الكلمة الصحيحة في غير مكانها، مثل «علي» في «حصل الطالب علي جائزة كبيرة من الجامعة في نهاية العام»، و«أن» في «وقال المصدر أن الاجتماع سيعقد غدا».

القاموس يفحص كل كلمة وحدها، و«علي» كلمة صحيحة، فلا يضع تحتها خطّا. أما سياقٌ فيقرأ الجملة كلها، ويعرف أي الصورتين تأتي فيها. تعلّم ذلك من نصوص عربية حرة. يعمل كله في جهازك، ولا يرسل شيئا.

</div>

<p align="center"><img alt="تصحيح «علي» إلى «على» من قائمة الزر الأيمن في لايبر أوفيس" src="images/demo.gif"></p>

<div dir="rtl">

## ما يكتشفه

1. الياء والألف المقصورة في آخر الكلمة: «علي» و«على».
2. همزة الألف: «لان» و«لأن».
3. الهاء والتاء المربوطة: «منصبة» و«منصبه».
4. «أن» بعد القول، وموضعها «إن»، والعكس.

## ما لا يكتشفه

1. ما يشك فيه، فهو يسكت إذا لم يطمئن. ويسكت أكثر في الجمل القصيرة، مثل «حصل علي جائزة» وحدها.
2. حرفا سقط أو تبدّل فصارت الكلمة كلمة أخرى، مثل «بيت» و«بين».

## كم يصيب

1. من 214 خطأ حقيقيا لا يراها قاموس [إملاء](https://github.com/bilarabiya/imla)، صحح 113، أي نحو نصفها، ولم يصحح خطأ منها إلى كلمة أخرى.
2. قرأنا 100 من علاماته على أخبار وكتب لم يرها من قبل: أصاب في 93، وأخطأ في 5، واثنتان لا يتضح صوابهما. ثم أصلحنا 3 من الخمس.
3. وقرأنا 45 علامة على «أن» و«إن»: أصاب في 42، وأخطأ في 2، وواحدة لا تتضح.
4. في 154 ألف كلمة من هذه النصوص وضع نحو علامتين في كل ألف كلمة.

كتبنا في الإصدار الأول أنه أصاب في 74 من 78 علامة. ثم قسناه على نصوص جديدة فأصاب في نحو 8 من كل 10. وهذا الإصدار أدق منه.

## في لايبر أوفيس

نزّل الملف المنتهي بـ <code dir="ltr">.oxt</code> من صفحة [الإصدارات](https://github.com/bilarabiya/siyaq/releases/latest) وافتحه، ثم أعد تشغيل البرنامج، واجعل لغة المستند العربية. يظهر الخط الأحمر المعتاد، والصواب في قائمة الزر الأيمن. و«تجاهل الكل» يسكت عن الكلمة نفسها وحدها.

ثبّت معه قاموس [إملاء](https://github.com/bilarabiya/imla)، فسياقٌ ليس بديلا عنه. وفي بعض أنظمة لينكس يحتاج لايبر أوفيس إلى حزمة بايثون الخاصة به. 

المدقق الكامل يعمل على لينكس في الأجهزة المعتادة (x86_64) من عام 2021 فصاعدا. جربناه على دبيان 12 و13، وأوبنتو 22.04 و24.04، وفيدورا 44، وآرتش. وفي غير ذلك يعمل بدلا منه مدقق أصغر ينظر إلى الكلمات المجاورة فقط.

## في برنامجك

</div>

```python
from siyaq.engine import open_best

for mark in open_best().check("حصل الطالب علي جائزة كبيرة من الجامعة في نهاية العام."):
    print(mark)
```

```js
import { open } from './js/siyaq.js';

const siyaq = await open('siyaq.gz');
siyaq.check('حصل علي جائزة');
```

<div dir="rtl">

## للمطورين

المدقق الأصغر لا يحتاج إلى شيء، ومنه نسخة جافا سكريبت لصفحات الويب. والمدقق الكامل مكتبة صغيرة بلغة رست، تُبنى في حاوية:

</div>

```sh
engine/build.sh
cp build/libsiyaq.so siyaq/
python3 pack.py
python3 measure.py
python3 -m unittest discover -s tests
```

<div dir="rtl">

في مجلد `judged` العلامات التي قسنا بها هذا الإصدار، وهي في `fresh.tsv`، والتي تعلّم منها، وهي في `fitting.tsv`، والأخطاء الحقيقية في جملها. وبرامج التعليم في `teach`، وللمدقق الأصغر `read.py` و `build.py`. والتصميم وخطوات التعليم في `docs/design.md`.

## الرخصة

الشفرة برخصة MIT. وما تعلّمه من ويكيبيديا وأخواتها وتاتويبا، والجمل في `judged`، برخصة [المشاع الإبداعي، النسبة والترخيص بالمثل 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ar). والمصادر في `siyaq/SOURCES.md` و `judged/SOURCES.md`.

جزء من [بالعربية](https://github.com/bilarabiya).

</div>
