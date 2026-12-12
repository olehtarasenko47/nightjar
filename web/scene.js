/* Map scene: links, nodes, gauges, labels, checkpoints. No per-frame allocations. */
(function () {
  'use strict';
  var COL = { ok: '#39ff88', doubt: '#ffb020', hostile: '#ff3355', ejected: '#5b6672', courier: '#4cc9ff' };
  var TXT = '#cfe8ff', FONT = 'ui-monospace, Menlo, Consolas, monospace', TAU = Math.PI * 2;
  var DASH = [12, 9], NODASH = [], RING = [4, 5], DOTS = [2, 6], FORGE = '#ff4dd2';
  NJ.COL = COL;
  function halo(c, t, x, y) {
    c.lineJoin = 'round'; c.lineWidth = 4; c.strokeStyle = '#05080d'; c.strokeText(t, x, y); c.fillText(t, x, y);
  }

  NJ.nodeColor = function (n) {
    if (n.state === 'ejected' || n.off) return COL.ejected;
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
      c.globalAlpha = l.courier ? 0.9 : 1;
      c.setLineDash(l.courier ? DOTS : NODASH);
      c.strokeStyle = 'rgba(76,201,255,0.28)'; c.lineWidth = 1.4;
      if (l === NJ.hoverLink) { c.strokeStyle = '#cfe8ff'; c.lineWidth = 3; }
      c.beginPath(); c.moveTo(NJ.MX + l.a.x, NJ.MY + l.a.y); c.lineTo(NJ.MX + l.b.x, NJ.MY + l.b.y); c.stroke();
    }
    c.setLineDash(NODASH);
    for (i = 0; i < NJ.links.length; i++) {
      l = NJ.links[i]; if (l.kind !== 'backbone') continue;
      a = l.a; b = l.b;
      c.globalAlpha = NJ.bo >= 1 ? 0.45 : d * NJ.bbAlpha;
      c.setLineDash(NJ.bo < 1 ? DASH : RING);
      c.lineDashOffset = -now / 35;
      c.strokeStyle = l === NJ.hoverLink ? '#ffffff' : NJ.bo < 1 ? '#ffd166' : '#5b6672'; c.shadowColor = '#ffb020'; c.shadowBlur = NJ.bo < 1 ? 12 : 0; c.lineWidth = NJ.bo < 1 ? 3 : 1.5;
      c.beginPath(); c.moveTo(NJ.MX + a.x, NJ.MY + a.y); c.lineTo(NJ.MX + b.x, NJ.MY + b.y); c.stroke();
    }
    c.setLineDash(NODASH); c.shadowBlur = 0; c.globalAlpha = 1;
  }


  var PCOL = { REPORT: '#4cc9ff', TASKING: '#ffffff', ASSESSMENT: '#ffd166', REVOCATION: '#ff3355', ACK: '#9fb4c7', RECEIPT: '#9fb4c7' };
  function ease(p) { return p <= 0 ? 0 : p >= 1 ? 1 : p < 0.5 ? 2 * p * p : 1 - 2 * (1 - p) * (1 - p); }

  function drawTrails(c, d) {
    var i, j, n, m, pi, pj;
    c.lineWidth = 3; c.lineCap = 'round'; c.strokeStyle = COL.courier;
    for (i = 0; i < NJ.dn.length; i++) {
      n = NJ.dn[i]; if (n.role !== 'courier' || !n.tr || n.state === 'ejected') continue;
      m = n.tr.length / 2;
      for (j = 0; j < m - 1; j++) {
        pi = ((n.trI + 1 + j) % m) * 2; pj = ((n.trI + 2 + j) % m) * 2;
        if (n.tr[pi] < -900 || n.tr[pj] < -900) continue;
        c.globalAlpha = Math.max(d, 0.85) * 0.55 * (j + 1) / m;
        c.beginPath(); c.moveTo(NJ.MX + n.tr[pi], NJ.MY + n.tr[pi + 1]); c.lineTo(NJ.MX + n.tr[pj], NJ.MY + n.tr[pj + 1]); c.stroke();
      }
    }
    c.globalAlpha = 1;
  }

  function drawPackets(c, now, d) {
    var i, j, k, p, f, e0, e1, ax, ay, bx, by, dx, dy, col, al, ang, fl, u = NJ.view.ui;
    c.lineCap = 'round';
    for (i = 0; i < NJ.packets.length; i++) {
      p = NJ.packets[i]; f = (NJ.simT - p.sent) / Math.max(0.5, p.arrive - p.sent);
      if (f < 0 || f > 1) continue;
      if (p.forged && f > 0.84) { if (now - (p.to.rejAt || -1e9) > 2500) p.to.rejAt = now; continue; }
      ax = NJ.MX + p.from.x; ay = NJ.MY + p.from.y; dx = (p.to.x - p.from.x); dy = (p.to.y - p.from.y);
      col = p.forged ? FORGE : p.tampered ? COL.hostile : (PCOL[p.type] || '#fff');
      al = (p.tampered || p.forged) ? 0.45 + 0.55 * (Math.sin(now / 38 + i * 2.3) > -0.2 ? 1 : 0.1) : 1;
      c.strokeStyle = col; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 12;
      for (j = 0; j < 4; j++) {
        e0 = ease(f - 0.3 + j * 0.075); e1 = ease(f - 0.3 + (j + 1) * 0.075);
        c.globalAlpha = al * (0.18 + 0.2 * j); c.lineWidth = (2 + j * 1.3) * u;
        c.beginPath(); c.moveTo(ax + dx * e0, ay + dy * e0); c.lineTo(ax + dx * e1, ay + dy * e1); c.stroke();
      }
      e1 = ease(f); bx = ax + dx * e1; by = ay + dy * e1;
      c.globalAlpha = al; c.beginPath(); c.arc(bx, by, (p.type === 'REVOCATION' ? 6 : 4.4) * u, 0, TAU); c.fill();
      c.shadowBlur = 0; c.fillStyle = '#fff'; c.globalAlpha = al * 0.9;
      c.beginPath(); c.arc(bx, by, 2 * u, 0, TAU); c.fill();
      if (p.encrypted) {
        c.fillStyle = col; c.strokeStyle = col; c.globalAlpha = al * 0.95; c.lineWidth = 1.3 * u;
        c.beginPath(); c.arc(bx + 8 * u, by - 11 * u, 2.3 * u, Math.PI, TAU); c.stroke(); c.fillRect(bx + 5 * u, by - 11 * u, 6 * u, 4.6 * u);
      }
      if (p.forged) { c.fillStyle = FORGE; c.font = 'bold ' + 9 * u + 'px ' + FONT; c.textAlign = 'left'; c.textBaseline = 'middle'; c.globalAlpha = al; c.fillText('FORGED', bx + 8 * u, by + 9 * u); }
      if (p.tampered) {
        c.strokeStyle = '#ffb020'; c.lineWidth = 1.4; fl = Math.floor(now / 70);
        for (k = 0; k < 3; k++) {
          ang = Math.sin(fl * 12.9898 + k * 78.233 + i) * 43758.5453; ang = (ang - Math.floor(ang)) * TAU;
          c.globalAlpha = 0.9; c.beginPath(); c.moveTo(bx + Math.cos(ang) * 4, by + Math.sin(ang) * 4);
          c.lineTo(bx + Math.cos(ang) * 11, by + Math.sin(ang) * 11); c.stroke();
        }
      }
    }
    c.shadowBlur = 0; c.globalAlpha = 1;
  }

  function drawNode(c, n, now, d) {
    var x = NJ.MX + n.x, y = NJ.MY + n.y, r = n.r, col = n.col, age, ej = n.state === 'ejected', af = n.off ? 0.55 : 1;
    c.save(); c.translate(x, y); c.scale(NJ.view.ui, NJ.view.ui); x = 0; y = 0;
    c.globalAlpha = (n.role === 'hq' ? d : Math.max(d, 0.85)) * af;
    age = (now - n.pulse) / 1400;
    if (age >= 0 && age < 1) {
      c.strokeStyle = n.pcol; c.globalAlpha *= (1 - age) * 0.9; c.lineWidth = 2;
      c.beginPath(); c.arc(x, y, r + 6 + age * 38, 0, TAU); c.stroke();
      c.globalAlpha = (n.role === 'hq' ? d : Math.max(d, 0.85)) * af;
    }
    c.shadowColor = col; c.shadowBlur = (ej || n.off) ? 0 : 14 + 5 * Math.sin(now / 520 + n.phase);
    c.fillStyle = col; c.globalAlpha *= 0.16; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
    c.globalAlpha = (n.role === 'hq' ? d : Math.max(d, 0.85)) * af;
    c.strokeStyle = col; c.lineWidth = n.role === 'hq' ? 3 : 2.2;
    c.beginPath(); c.arc(x, y, r, 0, TAU); c.stroke();
    c.beginPath(); c.arc(x, y, r * 0.42, 0, TAU); c.fillStyle = col; c.fill();
    c.shadowBlur = 0;
    c.strokeStyle = 'rgba(207,232,255,0.12)'; c.lineWidth = 3;
    c.beginPath(); c.arc(x, y, r + 7, 0, TAU); c.stroke();
    c.strokeStyle = col; c.lineWidth = 3;
    c.beginPath(); c.arc(x, y, r + 7, -Math.PI / 2, -Math.PI / 2 + TAU * n.gv); c.stroke();
    if (ej) {
      c.strokeStyle = COL.hostile; c.lineWidth = 2.6; c.globalAlpha = 0.9; c.shadowColor = COL.hostile; c.shadowBlur = 8;
      c.beginPath(); c.arc(x, y, r + 11, 0, TAU); c.moveTo(-(r + 15) * 0.72, (r + 15) * 0.72); c.lineTo((r + 15) * 0.72, -(r + 15) * 0.72); c.stroke(); c.shadowBlur = 0;
    }
    age = (now - (n.ejAt || -1e9)) / 2000;
    if (age >= 0 && age < 1) {
      for (var w = 0; w < 3; w++) {
        var a2 = age - w * 0.18;
        if (a2 <= 0) continue;
        c.strokeStyle = COL.hostile; c.globalAlpha = (1 - a2) * 0.85; c.lineWidth = 3.5 * (1 - a2) + 1;
        c.beginPath(); c.arc(x, y, r + 10 + a2 * 110, 0, TAU); c.stroke();
      }
    }
    c.globalAlpha = 1;
    if (n.role === 'courier' && !ej) {
      c.strokeStyle = col; c.lineWidth = 1.4; c.setLineDash(RING); c.lineDashOffset = -now / 60;
      c.beginPath(); c.arc(x, y, r + 13, 0, TAU); c.stroke(); c.setLineDash(NODASH);
    }
    if (NJ.god && n.truth !== 'honest' && n.truth) {
      c.strokeStyle = COL.hostile; c.lineWidth = 1.6; c.setLineDash(RING);
      c.beginPath(); c.arc(x, y, r + 13, 0, TAU); c.stroke(); c.setLineDash(NODASH);
    }
    age = (now - (n.rejAt || -1e9)) / 1800;
    if (age >= 0 && age < 1) {
      c.strokeStyle = FORGE; c.lineWidth = 3; c.globalAlpha = (1 - age) * (Math.sin(now / 45) > -0.3 ? 1 : 0.35); c.shadowColor = FORGE; c.shadowBlur = 10;
      c.beginPath(); c.arc(x, y, r + 12 + age * 14, 0, TAU);
      c.moveTo(-(r + 9) * 0.72, -(r + 9) * 0.72); c.lineTo((r + 9) * 0.72, (r + 9) * 0.72); c.moveTo((r + 9) * 0.72, -(r + 9) * 0.72); c.lineTo(-(r + 9) * 0.72, (r + 9) * 0.72);
      c.stroke(); c.shadowBlur = 0;
    }
    if (n.assessor) {
      c.strokeStyle = '#ffd166'; c.lineWidth = 2.4; c.globalAlpha = 0.95; c.shadowColor = '#ffd166'; c.shadowBlur = 14;
      c.beginPath(); c.arc(x, y, r + 17 + 2 * Math.sin(now / 300), 0, TAU); c.stroke(); c.shadowBlur = 0;
    }
    c.restore();
  }

  function drawLabels(c, d) {
    var i, n;
    c.textAlign = 'center'; c.textBaseline = 'top';
    for (i = 0; i < NJ.dn.length; i++) {
      n = NJ.dn[i];
      if (!(NJ.god || n.role === 'hq' || n.role === 'courier' || n.leader || n.state !== 'ok' || n.off || n.assessor || NJ.nowMs - (n.rejAt || -1e9) < 1800 || n.id === NJ.sel || n.id === NJ.hover)) continue;
      c.save(); c.translate(NJ.MX + n.x, NJ.MY + n.y); c.scale(NJ.view.ui, NJ.view.ui);
      c.globalAlpha = n.state === 'ejected' ? 0.55 : n.role === 'hq' ? d : Math.max(d, 0.85);
      c.font = (n.role === 'hq' ? 'bold 17px ' : n.leader ? 'bold 14px ' : '13px ') + FONT;
      c.fillStyle = TXT;
      if (n.role === 'courier') {
        c.textAlign = 'left'; c.textBaseline = 'middle'; c.fillStyle = COL.courier; c.font = 'bold 13px ' + FONT;
        halo(c, n.id, n.r + 20, 0); c.textAlign = 'center'; c.textBaseline = 'top';
      } else halo(c, n.id, 0, n.r + 12);
      if (NJ.god && n.truth && n.truth !== 'honest') {
        c.font = 'bold 11px ' + FONT; c.fillStyle = COL.hostile;
        halo(c, n.truth.toUpperCase(), 0, n.r + (n.state === 'ejected' ? 42 : 28));
      }
      if (n.hqDown || n.assessor || (n.off && n.state !== 'ejected')) {
        c.font = 'bold 11px ' + FONT; c.fillStyle = n.assessor ? '#ffd166' : n.hqDown ? COL.hostile : COL.ejected; c.globalAlpha = 1;
        halo(c, n.hqDown ? 'HQ DOWN' : n.assessor ? 'ASSESSOR' : 'OFFLINE', 0, n.r + 28);
      }
      if (NJ.nowMs - (n.rejAt || -1e9) < 1800) {
        c.font = 'bold 11px ' + FONT; c.fillStyle = FORGE; c.globalAlpha = 1; halo(c, 'FORGED, REJECTED', 0, -(n.r + 26));
      }
      if (n.state === 'ejected') {
        c.font = 'bold 11px ' + FONT; c.fillStyle = COL.hostile; c.globalAlpha = 0.9;
        halo(c, n.tte != null ? 'EJECTED T+' + n.tte + 's' : 'EJECTED', 0, n.r + 28);
      }
      c.restore();
    }
    c.globalAlpha = 1;
  }

  function drawCheckpoints(c, now, d) {
    var i, p, x, y, s = 10, age;
    c.textAlign = 'center'; c.textBaseline = 'top'; c.font = '12px ' + FONT; c.lineWidth = 1.6;
    for (i = 0; i < NJ.cps.length; i++) {
      p = NJ.cps[i];
      c.save(); c.translate(NJ.MX + p.x, NJ.MY + p.y); c.scale(NJ.view.ui, NJ.view.ui); x = 0; y = 0;
      c.globalAlpha = d * (0.75 + 0.15 * Math.sin(now / 700 + i));
      c.strokeStyle = TXT; c.fillStyle = 'rgba(207,232,255,0.1)';
      c.beginPath(); c.moveTo(x, y - s); c.lineTo(x + s, y); c.lineTo(x, y + s); c.lineTo(x - s, y); c.closePath();
      c.fill(); c.stroke();
      age = (now - (NJ.cpPulse[p.id] || -1e9)) / 2000;
      if (age >= 0 && age < 1) {
        c.strokeStyle = '#ffd166'; c.globalAlpha = (1 - age) * 0.9; c.lineWidth = 2.5;
        c.beginPath(); c.arc(x, y, 14 + age * 46, 0, TAU); c.stroke(); c.globalAlpha = d * 0.8;
      }
      c.fillStyle = TXT; c.textAlign = 'left'; c.textBaseline = 'middle'; halo(c, p.id, x + s + 5, y);
      if (NJ.god) { c.fillStyle = COL.doubt; halo(c, p.truth || '', x + s + 5, y + 14); }
      c.textAlign = 'center'; c.textBaseline = 'top';
      c.restore();
    }
    c.globalAlpha = 1;
  }

  NJ.draw = function (c, now) {
    var d = 1 - 0.65 * NJ.bo, i;
    NJ.nowMs = now;
    var v = NJ.view;
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, c.canvas.width, c.canvas.height);
    c.globalAlpha = d; c.drawImage(NJ.back, 0, 0); c.globalAlpha = 1;
    c.setTransform(v.dpr * v.K, 0, 0, v.dpr * v.K, v.dpr * v.OX, v.dpr * v.OY);
    drawLinks(c, now, d);
    drawTrails(c, d);
    drawPackets(c, now, d);
    for (i = 0; i < NJ.dn.length; i++) drawNode(c, NJ.dn[i], now, d);
    drawLabels(c, d);
    if (NJ.sel && NJ.byId[NJ.sel]) {
      var sn = NJ.byId[NJ.sel];
      c.strokeStyle = '#ffd166'; c.lineWidth = 1.6; c.setLineDash(RING); c.lineDashOffset = now / 50;
      c.beginPath(); c.arc(NJ.MX + sn.x, NJ.MY + sn.y, (sn.r + 20) * v.ui, 0, TAU); c.stroke(); c.setLineDash(NODASH);
    }
    drawCheckpoints(c, now, d);
    if (NJ.hoverLink) {
      var hl = NJ.hoverLink, u = NJ.view.ui;
      c.save(); c.translate(NJ.MX + (hl.a.x + hl.b.x) / 2, NJ.MY + (hl.a.y + hl.b.y) / 2 - 12); c.scale(u, u);
      c.textAlign = 'center'; c.textBaseline = 'bottom'; c.font = 'bold 12px ' + FONT; c.fillStyle = '#cfe8ff'; halo(c, hl.tech, 0, 0); c.restore();
    }
  };
})();
