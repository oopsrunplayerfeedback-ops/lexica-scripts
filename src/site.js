(function () {
  'use strict';
  var menu = document.querySelector('.lx2-menu');
  if (menu) {
    document.addEventListener('click', function (e) { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    document.addEventListener('keydown', function (e) { if (menu.open && e.key === 'Escape') { menu.open = false; menu.querySelector('summary').focus(); } });
  }
  document.querySelectorAll('.lx2-cats a, .lx2-menu nav a').forEach(function (a) {
    var here = location.pathname;
    if (a.pathname === here) a.setAttribute('aria-current', 'page');
    else if (a.pathname !== '/' && here.indexOf(a.pathname) === 0) a.setAttribute('aria-current', 'true');
  });
  // keep the active section tab visible when the tab row scrolls sideways
  var activeTab = document.querySelector('.lx2-cats a[aria-current]');
  if (activeTab && activeTab.scrollIntoView) { try { activeTab.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (e) {} }

  // light / dark theme (remembered on this device, like Lucky Almanac)
  var themeBtn = document.querySelector('.lx2-theme');
  function paintTheme(t) {
    document.documentElement.dataset.theme = t;
    var m = document.querySelector('meta[name="theme-color"]');
    if (m) m.setAttribute('content', t === 'light' ? '#f7f5f0' : '#050507');
    if (themeBtn) themeBtn.setAttribute('aria-pressed', t === 'light' ? 'true' : 'false');
  }
  paintTheme(document.documentElement.dataset.theme === 'light' ? 'light' : 'dark');
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var t = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
    paintTheme(t);
    try { localStorage.setItem('lx-theme', t); } catch (e) {}
  });

  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { window.prompt('Copy this script:', text); });
    } else {
      window.prompt('Copy this script:', text);
      done();
    }
  }

  // Buttons used inside older posts (the Blogger theme defined these globally).
  window.lexicaCopiedState = window.lexicaCopiedState || function (btn) {
    var old = btn.innerText;
    btn.innerText = '✓ COPIED';
    btn.classList.add('is-copied');
    setTimeout(function () { btn.innerText = old; btn.classList.remove('is-copied'); }, 2000);
  };
  window.copyScript = window.copyScript || function (btn) {
    var card = btn.closest('.script-card');
    var target = card && (card.querySelector('.copy-target') || card.querySelector('.script-highlight') || card.querySelector('.script-text') || card.querySelector('blockquote'));
    if (!target) return;
    copyText(target.innerText.trim(), function () { window.lexicaCopiedState(btn); });
  };
  window.toggleMore = window.toggleMore || function (btn) {
    var card = btn.closest('.script-card');
    var content = card && card.querySelector('.extra-content');
    if (!content) return;
    var show = getComputedStyle(content).display === 'none';
    content.style.display = show ? 'block' : 'none';
    btn.innerText = show ? 'VIEW LESS' : 'VIEW MORE';
  };
  window.sharePost = window.sharePost || function () {
    var data = { title: document.title, url: location.href };
    if (navigator.share) { navigator.share(data).catch(function () {}); return; }
    copyText(location.href, function () { alert('Link copied!'); });
  };

  // One-click copy for every script line that has no copy button yet.
  var body = document.querySelector('.post-wrapper .post-body');
  if (!body) return;
  var hasOwnButton = function (el) {
    if (el.matches('[data-lexica-line], .copy-target') || el.querySelector('[data-lexica-line], .copy-target') || el.closest('[data-lexica-line], .lx-collection')) return true;
    var card = el.closest('.script-card');
    return card && card.querySelector('button[onclick*="copyScript"], [data-lexica-copy], [data-lx-copy]');
  };
  var seen = [];
  body.querySelectorAll('blockquote, .script-text, .main-copy').forEach(function (el) {
    if (seen.some(function (s) { return s.contains(el) || el.contains(s); })) return;
    // only real script lines: no headings, sections or nested quotes inside, and not a whole article block
    if (el.querySelector('h1,h2,h3,h4,h5,h6,section,article,blockquote,ul,ol,table')) return;
    var text = (el.innerText || '').replace(/\s+/g, ' ').trim().replace(/^[“"]|[”"]$/g, '');
    if (text.length < 12 || text.length > 700 || hasOwnButton(el)) return;
    seen.push(el);
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'lx2-copy-btn';
    btn.textContent = 'Copy';
    btn.setAttribute('aria-label', 'Copy this script');
    btn.addEventListener('click', function () {
      copyText(text, function () {
        btn.textContent = 'Copied ✓';
        btn.classList.add('is-copied');
        setTimeout(function () { btn.textContent = 'Copy'; btn.classList.remove('is-copied'); }, 1800);
      });
    });
    el.classList.add('lx2-has-copy');
    el.insertAdjacentElement('afterend', btn);
  });
})();

// Live visitor counter: a small "online · today" button fixed at the bottom left, like on Lucky Almanac.
// It is shown only once today's visitors reach visitorCounterShowFrom (site.config.json).
// Tap it for details. No cookies or local storage: the Worker counts visitors anonymously.
// Automated browsers are skipped, requests give up after 8 seconds, and the button hides itself
// if its numbers are more than 6 minutes old, so it never shows stale figures.
(function () {
  var btn = document.getElementById('lx-vc'), panel = document.getElementById('lx-vc-more');
  if (!btn || !panel || !window.fetch || navigator.webdriver) return;
  var fmt = function (n) { try { return Number(n).toLocaleString('en-US'); } catch (e) { return String(n); } };
  var busy = false, last = 0, asked = 0;
  var showFrom = parseInt(btn.getAttribute('data-show-from'), 10) || 0;   // visitorCounterShowFrom in site.config.json
  function set(k, v) {
    document.querySelectorAll('[data-k="' + k + '"]').forEach(function (el) { el.textContent = fmt(v); });
    document.querySelectorAll('[data-pl^="' + k + '|"]').forEach(function (el) { var w = el.getAttribute('data-pl').split('|'); el.textContent = v === 1 ? w[1] : w[2]; });
  }
  function show(d) {
    if (!d || typeof d.online !== 'number') return false;
    // The visit is always counted (the POST above); the button only appears on days with enough visitors.
    if (d.today < showFrom) { btn.hidden = true; panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); last = Date.now(); return true; }
    var on = Math.max(1, d.online), td = Math.max(1, d.today), tt = Math.max(td, d.total || 0);
    set('online', on); set('today', td); set('total', tt);
    btn.setAttribute('aria-label', fmt(on) + ' online, ' + fmt(td) + ' visitors today. Show details');
    last = Date.now(); btn.hidden = false;
    return true;
  }
  function stale() {
    if (last && Date.now() - last > 360000) { btn.hidden = true; panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
  }
  function ping() {
    if (busy || document.visibilityState === 'hidden' || Date.now() - asked < 30000) return;
    busy = true; asked = Date.now();
    var ac = window.AbortController ? new AbortController() : null;
    var tm = setTimeout(function () { if (ac) ac.abort(); }, 8000);
    fetch('/api/stats', { method: 'POST', credentials: 'omit', cache: 'no-store', signal: ac ? ac.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (!show(d)) stale(); })
      .catch(stale)
      .then(function () { clearTimeout(tm); busy = false; });
  }
  btn.addEventListener('click', function () {
    var open = btn.getAttribute('aria-expanded') !== 'true';
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    panel.hidden = !open;
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && !panel.hidden) { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); btn.focus(); }
  });
  document.addEventListener('click', function (e) {
    if (!panel.hidden && !panel.contains(e.target) && !btn.contains(e.target)) { panel.hidden = true; btn.setAttribute('aria-expanded', 'false'); }
  });
  setTimeout(ping, 1200);
  setInterval(function () { ping(); stale(); }, 60000);
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') ping(); });
})();
