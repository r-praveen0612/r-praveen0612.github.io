/* ==========================================================================
   site.js: small helpers. Every page works without this file: the copy
   buttons and the publication filters stay hidden until this script runs,
   and nothing is faded out unless this script runs (see the end of the file).
   Parts: copy buttons, publication filters, progress line + header shadow
   (older browsers only), home story, header name, 404 address, spotlight
   on cards and magnetic buttons (mouse only), picture viewer, fade and rise of the parts
   below the screen.
   ========================================================================== */
(function () {
  'use strict';

  // A hidden line that screen readers read out when it changes ("Copied").
  var live = document.createElement('p');
  live.className = 'visually-hidden';
  live.setAttribute('role', 'status');
  document.body.appendChild(live);

  // Put a text on the clipboard. Modern browsers: the Clipboard API.
  // If that is missing or refused: a hidden text box is selected and copied.
  function copy(text) {
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(function () { return copyOld(text); });
    }
    return copyOld(text);
  }

  function copyOld(text) {
    return new Promise(function (resolve, reject) {
      var box = document.createElement('textarea');
      box.value = text;
      box.setAttribute('readonly', '');
      box.style.position = 'fixed';
      box.style.opacity = '0';
      document.body.appendChild(box);
      box.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(box);
      if (ok) { resolve(); } else { reject(); }
    });
  }

  // Copy buttons: <button data-copy="text" data-done="Copied" hidden>
  document.querySelectorAll('button[data-copy]').forEach(function (button) {
    var label = button.textContent;
    button.hidden = false;                       // show the button now that it can work
    button.addEventListener('click', function () {
      copy(button.getAttribute('data-copy')).then(function () {
        var done = button.getAttribute('data-done');
        button.textContent = done;               // "Copied" on the button ...
        live.textContent = done;                 // ... and for screen readers
        setTimeout(function () {
          button.textContent = label;
          live.textContent = '';
        }, 2000);
      }, function () { /* copying refused: the text is still visible to select by hand */ });
    });
  });

  // Publication filters (on the page only when there are enough publications)
  var form = document.querySelector('form[data-filters]');
  if (form) {
    form.hidden = false;
    var pubs = document.querySelectorAll('.pub[data-type]');
    form.addEventListener('change', function () {
      var type = form.elements.ftype.value;
      var year = form.elements.fyear.value;
      pubs.forEach(function (li) {
        var hide = (type !== '' && li.getAttribute('data-type') !== type) ||
                   (year !== '' && li.getAttribute('data-year') !== year);
        li.hidden = hide;
      });
      // hide a group heading ("Published", ...) when none of its entries is left
      document.querySelectorAll('.pub-group').forEach(function (group) {
        group.hidden = !group.querySelector('.pub:not([hidden])');
      });
    });
  }

  // ---------- Reading: progress line and header shadow ----------
  // Newer browsers do both in CSS (site.css, "scroll-driven"). Older ones: this listener sets
  // --p (0 to 1, how far down the page) on the line and "is-scrolled" on the header.
  var noTimeline = !(window.CSS && CSS.supports && CSS.supports('animation-timeline: scroll()'));
  var bar = document.querySelector('.progress');
  var header = document.querySelector('.site-header');
  if (noTimeline && (bar || header)) {
    var queued = false;
    var update = function () {
      queued = false;
      var room = document.documentElement.scrollHeight - window.innerHeight;   // how far the page can scroll
      var y = window.scrollY;
      if (bar) { bar.style.setProperty('--p', room > 0 ? Math.min(1, y / room).toFixed(4) : 0); }
      if (header) { header.classList.toggle('is-scrolled', y > 4); }
    };
    // at most one update per screen refresh, however often the scroll event fires
    var ask = function () { if (!queued) { queued = true; requestAnimationFrame(update); } };
    window.addEventListener('scroll', ask, { passive: true });
    window.addEventListener('resize', ask);
    update();
  }

  // ---------- Home: the "From powder to part" story ----------
  // Large screens ("story-on", set in the page head): the step crossing a line a little above
  // the middle of the screen becomes the active one; its drawing shows beside the text (the
  // drawing's own short movement is in site.css). Phones: every step shows its own drawing.
  var story = document.querySelector('.story');
  if (story && document.documentElement.classList.contains('story-on') && 'IntersectionObserver' in window) {
    var steps = story.querySelectorAll('.story-step');
    var arts = story.querySelectorAll('.story-frame .story-art');
    var activate = function (n) {
      steps.forEach(function (s) { s.classList.toggle('is-active', s.getAttribute('data-stage') === n); });
      arts.forEach(function (a, i) {
        var on = String(i + 1) === n;
        if (on && !a.classList.contains('is-active')) {
          a.classList.add('is-active');                    // switching it on (again) plays its movement
        } else if (!on) {
          a.classList.remove('is-active');
        }
      });
    };
    activate('1');
    var reading = new IntersectionObserver(function (seen) {
      seen.forEach(function (s) { if (s.isIntersecting) { activate(s.target.getAttribute('data-stage')); } });
    }, { rootMargin: '-45% 0px -50% 0px' });                                     // a thin band at 45-50 % of the height
    steps.forEach(function (s) { reading.observe(s); });
  }

  // ---------- Home: the name in the header appears once the big name has scrolled away ----------
  var big = document.querySelector('.hero-name');
  if (big && document.documentElement.classList.contains('brand-wait')) {
    new IntersectionObserver(function (seen) {
      document.documentElement.classList.toggle('brand-in', !seen[0].isIntersecting);
    }, { rootMargin: '-72px 0px 0px 0px' }).observe(big);                        // 72 px: under the header
  }

  // ---------- 404 page: the terminal "opens" the address the visitor asked for ----------
  var asked = document.querySelector('.term-path');
  if (asked) { asked.textContent = location.pathname; }          // textContent: shown as plain text, never as HTML

  // ---------- Spotlight on cards and magnetic buttons (Phase 5) ----------
  // Only with a real mouse and motion allowed; touch screens and reduced motion get the plain look.
  var mouse = window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches &&
              !matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (mouse) {
    // Spotlight: the glow (.spot::after in site.css) is moved to the mouse with transform only,
    // at most once per screen refresh.
    document.querySelectorAll('.card, .overview-card, .band').forEach(function (card) {
      card.classList.add('spot');
      var x = 0, y = 0, queued = false;
      var place = function () {
        queued = false;
        var r = card.getBoundingClientRect();                    // where the card is now (it may have scrolled)
        card.style.setProperty('--mx', (x - r.left).toFixed(0) + 'px');
        card.style.setProperty('--my', (y - r.top).toFixed(0) + 'px');
      };
      card.addEventListener('pointermove', function (e) {
        x = e.clientX; y = e.clientY;
        if (!queued) { queued = true; requestAnimationFrame(place); }
      });
      card.addEventListener('pointerenter', function (e) { x = e.clientX; y = e.clientY; place(); card.classList.add('is-lit'); });
      card.addEventListener('pointerleave', function () { card.classList.remove('is-lit'); });
    });

    // Magnetic buttons: GitHub, LinkedIn, ORCID (the outside links among the About page buttons).
    // The button leans towards the mouse: a quarter of the distance, at most 6 px across and 4 px up or down.
    document.querySelectorAll('.buttons a.button[href^="http"]').forEach(function (b) {
      b.classList.add('magnet');
      b.addEventListener('pointermove', function (e) {
        var r = b.getBoundingClientRect();
        var dx = Math.max(-6, Math.min(6, (e.clientX - (r.left + r.width / 2)) * 0.25));
        var dy = Math.max(-4, Math.min(4, (e.clientY - (r.top + r.height / 2)) * 0.25));
        b.classList.remove('is-away');
        b.style.transform = 'translate(' + dx.toFixed(1) + 'px, ' + dy.toFixed(1) + 'px)';
      });
      b.addEventListener('pointerleave', function () {
        b.classList.add('is-away');                               // a slower, softer way back
        b.style.transform = '';
      });
    });
  }

  // ---------- Pictures open larger (picture viewer) ----------
  // Each photo (own or temporary; not the "Picture to come" drawing) becomes a button. It opens
  // one shared viewer: a <dialog>, which keeps keyboard focus inside, closes with Esc and gives
  // focus back afterwards. In the "Photos" grid, Previous / Next (and the arrow keys) go through
  // the grid. Without JavaScript or <dialog> support the pictures simply stay as they are.
  var figs = document.querySelectorAll('figure.photo[data-open]');
  if (figs.length && window.HTMLDialogElement) {
    var first = figs[0].dataset;
    var box = document.createElement('dialog');
    box.className = 'lightbox';
    box.setAttribute('aria-label', first.open);
    var bigFig = document.createElement('figure');
    var big = document.createElement('img');
    var cap = document.createElement('figcaption');
    bigFig.appendChild(big); bigFig.appendChild(cap);
    var tools = document.createElement('div');
    tools.className = 'lightbox-bar';
    var count = document.createElement('p');
    count.className = 'lightbox-count';
    function button(text) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = text;
      return b;
    }
    var prev = button(first.prev), next = button(first.next), close = button(first.close);
    tools.appendChild(count); tools.appendChild(prev); tools.appendChild(next); tools.appendChild(close);
    box.appendChild(bigFig); box.appendChild(tools);
    document.body.appendChild(box);

    var group = [], at = 0, opener = null;
    function show(i) {                                    // put picture i of the group in the viewer
      at = (i + group.length) % group.length;
      var img = group[at].querySelector('img'), fc = group[at].querySelector('figcaption');
      big.src = img.currentSrc || img.src;
      big.alt = img.alt;
      box.setAttribute('aria-label', img.alt || first.open);   // screen readers name the viewer
      cap.textContent = '';
      if (fc) { Array.prototype.forEach.call(fc.childNodes, function (n) { cap.appendChild(n.cloneNode(true)); }); }
      var many = group.length > 1;
      prev.hidden = next.hidden = count.hidden = !many;
      count.textContent = many ? first.count.replace('{n}', at + 1).replace('{total}', group.length) : '';
    }
    Array.prototype.forEach.call(figs, function (fig) {
      var img = fig.querySelector('img');
      var open = document.createElement('button');
      open.type = 'button';
      open.className = 'photo-open';
      open.setAttribute('aria-label', fig.dataset.open + (img.alt ? ': ' + img.alt : ''));
      img.parentNode.insertBefore(open, img);
      open.appendChild(img);
      open.addEventListener('click', function () {
        var grid = fig.closest('.gallery');
        group = grid ? Array.prototype.slice.call(grid.querySelectorAll('figure.photo[data-open]')) : [fig];
        opener = open;
        show(group.indexOf(fig));
        box.showModal();
        close.focus();
      });
    });
    prev.addEventListener('click', function () { show(at - 1); });
    next.addEventListener('click', function () { show(at + 1); });
    close.addEventListener('click', function () { box.close(); });
    box.addEventListener('click', function (e) {          // a click on the dark area around the viewer closes it
      var r = box.getBoundingClientRect();
      if (e.target === box && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) { box.close(); }
    });
    box.addEventListener('keydown', function (e) {
      if (group.length < 2) { return; }
      if (e.key === 'ArrowLeft') { show(at - 1); e.preventDefault(); }
      if (e.key === 'ArrowRight') { show(at + 1); e.preventDefault(); }
    });
    box.addEventListener('close', function () { if (opener) { opener.focus(); } });   // back to the picture
  }

  // ---------- Fade and rise: parts appear the first time they come into view ----------
  // Only what is still below the screen when the page opens is hidden (class rv-wait), so
  // nothing visible ever blinks. No movement when the visitor asks for reduced motion, and
  // nothing is hidden when JavaScript is off or this browser has no IntersectionObserver.
  var still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (still || !('IntersectionObserver' in window)) { return; }

  var ITEMS = '.story-step, .band, .journey-item, .overview-card, .card, .entry, .pub, .schematic, .page-photo, .pager';
  // the parts that move: cards, entries, ... and text sections (.block) that hold none of them
  var parts = Array.prototype.filter.call(document.querySelectorAll(ITEMS + ', .block'), function (el) {
    if (el.closest('.hero, .x3d')) { return false; }                           // the opening screen and the 3D view move on their own
    return !(el.matches('.block') && el.querySelector(ITEMS));                 // a list section: its items move instead
  });
  // never a part inside another moving part (a drawing inside an entry moves with the entry)
  parts = parts.filter(function (el) {
    return !parts.some(function (outer) { return outer !== el && outer.contains(el); });
  });

  var STEP = 70;     // ms between neighbours that appear together (the stagger)
  var MOST = 4;      // longest wait: 4 steps (0.28 s), then the 0.5 s movement
  function show(el, i) {                                                        // let one waiting part appear
    watch.unobserve(el);                                                        // once only
    el.style.transitionDelay = Math.min(i, MOST) * STEP + 'ms';
    el.classList.add('rv-in');                                                  // switch the movement on ...
    el.classList.remove('rv-wait');                                             // ... and let it play
    el.addEventListener('transitionend', function done(e) {
      if (e.target !== el || e.propertyName !== 'transform') { return; }
      el.classList.remove('rv-in');                                             // clean up: hover effects
      el.style.transitionDelay = '';                                            // keep their own timing
      el.removeEventListener('transitionend', done);
    });
  }
  var watch = new IntersectionObserver(function (seen) {
    seen.filter(function (s) { return s.isIntersecting; })
      .forEach(function (s, i) { show(s.target, i); });
  }, { rootMargin: '0px 0px -8% 0px' });                                       // starts just inside the bottom edge

  // Keyboard: Tab can scroll a link to the very bottom edge, where the part has not appeared
  // yet. A focused link must always be visible, so its part appears at once (Phase 6 check).
  document.addEventListener('focusin', function (e) {
    var part = e.target.closest && e.target.closest('.rv-wait');
    if (part) { show(part, 0); }
  });

  var bottom = window.innerHeight;
  parts.forEach(function (el) {
    if (el.getBoundingClientRect().top > bottom) {                             // below the screen: wait, then appear
      el.classList.add('rv-wait');
      watch.observe(el);
    }
  });
})();
