/* ==========================================================================
   pick.js: "pick a part" in a project drawing (Phase 5). Loaded only on the
   P2 (clad bead: W, H, D, dilution), P4 (heat-treatment paths) and P6
   (the ten workflow steps) pages.

   The page already shows the whole drawing and its caption; without this
   file nothing changes. With it:
   - the list under the drawing (.pick-notes) becomes a row of buttons,
   - choosing a button (click, tap, keyboard) or pointing at a part of the
     drawing with the mouse lights that part up and dims the others,
   - its name and text appear in one box next to the drawing,
   - P6 ("data-steps") also gets Previous / Next and "Step n of 10".
   Only opacity changes (site.css, 0.3 s); with reduced motion it is instant.
   ========================================================================== */
(function () {
  'use strict';

  document.querySelectorAll('.pick').forEach(function (box) {
    var notes = box.querySelector('.pick-notes');
    var svg = box.querySelector('.pick-art svg');
    if (!notes || !svg) { return; }

    // The items, read from the list the generator wrote: key, name, text (text may be missing)
    var items = Array.prototype.map.call(notes.querySelectorAll('[data-key]'), function (row) {
      return { key: row.getAttribute('data-key'), name: row.querySelector('dt').textContent,
               text: row.querySelectorAll('dd') };            // the text, and on P6 also the common mistake
    });
    if (!items.length) { return; }
    var steps = box.hasAttribute('data-steps');             // P6: step through, one is always chosen
    var parts = svg.querySelectorAll('[data-k]');           // the groups in the drawing

    // ---- build the controls: a labelled row of buttons and one text box ----
    var side = document.createElement('div');
    side.className = 'pick-side';
    var heading = document.createElement('p');
    heading.className = 'pick-label';
    heading.textContent = box.getAttribute('data-label');   // "Show in the drawing"
    var bar = document.createElement('div');
    bar.className = 'pick-bar' + (steps ? ' pick-bar--steps' : '');
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', heading.textContent);

    var buttons = items.map(function (item, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'pick-btn';
      b.setAttribute('data-key', item.key);
      b.setAttribute('aria-pressed', 'false');
      if (steps) {                                            // P6: small round buttons "1" ... "10"
        b.textContent = String(i + 1);
        b.setAttribute('aria-label', item.name);              // screen readers hear the step's name
        b.title = item.name;                                  // the mouse shows it too
      } else {
        b.textContent = item.name;
      }
      b.addEventListener('click', function () { choose(steps || current !== item.key ? item.key : ''); });
      bar.appendChild(b);
      return b;
    });

    var all = null;
    if (!steps) {                                             // "Show all": back to the whole drawing
      all = document.createElement('button');
      all.type = 'button';
      all.className = 'pick-btn pick-btn--all';
      all.textContent = box.getAttribute('data-all');
      all.addEventListener('click', function () { choose(''); });
      bar.appendChild(all);
    }

    // the text box; role="status": screen readers read the new text when it changes
    var panel = document.createElement('div');
    panel.className = 'pick-panel';
    panel.setAttribute('role', 'status');
    var count = document.createElement('p');
    count.className = 'pick-count';
    var name = document.createElement('p');
    name.className = 'pick-name';
    var text = document.createElement('div');
    text.className = 'pick-text';
    panel.appendChild(count);
    panel.appendChild(name);
    panel.appendChild(text);

    var prev, next;
    if (steps) {                                              // P6: Previous / Next under the text
      var nav = document.createElement('div');
      nav.className = 'pick-nav';
      prev = document.createElement('button');
      next = document.createElement('button');
      [[prev, 'data-prev', -1], [next, 'data-next', 1]].forEach(function (x) {
        x[0].type = 'button';
        x[0].className = 'pick-btn pick-btn--' + (x[2] < 0 ? 'prev' : 'next');
        x[0].textContent = box.getAttribute(x[1]);
        x[0].addEventListener('click', function () { move(x[2]); });
        nav.appendChild(x[0]);
      });
    }

    side.appendChild(heading);
    side.appendChild(bar);
    side.appendChild(panel);
    if (nav) { side.appendChild(nav); }
    notes.hidden = true;                                      // the buttons and the box replace the list
    box.insertBefore(side, notes);
    box.classList.add('is-on');                               // site.css: drawing and controls side by side

    // ---- choosing ----
    var current = '';
    function choose(key) {
      current = key;
      var index = -1;
      items.forEach(function (item, i) { if (item.key === key) { index = i; } });
      buttons.forEach(function (b, i) { b.setAttribute('aria-pressed', String(i === index)); });
      if (all) { all.setAttribute('aria-pressed', String(!key)); }
      svg.classList.toggle('has-pick', !!key);                // site.css dims every part without "is-picked"
      parts.forEach(function (g) {
        g.classList.toggle('is-picked', !!key && g.getAttribute('data-k').split(' ').indexOf(key) >= 0);
      });
      var item = items[index];
      count.textContent = steps && item ? box.getAttribute('data-steps')
        .replace('{n}', index + 1).replace('{total}', items.length) : '';
      count.hidden = !count.textContent;
      name.textContent = item ? item.name : box.getAttribute('data-hint');
      name.classList.toggle('pick-name--hint', !item);
      // the text is a copy of the generator's own <dd> lines (links and all), never typed-in HTML
      text.textContent = '';
      if (item) {
        Array.prototype.forEach.call(item.text, function (dd) {
          var line = document.createElement('p');
          line.className = dd.className;                        // "pick-mistake" for the common mistake
          var copy = dd.cloneNode(true);
          while (copy.firstChild) { line.appendChild(copy.firstChild); }   // move every piece, in order
          text.appendChild(line);
        });
      }
      text.hidden = !text.childNodes.length;
      if (steps) {
        prev.disabled = index <= 0;
        next.disabled = index >= items.length - 1;
      }
    }
    function move(by) {                                       // P6: the step before / after
      var index = 0;
      items.forEach(function (item, i) { if (item.key === current) { index = i; } });
      index = Math.max(0, Math.min(items.length - 1, index + by));
      choose(items[index].key);
    }

    // ---- pointing at the drawing ----
    // Mouse: resting on a part shows it. Touch: tapping a part shows it.
    // (The buttons stay the main way: they work with keyboard and screen readers.)
    var fine = window.matchMedia && matchMedia('(hover: hover) and (pointer: fine)').matches;
    parts.forEach(function (g) {
      var first = g.getAttribute('data-k');                   // only parts that belong to one item
      if (!items.some(function (item) { return item.key === first; })) { return; }
      g.classList.add('is-pickable');
      // thin lines are hard to point at: each gets an invisible copy 16 px wide on top (.pick-hit in site.css)
      g.querySelectorAll('line, path, polyline').forEach(function (line) {
        var hit = line.cloneNode(false);
        ['class', 'style', 'marker-start', 'marker-end', 'stroke-dasharray', 'opacity'].forEach(function (a) { hit.removeAttribute(a); });
        hit.setAttribute('class', 'pick-hit');
        g.appendChild(hit);
      });
      if (fine) {
        g.addEventListener('pointerenter', function () { choose(first); });
      } else {
        g.addEventListener('click', function () { choose(first); });
      }
    });

    choose(steps ? items[0].key : '');                        // P6 starts at step 1; others show everything
  });
})();
