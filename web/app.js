/* Feed (mock or live /ws), snapshot ingest, interpolation, render loop. */
(function () {
  'use strict';
  var q = new URLSearchParams(location.search), live = q.get('live') === '1', lastMsg = 0, lastIn = 0, lostEl = document.getElementById('linklost'), tries = 0;
  var cv = document.getElementById('map'), ctx = cv.getContext('2d'), wrap = document.getElementById('mapwrap');
  var tnow = document.getElementById('tnow'), feed = document.getElementById('feed');
  var last = 0, lastSec = -1, blackoutOn = false, nosig = document.getElementById('nosignal');
  Object.assign(NJ, { dn: [], byId: {}, links: [], packets: [], cps: [], snap: null, simT: 0, bo: 0, bbAlpha: 1,
    god: false, paused: false, rate: 1, seen: {}, onEvent: [], onSnap: [], onReset: [], onFrame: [], onEject: [], onGod: [], onView: [], viewAt: -1e9, maxSeq: 0, sel: null, hover: null, hoverLink: null, nowMs: 0, cpPulse: {} });

  function resize() {
    var v = NJ.view, dpr = window.devicePixelRatio || 1, w = wrap.clientWidth, h = wrap.clientHeight, pad = 28;
    if (w < 10 || h < 10) return;
    v.w = w; v.h = h; v.dpr = dpr;
    v.K = Math.max(0.1, Math.min((w - pad * 2) / NJ.MW, (h - pad * 2) / NJ.MH));
    v.OX = (w - NJ.MW * v.K) / 2; v.OY = (h - NJ.MH * v.K) / 2;
    v.ui = Math.max(1, 0.95 / v.K);
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    NJ.buildBackdrop();
  }
  var rzPending = false;
  function queueResize() { if (!rzPending) { rzPending = true; requestAnimationFrame(function () { rzPending = false; resize(); }); } }

  function ingest(s) {
    var i, n, e, a, b, key, evs;
    var first = !NJ.snap, nowMs = performance.now(), wd;
    if (NJ.snap) {
      wd = (nowMs - lastIn) / 1000;
      if (s.t > NJ.snap.t && wd > 0.005) NJ.rate += ((s.t - NJ.snap.t) / wd - NJ.rate) * 0.15;
      else if (s.t === NJ.snap.t && wd > 0.4) NJ.rate = 0;
      else if (s.t < NJ.snap.t - 3) NJ.rate = s.speed || 1;
    } else NJ.rate = s.speed || 1;
    if (!NJ.snap || s.t !== NJ.snap.t || wd > 0.4) lastIn = nowMs;
    if (!NJ.snap) NJ.bo = s.blackout ? 1 : 0;
    else if (s.t < NJ.snap.t - 1) { NJ.seen = {}; NJ.maxSeq = 0; for (a = 0; a < NJ.onReset.length; a++) NJ.onReset[a](); }
    NJ.snap = s;
    if (Math.abs(NJ.simT - s.t) > 3 || s.t < NJ.simT - 1.5) NJ.simT = s.t;
    else if (NJ.simT < s.t) NJ.simT += (s.t - NJ.simT) * 0.4;
    for (i = 0; i < s.nodes.length; i++) {
      e = s.nodes[i]; n = NJ.byId[e.id];
      if (!n) {
        n = NJ.byId[e.id] = { id: e.id, x: e.x, y: e.y, gv: e.trust_consensus != null ? e.trust_consensus : 1, pulse: -1e9, pcol: '#fff', phase: Math.random() * 6,
          tr: e.role === 'courier' ? new Float32Array(48).fill(-999) : null, trI: 0, trT: 0 };
        NJ.dn.push(n);
      }
      var was = n.state;
      n.tte = s.metrics && s.metrics.on && s.metrics.on.time_to_eject ? s.metrics.on.time_to_eject[e.id] : undefined;
      n.tx = e.x; n.ty = e.y; n.role = e.role || 'cell'; n.leader = !!e.leader; n.state = e.state || 'ok';
      if (was && was !== 'ejected' && n.state === 'ejected' && performance.now() - NJ.viewAt > 2500) {
        n.ejAt = performance.now(); n.pulse = n.ejAt; n.pcol = '#ff3355';
        for (a = 0; a < NJ.onEject.length; a++) NJ.onEject[a](n, s);
      }
      n.truth = e.truth_behaviour; n.th = e.trust_hq; n.tc = e.trust_consensus != null ? e.trust_consensus : (e.trust_hq != null ? e.trust_hq : 1);
      n.store = e.store || 0; n.ejected = !!e.ejected; n.cluster = e.cluster;
      n.online = e.online !== false;
      n.hqDown = n.role === 'hq' && s.authority && s.authority.hq === 'down';
      n.off = !n.online || n.hqDown;
      n.assessor = !!(s.authority && s.authority.assessor === n.id && n.role !== 'hq' && s.authority.hq === 'down');
      n.r = NJ.nodeRadius(n); n.col = NJ.nodeColor(n);
    }
    NJ.links = [];
    for (i = 0; i < (s.links || []).length; i++) {
      a = NJ.byId[s.links[i].a]; b = NJ.byId[s.links[i].b];
      if (a && b) NJ.links.push({ a: a, b: b, kind: s.links[i].kind, tech: s.links[i].tech || '', active: s.links[i].active !== false, courier: a.role === 'courier' || b.role === 'courier' });
    }
    NJ.packets = [];
    for (i = 0; i < (s.packets || []).length; i++) {
      e = s.packets[i]; a = NJ.byId[e.from]; b = NJ.byId[e.to];
      if (a && b) NJ.packets.push({ id: e.id, from: a, to: b, type: e.type, sent: e.sent, arrive: e.arrive, tampered: !!e.tampered, encrypted: e.encrypted === true, forged: e.forged === true });
    }
    NJ.cps = (s.world && s.world.checkpoints) || [];
    evs = (s.events || []).slice().sort(function (x, y) { return (x.t - y.t) || ((x.seq || 0) - (y.seq || 0)); });
    for (i = 0; i < evs.length; i++) {
      e = evs[i];
      if (e.seq != null) {
        if (e.seq === 1 && NJ.maxSeq > 1) { NJ.seen = {}; NJ.maxSeq = 0; for (a = 0; a < NJ.onReset.length; a++) NJ.onReset[a](); }
        if (e.seq > NJ.maxSeq) NJ.maxSeq = e.seq;
      }
      key = e.seq != null ? 's' + e.seq : e.t + '|' + e.text;
      if (NJ.seen[key]) continue;
      NJ.seen[key] = 1;
      n = NJ.byId[e.node];
      if (n && (e.kind === 'forged' || /forged|spoof/i.test(e.text || '')) && (!NJ.snap0 || e.t >= s.t - 3)) n.rejAt = performance.now();
      if (n && (!NJ.snap0 || e.t >= s.t - 3) && performance.now() - n.pulse > 300) { n.pulse = performance.now(); n.pcol = e.severity === 'alert' ? '#ff3355' : e.severity === 'warn' ? '#ffb020' : '#39ff88'; }
      for (a = 0; a < NJ.onEvent.length; a++) NJ.onEvent[a](e);
    }
    for (a = 0; a < NJ.onSnap.length; a++) NJ.onSnap[a](s);
    NJ.snap0 = true;
    if (first) { tnow.textContent = 'T+' + Math.floor(s.t); NJ.draw(ctx, performance.now()); }
  }

  function frame(ms) {
    var dt = Math.min(0.1, (ms - last) / 1000), i, n, f, s = NJ.snap;
    last = ms;
    if (s) {
      if (NJ.rate === 0) NJ.simT = s.t;
      else { NJ.simT += dt * NJ.rate; if (NJ.simT > s.t + Math.max(1, NJ.rate * 0.1)) NJ.simT = s.t + Math.max(1, NJ.rate * 0.1); }
      f = 1 - Math.exp(-dt * 14);
      NJ.bo += Math.max(-1, Math.min(1, ((s.blackout ? 1 : 0) - NJ.bo) * 1e3)) * dt / 1.5;
      NJ.bo = Math.max(0, Math.min(1, NJ.bo));
      NJ.bbAlpha = NJ.bo <= 0 ? 1 : NJ.bo >= 1 ? 0.3 : (Math.sin(ms / 53) + Math.sin(ms / 131) > -0.4 ? 1 : 0.08);
      if (blackoutOn !== !!s.blackout) { blackoutOn = !!s.blackout; nosig.classList.toggle('on', blackoutOn); }
      for (i = 0; i < NJ.dn.length; i++) {
        n = NJ.dn[i]; n.x += (n.tx - n.x) * f; n.y += (n.ty - n.y) * f; n.gv += (n.tc - n.gv) * Math.min(1, dt * 4);
        if (n.tr && ms - n.trT > 140) { n.trT = ms; n.trI = (n.trI + 1) % 24; n.tr[n.trI * 2] = n.x; n.tr[n.trI * 2 + 1] = n.y; }
      }
      if (Math.floor(s.t) !== lastSec) { lastSec = Math.floor(s.t); tnow.textContent = 'T+' + lastSec; }
      NJ.draw(ctx, ms);
    }
    for (i = 0; i < NJ.onFrame.length; i++) NJ.onFrame[i](ms, dt);
    requestAnimationFrame(frame);
  }

  var toastEl = document.getElementById('toast'), toastT = 0;
  NJ.toast = function (msg) {
    toastEl.textContent = msg; toastEl.classList.add('on');
    clearTimeout(toastT); toastT = setTimeout(function () { toastEl.classList.remove('on'); }, 3500);
  };
  NJ.live = live;
  NJ.cmd = function (obj) {
    if (NJ.locked) return Promise.resolve();   // scripted launch: nothing can interrupt the run
    if (obj.cmd === 'reset') NJ.paused = false;
    if (!live) { NJMock.cmd(obj); return Promise.resolve(); }
    return fetch('/cmd', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(obj) })
      .then(function (r) { if (!r.ok) r.json().then(function (j) { NJ.toast(obj.cmd + ': ' + (j.detail || r.status)); }, function () { NJ.toast(obj.cmd + ' failed (' + r.status + ')'); }); })
      .catch(function () { NJ.toast('command not sent: server unreachable'); });
  };
  /* same client-side clearing as a detected RESET: log, sparklines, assessments, seen-events cache */
  NJ.restart = function (msg) {
    var i;
    NJ.seen = {}; NJ.paused = false; NJ.maxSeq = 0;
    for (i = 0; i < NJ.onReset.length; i++) NJ.onReset[i]();
    if (msg) NJ.notice(msg);
  };
  var noticeEl = document.getElementById('notice'), noticeT = 0;
  NJ.notice = function (msg) {
    noticeEl.textContent = msg; noticeEl.classList.add('on');
    clearTimeout(noticeT); noticeT = setTimeout(function () { noticeEl.classList.remove('on'); }, 2600);
  };

  function lost(msg, offer) {
    lostEl.innerHTML = '<b>' + msg + '</b>' + (offer ? '<button id="usemock">RUN OFFLINE MOCK FEED</button><small>mock data, not the live simulation</small>' : '');
    lostEl.classList.add('on');
    var b = document.getElementById('usemock');
    if (b) b.onclick = function () { live = false; NJ.live = false; lostEl.classList.remove('on'); feed.textContent = 'MOCK FEED (OFFLINE)'; NJMock.start(ingest); };
  }
  function connect() {
    if (!live) return;
    var ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
    ws.onopen = function () { feed.textContent = 'LIVE FEED'; tries = 0; lastMsg = performance.now(); };
    ws.onmessage = function (m) {
      lastMsg = performance.now(); lostEl.classList.remove('on');
      try { ingest(JSON.parse(m.data)); } catch (x) { feed.textContent = 'BAD FRAME ' + x.message; }
    };
    ws.onclose = function () {
      if (!live) return;
      tries++; feed.textContent = 'LINK LOST'; lost('LINK LOST, RECONNECTING (' + tries + ')', tries >= 4);
      setTimeout(connect, Math.min(4000, 800 + tries * 400));
    };
  }
  setInterval(function () {
    if (live && NJ.snap && lastMsg && performance.now() - lastMsg > 3500 && !lostEl.classList.contains('on')) lost('NO DATA FROM SERVER', true);
  }, 1000);

  function pick(ev) {
    var r = cv.getBoundingClientRect(), v = NJ.view, x = ev.clientX - r.left, y = ev.clientY - r.top, i, n, best = null, bd = 1e9, dd;
    for (i = 0; i < NJ.dn.length; i++) {
      n = NJ.dn[i]; dd = Math.hypot(v.OX + n.x * v.K - x, v.OY + n.y * v.K - y);
      if (dd < (n.r + 8) * v.ui * v.K + 10 && dd < bd) { bd = dd; best = n.id; }
    }
    return best;
  }
    function pickLink(ev) {
    var r = cv.getBoundingClientRect(), v = NJ.view, x = ev.clientX - r.left, y = ev.clientY - r.top, i, l, ax, ay, bx, by, vx, vy, t, dd, best = null, bd = 9;
    for (i = 0; i < NJ.links.length; i++) {
      l = NJ.links[i]; ax = v.OX + l.a.x * v.K; ay = v.OY + l.a.y * v.K; bx = v.OX + l.b.x * v.K; by = v.OY + l.b.y * v.K;
      vx = bx - ax; vy = by - ay; t = Math.max(0, Math.min(1, ((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy || 1)));
      dd = Math.hypot(ax + vx * t - x, ay + vy * t - y);
      if (dd < bd) { bd = dd; best = l; }
    }
    return best;
  }
  cv.addEventListener('mousemove', function (ev) {
    NJ.hover = pick(ev); var l = NJ.hover ? null : pickLink(ev);
    NJ.hoverLink = l && l.tech ? l : null; cv.style.cursor = NJ.hover ? 'pointer' : 'default';
  });
  cv.addEventListener('mouseleave', function () { NJ.hover = null; NJ.hoverLink = null; });
  NJ.onSel = [];
  NJ.setNode = function (id) { NJ.sel = id; for (var i = 0; i < NJ.onSel.length; i++) NJ.onSel[i](id); };

  window.addEventListener('error', function (e) { feed.textContent = 'ERR ' + e.message + ' @' + e.lineno; });
  window.addEventListener('resize', queueResize);
  if (window.ResizeObserver) new ResizeObserver(queueResize).observe(wrap);
  resize();
  window.addEventListener('load', function () {
    if (live) connect();
    else {
      if (q.get('mockt')) NJMock.seek(parseFloat(q.get('mockt')));
      if (q.get('freeze')) NJMock.pause(true);
      if (q.get('speed')) NJMock.cmd({ cmd: 'speed', value: parseInt(q.get('speed'), 10) });
      if (q.get('demo')) q.get('demo').split(',').forEach(function (c) { var p = c.split(':'); NJMock.cmd({ cmd: p[0], node: p[1], kind: p[1], value: p[2] === undefined ? undefined : p[2] === 'true' }); });
      NJMock.start(ingest);
    }
  });
  requestAnimationFrame(frame);
})();
