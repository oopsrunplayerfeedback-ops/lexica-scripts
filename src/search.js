(function () {
  var q = new URLSearchParams(location.search).get('q') || '';
  var input = document.getElementById('q'), out = document.getElementById('lx2-results'), st = document.getElementById('lx2-status');
  if (!input) return;
  input.value = q;
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  if (!q.trim()) { st.textContent = 'Type a situation, e.g. “first date” or “follow up”.'; return; }

  // Words that carry no meaning in a search ("how to say no to my boss" -> "no", "boss").
  var STOP = ' a an the to of and or for in on at with by as is are be it this that from how what when who why do does did i me my we our you your they them their someone something some about into can could would should will just say tell ask write reply respond send get need want way best good ';
  // Everyday words people type, mapped to the words the guides use.
  var SYN = {
    boss: ['boss', 'manager', 'supervisor'], manager: ['manager', 'boss', 'supervisor'], supervisor: ['supervisor', 'manager', 'boss'],
    coworker: ['coworker', 'colleague', 'teammate'], 'co-worker': ['coworker', 'colleague', 'teammate'], colleague: ['colleague', 'coworker', 'teammate'],
    text: ['text', 'message', 'dm'], texting: ['text', 'message'], message: ['message', 'text', 'dm'], dm: ['dm', 'message', 'text'],
    sorry: ['sorry', 'apolog'], apologize: ['apolog', 'sorry'], apologise: ['apolog', 'sorry'], apology: ['apolog', 'sorry'],
    thanks: ['thank', 'gratitude'], thank: ['thank', 'gratitude'], grateful: ['thank', 'gratitude'],
    decline: ['decline', 'refuse', 'turn down'], refuse: ['refuse', 'decline'], reject: ['reject', 'decline', 'turn down'],
    boyfriend: ['boyfriend', 'partner'], girlfriend: ['girlfriend', 'partner'], bf: ['boyfriend', 'partner'], gf: ['girlfriend', 'partner'],
    breakup: ['break up', 'breakup', 'end things'], job: ['job', 'work', 'career'], interview: ['interview'],
    condolence: ['condolence', 'sympathy', 'grief', 'loss'], condolences: ['condolence', 'sympathy', 'grief', 'loss'], sympathy: ['sympathy', 'condolence', 'grief'],
    mom: ['mom', 'mother', 'parent'], dad: ['dad', 'father', 'parent'], parents: ['parent', 'family'],
    bday: ['birthday'], wedding: ['wedding', 'marriage'], crush: ['crush', 'ask out', 'date'], ghosted: ['ghost', 'no reply', 'ignored'], ghosting: ['ghost', 'no reply']
  };
  function stem(w) {
    if (w.length <= 4) return w;
    return w.replace(/(ings|ing|ies|ied|ed|es|s|e|y)$/, '').replace(/(.)\1$/, '$1') || w;
  }
  function words(s) { return (' ' + String(s || '').toLowerCase().replace(/[^a-z0-9'\- ]+/g, ' ') + ' '); }
  // A form matches a whole word, or the start of a word for longer terms (apolog -> apologize, apology).
  function has(text, form) {
    if (form.indexOf(' ') > -1) return text.indexOf(' ' + form + ' ') > -1 || text.indexOf(' ' + form) > -1;
    if (form.length < 4) return text.indexOf(' ' + form + ' ') > -1;
    return text.indexOf(' ' + stem(form)) > -1;
  }
  var raw = q.toLowerCase().replace(/[^a-z0-9'\- ]+/g, ' ').split(/\s+/).filter(Boolean);
  var terms = raw.filter(function (t) { return STOP.indexOf(' ' + t + ' ') < 0; });
  if (!terms.length) terms = raw;
  var groups = terms.map(function (t) { return SYN[t] || [t]; });

  function score(p, needAll) {
    var t = words(p.t), e = words(p.e + ' ' + p.c), h = words(p.h), k = words(p.k), s = 0, hit = 0;
    for (var i = 0; i < groups.length; i++) {
      var best = 0;
      for (var j = 0; j < groups[i].length; j++) {
        var f = groups[i][j], w = j === 0 ? 1 : 0.8;
        if (has(t, f)) best = Math.max(best, 5 * w); else if (has(e, f) || has(h, f)) best = Math.max(best, 2.5 * w); else if (has(k, f)) best = Math.max(best, 1 * w);
      }
      if (!best && needAll) return 0;
      if (best) hit++;
      s += best;
    }
    return hit ? s + hit * 2 : 0;
  }
  function run(all, needAll) {
    return all.map(function (p) { return { s: score(p, needAll), p: p }; }).filter(function (r) { return r.s > 0; })
      .sort(function (a, b) { return b.s - a.s || (a.p.d < b.p.d ? 1 : -1); }).slice(0, 60);
  }
  fetch('/search-index.json').then(function (r) { return r.json(); }).then(function (all) {
    var res = run(all, true), loose = false;
    if (!res.length && groups.length > 1) { res = run(all, false); loose = true; }
    st.textContent = !res.length ? 'No scripts found for “' + q + '”. Try one or two words, like “boss” or “thank you”.'
      : loose ? 'No guide matches every word. Closest matches for “' + q + '”:'
      : res.length + ' script' + (res.length > 1 ? 's' : '') + ' for “' + q + '”';
    out.innerHTML = res.map(function (r) {
      return '<a class="lx2-card" href="' + esc(r.p.u) + '"><span class="lx2-chip">' + esc(r.p.c) + '</span><h3>' + esc(r.p.t) + '</h3><p>' + esc(r.p.e) + '</p>'
        + (r.p['in'] ? '<span class="lx2-in">In: ' + esc(r.p['in']) + '</span>' : '') + '<span class="lx2-more">Read script →</span></a>';
    }).join('');
  }).catch(function () { st.textContent = 'Search could not load. Please refresh.'; });
})();
