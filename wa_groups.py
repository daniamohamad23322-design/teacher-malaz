"""اختبار: روابط مجموعات الإرسال (نسخ ثم فتح المجموعة) + بطاقات الإضبارة القابلة للطي.
يعمل في Chromium حقيقي مع محاكاة Supabase؛ لا يفتح واتساب فعلياً (window.open و execCommand مُعترَضان)."""
import json, sys, threading, http.server, socketserver, functools, os
from playwright.sync_api import sync_playwright

WWW = os.path.join(os.path.dirname(__file__), '..', 'www')
PORT = 8791
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=WWW))
socketserver.TCPServer.allow_reuse_address = True
threading.Thread(target=srv.serve_forever, daemon=True).start()

GROUP = 'https://chat.whatsapp.com/AbCdEf123456'
GROUP2 = 'https://chat.whatsapp.com/SpellingOnly99'
results = []
def check(name, cond, extra=''):
    results.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  -> {extra}'))

def run():
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='ar')
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:200]))
        def route(r):
            u = r.request.url
            if 'supabase.co' in u:
                if '/auth/v1/token' in u:
                    return r.fulfill(status=200, content_type='application/json', body=json.dumps({"access_token": "a", "refresh_token": "r", "expires_in": 3600, "token_type": "bearer", "user": {"id": "u1", "email": "t@t.com"}}))
                return r.fulfill(status=200 if r.request.method == 'GET' else 201, content_type='application/json', body='[]')
            if u.startswith('http://127.0.0.1'): return r.continue_()
            return r.abort()
        ctx.route('**/*', route)
        page.goto(f'http://127.0.0.1:{PORT}/index.html')
        data = page.evaluate("() => JSON.parse(JSON.stringify(defaultMultiData))")
        acc = data['accounts']['acc_1']
        acc['students'] = [{"id": str(i), "name": f"تلميذ{i}", "gender": "male", "father": f"الأب{i}", "mother": f"الأم{i}",
                            "phone": "0999123456", "health": "حساسية", "status": "regular", "contactLog": [], "certificateCount": 0, "certificatesLog": []} for i in range(1, 4)]
        page.evaluate("""([k,d]) => { localStorage.setItem(k, JSON.stringify(d));
            localStorage.setItem('malaz_sb_session', JSON.stringify({access_token:'a',refresh_token:'r',expires_at:Math.floor(Date.now()/1000)+3600,email:'t@t.com',user_id:'u1'})); }""",
            ['myclass_multidata_malaz_v20', data])
        page.reload(); page.wait_for_timeout(1500)

        # اعتراض window.open والنسخ
        page.evaluate("""() => { window.__opened = []; window.__copied = null; window.__copyOk = true;
            window.open = function(u){ window.__opened.push(String(u)); return null; };
            document.execCommand = function(){ const t = document.querySelector('textarea[readonly]'); if(window.__copyOk){ window.__copied = t ? t.value : null; } return window.__copyOk; };
            window.__reset = function(){ window.__opened = []; window.__copied = null; window.__copyOk = true; }; }""")
        def send(msg, cat):
            page.evaluate("([m,c]) => { __reset(); sendToWaGroup(m, c); }", [msg, cat])
            return page.evaluate("() => ({opened: __opened, copied: __copied})")
        def setg(g): page.evaluate("g => { appData.waGroups = g; }", g)

        # --- منطق الإرسال ---
        setg({})
        r = send('مرحبا', 'spelling')
        check('بلا رابط: السلوك القديم (واتساب مع النص)', r['opened'] and r['opened'][0].startswith('https://wa.me/?text='), r)
        setg({'mode': 'group', 'links': {'default': GROUP}})
        r = send('نص التقرير', 'attendance')
        check('رابط عام: النص يُنسخ كما هو', r['copied'] == 'نص التقرير', r)
        check('رابط عام: تُفتح المجموعة مباشرة (بلا نص في الرابط)', r['opened'] == [GROUP], r)
        setg({'mode': 'group', 'links': {'default': GROUP, 'spelling': GROUP2}})
        check('رابط القسم يتقدّم على العام', send('x', 'spelling')['opened'] == [GROUP2])
        check('قسم بلا رابط خاص يستخدم العام', send('x', 'fund')['opened'] == [GROUP])
        setg({'mode': 'copy', 'links': {'default': GROUP}})
        r = send('فقط نسخ', 'fund')
        check('وضع «نسخ فقط»: ينسخ ولا يفتح شيئاً', r['copied'] == 'فقط نسخ' and r['opened'] == [], r)
        setg({'mode': 'wa', 'links': {'default': GROUP}})
        r = send('قديم', 'fund')
        check('وضع «الطريقة القديمة» يتجاهل الرابط', r['opened'] and r['opened'][0].startswith('https://wa.me/?text='), r)
        for bad in ['javascript:alert(1)', 'http://chat.whatsapp.com/abc', 'https://evil.com/chat.whatsapp.com/abc', 'https://u:p@chat.whatsapp.com/abc', 'https://whatsapp.com/']:
            setg({'mode': 'group', 'links': {'default': bad}})
            r = send('t', 'fund')
            check(f'رابط مُتلاعَب به لا يُفتح: {bad[:34]}', r['opened'] and r['opened'][0].startswith('https://wa.me/?text='), r)
        setg({'mode': 'group', 'links': {'default': GROUP}})
        page.evaluate("() => { __reset(); __copyOk = false; try{ Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true}); }catch(e){} sendToWaGroup('t','fund'); }")
        r = page.evaluate("() => __opened")
        check('فشل النسخ: لا نفتح المجموعة (كي لا تضيع الرسالة) ونرجع للطريقة القديمة', r and r[0].startswith('https://wa.me/?text='), r)
        norm = page.evaluate("""() => ['chat.whatsapp.com/ABC123','https://whatsapp.com/channel/xyz','t.me/mygroup','','http://t.me/x','https://whatsapp.com/','https://evil.com/x','https://wa.me/'].map(normalizeGroupLink)""")
        check('normalizeGroupLink', norm == ['https://chat.whatsapp.com/ABC123', 'https://whatsapp.com/channel/xyz', 'https://t.me/mygroup', '', None, None, None, None], norm)

        # --- دالة إرسال حقيقية من التطبيق ---
        setg({'mode': 'group', 'links': {'spelling': GROUP2}})
        page.evaluate("() => { navigateTo('spellingPage'); document.getElementById('tomorrowSpellingInput').value = 'كلمة١ كلمة٢'; __reset(); shareTomorrowSpelling(); }")
        r = page.evaluate("() => ({o: __opened, c: __copied})")
        check('shareTomorrowSpelling تمرّ عبر رابط الإملاء', r['o'] == [GROUP2] and r['c'] and 'كلمة١ كلمة٢' in r['c'], r)

        # --- نافذة الإعدادات والحفظ ---
        setg({})
        page.evaluate("() => { openModal('waGroupsModal'); }")
        page.fill('#wgLink_default', 'chat.whatsapp.com/Zzz999')
        page.fill('#wgLink_spelling', GROUP2)
        page.select_option('#wgMode', 'group')
        page.evaluate("() => saveWaGroups()")
        saved = page.evaluate("() => appData.waGroups")
        check('الحفظ: الرابط العام يُطبَّع إلى https', saved['links'].get('default') == 'https://chat.whatsapp.com/Zzz999', saved)
        check('الحفظ: رابط القسم محفوظ', saved['links'].get('spelling') == GROUP2, saved)
        stored = page.evaluate("() => localStorage.getItem('myclass_multidata_malaz_v20')")
        check('الحفظ: موجود في التخزين المحلي', 'Zzz999' in stored)
        page.reload(); page.wait_for_timeout(1500)
        page.evaluate("() => openModal('waGroupsModal')")
        check('بعد إعادة التحميل: الحقول تُملأ من المحفوظ', page.input_value('#wgLink_default') == 'https://chat.whatsapp.com/Zzz999' and page.input_value('#wgLink_spelling') == GROUP2)
        page.fill('#wgLink_fund', 'https://example.com/x')
        page.evaluate("() => saveWaGroups()")
        saved2 = page.evaluate("() => appData.waGroups")
        check('رابط غير صالح يُرفض ولا يُحفظ', 'fund' not in saved2['links'] and page.evaluate("() => document.getElementById('waGroupsModal').classList.contains('show')"), saved2)
        page.evaluate("() => clearWaGroups()")
        check('مسح الروابط', page.evaluate("() => Object.keys(appData.waGroups.links).length") == 0)
        page.evaluate("() => closeModal('waGroupsModal')")

        # --- بطاقات الإضبارة ---
        page.evaluate("() => { navigateTo('studentsPage'); renderStudents(); }")
        page.wait_for_timeout(300)
        cards = page.locator('#studentsListContainer .student-card-details')
        check('3 بطاقات تلاميذ', cards.count() == 3, cards.count())
        c0 = cards.nth(0)
        txt = c0.inner_text()
        check('مطوية افتراضياً: يظهر الاسم فقط', 'تلميذ1' in txt and 'الأب' not in txt and 'الهاتف' not in txt and 'تقرير' not in txt and 'حذف' not in txt, txt)
        check('مطوية: الجسم غير مرئي', not c0.locator('.stu-body').is_visible())
        c0.locator('.stu-head').click()
        check('بعد الضغط: تظهر التفاصيل', c0.locator('.stu-body').is_visible() and 'الأب1' in c0.inner_text() and 'حساسية' in c0.inner_text())
        check('aria-expanded=true', c0.locator('.stu-head').get_attribute('aria-expanded') == 'true')
        check('بطاقة أخرى تبقى مطوية', not cards.nth(1).locator('.stu-body').is_visible())
        page.evaluate("() => renderStudents()")
        check('الحالة تبقى بعد إعادة الرسم', cards.nth(0).locator('.stu-body').is_visible())
        cards.nth(0).locator('.stu-head').click()
        txt2 = cards.nth(0).inner_text()
        check('الضغط ثانية يطوي ويبقى الاسم فقط', not cards.nth(0).locator('.stu-body').is_visible() and 'الأب' not in txt2 and 'تلميذ1' in txt2, txt2)
        cards.nth(0).locator('.stu-head').click()
        cards.nth(0).locator('button:has-text("تعديل")').click()
        check('أزرار البطاقة المفتوحة تعمل (تعديل يفتح النافذة)', page.evaluate("() => !!document.querySelector('.page-modal.show')"))

        check('لا أخطاء JavaScript', not errors, errors[:3])
        b.close()

if __name__ == '__main__':
    run(); srv.shutdown()
    ok = all(results); print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if ok else 1)
