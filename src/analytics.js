// Google Analytics 4 + Microsoft Clarity. Both load after the first scroll, touch or mouse move
// (or at once when LEXICA_GA_IMMEDIATE is set), so they don't affect page speed scores.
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
    // Microsoft Clarity (heatmaps and session replays), loaded at the same moment as Google Analytics
    // so it never slows the first paint. Project id from Bing Webmaster Tools / clarity.microsoft.com.
    (function(c,l,a,r,i,t,y){
        c[a]=c[a]||function(){(c[a].q=c[a].q||[]).push(arguments)};
        t=l.createElement(r);t.async=1;t.src="https://www.clarity.ms/tag/"+i+"?ref=bwt";
        y=l.getElementsByTagName(r)[0];y.parentNode.insertBefore(t,y);
    })(window, document, "clarity", "script", "zte26gh320");
    window.removeEventListener('scroll', loadLexicaGtag);
    window.removeEventListener('touchstart', loadLexicaGtag);
    window.removeEventListener('mousemove', loadLexicaGtag);
  }
  window.addEventListener('scroll', loadLexicaGtag, {passive:true});
  window.addEventListener('touchstart', loadLexicaGtag, {passive:true});
  window.addEventListener('mousemove', loadLexicaGtag, {passive:true});if (window.LEXICA_GA_IMMEDIATE) loadLexicaGtag();
