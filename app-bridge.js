/* جسر التطبيق (أندرويد): يربط ميزات الموقع بالنظام. لا يعمل على المتصفح العادي. */
(function(){
  'use strict';
  var SITE = 'https://relaxed-bavarois-829457.netlify.app';
  /* رابط المشاركة (زر «مشاركة التطبيق»). غيّريه لرابط قناة التلجرام عند توفره. */
  var SHARE_URL = SITE + '/';
  window.MALAZ_SHARE_URL = SHARE_URL;

  var C = window.Capacitor;
  var native = !!(C && ((C.isNativePlatform && C.isNativePlatform()) || (C.getPlatform && C.getPlatform() !== 'web')));

  /* ---------- مشاركة ملف APK الحقيقي المثبّت (زر «مشاركة التطبيق») ----------
     تُعرَّف هنا قبل الخروج للمتصفح كي يجد الزر كائناً دائماً: في المتصفح يُعيد {ok:false, code:'NOT_NATIVE'}.
     الجزء الأصلي في native/ApkSharePlugin.java.txt؛ لا يوجد أي رجوع لرابط عند الفشل. */
  var APK_MIME = 'application/vnd.android.package-archive';
  var APK_MSG = {
    NOT_NATIVE: 'مشاركة ملف التثبيت (APK) متاحة فقط داخل تطبيق أندرويد المثبّت، وليس من المتصفح.',
    UNIMPLEMENTED: 'ميزة مشاركة ملف التطبيق غير موجودة في هذه النسخة. يلزم تثبيت أحدث إصدار من التطبيق.',
    SPLIT_APK: 'هذه النسخة مثبّتة بصيغة حزم مقسّمة (من متجر Google Play)، ولا يمكن مشاركتها كملف APK واحد قابل للتثبيت. ولمشاركته يلزم تثبيت ملف APK المباشر للتطبيق.',
    NOT_FOUND: 'تعذّر العثور على ملف التطبيق المثبّت على الجهاز.',
    NOT_READABLE: 'تعذّرت قراءة ملف التطبيق المثبّت على الجهاز.',
    EMPTY_FILE: 'ملف التطبيق المثبّت فارغ، لذلك لم تتم المشاركة.',
    NOT_ZIP: 'ملف التطبيق المثبّت ليس ملف APK سليماً، لذلك لم تتم المشاركة.',
    CORRUPT_ZIP: 'ملف التطبيق المثبّت تالف، لذلك لم تتم المشاركة.',
    NO_MANIFEST: 'ملف التطبيق ناقص (بلا AndroidManifest)، لذلك لم تتم المشاركة.',
    NO_DEX: 'ملف التطبيق ناقص (بلا classes.dex)، لذلك لم تتم المشاركة.',
    IO_ERROR: 'تعذّر تجهيز نسخة من الملف للمشاركة. يُرجى التأكد من وجود مساحة تخزين كافية ثم إعادة المحاولة.',
    COPY_MISMATCH: 'النسخة المجهّزة لا تطابق الملف المثبّت، لذلك أُلغيت المشاركة حفاظاً على سلامة الملف.',
    INVALID_APK: 'لم يتمكن النظام من التحقق من ملف التطبيق المجهّز، لذلك أُلغيت المشاركة.',
    NO_SHARE_TARGET: 'لا يوجد على الجهاز تطبيق يستطيع استقبال الملف.',
    BUSY: 'عملية مشاركة أخرى قيد التنفيذ، يُرجى الانتظار لحظة.',
    SHARE_FAILED: 'تعذّر فتح قائمة المشاركة.'
  };
  var apkPlugin = null, apkBusy = false;
  function getApkPlugin(){
    if(!apkPlugin && C && C.registerPlugin){ try { apkPlugin = C.registerPlugin('ApkShare'); } catch(e){ apkPlugin = null; } }
    return apkPlugin;
  }
  function apkFail(code, detail){
    var msg = APK_MSG[code] || ('تعذّرت مشاركة ملف التطبيق' + (detail ? ' (' + detail + ')' : '') + '.');
    return { ok: false, code: code, message: msg };
  }
  /* لا يرمي أبداً: يُعيد {ok:true,...معلومات الملف} أو {ok:false, code, message} */
  async function shareApk(opts){
    if(!native) return apkFail('NOT_NATIVE');
    var P = getApkPlugin();
    if(!P || typeof P.shareInstalledApk !== 'function') return apkFail('UNIMPLEMENTED');
    if(apkBusy) return apkFail('BUSY');
    apkBusy = true;
    try {
      opts = opts || {};
      var r = await P.shareInstalledApk({
        mimeType: APK_MIME,
        title: opts.title || 'منصة ملاذ المعلم',
        text: opts.text || '',
        dialogTitle: opts.dialogTitle || 'مشاركة التطبيق'
      });
      if(!r || r.shared !== true || r.mimeType !== APK_MIME) return apkFail('SHARE_FAILED');
      try { console.log('[ملاذ] مشاركة APK:', r.fileName, r.size, 'bytes', 'sha256=' + r.sha256); } catch(e){}
      return { ok: true, fileName: r.fileName, size: r.size, sha256: r.sha256, mimeType: r.mimeType, versionName: r.versionName, versionCode: r.versionCode };
    } catch(e){
      var code = (e && e.code) ? String(e.code) : '';
      if(!code && e && /not implemented|unimplemented/i.test(String(e.message || e))) code = 'UNIMPLEMENTED';
      console.warn('apk share failed', e);
      return apkFail(code || 'SHARE_FAILED', e && e.message);
    } finally { apkBusy = false; }
  }
  window.MalazApkShare = { mime: APK_MIME, available: native, share: shareApk };

  if(!native) return;
  window.MALAZ_NATIVE = true;   /* export-kit يتوقف عن إظهار إشعاره لأن الجسر يعرض معلومات الملف بعد المشاركة */

  function plugin(n){ try { return C.registerPlugin(n); } catch(e){ return null; } }
  var FS = plugin('Filesystem'), SH = plugin('Share'), LN = plugin('LocalNotifications'), PR = plugin('PrintHtml'), AP = plugin('App');
  function toast(m){ try { if(typeof window.showToast === 'function') window.showToast(m); } catch(e){} }
  function isCancel(e){ return !!(e && /cancel/i.test(String(e.message || e))); }

  /* ---------- تحويل الملفات وحفظها مؤقتاً ---------- */
  function blobToBase64(blob){
    return new Promise(function(res, rej){
      var r = new FileReader();
      r.onload = function(){ var s = String(r.result); res(s.slice(s.indexOf(',') + 1)); };
      r.onerror = function(){ rej(r.error); };
      r.readAsDataURL(blob);
    });
  }
  function safeName(n){ return String(n || 'file').replace(/[\\\/:*?"<>|\s]+/g, '_'); }
  async function saveToCache(blob, name){
    var data = await blobToBase64(blob);
    var r = await FS.writeFile({ path: 'share/' + Date.now() + '/' + safeName(name), data: data, directory: 'CACHE', recursive: true });
    return r.uri;
  }

  try { if(FS) FS.rmdir({ path: 'share', directory: 'CACHE', recursive: true }).catch(function(){}); } catch(e){}

  /* ---------- 1) التنزيل (نسخة احتياطية، CSV، صور الشهادات...) ---------- */
  var origClick = HTMLAnchorElement.prototype.click;
  HTMLAnchorElement.prototype.click = function(){
    var a = this, href = a.href || '';
    if(a.hasAttribute('download') && /^(blob:|data:)/.test(href) && FS && SH){
      var name = a.getAttribute('download') || 'file';
      (async function(){
        try {
          var blob = await (await fetch(href)).blob();
          var uri = await saveToCache(blob, name);
          await SH.share({ title: name, dialogTitle: 'حفظ أو مشاركة الملف', files: [uri] });
          var info = (window.MalazFiles && window.MalazFiles.fileInfo) ? window.MalazFiles.fileInfo(blob, name) : null;
          toast(info ? ('📁 ' + info.name + ' — ' + info.type + ' — ' + info.sizeText) : '📁 تم تجهيز الملف');
        } catch(e){
          if(isCancel(e)) return;
          console.warn('download bridge failed', e);
          toast('⚠️ تعذّر حفظ الملف');
        }
      })();
      return;
    }
    return origClick.apply(this, arguments);
  };

  /* ---------- 2) المشاركة (مع الصور والملفات) ---------- */
  async function nativeShare(data){
    data = data || {};
    var files = [];
    if(data.files && data.files.length){
      for(var i = 0; i < data.files.length; i++){
        var f = data.files[i];
        files.push(await saveToCache(f, f.name || ('file' + i)));
      }
    }
    var o = { dialogTitle: data.title || 'مشاركة' };
    if(data.title) o.title = data.title;
    if(data.text) o.text = data.text;
    if(data.url && !(data.text && String(data.text).indexOf(data.url) !== -1)) o.url = data.url;
    if(files.length) o.files = files;
    try { await SH.share(o); }
    catch(e){
      if(isCancel(e)){ var err = new Error('Share canceled'); err.name = 'AbortError'; throw err; }
      throw e;
    }
  }
  if(SH && FS){
    try {
      Object.defineProperty(navigator, 'share', { value: nativeShare, configurable: true, writable: true });
      Object.defineProperty(navigator, 'canShare', { value: function(){ return true; }, configurable: true, writable: true });
    } catch(e){ console.warn('share shim failed', e); }
  }

  /* ---------- 3) الطباعة + الروابط النسبية ---------- */
  var origOpen = window.open.bind(window);
  function doPrint(html){
    if(!PR){ toast('⚠️ الطباعة غير متاحة'); return; }
    PR.print({ html: html, name: 'ملاذ_المعلم' }).catch(function(){ toast('⚠️ تعذّرت الطباعة'); });
  }
  window.open = function(url, target, features){
    if(url === '' || url == null || url === 'about:blank'){
      var buf = [];
      return {
        closed: false,
        document: {
          write: function(h){ buf.push(String(h)); },
          writeln: function(h){ buf.push(String(h) + '\n'); },
          open: function(){}, close: function(){}
        },
        focus: function(){}, blur: function(){}, close: function(){ this.closed = true; },
        print: function(){ doPrint(buf.join('')); }
      };
    }
    if(!/^[a-z][a-z0-9+.\-]*:/i.test(String(url))) url = SITE + '/' + String(url).replace(/^\.?\//, '');
    return origOpen(url, target, features);
  };

  /* ---------- 4) الإشعارات ---------- */
  var SCHED = { active: false };   /* true بعد نجاح جدولة تنبيهات الحصص: نمنع تكرار التنبيه الفوري لنفس الأحداث */
  var DUP_TITLE = /^🔔 (بداية الحصة|نهاية الحصة|بدء الدوام)/;
  if(LN){
    var NN = function(title, opts){
      try {
        if(SCHED.active && DUP_TITLE.test(String(title || ''))) return;   /* التنبيه المجدول سيظهر في موعده */
        LN.schedule({ notifications: [{ id: Math.floor(Math.random() * 2000000000), title: String(title || ''), body: String((opts && opts.body) || '') }] }).catch(function(){});
      } catch(e){}
    };
    NN.permission = 'default';
    NN.requestPermission = function(){
      return LN.requestPermissions().then(function(r){
        NN.permission = (r && r.display === 'granted') ? 'granted' : 'denied';
        if(NN.permission === 'granted'){ ensureExactAlarm(); rebuildSchedule(); }
        return NN.permission;
      }).catch(function(){ NN.permission = 'denied'; return 'denied'; });
    };
    try { LN.checkPermissions().then(function(r){ if(r && r.display === 'granted') NN.permission = 'granted'; }).catch(function(){}); } catch(e){}
    window.Notification = NN;

    /* ----- جدولة تنبيهات الحصص (بداية الدوام + بداية ونهاية كل حصة) ----- */
    var ID_BASE = 1000, ID_MAX = 9999, DAYS_AHEAD = 7, CHANNEL = 'class-bells', FP_KEY = 'malaz_notif_fp';
    var DAY_NAMES = ['الأحد', 'الاثنين', 'الثلاثاء', 'الأربعاء', 'الخميس'];

    function readApp(){
      try { return (typeof appData !== 'undefined' && appData) ? appData : null; } catch(e){ return null; }
    }
    /* يبني قائمة التنبيهات القادمة من بيانات الجدول الحقيقية (لا بيانات افتراضية) */
    function buildPlan(now){
      var ad = readApp(); if(!ad) return [];
      var startStr = ad.schoolStartTime || (ad.shiftType === 'evening' ? '12:00' : '08:00');
      var st = String(startStr).split(':').map(Number); if(isNaN(st[0]) || isNaN(st[1])) return [];
      var pDur = parseInt(ad.periodDuration || 40, 10), bDur = parseInt(ad.breakDuration || 10, 10);
      var maxP = (typeof getMaxDayPeriods === 'function') ? getMaxDayPeriods() : 6;
      var slots = [], cur = st[0] * 60 + st[1], p;
      for(p = 1; p <= maxP; p++){
        slots.push({ p: p, s: cur, e: cur + pDur }); cur += pDur;
        if(p === 2) cur += bDur;
        if(p === 4 && maxP > 4) cur += bDur;
      }
      var plan = [], d;
      for(d = 0; d < DAYS_AHEAD; d++){
        var day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + d);
        var dow = day.getDay(); if(dow > 4) continue;           /* الجمعة والسبت عطلة */
        var name = DAY_NAMES[dow];
        var count = (typeof getDayPeriodsCount === 'function') ? getDayPeriodsCount(name) : 6;
        var subs = (ad.schedule && ad.schedule[name]) || [];
        var at = function(min){ return new Date(day.getFullYear(), day.getMonth(), day.getDate(), 0, min, 0, 0); };
        plan.push({ id: ID_BASE + d * 100, at: at(st[0] * 60 + st[1]), title: '🔔 بدء الدوام', body: 'بدأ اليوم الدراسي' });
        slots.forEach(function(sl){
          if(sl.p > count) return;
          if(sl.p > 1) plan.push({ id: ID_BASE + d * 100 + sl.p * 2, at: at(sl.s), title: '🔔 بداية الحصة ' + sl.p, body: subs[sl.p - 1] || ('الحصة ' + sl.p) });
          plan.push({ id: ID_BASE + d * 100 + sl.p * 2 + 1, at: at(sl.e), title: '🔔 نهاية الحصة ' + sl.p, body: 'انتهت الحصة ' + sl.p });
        });
      }
      var minAt = now.getTime() + 5000;
      return plan.filter(function(n){ return n.at.getTime() > minAt; });
    }
    function fingerprint(){
      var ad = readApp(); if(!ad) return '';
      var n = new Date();
      return JSON.stringify([ad.schedule, ad.dayPeriods, ad.schoolStartTime, ad.periodDuration, ad.breakDuration, ad.shiftType, n.getFullYear(), n.getMonth(), n.getDate()]);
    }
    /* يمسح كل تنبيهات الحصص المجدولة (ضمن نطاق المعرّفات الخاص بها فقط) */
    async function clearSchedule(){
      try {
        var pend = await LN.getPending();
        var mine = ((pend && pend.notifications) || []).filter(function(n){ return n.id >= ID_BASE && n.id <= ID_MAX; }).map(function(n){ return { id: n.id }; });
        if(mine.length) await LN.cancel({ notifications: mine });
        return mine.length;
      } catch(e){ return 0; }
    }
    /* يمسح ثم يعيد بناء الجدولة. يُستدعى تلقائياً عند تعديل الجدول أو فتح التطبيق أو منح الإذن */
    async function rebuildSchedule(){
      try {
        var perm = await LN.checkPermissions();
        if(!perm || perm.display !== 'granted'){ SCHED.active = false; return { ok: false, reason: 'no-permission' }; }
        try { if(LN.createChannel) await LN.createChannel({ id: CHANNEL, name: 'تنبيهات الحصص', description: 'بداية ونهاية الحصص المدرسية', importance: 4, visibility: 1, vibration: true }); } catch(e){}
        await clearSchedule();
        var plan = buildPlan(new Date());
        if(plan.length){
          await LN.schedule({ notifications: plan.map(function(n){
            return { id: n.id, title: n.title, body: n.body, channelId: CHANNEL, schedule: { at: n.at, allowWhileIdle: true } };
          }) });
        }
        SCHED.active = true;
        try { localStorage.setItem(FP_KEY, fingerprint()); } catch(e){}
        return { ok: true, count: plan.length };
      } catch(e){
        console.warn('schedule rebuild failed', e); SCHED.active = false;
        return { ok: false, reason: 'error' };
      }
    }
    /* الجدولة الدقيقة تحتاج إذن «المنبهات والتذكيرات» في أندرويد 12+ */
    async function ensureExactAlarm(){
      try {
        if(!LN.checkExactNotificationSetting) return;
        var r = await LN.checkExactNotificationSetting();
        if(r && r.exact_alarm === 'denied' && !localStorage.getItem('malaz_exact_asked')){
          localStorage.setItem('malaz_exact_asked', '1');
          if(window.confirm('لتصل تنبيهات الحصص في موعدها بالضبط، فعّلي خيار «المنبهات والتذكيرات» لهذا التطبيق من الإعدادات.\nفتح الإعدادات الآن؟') && LN.changeExactNotificationSetting) await LN.changeExactNotificationSetting();
        }
      } catch(e){}
    }
    var rebuildTimer = null;
    function rebuildIfChanged(){
      if(rebuildTimer) clearTimeout(rebuildTimer);
      rebuildTimer = setTimeout(function(){
        var fp = fingerprint(), old = ''; try { old = localStorage.getItem(FP_KEY) || ''; } catch(e){}
        if(fp && fp !== old) rebuildSchedule();
      }, 1500);
    }
    window.MalazNotify = { rebuild: rebuildSchedule, clear: clearSchedule, plan: function(){ return buildPlan(new Date()); } };

    document.addEventListener('DOMContentLoaded', function(){
      /* أي حفظ للبيانات قد يغيّر الجدول: نقارن البصمة ونعيد الجدولة عند التغيّر فقط */
      try {
        var sd = window.saveData;
        if(typeof sd === 'function' && !sd.__malazWrapped){
          var wrapped = function(){ var r = sd.apply(this, arguments); rebuildIfChanged(); return r; };
          wrapped.__malazWrapped = true; window.saveData = wrapped;
        }
      } catch(e){}
      document.addEventListener('visibilitychange', function(){ if(!document.hidden) rebuildIfChanged(); });
      setTimeout(function(){ rebuildSchedule(); }, 2500);
    });
  }

  /* ---------- 4-ب) زر الرجوع الفيزيائي ---------- */
  if(AP && AP.addListener){
    AP.addListener('backButton', function(ev){
      try {
        /* 1) نافذة منبثقة مفتوحة: تُغلق أولاً (الأعلى فالأدنى) */
        var wa = document.querySelector('.wa-menu-panel.open');
        if(wa && typeof window.closeWaMenus === 'function'){ window.closeWaMenus(); return; }
        var open = document.querySelectorAll('.page-modal.show, .modal.active');
        if(open.length){
          var top = open[open.length - 1];
          if(top.id && typeof window.closeModal === 'function') window.closeModal(top.id);
          else top.classList.remove('show', 'active');
          return;
        }
        /* 2) صفحة داخلية: رجوع (يعيدها لسجل التنقل، أو للرئيسية مباشرة) */
        var act = document.querySelector('.page.active'), id = act ? act.id : '';
        if(id && id !== 'homePage' && id !== 'loginPage'){
          if(window.history.state && window.history.state.page && (!ev || ev.canGoBack !== false)) window.history.back();
          else if(typeof window.navigateTo === 'function') window.navigateTo('homePage');
          return;
        }
        /* 3) الرئيسية أو الدخول: خروج من التطبيق */
        AP.exitApp();
      } catch(e){ try { AP.exitApp(); } catch(_){} }
    });
  }

  /* ---------- 5) لا حاجة لـ Service Worker داخل التطبيق ---------- */
  try {
    if('serviceWorker' in navigator){
      navigator.serviceWorker.getRegistrations().then(function(rs){ rs.forEach(function(r){ r.unregister(); }); }).catch(function(){});
    }
    if(window.caches && caches.keys){ caches.keys().then(function(ks){ ks.forEach(function(k){ caches.delete(k); }); }).catch(function(){}); }
  } catch(e){}

  /* ---------- 6) تحميل خط Cairo مسبقاً (للشهادات والصور) ---------- */
  document.addEventListener('DOMContentLoaded', function(){
    try { if(document.fonts && document.fonts.load){ ['400','600','800'].forEach(function(w){ document.fonts.load(w + ' 16px Cairo').catch(function(){}); }); } } catch(e){}
  });
})();
