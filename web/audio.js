/* Optional WebAudio blips. Off by default; toggle with the SOUND button or key M. */
(function () {
  'use strict';
  var ctx = null, on = false, lastTick = 0, btn;
  function tone(f0, f1, dur, vol, type) {
    var t = ctx.currentTime, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = type || 'sine'; o.frequency.setValueAtTime(f0, t); if (f1) o.frequency.exponentialRampToValueAtTime(f1, t + dur);
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + dur + 0.02);
  }
  function blip(e) {
    var now = performance.now();
    if (!on || !ctx) return;
    if (e.severity === 'alert') { tone(220, 90, 0.5, 0.12, 'sawtooth'); return; }
    if (e.severity === 'warn') { tone(440, 330, 0.18, 0.06, 'square'); return; }
    if (e.stage === 'analysis' && e.severity === 'ok') { tone(660, 0, 0.2, 0.08); setTimeout(function () { if (ctx) tone(990, 0, 0.3, 0.08); }, 140); return; }
    if (e.stage === 'collection' && now - lastTick > 250) { lastTick = now; tone(1200, 0, 0.05, 0.025); }
  }
  function toggle() {
    on = !on;
    if (on && !ctx) { try { ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (x) { on = false; } }
    if (on && ctx && ctx.state === 'suspended') ctx.resume();
    btn.classList.toggle('on', on); btn.textContent = on ? 'SOUND ON' : 'SOUND OFF';
    if (on) tone(880, 0, 0.1, 0.06);
  }
  btn = document.createElement('button'); btn.className = 'btn'; btn.textContent = 'SOUND OFF'; btn.title = 'M: audio blips (off by default)';
  btn.onclick = toggle;
  var g = document.querySelector('#controls .grp:last-child'); if (g) g.appendChild(btn);
  NJ.onEvent.push(blip);
  window.addEventListener('keydown', function (ev) { if ((ev.key === 'm' || ev.key === 'M') && !ev.ctrlKey && !ev.metaKey && ev.target.tagName !== 'SELECT') toggle(); });
})();
