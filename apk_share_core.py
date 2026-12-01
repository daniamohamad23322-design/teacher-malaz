"""يختبر الشيفرة الحقيقية لنسخ/فحص ملف APK (native/ApkShareCore.java.txt) بعد ترجمتها بـ javac وتشغيلها على ملفات ZIP/APK مُولَّدة بمولّد مستقل (zipfile في بايثون).
يتحقق: APK سليم يُقبل وتُنسخ نسخة مطابقة بايتاً ببايت (SHA-256 يحسبه بايثون مستقلاً)، وكل أنواع الملفات الفاسدة تُرفض برمز واضح.
تنبيه: لا يستطيع تشغيل كود أندرويد (FileProvider/Intent) — ذلك يُفحص في CI بالبناء وعلى الجهاز."""
import hashlib, os, shutil, subprocess, sys, tempfile, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
fails = 0
def check(name, cond, detail=''):
    global fails
    if not cond: fails += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail)[:300] if detail and not cond else ''))

work = tempfile.mkdtemp(prefix='apkshare_')
src = os.path.join(work, 'src', 'com', 'malaz', 'teacher', 'app'); os.makedirs(src)
core = open(os.path.join(ROOT, 'native', 'ApkShareCore.java.txt'), encoding='utf-8').read().replace('__PKG__', 'com.malaz.teacher.app')
open(os.path.join(src, 'ApkShareCore.java'), 'w', encoding='utf-8').write(core)
shutil.copy(os.path.join(HERE, 'ApkShareCoreCheck.java'), src)
classes = os.path.join(work, 'classes'); os.makedirs(classes)
javac = shutil.which('javac')
cmd = [javac] if javac else ['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main']
r = subprocess.run(cmd + ['-encoding', 'UTF-8', '-d', classes, os.path.join(src, 'ApkShareCore.java'), os.path.join(src, 'ApkShareCoreCheck.java')], capture_output=True, text=True)
check('ترجمة ApkShareCore.java بـ javac', r.returncode == 0, r.stderr)
if r.returncode: sys.exit(1)

fx = os.path.join(work, 'fx'); os.makedirs(fx)
def mk(name, entries, mode=zipfile.ZIP_DEFLATED):
    with zipfile.ZipFile(os.path.join(fx, name), 'w', mode) as z:
        for n, d in entries: z.writestr(n, d)
rnd = os.urandom
apk_like = [('AndroidManifest.xml', rnd(3000)), ('classes.dex', rnd(40000)), ('resources.arsc', rnd(9000)), ('res/layout/a.xml', rnd(500)), ('META-INF/MANIFEST.MF', b'Manifest-Version: 1.0\n')]
mk('good.apk', apk_like)
mk('good_multidex.apk', apk_like + [('classes2.dex', rnd(20000)), ('classes10.dex', rnd(100))])
mk('nomanifest.apk', [e for e in apk_like if e[0] != 'AndroidManifest.xml'])
mk('nodex.apk', [e for e in apk_like if e[0] != 'classes.dex'])
mk('notanapk.apk', [('readme.txt', b'hello'), ('data.bin', rnd(100))])
with zipfile.ZipFile(os.path.join(fx, 'big.apk'), 'w', zipfile.ZIP_STORED) as z:   # ~24 MB: يتحقق من النسخ المتدفق
    z.writestr('AndroidManifest.xml', rnd(5000)); z.writestr('classes.dex', rnd(24 * 1024 * 1024))
open(os.path.join(fx, 'empty.apk'), 'wb').close()
open(os.path.join(fx, 'text.apk'), 'wb').write(b'this is just text, not a zip archive\n' * 200)
good = open(os.path.join(fx, 'good.apk'), 'rb').read()
open(os.path.join(fx, 'truncated.apk'), 'wb').write(good[:len(good) // 2])
open(os.path.join(fx, 'html.apk'), 'wb').write(b'<!doctype html><html><body>404 Not Found</body></html>' * 50)

r = subprocess.run(['java', '-cp', classes, 'com.malaz.teacher.app.ApkShareCoreCheck', fx], capture_output=True, text=True)
check('تشغيل المُشغِّل بلا استثناء غير متوقع', r.returncode == 0, r.stderr)
res = {}
for line in r.stdout.splitlines():
    p = line.split('|'); res[p[0]] = p[1:]
def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for ch in iter(lambda: f.read(1 << 20), b''): h.update(ch)
    return h.hexdigest()

for name in ['good.apk', 'good_multidex.apk', 'big.apk']:
    v = res.get(name, [])
    path = os.path.join(fx, name); outp = os.path.join(fx, 'out', name)
    check(f'{name}: يُقبل كـ APK سليم', v[:1] == ['OK'], v)
    if v[:1] == ['OK']:
        check(f'{name}: SHA-256 من جافا = SHA-256 المحسوب مستقلاً في بايتون', v[1] == sha(path), (v[1], sha(path)))
        check(f'{name}: الحجم مطابق', int(v[2]) == os.path.getsize(path))
        check(f'{name}: النسخة المشاركة مطابقة بايتاً ببايت للأصل', os.path.exists(outp) and sha(outp) == sha(path) and os.path.getsize(outp) == os.path.getsize(path))
        check(f'{name}: النسخة تُفتح كـ ZIP وتحوي AndroidManifest.xml وclasses.dex', zipfile.ZipFile(outp).testzip() is None and {'AndroidManifest.xml', 'classes.dex'} <= set(zipfile.ZipFile(outp).namelist()))
for name, code in [('empty.apk', 'EMPTY_FILE'), ('text.apk', 'NOT_ZIP'), ('html.apk', 'NOT_ZIP'), ('truncated.apk', 'CORRUPT_ZIP'),
                   ('nomanifest.apk', 'NO_MANIFEST'), ('nodex.apk', 'NO_DEX'), ('notanapk.apk', 'NO_MANIFEST'), ('missing', 'NOT_FOUND')]:
    v = res.get(name, [])
    check(f'{name}: يُرفض بالرمز {code}', v == ['ERR', code], v)
    if name != 'missing': check(f'{name}: لا يُنشأ ملف للمشاركة', not os.path.exists(os.path.join(fx, 'out', name)))
check('لا يبقى أي ملف .part بعد النسخ', res.get('part-files') == ['0'], res.get('part-files'))
check('إعادة النسخ فوق نسخة قديمة تعمل (نسخة مطابقة)', sha(os.path.join(fx, 'out', 'good.apk')) == sha(os.path.join(fx, 'good.apk')))
check('كشف التثبيت المقسّم (App Bundle)', res.get('splits') == ['false', 'false', 'true'], res.get('splits'))
check('اسم الملف الآمن', res.get('safe') == ['malaz_teacher_1.0_.apk', 'malaz-teacher.apk', 'x.apk'], res.get('safe'))
check('نوع MIME = application/vnd.android.package-archive', res.get('mime') == ['application/vnd.android.package-archive'], res.get('mime'))

# اتساق الملفات الأصلية مع ما يتوقعه CI/الإعداد
plug = open(os.path.join(ROOT, 'native', 'ApkSharePlugin.java.txt'), encoding='utf-8').read()
check('الإضافة تستعمل MIME من ApkShareCore وتضبطه على Intent', 'send.setType(ApkShareCore.MIME)' in plug)
check('الإضافة: ACTION_SEND + EXTRA_STREAM + صلاحية قراءة + ClipData + chooser', all(x in plug for x in ['Intent.ACTION_SEND', 'Intent.EXTRA_STREAM', 'FLAG_GRANT_READ_URI_PERMISSION', 'ClipData.newRawUri', 'Intent.createChooser']))
check('الإضافة: تستعمل FileProvider وauthority = ‎${package}.apkshare', 'FileProvider.getUriForFile(ctx, pkg + ".apkshare"' in plug)
check('الإضافة: تقرأ APK المثبّت من ApplicationInfo.sourceDir', 'ai.sourceDir' in plug)
check('الإضافة: لا رابط ولا http في المشاركة', 'http' not in plug.lower())
check('MainActivity يسجّل الإضافتين', 'registerPlugin(ApkSharePlugin.class)' in open(os.path.join(ROOT, 'native', 'MainActivity.java.txt')).read() and 'registerPlugin(PrintHtmlPlugin.class)' in open(os.path.join(ROOT, 'native', 'MainActivity.java.txt')).read())
paths = open(os.path.join(ROOT, 'native', 'apk_share_paths.xml'), encoding='utf-8').read()
check('مسارات FileProvider: cache/shared_apk فقط', '<cache-path name="shared_apk" path="shared_apk/"' in paths and paths.count('-path ') == 1)
shutil.rmtree(work, ignore_errors=True)
print(f'\nالنتيجة: {"نجحت كل الفحوص" if not fails else str(fails) + " فشل"}')
sys.exit(1 if fails else 0)
