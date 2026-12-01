"""اختبار منطق الجسر الأصلي (جدولة التنبيهات + زر الرجوع) بمحاكاة إضافات Capacitor، + شريط الاتصال + العمل دون إنترنت الحقيقي بالـ Service Worker
+ الخطوط (3 أوزان فقط) + منع تحديد النص.
تنبيه: يختبر منطق JavaScript فقط؛ سلوك أندرويد الفعلي (AlarmManager، وضع توفير الطاقة) غير قابل للاختبار هنا."""
import json, os, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__)); WWW = os.path.join(HERE, '..', 'www'); PORT = 8783
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
fails = 0
def check(name, cond, detail=''):
    global fails
    if not cond: fails += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail)[:300] if detail and not cond else ''))
SESSION = "{access_token:'a',refresh_token:'r',expires_at:Math.floor(Date.now()/1000)+3600,email:'t@t.com'}"

STUB = """
(function(){
  var perm = %s;
  var st = { schedules: [], pending: [], cancels: 0, exits: 0, listeners: {}, channels: 0, immediate: 0 };
  window.__st = st;
  var ok = function(v){ return Promise.resolve(v === undefined ? {} : v); };
  var plugins = {
    LocalNotifications: {
      checkPermissions: function(){ return ok({ display: perm }); },
      requestPermissions: function(){ return ok({ display: perm }); },
      getPending: function(){ return ok({ notifications: st.pending.map(function(n){ return { id: n.id }; }) }); },
      cancel: function(o){ var ids = o.notifications.map(function(n){ return n.id; }); st.cancels += ids.length; st.pending = st.pending.filter(function(n){ return ids.indexOf(n.id) < 0; }); return ok(); },
      schedule: function(o){
        o.notifications.forEach(function(n){ if(n.schedule){ st.pending.push(n); st.schedules.push(n); } else st.immediate++; });
        return ok({ notifications: [] });
      },
      createChannel: function(){ st.channels++; return ok(); },
      checkExactNotificationSetting: function(){ return ok({ exact_alarm: 'granted' }); }
    },
    App: { addListener: function(n, fn){ st.listeners[n] = fn; return ok({ remove: function(){} }); }, exitApp: function(){ st.exits++; return ok(); } },
    Filesystem: { writeFile: function(){ return ok({ uri: 'x' }); }, rmdir: function(){ return ok(); } },
    Share: { share: function(){ return ok(); } },
    PrintHtml: { print: function(){ return ok(); } }
  };
  window.Capacitor = { isNativePlatform: function(){ return true; }, getPlatform: function(){ return 'android'; }, registerPlugin: function(n){ return plugins[n] || {}; } };
})();
"""

def seed_page(p, perm='granted', native=True):
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':390,'height':844}); page = ctx.new_page()
    errs = []; page.on('pageerror', lambda e: errs.append(str(e)[:200])); page.on('dialog', lambda d: d.accept())
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.fulfill(status=200, content_type='application/json', body='[]'))
    if native: ctx.add_init_script(STUB % json.dumps(perm))
    page.goto(f'http://127.0.0.1:{PORT}/index.html')
    data = page.evaluate("() => JSON.parse(JSON.stringify(defaultMultiData))")
    page.evaluate("([k,d]) => { localStorage.setItem(k, JSON.stringify(d)); localStorage.setItem('malaz_sb_session', JSON.stringify(" + SESSION + ")); }", ['myclass_multidata_malaz_v20', data])
    page.reload(); page.wait_for_timeout(1200)
    return b, ctx, page, errs

with sync_playwright() as p:
    # ============ 1) جدولة التنبيهات ============
    b, ctx, page, errs = seed_page(p)
    page.wait_for_timeout(3500)
    st = page.evaluate("window.__st")
    sch = st['schedules']
    check('الجدولة: تمت جدولة تنبيهات', len(sch) > 10, len(sch))
    check('الجدولة: كلها allowWhileIdle=true', all(n['schedule']['allowWhileIdle'] is True for n in sch))
    check('الجدولة: معرّفات فريدة ضمن النطاق', len({n['id'] for n in sch}) == len(sch) and all(1000 <= n['id'] <= 9999 for n in sch))
    check('الجدولة: أُنشئت قناة التنبيهات', st['channels'] >= 1)
    plan = page.evaluate("MalazNotify.plan().map(n => ({t:n.title, b:n.body, d:n.at.getDay(), h:n.at.getHours(), m:n.at.getMinutes(), ms:n.at.getTime()}))")
    now_ms = page.evaluate("Date.now()")
    check('الجدولة: كلها في المستقبل وخلال 7 أيام', all(now_ms < n['ms'] <= now_ms + 8*86400000 for n in plan))
    check('الجدولة: لا شيء يوم الجمعة أو السبت', all(n['d'] <= 4 for n in plan), {n['d'] for n in plan})
    first_day = plan[0]['ms']
    day0 = [n for n in plan if abs(n['ms'] - first_day) < 86400000 and n['d'] == plan[0]['d']]
    times = {n['t']: (n['h'], n['m']) for n in day0}
    check('التوقيت: بدء الدوام 08:00 أو أقرب مستقبلي', any(n['t'] == '🔔 بدء الدوام' for n in plan))
    # أي يوم كامل: نهاية الحصة 1 = 08:40، بداية الحصة 2 = 08:40، نهاية 2 = 09:20 (بدء 08:00، مدة 40، فسحة 10 بعد الثانية)
    full = {}
    for n in plan: full.setdefault((n['ms'] // 86400000), {})[n['t']] = (n['h'], n['m'])
    day = next((v for v in full.values() if '🔔 بدء الدوام' in v and '🔔 نهاية الحصة 6' in v), None)
    check('التوقيت: يوم كامل متاح', day is not None)
    if day:
        check('التوقيت: 08:00 / 08:40 / 08:40 / 09:20', day['🔔 بدء الدوام'] == (8, 0) and day['🔔 نهاية الحصة 1'] == (8, 40) and day['🔔 بداية الحصة 2'] == (8, 40) and day['🔔 نهاية الحصة 2'] == (9, 20), day)
        check('التوقيت: الحصة 3 تبدأ بعد الفسحة 09:30', day['🔔 بداية الحصة 3'] == (9, 30), day.get('🔔 بداية الحصة 3'))
    subj = page.evaluate("(()=>{const d=['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس'];return appData.schedule[d[0]][1]})()")
    check('المحتوى: اسم المادة الحقيقية في نص بداية الحصة', any(n['t'] == '🔔 بداية الحصة 2' and n['b'] == subj for n in plan), subj)

    # تغيير الجدول → مسح وإعادة بناء (دون تكرار)
    cnt_before = len(st['schedules']); pend_before = len(page.evaluate("window.__st.pending"))
    page.evaluate("appData.schoolStartTime = '09:00'; saveData();"); page.wait_for_timeout(2600)
    pend = page.evaluate("window.__st.pending.map(n => ({t:n.title, h:new Date(n.schedule.at).getHours()}))")
    check('إعادة البناء: لا تنبيهات قديمة الساعة 08:00', not any(n['t'] == '🔔 بدء الدوام' and n['h'] == 8 for n in pend), pend[:3])
    check('إعادة البناء: بدء الدوام الجديد 09:00', any(n['t'] == '🔔 بدء الدوام' and n['h'] == 9 for n in pend))
    check('إعادة البناء: لا تكرار (العدد لا يتضاعف)', len(pend) <= pend_before + 1, (pend_before, len(pend)))
    check('إعادة البناء: حصل إلغاء للقديم', page.evaluate("window.__st.cancels") > 0)
    # حفظ بلا تغيير في الجدول لا يعيد الجدولة
    c1 = page.evaluate("window.__st.schedules.length"); page.evaluate("saveData()"); page.wait_for_timeout(2200)
    check('لا إعادة جدولة عند حفظ لا يمس الجدول', page.evaluate("window.__st.schedules.length") == c1)
    # clear
    page.evaluate("MalazNotify.clear()"); page.wait_for_timeout(300)
    check('دالة المسح تفرّغ التنبيهات المجدولة', page.evaluate("window.__st.pending.length") == 0)
    # عدم تكرار التنبيه الفوري لنفس الحدث
    page.evaluate("MalazNotify.rebuild()"); page.wait_for_timeout(500)
    imm0 = page.evaluate("window.__st.immediate")
    page.evaluate("new Notification('🔔 بداية الحصة 3', {body:'x'})"); page.wait_for_timeout(100)
    check('تنبيه الحصة الفوري يُتجاهل (المجدول يغني عنه)', page.evaluate("window.__st.immediate") == imm0)
    page.evaluate("new Notification('⏰ تذكير', {body:'x'})"); page.wait_for_timeout(100)
    check('التذكيرات الأخرى ما زالت تُرسل فوراً', page.evaluate("window.__st.immediate") == imm0 + 1)

    # ============ 2) زر الرجوع ============
    def home(): page.evaluate("navigateTo('homePage')"); page.wait_for_timeout(200)
    check('الرجوع: المستمع مسجّل', page.evaluate("typeof window.__st.listeners.backButton") == 'function')
    home(); page.evaluate("window.__st.exits = 0")
    page.evaluate("openModal('exportCenterModal')"); page.wait_for_timeout(100)
    page.evaluate("window.__st.listeners.backButton({canGoBack:true})"); page.wait_for_timeout(150)
    check('الرجوع: يغلق النافذة المفتوحة أولاً', not page.evaluate("document.getElementById('exportCenterModal').classList.contains('show')") and page.evaluate("window.__st.exits") == 0)
    page.evaluate("navigateTo('studentsPage')"); page.wait_for_timeout(150)
    page.evaluate("openModal('exportCenterModal')"); page.wait_for_timeout(100)
    page.evaluate("window.__st.listeners.backButton({canGoBack:true})"); page.wait_for_timeout(300)
    check('الرجوع: النافذة تُغلق دون مغادرة الصفحة', page.evaluate("document.querySelector('.page.active').id") == 'studentsPage')
    page.evaluate("window.__st.listeners.backButton({canGoBack:true})"); page.wait_for_timeout(500)
    check('الرجوع: من صفحة داخلية إلى الرئيسية', page.evaluate("document.querySelector('.page.active').id") == 'homePage' and page.evaluate("window.__st.exits") == 0, page.evaluate("document.querySelector('.page.active').id"))
    page.evaluate("window.__st.listeners.backButton({canGoBack:false})"); page.wait_for_timeout(200)
    check('الرجوع: من الرئيسية يخرج من التطبيق', page.evaluate("window.__st.exits") == 1)
    check('الجسر: لا أخطاء JavaScript', not errs, errs)

    # ============ 3) شريط الاتصال ============
    ctx.set_offline(True); page.wait_for_timeout(300)
    vis = page.evaluate("(()=>{const e=document.getElementById('netStatusBar');return e&&getComputedStyle(e).display!=='none'?e.textContent:null})()")
    check('الشريط: يظهر عند انقطاع الاتصال مع رسالة الحفظ المحلي', vis and 'تُحفظ على جهازك' in vis, vis)
    ctx.set_offline(False); page.wait_for_timeout(300)
    vis = page.evaluate("document.getElementById('netStatusBar').textContent")
    check('الشريط: رسالة عودة الاتصال', 'عاد الاتصال' in vis, vis)
    page.wait_for_timeout(3800)
    check('الشريط: يختفي بعد عودة الاتصال', page.evaluate("getComputedStyle(document.getElementById('netStatusBar')).display") == 'none')
    b.close()

    # ============ 4) رفض الإذن: لا جدولة ============
    b, ctx, page, errs = seed_page(p, perm='denied'); page.wait_for_timeout(3500)
    check('الإذن مرفوض: لا تُجدول أي تنبيهات', page.evaluate("window.__st.schedules.length") == 0)
    b.close()

    # ============ 5) الويب: خطوط، تحديد النص، Service Worker دون إنترنت ============
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':390,'height':844}); page = ctx.new_page()
    reqs = []; page.on('request', lambda r: reqs.append(r.url))
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.fulfill(status=200, content_type='application/json', body='[]'))
    page.goto(f'http://127.0.0.1:{PORT}/index.html')
    data = page.evaluate("() => JSON.parse(JSON.stringify(defaultMultiData))")
    page.evaluate("([k,d]) => { localStorage.setItem(k, JSON.stringify(d)); localStorage.setItem('malaz_sb_session', JSON.stringify(" + SESSION + ")); }", ['myclass_multidata_malaz_v20', data])
    page.reload(); page.wait_for_timeout(2500)
    faces = page.evaluate("Array.from(document.fonts).map(f => f.weight)")
    check('الخطوط: ثلاثة أوجه فقط', len(faces) == 3, faces)
    page.evaluate("document.fonts.load('400 16px Cairo'); document.fonts.load('600 16px Cairo'); document.fonts.load('800 16px Cairo'); document.fonts.load('700 16px Cairo'); document.fonts.load('900 16px Cairo')"); page.wait_for_timeout(800)
    fonts_req = sorted({u.rsplit('/', 1)[1] for u in reqs if '/fonts/' in u})
    check('الخطوط: لا تُطلب ملفات 500/700/900', not any(x in fonts_req for x in ['cairo-500.woff2', 'cairo-700.woff2', 'cairo-900.woff2']), fonts_req)
    check('الخطوط: الأوزان 700 و900 تُحمّل من ملف 800', page.evaluate("document.fonts.check('700 16px Cairo') && document.fonts.check('900 16px Cairo')"))
    fh = page.evaluate("checkFontFiles()")
    check('فحص الخطوط في التطبيق: 3/3 موجودة ولا نواقص', fh['total'] == 3 and fh['found'] == 3 and not fh['missing'] and fh['loadedFaces'] == 3, fh)
    us = page.evaluate("""(()=>{const b=document.createElement('button');b.className='btn';document.body.appendChild(b);
      const i=document.createElement('input');document.body.appendChild(i);const t=document.createElement('textarea');document.body.appendChild(t);
      const n=document.createElement('div');n.className='nav-btn';document.body.appendChild(n);
      const g=e=>getComputedStyle(e).userSelect;return {btn:g(b),input:g(i),ta:g(t),nav:g(n)}})()""")
    check('تحديد النص: الأزرار none وحقول الإدخال text', us == {'btn':'none','input':'text','ta':'text','nav':'none'}, us)
    page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.controller", timeout=8000) if False else None
    page.evaluate("navigator.serviceWorker.ready.then(() => 1)"); page.wait_for_timeout(2500)
    cache = page.evaluate("""caches.keys().then(async ks => { const k = ks.find(x => x.startsWith('malaz-v')); if(!k) return null; const c = await caches.open(k); const r = await c.keys(); return { name: k, urls: r.map(x => new URL(x.url).pathname) }; })""")
    check('SW: الكاش الحالي موجود (v40)', cache and cache['name'] == 'malaz-v40-2026-12-01', cache and cache['name'])
    must = ['/index.html', '/export-kit.js', '/export-center.js', '/app-bridge.js', '/net-status.js', '/sw.js', '/manifest.webmanifest', '/fonts/cairo-400.woff2', '/fonts/cairo-600.woff2', '/fonts/cairo-800.woff2', '/icons/icon-192.png', '/icons/icon-512.png']
    miss = [m for m in must if m != '/sw.js' and cache and m not in cache['urls']]
    check('SW: كل الملفات المحلية والخطوط والأيقونات في الكاش', cache and not miss, miss)
    ctx.set_offline(True)
    page.reload(); page.wait_for_timeout(1500)
    title = page.evaluate("document.title"); has_app = page.evaluate("!!document.getElementById('homePage')")
    check('دون إنترنت: الصفحة تُحمَّل من الكاش بعد إعادة التحميل', 'ملاذ' in title and has_app, title)
    bar = page.evaluate("(()=>{const e=document.getElementById('netStatusBar');return e&&getComputedStyle(e).display!=='none'})()")
    check('دون إنترنت: الشريط ظاهر عند التحميل', bar)
    check('دون إنترنت: ملفات JS المساعدة تعمل (MalazFiles)', page.evaluate("typeof MalazFiles === 'object'"))
    b.close()

srv.shutdown()
print('FAILED:', fails); sys.exit(1 if fails else 0)
