(() => {
  const hub = document.querySelector('.lx-collection');
  if (!hub) return;
  const filter = hub.querySelector('.lx-collection-filter');
  const input = filter.querySelector('input');
  const results = filter.querySelector('.lx-collection-results');
  const topics = Array.from(hub.querySelectorAll('.lx-collection-topic'), el => ({
    el, text: el.textContent.toLowerCase()
  }));
  function search() {
    const terms = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    let visible = 0;
    for (const {el, text} of topics) {
      el.hidden = !terms.every(term => text.includes(term));
      if (!el.hidden) visible++;
    }
    results.textContent = visible ? visible + ' of ' + topics.length + ' topics' : 'No topics found. Try another word or clear the search.';
  }
  const directory = hub.querySelector('.lx-collection-directory');
  const compact = window.matchMedia('(max-width: 759px)');
  const syncDirectory = () => { directory.open = !compact.matches; };
  syncDirectory();
  compact.addEventListener('change', syncDirectory);
  filter.hidden = false;
  input.addEventListener('input', search);
  hub.querySelector('.lx-collection-nav').addEventListener('click', () => {
    input.value = '';
    search();
    if (compact.matches) directory.open = false;
  });
  const status = hub.querySelector('.lx-collection-status');
  for (const button of hub.querySelectorAll('[data-lx-copy]')) {
    button.hidden = false;
    button.addEventListener('click', async () => {
      const quote = button.parentElement.querySelector('blockquote');
      try {
        await navigator.clipboard.writeText(quote.textContent.trim());
        button.textContent = 'Copied';
        status.textContent = 'Message copied to clipboard.';
      } catch {
        const selection = window.getSelection();
        const range = document.createRange();
        range.selectNodeContents(quote);
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = 'Message selected. Use your device’s copy command.';
      }
    });
  }
  search();
})();