(function () {
  'use strict';
  var body = document.querySelector('.post-body.entry-content');
  if (!body || body.querySelector('img[src]')) return;
  var plain = function (element) { return (element.innerText || element.textContent).replace(/\s+/g, ' ').trim(); };
  var section = body.querySelector('section#lexica-practical-case, section.lexica-practical-example');
  var example = section && section.querySelector('blockquote');
  var context = section && section.querySelector('p');
  var scene = context ? plain(context) : '';
  var quote = example ? plain(example).replace(/^“|”$/g, '') : '';
  var sceneLabel = 'THE SITUATION';
  var quoteLabel = 'TRY SAYING';

  if (!scene || !quote) {
    var heading = body.querySelector('h1') || document.querySelector('h1');
    if (!heading) return;
    scene = plain(heading);
    sceneLabel = 'THE TOPIC';
    var selectors = ['.main-copy', 'blockquote', '.script-highlight', '.script-text'];
    for (var i = 0; i < selectors.length; i++) {
      example = Array.from(body.querySelectorAll(selectors[i])).find(function (node) {
        return plain(node).length >= 15;
      });
      if (example) break;
    }
    if (example) {
      var sample = plain(example.querySelector('.script-text') || example);
      var quoted = sample.match(/“([^”]+)”|"([^"]+)"/);
      quote = quoted ? quoted[1] || quoted[2] : sample.replace(/^\[[^\]]{35,}\]\s*/, '').replace(/^(?:example|sample script|script|try saying)\s*:\s*/i, '');
    } else {
      var preferred = {
        'the-asymmetric-deference-architecture-scripts.html': 'I can give you the three verified numbers',
        'how-to-move-beyond-surface-level-small.html': 'Which part of the path do you like?',
        'high-stakes-upward-communication.html': 'We can keep Friday only if the backup kit'
      }[location.pathname.split('/').pop()];
      Array.from(body.querySelectorAll('p')).some(function (paragraph) {
        var candidates = Array.from(plain(paragraph).matchAll(/“([^”]{18,})”|"([^"]{18,})"/g), function (match) {
          return match[1] || match[2];
        });
        quote = preferred ? candidates.find(function (candidate) {
          return candidate.indexOf(preferred) === 0;
        }) : candidates[0];
        if (!quote) return false;
        example = paragraph;
        return true;
      });
    }
    if (quote && quote.length > 225) {
      var sentences = quote.slice(0, 226).match(/^.*[.!?](?=\s|$)/);
      quote = sentences && sentences[0].length >= 70
        ? sentences[0]
        : quote.slice(0, 225).replace(/\s+\S*$/, '') + '…';
      quoteLabel = 'SCRIPT EXCERPT';
    }
  }
  if (!scene || !quote || !example) return;

  var canvas = document.createElement('canvas');
  var ctx = canvas.getContext('2d');
  if (!ctx) return;
  var family = 'system-ui, sans-serif';
  var palettes = [
    ['#81e3ed', '#153039', '#0e1926'],
    ['#efc381', '#3c2e27', '#181825'],
    ['#c4b3fa', '#302747', '#14192c'],
    ['#a5dcc4', '#1e362e', '#102426']
  ];
  var key = Array.from(location.pathname).reduce(function (sum, letter) { return (sum * 31 + letter.charCodeAt(0)) >>> 0; }, 0);
  var colors = palettes[key % palettes.length];
  function wrap(text, font, maxWidth) {
    ctx.font = font;
    var lines = [];
    var line = '';
    text.split(' ').forEach(function (word) {
      var candidate = line ? line + ' ' + word : word;
      if (line && ctx.measureText(candidate).width > maxWidth) {
        lines.push(line);
        line = word;
      } else {
        line = candidate;
      }
    });
    if (line) lines.push(line);
    return lines;
  }
  function rounded(x, y, w, h, r, color) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
    ctx.fillStyle = color;
    ctx.fill();
  }
  function label(text, x, y, color) {
    ctx.fillStyle = color;
    ctx.font = '700 22px ' + family;
    ctx.fillText(text, x, y);
  }
  function paragraph(lines, font, x, y, step, color) {
    ctx.font = font;
    ctx.fillStyle = color;
    lines.forEach(function (line, i) { ctx.fillText(line, x, y + i * step); });
  }
  var width = 620;
  var sceneFont = '500 29px ' + family;
  var quoteFont = '650 33px ' + family;
  var sceneLines = wrap(scene, sceneFont, 522);
  var quoteLines = wrap('“' + quote + '”', quoteFont, 484);
  var bubbleY = 133 + sceneLines.length * 39;
  var bubbleH = 72 + quoteLines.length * 45;
  var height = bubbleY + bubbleH + 49;
  var density = 2;
  canvas.width = width * density;
  canvas.height = height * density;
  ctx.scale(density, density);
  var bg = ctx.createLinearGradient(0, 0, width, height);
  bg.addColorStop(0, colors[2]);
  bg.addColorStop(1, '#10151d');
  rounded(0, 0, width, height, 24, bg);
  rounded(34, 32, 32, 32, 11, colors[0]);
  rounded(43, 40, 14, 11, 3, colors[2]);
  ctx.fillStyle = colors[2];
  ctx.beginPath();
  ctx.moveTo(46, 49); ctx.lineTo(46, 54); ctx.lineTo(51, 49); ctx.fill();
  label('LEXICA SCRIPTS', 80, 55, '#f3f5f9');
  ctx.fillStyle = '#3a4652';
  ctx.fillRect(35, 79, width - 70, 1);
  label(sceneLabel, 37, 117, colors[0]);
  paragraph(sceneLines, sceneFont, 37, 157, 39, '#edf3fa');
  rounded(34, bubbleY, width - 68, bubbleH, 17, colors[1]);
  ctx.fillStyle = colors[1];
  ctx.beginPath();
  ctx.moveTo(57, bubbleY + bubbleH - 4); ctx.lineTo(57, bubbleY + bubbleH + 15);
  ctx.lineTo(79, bubbleY + bubbleH - 4); ctx.fill();
  label(quoteLabel, 62, bubbleY + 37, colors[0]);
  paragraph(quoteLines, quoteFont, 62, bubbleY + 82, 45, '#fbfcff');

  var picture = document.createElement('img');
  picture.className = 'lexica-script-visual';
  picture.src = canvas.toDataURL('image/webp', 0.9);
  picture.width = width;
  picture.height = height;
  picture.decoding = 'async';
  picture.alt = 'Illustrated script. ' + scene + ' Example: ' + quote;
  picture.style.cssText = 'display:block;width:100%;max-width:620px;height:auto;margin:16px auto 22px;border-radius:14px';
  example.insertAdjacentElement('afterend', picture);
})();