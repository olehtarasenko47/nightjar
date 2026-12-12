/* Controls bar, keyboard shortcuts and side-window tabs. All commands go through NJ.cmd. */
(function () {
  'use strict';
  var bar = document.getElementById('controls'), pausetag = document.getElementById('pausetag');
  var SPEEDS = [1, 3, 6], SPEEDKEY = { 1: 1, 3: 3, 6: 6 };
  var speedBtns = {}, darkBtn, restoreBtn, pauseBtn, qs = new URLSearchParams(location.search);

  function el(tag, cls, text, parent) {
    var e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; if (parent) parent.appendChild(e); return e;
  }
  function grp(label) { var g = el('div', 'grp', '', bar); if (label) el('label', '', label, g); return g; }
  function btn(g, text, cls, fn, title) {
    var b = el('button', 'btn ' + (cls || ''), text, g); b.onclick = function () { fn(); b.blur(); }; if (title) b.title = title; return b;
  }
  function send(o) { return NJ.cmd(o); }
  NJ.ctl = { el: el, grp: grp, btn: btn, send: send };

  var g = grp();
  darkBtn = btn(g, 'GO DARK', 'dark', function () { send({ cmd: 'go_dark' }); }, 'cut the backbone (blackout)');
  restoreBtn = btn(g, 'RESTORE', 'go', function () { send({ cmd: 'restore' }); }, 'bring the backbone back');
  var killBtn = btn(g, 'KILL HQ', 'dark', function () { send({ cmd: 'kill_hq' }); }, 'take HQ offline: the lowest-id live leader takes over');

  var NODES = ['A1', 'A2', 'A3', 'A4', 'B1', 'B2', 'B3', 'B4', 'C1', 'C2', 'C3', 'C4', 'K1', 'K2'], BEH = ['liar', 'tamperer', 'sleeper'];
  g = grp('NODE');
  var selNode = el('select', '', '', g), selBeh = el('select', '', '', g), offBtn;
  NODES.forEach(function (n) { el('option', '', n, selNode).value = n; }); selNode.value = 'B2';
  BEH.forEach(function (n) { el('option', '', n, selBeh).value = n; });
  btn(g, 'ATTACK', 'warn', function () { send({ cmd: 'turn', node: selNode.value, behaviour: selBeh.value }); }, 'turn the picked node: it starts lying, tampering or waking');
  offBtn = btn(g, 'NODE OFFLINE', '', function () {
    var n = NJ.byId[selNode.value], online = !n || n.online !== false;
    send({ cmd: 'offline', node: selNode.value, value: online });
  }, 'take the picked node offline / bring it back');
  function syncOff() { var n = NJ.byId[selNode.value]; offBtn.textContent = n && n.online === false ? 'NODE ONLINE' : 'NODE OFFLINE'; offBtn.classList.toggle('on', !!(n && n.online === false)); }
  selNode.onchange = syncOff;
  g = grp('FORGE');
  var selKind = el('select', '', '', g); ['ASSESSMENT', 'TASKING'].forEach(function (k) { el('option', '', k, selKind).value = k; });
  btn(g, 'SPOOF', 'warn', function () { send({ cmd: 'spoof', kind: selKind.value }); }, 'an outsider forges a message claiming to be HQ');
  selKind.title = 'what kind of message the outsider forges';

  g = grp('SPEED');
  SPEEDS.forEach(function (v) { speedBtns[v] = btn(g, v + 'x', '', function () { send({ cmd: 'speed', value: v }); }); });

  g = el('div', 'grp right', '', bar);
  btn(g, 'REPORT', '', function () { NJ.toggleReport(); }, 'final report (key R)');
  btn(g, 'RESTART DEMO', 'warn', function () { NJ.restart('RESTARTING DEMO'); send({ cmd: 'reset' }); }, 'restart the scripted scenario from t=0');
  NJ.ctl.right = g;

  function togglePause() { NJ.paused = !NJ.paused; userPauseAt = performance.now(); send({ cmd: 'pause', value: NJ.paused }); showPause(); }
  var userPauseAt = -1e9, END = 540;
  function toggleGod() { NJ.god = !NJ.god; for (var i = 0; i < NJ.onGod.length; i++) NJ.onGod[i](NJ.god); }
  function fullscreen() {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(function () {});
  }
  function showPause() { pausetag.textContent = NJ.paused ? '|| PAUSED' : ''; }
  NJ.toggleGod = toggleGod;
  /* the snapshot has no pause flag: a clock that stops advancing (before the end) means paused */
  NJ.onFrame.push(function (ms) {
    var stalled = NJ.rate === 0 && NJ.snap && NJ.snap.t < END - 0.5;
    if (ms - userPauseAt > 900 && NJ.paused !== !!stalled) { NJ.paused = !!stalled; showPause(); }
  });
  NJ.onSnap.push(function (s) {
    var k;
    for (k in speedBtns) speedBtns[k].classList.toggle('on', Math.abs(parseFloat(k) - (s.speed || 1)) < 1e-6);
    darkBtn.classList.toggle('on', !!s.blackout);
    var down = s.authority && s.authority.hq === 'down';
    killBtn.classList.toggle('on', !!down); killBtn.textContent = down ? 'HQ DOWN' : 'KILL HQ';
    syncOff();
  });
  NJ.onReset.push(showPause);

  window.addEventListener('keydown', function (ev) {
    var k = ev.key, t = ev.target && ev.target.tagName;
    if (ev.ctrlKey || ev.metaKey || ev.altKey || t === 'SELECT' || t === 'INPUT') return;
    if (k === ' ') { ev.preventDefault(); togglePause(); }
    else if (k === 'g' || k === 'G') toggleGod();
    else if (k === 'f' || k === 'F') fullscreen();
    else if (SPEEDKEY[k] !== undefined) send({ cmd: 'speed', value: SPEEDKEY[k] });
  });

  /* live: the demo starts by itself. ?manual=1 posts autoplay false once for a sandbox. */
  if (NJ.live) {
    if (qs.get('manual')) { NJ.cmd({ cmd: 'autoplay', value: false }); NJ.notice && NJ.notice('SANDBOX: no scripted attackers'); }
    else fetch('/health', { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) {
      if (j.autoplay === false && j.mode !== 'replay') NJ.cmd({ cmd: 'reset' });
    }).catch(function () {});
  } else if (qs.get('manual')) NJMock.cmd({ cmd: 'autoplay', value: false });

  /* side window tabs */
  var tabs = document.querySelectorAll('.tab');
  function showTab(name) {
    Array.prototype.forEach.call(tabs, function (b) { b.classList.toggle('on', b.dataset.tab === name); });
    Array.prototype.forEach.call(document.querySelectorAll('.pane'), function (p) { p.classList.toggle('on', p.id === 'tab-' + name); });
  }
  Array.prototype.forEach.call(tabs, function (b) { b.onclick = function () { showTab(b.dataset.tab); }; });
  NJ.showTab = showTab;
  if (qs.get('tab')) showTab(qs.get('tab'));
  if (qs.get('god')) toggleGod();
})();
