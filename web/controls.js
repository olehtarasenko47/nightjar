/* Controls bar, keyboard shortcuts and side-window tabs. All commands go through NJ.cmd. */
(function () {
  'use strict';
  var bar = document.getElementById('controls'), pausetag = document.getElementById('pausetag');
  var NODES = ['A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3', 'B4', 'C1', 'C2', 'C3', 'C4', 'K1', 'K2'];
  var BEH = ['liar', 'tamperer', 'sleeper', 'honest'], SPEEDS = [0.25, 0.5, 1, 3, 6], SPEEDKEY = { q: 0.25, w: 0.5, 1: 1, 3: 3, 6: 6 };
  var speedBtns = {}, viewBtns = {}, darkBtn, restoreBtn, autoBtn, godBtn, pauseBtn, selNode, selBeh;
  var autoplay = !NJ.live, view = 'on', healthOK = true;

  function el(tag, cls, text, parent) {
    var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; if (parent) parent.appendChild(e); return e;
  }
  function grp(label) { var g = el('div', 'grp', '', bar); if (label) el('label', '', label, g); return g; }
  function btn(g, text, cls, fn, title) { var b = el('button', 'btn ' + (cls || ''), text, g); b.onclick = function () { fn(); b.blur(); }; if (title) b.title = title; return b; }
  function send(o) { NJ.cmd(o); }

  var g = grp();
  darkBtn = btn(g, 'GO DARK', 'dark', function () { send({ cmd: 'go_dark' }); }, 'cut the backbone (blackout)');
  restoreBtn = btn(g, 'RESTORE', 'go', function () { send({ cmd: 'restore' }); }, 'bring the backbone back');

  g = grp('TURN');
  selNode = el('select', '', '', g); NODES.forEach(function (n) { el('option', '', n, selNode).value = n; }); selNode.value = 'B2';
  selBeh = el('select', '', '', g); BEH.forEach(function (n) { el('option', '', n, selBeh).value = n; }); selBeh.value = 'liar';
  btn(g, 'TURN NODE', 'warn', function () { send({ cmd: 'turn', node: selNode.value, behaviour: selBeh.value }); });
  btn(g, 'SLEEPER WAKES', 'warn', function () { send({ cmd: 'turn', node: 'C3', behaviour: 'liar' }); }, 'C3 stops pretending: turns liar now');

  g = grp('VIEW');
  ['on', 'off'].forEach(function (v) {
    viewBtns[v] = btn(g, 'TRUST ' + v.toUpperCase(), v === view ? 'on' : '', function () { setView(v); }, 'which engine the map shows');
  });
  g = grp('SPEED');
  SPEEDS.forEach(function (v) { speedBtns[v] = btn(g, v < 1 ? v + 'x' : v + 'x', '', function () { setSpeed(v); }); });

  g = grp();
  autoBtn = btn(g, 'AUTOPLAY', autoplay ? 'on' : (NJ.live ? 'unk' : ''), function () { setAuto(!autoplay); }, 'run the scripted scenario (restarts the run)');
  pauseBtn = btn(g, 'PAUSE', '', function () { togglePause(); }, 'Space');
  btn(g, 'RESET', '', function () { send({ cmd: 'reset' }); });
  godBtn = btn(g, 'GOD VIEW', '', function () { toggleGod(); }, 'G: show true behaviours');
  btn(g, 'FULL', '', function () { fullscreen(); }, 'F');

  function setView(v) { view = v; NJ.viewAt = performance.now(); for (var i = 0; i < NJ.onView.length; i++) NJ.onView[i](v); for (var k in viewBtns) viewBtns[k].classList.toggle('on', k === v); send({ cmd: 'view', value: v }); }
  function setSpeed(v) { send({ cmd: 'speed', value: v }); }
  function paintAuto(v) {
    autoBtn.classList.toggle('unk', v == null); autoBtn.classList.toggle('on', v === true);
    autoBtn.title = v == null ? 'server autoplay state unknown' : 'autoplay is ' + (v ? 'on' : 'off') + ' on the server';
  }
  /* live: the server is the source of truth (GET /health); never assume a default */
  function syncAuto() {
    if (!NJ.live || !healthOK) return Promise.resolve();
    return fetch('/health', { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (j) {
      var v = j.autoplay != null ? j.autoplay : (j.engine && j.engine.autoplay);
      if (typeof v === 'boolean') { autoplay = v; paintAuto(v); } else paintAuto(null);
    }).catch(function () { healthOK = false; paintAuto(null); });
  }
  function setAuto(v) {
    if (!NJ.live) { autoplay = v; paintAuto(v); send({ cmd: 'autoplay', value: v }); return; }
    NJ.restart('RESTARTING (autoplay ' + (v ? 'on' : 'off') + ')');
    NJ.cmd({ cmd: 'autoplay', value: v }).then(syncAuto);
  }
  if (NJ.live) { syncAuto(); setInterval(syncAuto, 5000); }
  var userPauseAt = -1e9, END = 540;
  function togglePause() { NJ.paused = !NJ.paused; userPauseAt = performance.now(); send({ cmd: 'pause', value: NJ.paused }); showPause(); }
  /* the snapshot has no pause flag: a clock that stops advancing (before the end) means paused */
  NJ.onFrame.push(function (ms) {
    var stalled = NJ.rate === 0 && NJ.snap && NJ.snap.t < END - 0.5;
    if (ms - userPauseAt > 900 && NJ.paused !== !!stalled) { NJ.paused = !!stalled; showPause(); }
  });
  function toggleGod() { NJ.god = !NJ.god; godBtn.classList.toggle('on', NJ.god); for (var i = 0; i < NJ.onGod.length; i++) NJ.onGod[i](NJ.god); }
  function fullscreen() {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(function () {});
  }
  function showPause() { pausetag.textContent = NJ.paused ? '|| PAUSED' : ''; pauseBtn.classList.toggle('on', NJ.paused); }
  NJ.toggleGod = toggleGod;

  NJ.onSnap.push(function (s) {
    var k;
    for (k in speedBtns) speedBtns[k].classList.toggle('on', Math.abs(parseFloat(k) - (s.speed || 1)) < 1e-6);
    darkBtn.classList.toggle('on', !!s.blackout); restoreBtn.classList.toggle('on', false);
  });
  NJ.onReset.push(function () { showPause(); });

  window.addEventListener('keydown', function (ev) {
    var k = ev.key, t = ev.target && ev.target.tagName;
    if (ev.ctrlKey || ev.metaKey || ev.altKey || t === 'SELECT' || t === 'INPUT') return;
    if (k === ' ') { ev.preventDefault(); togglePause(); }
    else if (k === 'g' || k === 'G') toggleGod();
    else if (k === 'f' || k === 'F') fullscreen();
    else if (SPEEDKEY[k.toLowerCase()] !== undefined) setSpeed(SPEEDKEY[k.toLowerCase()]);
  });

  /* side window tabs */
  var tabs = document.querySelectorAll('.tab');
  function showTab(name) {
    Array.prototype.forEach.call(tabs, function (b) { b.classList.toggle('on', b.dataset.tab === name); });
    Array.prototype.forEach.call(document.querySelectorAll('.pane'), function (p) { p.classList.toggle('on', p.id === 'tab-' + name); });
  }
  Array.prototype.forEach.call(tabs, function (b) { b.onclick = function () { showTab(b.dataset.tab); }; });
  NJ.showTab = showTab;
  var qs = new URLSearchParams(location.search);
  if (qs.get('tab')) showTab(qs.get('tab'));
  if (qs.get('god')) toggleGod();
})();
