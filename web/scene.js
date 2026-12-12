/* Map scene: links, nodes, gauges, labels, checkpoints. No per-frame allocations. */
(function () {
  'use strict';
  var COL = { ok: '#39ff88', doubt: '#ffb020', hostile: '#ff3355', ejected: '#5b6672', courier: '#4cc9ff' };
  var TXT = '#cfe8ff', FONT = 'ui-monospace, Menlo, Consolas, monospace', TAU = Math.PI * 2;
  var DASH = [12, 9], NODASH = [], RING = [4, 5];
  NJ.COL = COL;

  NJ.nodeColor = function (n) {
    if (n.state === 'ejected') return COL.ejected;
    if (n.role === 'courier' && n.state === 'ok') return COL.courier;
    return COL[n.state] || COL.ok;
  };
  NJ.nodeRadius = function (n) { return n.role === 'hq' ? 17 : n.role === 'courier' ? 6 : n.leader ? 12 : 9; };

  function drawLinks(c, now, d) {
    var i, l, a, b;
    c.lineCap = 'round';
    for (i = 0; i < NJ.links.length; i++) {
      l = NJ.links[i]; if (l.kind === 'backbone') continue;
      if (!l.active) continue;
      c.globalAlpha = (l.a.role === 'courier' || l.b.role === 'courier') ? 0.9 : 1;
      c.strokeStyle = 'rgba(76,201,255,0.28)'; c.lineWidth = 1.4;
      c.beginPath(); c.moveTo(NJ.MX + l.a.x, NJ.MY + l.a.y); c.lineTo(NJ.MX + l.b.x, NJ.MY + l.b.y); c.stroke();
    }
    for (i = 0; i < NJ.links.length; i++) {
      l = NJ.links[i]; if (l.kind !== 'backbone') continue;
      a = l.a; b = l.b;
      c.globalAlpha = d * NJ.bbAlpha;
      c.setLineDash(l.active || NJ.bo > 0 ? DASH : RING);
      c.lineDashOffset = -now / 35;
      c.strokeStyle = '#ffd166'; c.shadowColor = '#ffb020'; c.shadowBlur = 12; c.lineWidth = 3;
      c.beginPath(); c.moveTo(NJ.MX + a.x, NJ.MY + a.y); c.lineTo(NJ.MX + b.x, NJ.MY + b.y); c.stroke();
    }
    c.setLineDash(NODASH); c.shadowBlur = 0; c.globalAlpha = 1;
  }

  function drawNode(c, n, now, d) {
    var x = NJ.MX + n.x, y = NJ.MY + n.y, r = n.r, col = n.col, age, ej = n.state === 'ejected';
    c.globalAlpha = n.role === 'hq' ? d : Math.max(d, 0.85);
    age = (now - n.pulse) / 1400;
    if (age >= 0 && age < 1) {
      c.strokeStyle = n.pcol; c.globalAlpha *= (1 - age) * 0.9; c.lineWidth = 2;
      c.beginPath(); c.arc(x, y, r + 6 + age * 38, 0, TAU); c.stroke();
      c.globalAlpha = n.role === 'hq' ? d : Math.max(d, 0.85);
    }
    c.shadowColor = col; c.shadowBlur = ej ? 0 : 14 + 5 * Math.sin(now / 520 + n.phase);
    c.fillStyle = col; c.globalAlpha *= 0.16; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
    c.globalAlpha = n.role === 'hq' ? d : Math.max(d, 0.85);
    c.strokeStyle = col; c.lineWidth = n.role === 'hq' ? 3 : 2.2;
    c.beginPath(); c.arc(x, y, r, 0, TAU); c.stroke();
    c.beginPath(); c.arc(x, y, r * 0.42, 0, TAU); c.fillStyle = col; c.fill();
    c.shadowBlur = 0;
    c.strokeStyle = 'rgba(207,232,255,0.12)'; c.lineWidth = 3;
    c.beginPath(); c.arc(x, y, r + 7, 0, TAU); c.stroke();
    c.strokeStyle = col; c.lineWidth = 3;
    c.beginPath(); c.arc(x, y, r + 7, -Math.PI / 2, -Math.PI / 2 + TAU * n.gv); c.stroke();
    if (NJ.god && n.truth !== 'honest' && n.truth) {
      c.strokeStyle = COL.hostile; c.lineWidth = 1.6; c.setLineDash(RING);
      c.beginPath(); c.arc(x, y, r + 13, 0, TAU); c.stroke(); c.setLineDash(NODASH);
    }
  }

  function drawLabels(c, d) {
    var i, n;
    c.textAlign = 'center'; c.textBaseline = 'top';
    for (i = 0; i < NJ.dn.length; i++) {
      n = NJ.dn[i];
      c.globalAlpha = n.state === 'ejected' ? 0.55 : n.role === 'hq' ? d : Math.max(d, 0.85);
      c.font = (n.role === 'hq' ? 'bold 17px ' : n.leader ? 'bold 14px ' : '13px ') + FONT;
      c.fillStyle = TXT;
      c.fillText(n.id, NJ.MX + n.x, NJ.MY + n.y + n.r + 12);
      if (NJ.god && n.truth && n.truth !== 'honest') {
        c.font = 'bold 11px ' + FONT; c.fillStyle = COL.hostile;
        c.fillText(n.truth.toUpperCase(), NJ.MX + n.x, NJ.MY + n.y + n.r + 28);
      }
    }
    c.globalAlpha = 1;
  }

  function drawCheckpoints(c, now, d) {
    var i, p, x, y, s = 10;
    c.textAlign = 'center'; c.textBaseline = 'top'; c.font = '12px ' + FONT; c.lineWidth = 1.6;
    for (i = 0; i < NJ.cps.length; i++) {
      p = NJ.cps[i]; x = NJ.MX + p.x; y = NJ.MY + p.y;
      c.globalAlpha = d * (0.75 + 0.15 * Math.sin(now / 700 + i));
      c.strokeStyle = TXT; c.fillStyle = 'rgba(207,232,255,0.1)';
      c.beginPath(); c.moveTo(x, y - s); c.lineTo(x + s, y); c.lineTo(x, y + s); c.lineTo(x - s, y); c.closePath();
      c.fill(); c.stroke();
      c.fillStyle = TXT; c.fillText(p.id, x, y + s + 3);
      if (NJ.god) { c.fillStyle = COL.doubt; c.fillText(p.truth || '', x, y + s + 17); }
    }
    c.globalAlpha = 1;
  }

  NJ.draw = function (c, now) {
    var d = 1 - 0.65 * NJ.bo, i;
    c.setTransform(NJ.k, 0, 0, NJ.k, 0, 0);
    c.clearRect(0, 0, 1920, 1080);
    c.globalAlpha = d; c.drawImage(NJ.back, 0, 0, 1920, 1080); c.globalAlpha = 1;
    drawLinks(c, now, d);
    for (i = 0; i < NJ.dn.length; i++) drawNode(c, NJ.dn[i], now, d);
    drawLabels(c, d);
    drawCheckpoints(c, now, d);
  };
})();
