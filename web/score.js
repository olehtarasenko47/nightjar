/* Scoreboard strip (SPEC section 20): one tile per judged claim, big animated numbers. Missing keys show "-". */
(function () {
  'use strict';
  var host = document.getElementById('score'), tiles = [];

  function num(x) { return typeof x === 'number' && isFinite(x) ? x : null; }
  function truthOf(s, id) { for (var i = 0; i < s.nodes.length; i++) if (s.nodes[i].id === id) return s.nodes[i].truth_behaviour; return undefined; }
  function split(s, m) {
    var ej = m.ejected, caught = [], falseN = 0, i, tt = m.time_to_eject || {}, sum = 0, n = 0, b;
    if (!Array.isArray(ej)) return null;
    for (i = 0; i < ej.length; i++) {
      b = truthOf(s, ej[i]);
      if (b === 'honest') falseN++; else { caught.push(ej[i]); if (num(tt[ej[i]]) != null) { sum += tt[ej[i]]; n++; } }
    }
    return { caught: caught.length, falseN: falseN, mean: n ? Math.round(sum / n) : null };
  }

  var DEFS = [
    { tag: 'SECURITY AND ROBUSTNESS', lab: 'Attackers caught', get: function (s, m) {
        var r = split(s, m); if (!r) return {};
        return { v: r.caught, cls: r.falseN ? 'bad' : (r.caught ? 'good' : ''), sub: 'false ejections: ' + r.falseN + (r.falseN ? '' : ' (none)') }; } },
    { tag: 'INNOVATION', lab: 'Accuracy after HQ loss', fmt: 'pct', get: function (s, m) {
        var a = s.authority || {}, v = num(m.accuracy_post_hq_loss);
        return { v: v == null ? null : v * 100, cls: v != null ? 'good' : '', sub: a.hq === 'down' ? 'no HQ, still answering' : 'HQ is optional: press KILL HQ' }; } }
  ];

  DEFS.forEach(function (d) {
    var t = document.createElement('div'), tag = document.createElement('div'), n = document.createElement('div'), lab = document.createElement('div'), sub = document.createElement('div');
    t.className = 'tile'; tag.className = 'tag'; tag.textContent = d.tag; n.className = 'num'; n.textContent = '-'; lab.className = 'lab'; lab.textContent = d.lab; sub.className = 'sub';
    t.appendChild(tag); t.appendChild(n); t.appendChild(lab); t.appendChild(sub); host.appendChild(t);
    tiles.push({ d: d, el: t, n: n, sub: sub, cur: 0, tgt: null, txt: '-', cls: '', subtxt: '' });
  });

  /* HQ and blackout status tile */
  var st = document.createElement('div'); st.className = 'tile status';
  st.innerHTML = '<div class="tag">GOING DARK</div><div class="srow"><span>HQ</span><b id="sHQ">-</b></div><div class="srow"><span>LINKS</span><b id="sLK">-</b></div><div class="sub" id="sAS"></div>';
  host.appendChild(st);
  var sHQ = st.querySelector('#sHQ'), sLK = st.querySelector('#sLK'), sAS = st.querySelector('#sAS');
  NJ.onSnap.push(function (s) {
    var a = s.authority || {}, up = a.hq !== 'down';
    sHQ.textContent = a.hq ? (up ? 'UP' : 'DOWN') : '-'; sHQ.className = a.hq ? (up ? 'ok' : 'bad') : '';
    sLK.textContent = s.blackout ? 'BLACKOUT' : 'NORMAL'; sLK.className = s.blackout ? 'bad' : 'ok';
    sAS.textContent = a.hq === 'down' ? 'assessor: ' + (a.assessor || '-') : (s.blackout ? 'radio + couriers only' : 'backbone up');
  });

  NJ.onSnap.push(function (s) {
    var m = (s.metrics && s.metrics.on) || {}, i, T, r;
    for (i = 0; i < tiles.length; i++) {
      T = tiles[i]; r = T.d.get(s, m) || {};
      if (r.v != null && T.tgt !== r.v && T.tgt != null) { T.el.classList.remove('flash'); void T.el.offsetWidth; T.el.classList.add('flash'); }
      T.tgt = r.v == null ? null : r.v;
      if ((r.cls || '') !== T.cls) { T.el.className = 'tile ' + (r.cls || ''); T.cls = r.cls || ''; }
      if ((r.sub || '') !== T.subtxt) { T.subtxt = r.sub || ''; T.sub.textContent = T.subtxt; }
    }
  });
  NJ.onReset.push(function () { tiles.forEach(function (T) { T.cur = 0; }); });
  NJ.onFrame.push(function (ms, dt) {
    var i, T, txt;
    for (i = 0; i < tiles.length; i++) {
      T = tiles[i];
      if (T.tgt == null) { txt = '-'; } else {
        T.cur += (T.tgt - T.cur) * Math.min(1, dt * 5); if (Math.abs(T.tgt - T.cur) < 0.4) T.cur = T.tgt;
        txt = Math.round(T.cur) + (T.d.fmt === 'pct' ? '%' : '');
      }
      if (txt !== T.txt) { T.txt = txt; T.n.textContent = txt; }
    }
  });
})();
