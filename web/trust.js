/* Left trust bars for non-courier nodes, sorted by trust (lowest first), with 60 s sparklines.
   On narrow windows the same panel moves into the side window's TRUST tab. */
(function () {
  'use strict';
  var host = document.getElementById('trust'), left = document.getElementById('left'), tabPane = document.getElementById('tab-trustTab');
  var RH = 24, HIST = 60, rows = {}, order = [], lastSec = -1, lastUpd = 0, built = false, title, box, latest = null;
  var COL = { ok: '#39ff88', doubt: '#ffb020', hostile: '#ff3355', ejected: '#5b6672' };

  function build(nodes) {
    var i, n, r;
    title = document.createElement('div'); title.className = 'ttitle'; title.textContent = 'TRUST (CONSENSUS)'; host.appendChild(title);
    box = document.createElement('div'); box.className = 'tbox'; host.appendChild(box);
    for (i = 0; i < nodes.length; i++) {
      n = nodes[i]; if (n.role === 'courier') continue;
      r = document.createElement('div'); r.className = 'trow';
      r.innerHTML = '<span class="tid">' + n.id + '</span><div class="tbar"><i></i></div><span class="tval">--</span><canvas width="108" height="32"></canvas>';
      box.appendChild(r);
      rows[n.id] = { el: r, bar: r.querySelector('i'), val: r.querySelector('.tval'), id: r.querySelector('.tid'), cv: r.querySelector('canvas'),
        h: new Float32Array(HIST).fill(-1), tc: 1, state: 'ok', pos: -1, txt: '' };
      order.push(n.id);
    }
    box.style.height = order.length * RH + 'px'; built = true;
  }

  function spark(r) {
    var c = r.cv.getContext('2d'), i, v, x, y, started = false, w = 108, h = 32;
    c.clearRect(0, 0, w, h); c.strokeStyle = COL[r.state] || '#39ff88'; c.lineWidth = 2; c.beginPath();
    for (i = 0; i < HIST; i++) {
      v = r.h[i]; if (v < 0) continue;
      x = i / (HIST - 1) * (w - 2) + 1; y = h - 3 - v * (h - 6);
      if (!started) { c.moveTo(x, y); started = true; } else c.lineTo(x, y);
    }
    c.stroke();
    c.strokeStyle = 'rgba(207,232,255,0.15)'; c.lineWidth = 1; c.beginPath(); y = h - 3 - 0.35 * (h - 6); c.moveTo(0, y); c.lineTo(w, y); c.stroke();
  }

  function place() {
    var narrow = window.matchMedia('(max-width:1299px)').matches;
    (narrow ? tabPane : left).appendChild(host);
    if (!narrow && NJ.showTab && document.querySelector('.tab.on') && document.querySelector('.tab.on').dataset.tab === 'trustTab') NJ.showTab('log');
  }

  NJ.onSnap.push(function (s) {
    var i, n, r, sec = Math.floor(s.t), k, h, tte;
    latest = s;
    if (!built) build(s.nodes);
    if (sec < lastSec - 2) { for (k in rows) rows[k].h.fill(-1); lastSec = -1; }
    tte = (s.metrics && s.metrics.on && s.metrics.on.time_to_eject) || {};
    for (i = 0; i < s.nodes.length; i++) {
      n = s.nodes[i]; r = rows[n.id]; if (!r) continue;
      r.tc = n.trust_consensus != null ? n.trust_consensus : (n.trust_hq != null ? n.trust_hq : 1);
      r.state = n.state || 'ok'; r.tte = tte[n.id]; r.truth = n.truth_behaviour;
      if (sec !== lastSec) {
        h = r.h;
        if (h[HIST - 1] < 0) h.fill(r.tc); else { h.copyWithin(0, 1); h[HIST - 1] = r.tc; }
      }
    }
    lastSec = sec;
  });

  NJ.onFrame.push(function (ms) {
    var i, k, r, txt, col;
    if (!built || ms - lastUpd < 200) return;
    lastUpd = ms;
    if (!box.classList.contains('ready')) setTimeout(function () { box.classList.add('ready'); }, 300);
    order.sort(function (a, b) { return rows[a].tc - rows[b].tc; });
    for (i = 0; i < order.length; i++) {
      k = order[i]; r = rows[k];
      if (r.pos !== i) { r.pos = i; r.el.style.transform = 'translateY(' + i * RH + 'px)'; }
      col = COL[r.state] || COL.ok;
      r.bar.style.width = Math.max(1, r.tc * 100) + '%'; r.bar.style.background = col; r.bar.style.boxShadow = '0 0 6px ' + col;
      txt = r.state === 'ejected' ? (r.tte != null ? 'T+' + r.tte + 's' : 'OUT') : Math.round(r.tc * 100) + '%';
      if (txt !== r.txt) { r.txt = txt; r.val.textContent = txt; }
      r.el.className = 'trow ' + r.state; r.val.style.color = col;
      r.id.textContent = k + (NJ.god && r.truth && r.truth !== 'honest' ? '*' : '');
      r.id.style.color = NJ.god && r.truth && r.truth !== 'honest' ? '#ff3355' : '';
      spark(r);
    }
  });
  NJ.onReset.push(function () { var k; for (k in rows) rows[k].h.fill(-1); lastSec = -1; });
  NJ.onView.push(function () { var k; for (k in rows) rows[k].h.fill(-1); lastSec = -1; });
  window.matchMedia('(max-width:1299px)').addEventListener('change', place);
  place();
})();
