// Reader feedback form on /feedback/. Sends to the Worker at /api/feedback (same site).
// The "Page" field is filled from ?page=<url> or from the LEXICA page the reader came from.
(function () {
  var form = document.getElementById('lx-fb');
  if (!form || !window.fetch) return;
  var $ = function (id) { return document.getElementById(id); };
  var result = $('lx-fb-result'), button = $('lx-fb-send');
  var MSG = {
    ok: 'Thank you! Your feedback has been sent. If you left an email address, we may reply within a few days.',
    empty: 'Please write a few words about your feedback.',
    link: 'Please paste a full link starting with https://, or leave the field empty.',
    too_many: 'You have sent several messages in a short time. Please try again in a few minutes.',
    failed: 'Sorry, your feedback could not be sent. Please try again, or email us from the Contact page.'
  };

  var params = new URLSearchParams(location.search);
  var page = params.get('page') || '';
  if (!page && document.referrer.indexOf(location.origin + '/') === 0 && document.referrer.indexOf('/feedback/') < 0) page = document.referrer;
  if (page && /^https?:\/\//i.test(page)) $('lx-fb-page').value = page.slice(0, 500);
  var kind = params.get('kind');
  if (kind && form.querySelector('input[name=kind][value="' + kind.replace(/[^a-z]/g, '') + '"]')) {
    form.querySelector('input[name=kind][value="' + kind.replace(/[^a-z]/g, '') + '"]').checked = true;
  }

  function show(type, text) {
    result.hidden = false;
    result.className = 'lx-fb-msg lx-fb-' + type;
    result.textContent = text;
    result.focus();
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var description = $('lx-fb-desc').value.trim();
    var media = $('lx-fb-media').value.trim();
    var pageUrl = $('lx-fb-page').value.trim();
    if (description.length < 3) { show('bad', MSG.empty); $('lx-fb-desc').focus(); return; }
    if (media && !/^https?:\/\/\S+$/i.test(media)) { show('bad', MSG.link); $('lx-fb-media').focus(); return; }
    if (pageUrl && !/^https?:\/\/\S+$/i.test(pageUrl)) { show('bad', MSG.link); $('lx-fb-page').focus(); return; }
    var checked = form.querySelector('input[name=kind]:checked');
    button.disabled = true;
    button.textContent = 'Sending…';
    fetch('/api/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        kind: checked ? checked.value : 'bug', area: $('lx-fb-area').value, description: description,
        page: pageUrl, media: media, contact: $('lx-fb-contact').value.trim(), website: $('lx-fb-website').value
      })
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (answer) {
        if (response.ok && answer.ok) {
          show('ok', MSG.ok);
          $('lx-fb-desc').value = ''; $('lx-fb-media').value = '';
        } else {
          show('bad', MSG[answer.error] || MSG.failed);
        }
      });
    }).catch(function () {
      show('bad', MSG.failed);
    }).then(function () {
      button.disabled = false;
      button.textContent = 'Send feedback';
    });
  });
})();
