"""يفحص ملف APK الناتج من البناء (في GitHub Actions) قبل رفعه: أنه APK حقيقي، وأن ميزة «مشاركة التطبيق» الأصلية مُضمَّنة فيه فعلاً
(فئات الإضافة والتحقق ومزوّد الملفات ومسارات FileProvider وإعلان المزوّد في AndroidManifest بعد الدمج).
الاستعمال: python tests/verify_built_apk.py path/to/app.apk"""
import glob, hashlib, os, re, subprocess, sys, zipfile

if len(sys.argv) < 2: sys.exit('usage: verify_built_apk.py APK')
apk = sys.argv[1]
fails = 0
def check(name, cond, detail=''):
    global fails
    if not cond: fails += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail)[:300] if detail and not cond else ''))

check('الملف موجود وغير فارغ', os.path.isfile(apk) and os.path.getsize(apk) > 0)
head = open(apk, 'rb').read(4)
check('يبدأ بتوقيع ZIP (PK\\x03\\x04)', head == b'PK\x03\x04', head)
try:
    z = zipfile.ZipFile(apk)
except zipfile.BadZipFile:
    check('أرشيف ZIP قابل للفتح', False, 'not a zip file')
    sys.exit(1)
check('أرشيف سليم (testzip)', z.testzip() is None)
names = z.namelist()
check('يحوي AndroidManifest.xml', 'AndroidManifest.xml' in names)
dexes = [n for n in names if re.fullmatch(r'classes\d*\.dex', n)]
check('يحوي classes.dex', len(dexes) > 0, names[:20])
check('يحوي resources.arsc', 'resources.arsc' in names)
dex = b''.join(z.read(n) for n in dexes)
for s in [b'ApkSharePlugin', b'ApkShareCore', b'ApkFileProvider', b'application/vnd.android.package-archive', b'shared_apk', b'.apkshare', b'shareInstalledApk', b'getPackageArchiveInfo']:
    check(f'الشيفرة المترجمة تحوي «{s.decode()}»', s in dex)
arsc = z.read('resources.arsc') if 'resources.arsc' in names else b''
check('مسارات FileProvider (apk_share_paths) مُضمَّنة في الموارد', b'apk_share_paths' in arsc or 'apk_share_paths'.encode('utf-16-le') in arsc or any('apk_share_paths' in n for n in names))
check('ملفات الويب مُضمَّنة (index.html وapp-bridge.js)', 'assets/public/index.html' in names and 'assets/public/app-bridge.js' in names)
bridge = z.read('assets/public/app-bridge.js').decode('utf-8', 'ignore') if 'assets/public/app-bridge.js' in names else ''
check('app-bridge.js المضمَّن يحوي جسر ApkShare', "registerPlugin('ApkShare')" in bridge and 'application/vnd.android.package-archive' in bridge)

home = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or ''
tools = sorted(glob.glob(os.path.join(home, 'build-tools', '*', 'aapt2'))) if home else []
if tools:
    out = subprocess.run([tools[-1], 'dump', 'xmltree', '--file', 'AndroidManifest.xml', apk], capture_output=True, text=True)
    t = out.stdout
    check('aapt2: قراءة AndroidManifest بعد الدمج', out.returncode == 0, out.stderr)
    check('Manifest: مزوّد ApkFileProvider معلَن', 'ApkFileProvider' in t, t[-500:])
    check('Manifest: authority ينتهي بـ .apkshare', re.search(r'authorities.*\.apkshare', t) is not None, t[-500:])
    check('Manifest: exported=false وgrantUriPermissions=true للمزوّد', re.search(r'ApkFileProvider.*?exported[^\n]*0x0', t, re.S) is not None and 'grantUriPermissions' in t)
    check('Manifest: مرجع مسارات FileProvider', 'FILE_PROVIDER_PATHS' in t)
    b = subprocess.run([tools[-1], 'dump', 'badging', apk], capture_output=True, text=True).stdout
    print('badging:', (b.splitlines() or [''])[0])
else:
    print('WARN: aapt2 غير متاح (ANDROID_HOME غير مضبوط) — تخطّي فحص AndroidManifest المدموج')

h = hashlib.sha256(open(apk, 'rb').read()).hexdigest()
print(f'SHA-256 {h}  size={os.path.getsize(apk)}  {os.path.basename(apk)}')
print('(هذا هو SHA-256 الذي ستعرضه مشاركة التطبيق داخل التطبيق في سجل console لنسخة مبنية من هذا الملف)')
sys.exit(1 if fails else 0)
