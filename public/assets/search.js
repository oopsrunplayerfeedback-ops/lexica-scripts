(function () {
  var q = new URLSearchParams(location.search).get('q') || '';
  var input = document.getElementById('q'), out = document.getElementById('lx2-results'), st = document.getElementById('lx2-status');
  if (!input) return;
  input.value = q;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  if (!q.trim()) { st.textContent = 'Type a situation, e.g. “first date” or “follow up”.'; return; }
  var terms = q.toLowerCase().split(/\s+/).filter(Boolean);
  fetch('/search-index.json').then(function (r) { return r.json(); }).then(function (all) {
    var res = all.map(function (p) {
      var t = p.t.toLowerCase(), e = (p.e + ' ' + p.c).toLowerCase(), s = 0;
      for (var i = 0; i < terms.length; i++) {
        if (t.indexOf(terms[i]) > -1) s += 3; else if (e.indexOf(terms[i]) > -1) s += 1; else return null;
      }
      return { s: s, p: p };
    }).filter(Boolean).sort(function (a, b) { return b.s - a.s || (a.p.d < b.p.d ? 1 : -1); }).slice(0, 60);
    st.textContent = res.length ? res.length + ' script' + (res.length > 1 ? 's' : '') + ' for “' + q + '”' : 'No scripts found for “' + q + '”. Try a shorter phrase.';
    out.innerHTML = res.map(function (r) {
      return '<a class="lx2-card" href="' + esc(r.p.u) + '"><span class="lx2-chip">' + esc(r.p.c) + '</span><h3>' + esc(r.p.t) + '</h3><p>' + esc(r.p.e) + '</p><span class="lx2-more">Read script →</span></a>';
    }).join('');
  }).catch(function () { st.textContent = 'Search could not load. Please refresh.'; });
})();
