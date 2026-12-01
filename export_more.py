"""اختبار أوراق التصدير الإضافية (القرآن، الصندوق، الكتب، النقاط، المقاعد) بتنزيل ملفات حقيقية وفتحها بـ openpyxl."""
import json, os, sys, threading, http.server, socketserver, functools, tempfile
from playwright.sync_api import sync_playwright
import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__)); WWW = os.path.join(HERE, '..', 'www'); PORT = 8782
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
socketserver.TCPServer.allow_reuse_address = True
srv = socketserver.TCPServer(('127.0.0.1', PORT), functools.partial(Q, directory=WWW)); threading.Thread(target=srv.serve_forever, daemon=True).start()
fails = 0
def check(name, cond, detail=''):
    global fails
    if not cond: fails += 1
    print(('PASS ' if cond else 'FAIL ') + name + (' — ' + str(detail) if detail and not cond else ''))
SESSION = "{access_token:'a',refresh_token:'r',expires_at:Math.floor(Date.now()/1000)+3600,email:'t@t.com'}"

with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width':390,'height':844}, accept_downloads=True); page = ctx.new_page()
    errs = []; page.on('pageerror', lambda e: errs.append(str(e)[:200])); page.on('dialog', lambda d: d.accept())
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.fulfill(status=200, content_type='application/json', body='[]'))
    page.goto(f'http://127.0.0.1:{PORT}/index.html')
    data = page.evaluate("() => JSON.parse(JSON.stringify(defaultMultiData))")
    books = page.evaluate("getCurriculumBooksForCurrentGrade(1)")
    a = data['accounts']['acc_1']; a['semester'] = 1
    a['students'] = [{"id": i, "name": n, "gender": "male", "father": "", "mother": "", "phone": "", "health": "", "status": "regular", "contactLog": [], "certificateCount": 0, "certificatesLog": []}
                     for i, n in [("s1", "محمد"), ("s2", "ليلى")]]
    a['targetFundAmount'] = 1000
    a['quranProgress'] = {"s1": {"الفيل": "memorized", "الماعون": "review"}, "s2": {"الفيل": "unmemorized"}}
    a['semestersData']['1']['fundPayments'] = {"s1": 600}; a['semestersData']['2']['fundPayments'] = {"s1": 400, "s2": 250}
    a['semestersData']['1']['bookDeliveries'] = {"s1": {books[0]: True, books[1]: True}}
    a['instantPoints'] = {"date": "2099-01-01", "scores": {}}
    a['rewardsWallet'] = {"s1": 12}
    a['rewardsRedemptions'] = [{"id": "1", "studentId": "s1", "itemName": "قراءة قصة للصف", "cost": 20, "date": "2026-10-01"}]
    a['seatingChart'] = {"rows": 2, "cols": 3, "seats": {"0_1": "s1", "1_2": "s2"}}
    page.evaluate("([k,d]) => { localStorage.setItem(k, JSON.stringify(d)); localStorage.setItem('malaz_sb_session', JSON.stringify(" + SESSION + ")); }", ['myclass_multidata_malaz_v20', data])
    page.reload(); page.wait_for_timeout(1200)

    def dl(js):
        with page.expect_download(timeout=8000) as di: page.evaluate(js)
        d = di.value; path = os.path.join(tempfile.gettempdir(), d.suggested_filename); d.save_as(path); return d.suggested_filename, path
    def rows_of(path, sheet=0):
        return list(openpyxl.load_workbook(path).worksheets[sheet].iter_rows(values_only=True))

    n, path = dl("MalazExport.quran()"); r = rows_of(path)
    check('القرآن: محمد محفوظة1 مراجعة1', r[4][2:4] == (1, 1), r[4])
    check('القرآن: ليلى لا محفوظ ولا مراجعة', r[5][2:4] == (0, 0), r[5])
    check('القرآن: خلايا الحالة بالعربية', 'محفوظة' in r[4] and 'قيد المراجعة' in r[4] and 'غير محفوظة' in r[5], r[4])

    n, path = dl("MalazExport.fund()"); r = rows_of(path)
    check('الصندوق: محمد مدفوع 1000 متبقي 0', r[4][3:7] == (600, 400, 1000, 0), r[4])
    check('الصندوق: ليلى مدفوع 250 متبقي 750', r[5][3:7] == (0, 250, 250, 750), r[5])

    n, path = dl("MalazExport.books()"); wb = openpyxl.load_workbook(path)
    check('الكتب: ورقتان', len(wb.worksheets) == 2, wb.sheetnames)
    r = list(wb.worksheets[0].iter_rows(values_only=True))
    check('الكتب: محمد استلم 2', r[4][2] == 2 and r[4][3] == 'مستلَم', r[4][:5]); check('الكتب: ليلى 0', r[5][2] == 0, r[5][:4])

    n, path = dl("MalazExport.points()"); wb = openpyxl.load_workbook(path)
    r = list(wb.worksheets[0].iter_rows(values_only=True))
    check('النقاط: رصيد محمد 12 وجائزة واحدة', r[4][3] == 12 and r[4][4] == 1, r[4])
    r2 = list(wb.worksheets[1].iter_rows(values_only=True))
    check('سجل الجوائز: صف صحيح', r2[-1][1:] == ('محمد', 'قراءة قصة للصف', 20), r2[-1])

    n, path = dl("MalazExport.seating()"); r = rows_of(path)
    check('المقاعد: محمد في الصف1 مقعد2', r[4][2] == 'محمد' and r[4][1] is None, r[4])
    check('المقاعد: ليلى في الصف2 مقعد3', r[5][3] == 'ليلى', r[5])

    n, path = dl("MalazExport.all()"); wb = openpyxl.load_workbook(path)
    check('الشامل: 14 ورقة بأسماء فريدة', len(wb.worksheets) == 14 and len(set(wb.sheetnames)) == 14, wb.sheetnames)
    check('لا أخطاء JavaScript', not errs, errs)
    b.close()
srv.shutdown()
print('FAILED:', fails); sys.exit(1 if fails else 0)
