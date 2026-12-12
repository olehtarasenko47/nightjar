/* Two ACCURACY dials (trust ON / OFF) with animated needles and the delta between them. */
(function () {
  'use strict';
  var W = 150, H = 68, CX = 75, CY = 54, R = 32, PI = Math.PI;
  var dialOn = mk('dOn', 'ACCURACY, TRUST ON', '#39ff88'), dialOff = mk('dOff', 'ACCURACY, TRUST OFF', '#ff3355');
  var dval = document.getElementById('dval'), dsub = null;

  function mk(id, label, accent) {
    var cv = document.getElementById(id), dpr = window.devicePixelRatio || 1;
    cv.style.width = W + 'px'; cv.style.height = H + 'px'; cv.width = W * dpr; cv.height = H * dpr;
    return { cv: cv, c: cv.getContext('2d'), label: label, accent: accent, cur: 0, tgt: null, total: null, dpr: dpr };
  }
  function zone(v) { return v >= 0.8 ? '#39ff88' : v >= 0.5 ? '#ffb020' : '#ff3355'; }

  function draw(d) {
    var c = d.c, v = d.cur, a, i, x, y, col = d.tgt == null ? '#5b6672' : zone(v);
    c.setTransform(d.dpr, 0, 0, d.dpr, 0, 0); c.clearRect(0, 0, W, H);
    c.textAlign = 'center'; c.font = '9px ui-monospace, Menlo, Consolas, monospace'; c.fillStyle = '#6b8ba6';
    c.fillText(d.label, CX, 9);
    c.lineWidth = 7; c.lineCap = 'butt';
    [[0, 0.5, '#ff3355'], [0.5, 0.8, '#ffb020'], [0.8, 1, '#39ff88']].forEach(function (z) {
      c.globalAlpha = 0.22; c.strokeStyle = z[2]; c.beginPath(); c.arc(CX, CY, R, PI + z[0] * PI, PI + z[1] * PI); c.stroke();
    });
    if (d.tgt != null && v > 0.004) {
      c.globalAlpha = 0.95; c.strokeStyle = col; c.shadowColor = col; c.shadowBlur = 8;
      c.beginPath(); c.arc(CX, CY, R, PI, PI + v * PI); c.stroke(); c.shadowBlur = 0;
    }
    c.globalAlpha = 0.5; c.strokeStyle = '#cfe8ff'; c.lineWidth = 1;
    for (i = 0; i <= 10; i++) {
      a = PI + i / 10 * PI; c.beginPath();
      c.moveTo(CX + Math.cos(a) * (R + 6), CY + Math.sin(a) * (R + 6)); c.lineTo(CX + Math.cos(a) * (R + (i % 5 ? 8 : 10)), CY + Math.sin(a) * (R + (i % 5 ? 8 : 10))); c.stroke();
    }
    c.globalAlpha = 1;
    a = PI + v * PI; x = CX + Math.cos(a) * (R - 4); y = CY + Math.sin(a) * (R - 4);
    c.strokeStyle = '#ffffff'; c.lineWidth = 2; c.shadowColor = col; c.shadowBlur = 10; c.lineCap = 'round';
    c.beginPath(); c.moveTo(CX, CY); c.lineTo(x, y); c.stroke(); c.shadowBlur = 0;
    c.fillStyle = '#cfe8ff'; c.beginPath(); c.arc(CX, CY, 3.5, 0, PI * 2); c.fill();
    c.fillStyle = col; c.font = 'bold 15px ui-monospace, Menlo, Consolas, monospace';
    c.fillText(d.tgt == null ? "--" : Math.round(v * 100) + "%", CX, 66);
  }

  NJ.onSnap.push(function (s) {
    var m = s.metrics || {}, on = m.on || {}, off = m.off || {}, none = !(s.assessments && s.assessments.length);
    dialOn.tgt = on.accuracy_rolling != null ? on.accuracy_rolling : on.accuracy_total;
    dialOff.tgt = off.accuracy_rolling != null ? off.accuracy_rolling : off.accuracy_total;
    if (none) dialOn.tgt = dialOff.tgt = null;
    dialOn.total = on.accuracy_total; dialOff.total = off.accuracy_total;
  });
  NJ.onReset.push(function () { dialOn.cur = dialOff.cur = 0; });
  NJ.onFrame.push(function (ms, dt) {
    var f = Math.min(1, dt * 3), d, v, i, ds = [dialOn, dialOff];
    for (i = 0; i < 2; i++) { d = ds[i]; if (d.tgt != null) d.cur += (d.tgt - d.cur) * f; draw(d); }
    if (dialOn.tgt == null || dialOff.tgt == null) { dval.textContent = '--'; dval.style.color = ''; }
    else {
      v = Math.round((dialOn.tgt - dialOff.tgt) * 100);
      dval.textContent = (v > 0 ? '+' : '') + v + ' pts'; dval.style.color = v > 0 ? '#39ff88' : v < 0 ? '#ff3355' : '#cfe8ff';
    }
  });
})();
