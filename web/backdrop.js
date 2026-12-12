/* Offscreen backdrop: city blocks, rail, canal, river Irwell, grid. Drawn once per resize. */
window.NJ = { MX: 0, MY: 0, MW: 1000, MH: 700, back: null, view: { w: 1, h: 1, K: 1, OX: 0, OY: 0, dpr: 1, ui: 1 } };
(function () {
  'use strict';
  var RIVER = [[-380, 380], [-120, 300], [120, 335], [300, 310], [385, 380], [330, 470], [250, 560], [262, 700], [220, 820], [270, 930]];
  var CANAL = [[1300, 660], [1040, 570], [800, 525], [640, 430], [585, 320], [530, 200], [470, 60], [490, -110]];
  var RAIL1 = [[-380, 455], [-100, 430], [250, 450], [560, 430], [900, 395], [1300, 380], [1500, 330]];
  var RAIL2 = [[560, 335], [720, 220], [900, 70], [1100, -80]];
  var STREETS = [[[-380, 60], [1500, 250]], [[-300, 700], [1500, 560]], [[160, -100], [330, 1000]], [[760, -100], [1000, 1000]], [[-380, 150], [900, 1000]]];
  var LABELS = [['SALFORD', 150, 300, 28], ['CHEETHAM HILL', 690, 40, 28], ['HULME', 440, 560, 28],
    ['R. IRWELL', -250, 320, 15], ['ROCHDALE CANAL', 900, 560, 15], ['PICCADILLY', 1000, 410, 15], ['VICTORIA', 880, 115, 15]];

  function spline(c, pts) {
    c.beginPath(); c.moveTo(NJ.MX + pts[0][0], NJ.MY + pts[0][1]);
    for (var i = 0; i < pts.length - 1; i++) {
      var p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      c.bezierCurveTo(NJ.MX + p1[0] + (p2[0] - p0[0]) / 6, NJ.MY + p1[1] + (p2[1] - p0[1]) / 6,
        NJ.MX + p2[0] - (p3[0] - p1[0]) / 6, NJ.MY + p2[1] - (p3[1] - p1[1]) / 6, NJ.MX + p2[0], NJ.MY + p2[1]);
    }
  }
  function rng(seed) { return function () { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }; }

  NJ.buildBackdrop = function () {
    var v = NJ.view, cv = document.createElement('canvas'), c, i, x, y, r = rng(7);
    cv.width = Math.round(v.w * v.dpr); cv.height = Math.round(v.h * v.dpr);
    c = cv.getContext('2d');
    c.fillStyle = '#05080d'; c.fillRect(0, 0, cv.width, cv.height);
    c.setTransform(v.dpr * v.K, 0, 0, v.dpr * v.K, v.dpr * v.OX, v.dpr * v.OY);
    c.strokeStyle = '#10202e'; c.lineWidth = 1.2;
    for (x = -900; x < 1900; x += 46) for (y = -700; y < 1400; y += 40) {
      if (r() < 0.42) continue;
      var w = 18 + r() * 18, hh = 16 + r() * 16, a = (r() - 0.5) * 0.3;
      c.save(); c.translate(x + r() * 8, y + r() * 8); c.rotate(a); c.strokeRect(0, 0, w, hh); c.restore();
    }
    c.lineWidth = 1.5;
    STREETS.forEach(function (s) {
      c.beginPath(); c.moveTo(NJ.MX + s[0][0], NJ.MY + s[0][1]); c.lineTo(NJ.MX + s[1][0], NJ.MY + s[1][1]); c.stroke();
    });
    [RAIL1, RAIL2].forEach(function (p) {
      spline(c, p); c.lineWidth = 5; c.strokeStyle = '#10202e'; c.stroke();
      spline(c, p); c.lineWidth = 2; c.strokeStyle = '#05080d'; c.stroke();
      spline(c, p); c.lineWidth = 7; c.setLineDash([2, 12]); c.strokeStyle = '#16303f'; c.stroke(); c.setLineDash([]);
    });
    [[RIVER, 22], [CANAL, 9]].forEach(function (w) {
      spline(c, w[0]); c.lineWidth = w[1] + 14; c.strokeStyle = '#05080d'; c.stroke();
      spline(c, w[0]); c.lineWidth = w[1]; c.strokeStyle = '#0b2a3d'; c.stroke();
      spline(c, w[0]); c.lineWidth = 1.5; c.strokeStyle = '#14516f'; c.stroke();
    });
    c.strokeStyle = 'rgba(76,201,255,0.06)'; c.lineWidth = 1;
    c.beginPath();
    for (x = 0; x <= NJ.MW; x += 50) { c.moveTo(NJ.MX + x, NJ.MY); c.lineTo(NJ.MX + x, NJ.MY + NJ.MH); }
    for (y = 0; y <= NJ.MH; y += 50) { c.moveTo(NJ.MX, NJ.MY + y); c.lineTo(NJ.MX + NJ.MW, NJ.MY + y); }
    c.stroke();
    c.strokeStyle = 'rgba(76,201,255,0.22)'; c.lineWidth = 1.5; c.beginPath();
    [[0, 0, 1, 1], [1000, 0, -1, 1], [0, 700, 1, -1], [1000, 700, -1, -1]].forEach(function (q) {
      c.moveTo(q[0] + q[2] * 22, q[1]); c.lineTo(q[0], q[1]); c.lineTo(q[0], q[1] + q[3] * 22);
    });
    c.stroke();
    c.textAlign = 'center'; c.fillStyle = 'rgba(207,232,255,0.07)';
    LABELS.forEach(function (l) {
      c.font = 'bold ' + l[3] + 'px ui-monospace, Menlo, Consolas, monospace';
      if ('letterSpacing' in c) c.letterSpacing = l[3] > 20 ? '12px' : '5px';
      c.fillText(l[0], NJ.MX + l[1], NJ.MY + l[2]);
    });
    NJ.back = cv;
  };
})();
