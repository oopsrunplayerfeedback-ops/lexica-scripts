var lexicaGtagLoaded = false;
  function loadLexicaGtag() {
    if (lexicaGtagLoaded) return;
    lexicaGtagLoaded = true;
    var script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtag/js?id=G-M18BT8ZVMW';
    document.head.appendChild(script);
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    window.gtag = gtag;
    gtag('js', new Date());
    gtag('config', 'G-M18BT8ZVMW');
    window.removeEventListener('scroll', loadLexicaGtag);
    window.removeEventListener('touchstart', loadLexicaGtag);
    window.removeEventListener('mousemove', loadLexicaGtag);
  }
  window.addEventListener('scroll', loadLexicaGtag, {passive:true});
  window.addEventListener('touchstart', loadLexicaGtag, {passive:true});
  window.addEventListener('mousemove', loadLexicaGtag, {passive:true});if (window.LEXICA_GA_IMMEDIATE) loadLexicaGtag();
