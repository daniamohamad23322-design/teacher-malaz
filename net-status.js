/* ملاذ المعلم — شريط حالة الاتصال (ويب + أندرويد).
   يوضّح للمعلمة أن بياناتها تُحفظ على الجهاز عند انقطاع الإنترنت وأنها ستُزامَن تلقائياً عند عودته.
   لا يعدّل أي بيانات. */
(function(){
  'use strict';
  var bar = null, hideTimer = null;

  function ensureBar(){
    if(bar) return bar;
    bar = document.createElement('div');
    bar.id = 'netStatusBar';
    bar.setAttribute('role', 'status');
    bar.setAttribute('aria-live', 'polite');
    bar.style.cssText = 'position:fixed;top:0;left:0;right:0;z-index:10050;display:none;text-align:center;' +
      'padding:calc(env(safe-area-inset-top,0px) + 7px) 12px 7px;font-size:.78rem;font-weight:600;line-height:1.5;' +
      'color:#fff;pointer-events:none;box-shadow:0 2px 8px rgba(0,0,0,.25);direction:rtl;';
    document.body.appendChild(bar);
    return bar;
  }
  function show(kind){
    var b = ensureBar();
    if(hideTimer){ clearTimeout(hideTimer); hideTimer = null; }
    if(kind === 'offline'){
      b.style.background = '#B45309';
      b.textContent = '📴 لا يوجد اتصال بالإنترنت — بياناتك تُحفظ على جهازك وستُزامَن تلقائياً عند عودة الاتصال';
      b.style.display = 'block';
    } else {
      b.style.background = '#15803D';
      b.textContent = '✅ عاد الاتصال — تتم مزامنة بياناتك';
      b.style.display = 'block';
      hideTimer = setTimeout(function(){ b.style.display = 'none'; }, 3500);
    }
  }
  function onOffline(){ show('offline'); }
  function onOnline(){ show('online'); }

  window.addEventListener('offline', onOffline);
  window.addEventListener('online', onOnline);
  function init(){ if(navigator.onLine === false) show('offline'); }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  window.MalazNet = { isOnline: function(){ return navigator.onLine !== false; } };
})();
