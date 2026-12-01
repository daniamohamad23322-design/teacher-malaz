"""اختبار زر «مشاركة التطبيق» (JavaScript) بمحاكاة إضافات Capacitor في Chromium:
- أندرويد: يستدعي ApkShare.shareInstalledApk بنوع application/vnd.android.package-archive، ولا يستدعي Share/wa.me/رابط أبداً.
- الأخطاء: رسالة واضحة لكل رمز خطأ، ولا يوجد رجوع لرابط.
- المتصفح: رسالة مناسبة، ولا استدعاء لإضافة APK.
- عدم كسر مشاركة الصور وPDF وExcel والنسخ الاحتياطية (navigator.share بملفات + تنزيل blob).
تنبيه: يختبر منطق JavaScript فقط؛ نافذة المشاركة الحقيقية تحتاج جهاز أندرويد."""
import json, os, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); WWW = os.path.join(HERE, '..', 'www'); PORT = 8791
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
fails = 0
def check(name, cond, detail=''):
    global fails
    if not cond: fails += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail)[:400] if detail and not cond else ''))

APK_MIME = 'application/vnd.android.package-archive'
STUB = """
(function(){
  var st = { apkCalls: [], shareCalls: [], writes: [], opens: [], navShares: [], dialogs: [] };
  window.__st = st;
  window.__apk = { mode: 'ok', delay: 0 };
  var ok = function(v){ return Promise.resolve(v === undefined ? {} : v); };
  var apk = {
    shareInstalledApk: function(o){
      st.apkCalls.push(o);
      var m = window.__apk.mode;
      return new Promise(function(res, rej){
        setTimeout(function(){
          if(m === 'ok') res({ shared: true, fileName: 'malaz-teacher-1.0.apk', size: 12582912, sha256: 'ab'.repeat(32), mimeType: 'application/vnd.android.package-archive', packageName: 'com.malaz.teacher.app', versionName: '1.0', versionCode: 7 });
          else if(m === 'wrongmime') res({ shared: true, fileName: 'x.apk', size: 1, sha256: 'a', mimeType: 'text/html' });
          else if(m === 'notshared') res({});
          else if(m === 'unimpl'){ var e = new Error('"ApkShare" plugin is not implemented on android'); e.code = 'UNIMPLEMENTED'; rej(e); }
          else if(m === 'throwplain') rej(new Error('boom'));
          else { var e2 = new Error('native ' + m); e2.code = m; rej(e2); }
        }, window.__apk.delay);
      });
    }
  };
  var plugins = {
    ApkShare: apk,
    Filesystem: { writeFile: function(o){ st.writes.push(o.path); return ok({ uri: 'file:///cache/' + o.path }); }, rmdir: function(){ return ok(); } },
    Share: { share: function(o){ st.shareCalls.push(o); return ok(); } },
    LocalNotifications: { checkPermissions: function(){ return ok({ display: 'denied' }); }, requestPermissions: function(){ return ok({ display: 'denied' }); } },
    App: { addListener: function(){ return ok({ remove: function(){} }); }, exitApp: function(){ return ok(); } },
    PrintHtml: { print: function(){ return ok(); } }
  };
  window.Capacitor = { isNativePlatform: function(){ return true; }, getPlatform: function(){ return 'android'; }, registerPlugin: function(n){ return plugins[n] || {}; } };
})();
"""
BROWSER_STUB = """
(function(){
  var st = { navShares: [], opens: [] }; window.__st = st;
  navigator.share = function(o){ st.navShares.push(o); return Promise.resolve(); };
  window.open = function(u){ st.opens.push(String(u)); return null; };
})();
"""

def new_page(p, native=True):
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}); page = ctx.new_page()
    errs = []; dialogs = []
    page.on('pageerror', lambda e: errs.append(str(e)[:200]))
    page.on('dialog', lambda d: (dialogs.append({'type': d.type, 'msg': d.message}), d.accept() if page.__dict__.get('_accept', True) else d.dismiss()))
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.fulfill(status=200, content_type='application/json', body='[]'))
    ctx.add_init_script(STUB if native else BROWSER_STUB)
    page.goto(f'http://127.0.0.1:{PORT}/index.html'); page.wait_for_timeout(900)
    return b, ctx, page, errs, dialogs
toast = lambda page: page.evaluate("document.getElementById('toast').textContent")

with sync_playwright() as p:
    # ===== 1) أندرويد: نجاح =====
    b, ctx, page, errs, dialogs = new_page(p)
    check('الجسر: MALAZ_NATIVE وMalazApkShare.available', page.evaluate("window.MALAZ_NATIVE === true && window.MalazApkShare.available === true"))
    check('الجسر: نوع الملف المعلن = application/vnd.android.package-archive', page.evaluate("window.MalazApkShare.mime") == APK_MIME)
    check('الزر موجود في الإعدادات ويستدعي shareAppToTeachers', page.evaluate("!!document.querySelector('.setting-menu-item[onclick*=\"shareAppToTeachers\"]')"))
    page.evaluate("document.querySelector('.setting-menu-item[onclick*=\"shareAppToTeachers\"]').click()"); page.wait_for_timeout(500)
    st = page.evaluate("window.__st")
    check('الزر: استدعاء إضافة ApkShare مرة واحدة', len(st['apkCalls']) == 1, st['apkCalls'])
    c = st['apkCalls'][0] if st['apkCalls'] else {}
    check('الطلب: mimeType = application/vnd.android.package-archive', c.get('mimeType') == APK_MIME, c)
    check('الطلب: نص المشاركة بلا أي رابط (لا http ولا netlify ولا github)', not any(x in (c.get('text', '') + c.get('title', '')).lower() for x in ['http', 'netlify', 'github', 'wa.me']), c.get('text'))
    check('لا استدعاء لإضافة Share ولا navigator.share (لا رابط)', st['shareCalls'] == [], st['shareCalls'])
    check('لا كتابة ملفات في الكاش من الواجهة (الملف يُجهَّز أصلياً من APK المثبّت)', st['writes'] == [], st['writes'])
    t = toast(page); check('رسالة النجاح تذكر اسم الملف وحجمه', 'malaz-teacher-1.0.apk' in t and '12.0' in t, t)
    check('لا نوافذ تنبيه عند النجاح', dialogs == [], dialogs)
    check('نجاح: لا أخطاء JavaScript', not errs, errs)

    # ===== 2) منع الضغط المزدوج =====
    page.evaluate("window.__apk.delay = 600; window.__st.apkCalls.length = 0")
    page.evaluate("shareAppToTeachers(); shareAppToTeachers(); shareAppToTeachers();"); page.wait_for_timeout(1000)
    check('ضغطات متتالية سريعة = استدعاء واحد فقط', len(page.evaluate("window.__st.apkCalls")) == 1, len(page.evaluate("window.__st.apkCalls")))
    page.evaluate("window.__apk.delay = 0")

    # ===== 3) رسائل الأخطاء (كل رمز) =====
    cases = {
        'SPLIT_APK': 'حزم مقسّمة', 'NOT_ZIP': 'ليس ملف APK سليماً', 'CORRUPT_ZIP': 'تالف', 'NO_MANIFEST': 'AndroidManifest', 'NO_DEX': 'classes.dex',
        'EMPTY_FILE': 'فارغ', 'NOT_FOUND': 'تعذّر العثور', 'IO_ERROR': 'مساحة تخزين', 'COPY_MISMATCH': 'لا تطابق', 'INVALID_APK': 'التحقق', 'NO_SHARE_TARGET': 'لا يوجد على الجهاز تطبيق',
        'unimpl': 'غير موجودة في هذه النسخة', 'throwplain': 'تعذّر فتح قائمة المشاركة', 'WEIRD_CODE': 'تعذّرت مشاركة ملف التطبيق', 'wrongmime': 'تعذّر فتح قائمة المشاركة', 'notshared': 'تعذّر فتح قائمة المشاركة'}
    for mode, frag in cases.items():
        page.evaluate("([m]) => { window.__apk.mode = m; window.__st.apkCalls.length = 0; window.__st.shareCalls.length = 0; }", [mode]); dialogs.clear()
        page.evaluate("shareAppToTeachers()"); page.wait_for_timeout(350)
        st = page.evaluate("window.__st")
        msg = dialogs[0]['msg'] if dialogs else ''
        check(f'خطأ {mode}: تظهر رسالة واضحة فيها «{frag}»', len(dialogs) == 1 and dialogs[0]['type'] == 'alert' and frag in msg, dialogs)
        check(f'خطأ {mode}: لا رجوع لرابط (Share/navigator.share/wa.me)', st['shareCalls'] == [] and len(st['apkCalls']) == 1)
        check(f'خطأ {mode}: ظهر تنبيه قصير أيضاً', 'تعذّرت مشاركة التطبيق' in toast(page), toast(page))
    check('أخطاء: لا أخطاء JavaScript غير معالجة', not errs, errs)
    page.evaluate("window.__apk.mode = 'ok'; window.__st.apkCalls.length = 0"); dialogs.clear()
    page.evaluate("shareAppToTeachers()"); page.wait_for_timeout(350)
    check('بعد الأخطاء: المشاركة تعمل من جديد (لا تعلق حالة الانشغال)', len(page.evaluate("window.__st.apkCalls")) == 1 and dialogs == [])

    # ===== 4) عدم كسر مشاركة الصور وPDF وExcel والنسخ الاحتياطية =====
    page.evaluate("window.__st.apkCalls.length = 0; window.__st.shareCalls.length = 0; window.__st.writes.length = 0")
    page.evaluate("""async () => {
      const f1 = new File([new Uint8Array([137,80,78,71])], 'card.png', {type:'image/png'});
      const f2 = new File([new Uint8Array([37,80,68,70])], 'report.pdf', {type:'application/pdf'});
      await navigator.share({ files: [f1, f2], title: 'ملفات' });
    }"""); page.wait_for_timeout(300)
    st = page.evaluate("window.__st")
    check('مشاركة صورة + PDF: تمر عبر Share.share بملفات (2)', len(st['shareCalls']) == 1 and len(st['shareCalls'][0].get('files', [])) == 2, st['shareCalls'])
    check('مشاركة الصور/PDF: لا تلمس إضافة APK', st['apkCalls'] == [])
    page.evaluate("window.__st.shareCalls.length = 0; window.__st.writes.length = 0")
    for fname, mime in [('students.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'), ('backup.json', 'application/json'), ('data.csv', 'text/csv')]:
        page.evaluate("""([n,m]) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([new Uint8Array([80,75,3,4])], {type:m})); a.download = n; document.body.appendChild(a); a.click(); a.remove(); }""", [fname, mime]); page.wait_for_timeout(300)
    st = page.evaluate("window.__st")
    check('تنزيل Excel/نسخة احتياطية/CSV: 3 ملفات عبر Share.share', len(st['shareCalls']) == 3 and all(len(s.get('files', [])) == 1 for s in st['shareCalls']), st['shareCalls'])
    check('التنزيلات: أسماء الملفات محفوظة', sorted(w.split('/')[-1] for w in st['writes']) == ['backup.json', 'data.csv', 'students.xlsx'], st['writes'])
    check('التنزيلات: لا تلمس إضافة APK', st['apkCalls'] == [])
    check('الملفات: لا أخطاء JavaScript', not errs, errs)
    b.close()

    # ===== 5) المتصفح: لا مشاركة APK =====
    for accept in (False, True):
        b, ctx, page, errs, dialogs = new_page(p, native=False)
        page._accept = accept
        check('المتصفح: MalazApkShare.available = false وMALAZ_NATIVE غير معرّف', page.evaluate("window.MalazApkShare.available === false && !window.MALAZ_NATIVE"))
        r = page.evaluate("window.MalazApkShare.share()")
        check('المتصفح: share() يُعيد NOT_NATIVE برسالة مناسبة ولا يرمي', r.get('ok') is False and r.get('code') == 'NOT_NATIVE' and 'تطبيق أندرويد' in r.get('message', ''), r)
        dialogs.clear(); page.evaluate("shareAppToTeachers()"); page.wait_for_timeout(300)
        st = page.evaluate("window.__st")
        check(f'المتصفح: تظهر رسالة تشرح أن APK لأندرويد فقط (accept={accept})', len(dialogs) == 1 and dialogs[0]['type'] == 'confirm' and 'APK' in dialogs[0]['msg'] and 'أندرويد' in dialogs[0]['msg'], dialogs)
        if accept:
            check('المتصفح + الموافقة: يُشارَك رابط الموقع فقط (الميزة القديمة محفوظة)', len(st['navShares']) == 1 and st['navShares'][0].get('url', '').startswith('http'), st['navShares'])
        else:
            check('المتصفح + الرفض: لا يُشارَك شيء', st['navShares'] == [] and st['opens'] == [], st)
        check('المتصفح: لا أخطاء JavaScript', not errs, errs)
        b.close()

print(f'\nالنتيجة: {"نجحت كل الفحوص" if not fails else str(fails) + " فشل"}')
sys.exit(1 if fails else 0)
