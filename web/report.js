/* Final report (client-side, no schema change): built from snapshots, accumulated events (deduped by seq upstream)
   and accumulated assessments (latest rev per task_id). Opens at the end of the run, via REPORT or key R. */
(function () {
  'use strict';
  var END = 540, R, root, bodyEl, isOpen = false, timer = 0, autoDone = false, hqSeen = false;
  function fresh() { R = { ev: [], as: {}, samples: [], last: null, lastSec: -1 }; autoDone = false; }
  fresh();
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function num(x) { return typeof x === 'number' && isFinite(x) ? x : null; }
  function pct(x) { return x == null ? '-' : Math.round(x * 100) + '%'; }
  function dash(x, suf) { return x == null ? '-' : x + (suf || ''); }
  function avg(a) { var v = a.filter(function (x) { return x != null; }); return v.length ? v.reduce(function (p, c) { return p + c; }, 0) / v.length : null; }
  function tag(t) { return '<span class="rtag">' + t + '</span>'; }

  NJ.onEvent.push(function (e) { if (R.ev.length < 20000) R.ev.push(e); });
  NJ.onSnap.push(function (s) {
    var i, a, k, on = (s.metrics && s.metrics.on) || {}, sec = Math.floor(s.t);
    R.last = s;
    for (i = 0; i < (s.assessments || []).length; i++) {
      a = s.assessments[i]; k = a.task_id; if (k == null) continue;
      if (!R.as[k] || (a.rev || 1) >= (R.as[k].rev || 1)) R.as[k] = a;
    }
    if (sec !== R.lastSec && R.samples.length < 800) {
      R.lastSec = sec;
      R.samples.push({ t: sec, bo: !!s.blackout, dr: num(on.delivery_ratio), md: num(on.median_delay_s), hq: s.authority && s.authority.hq, as: s.authority && s.authority.assessor });
    }
    if (s.t >= END - 0.5 && !autoDone) { autoDone = true; open(); }
  });
  NJ.onReset.push(function () { fresh(); if (isOpen) render(); });

  function firstEv(fn) { for (var i = 0; i < R.ev.length; i++) if (fn(R.ev[i])) return R.ev[i]; return null; }
  function countEv(fn) { var n = 0; for (var i = 0; i < R.ev.length; i++) if (fn(R.ev[i])) n++; return n; }

  function build() {
    var s = R.last || { nodes: [], metrics: {} }, m = (s.metrics && s.metrics.on) || {}, o = (s.metrics && s.metrics.off) || {}, M = { t: s.t || 0, m: m, o: o }, i;
    M.prog = !R.last || M.t < END - 0.5;
    var ids = Object.keys(R.as).sort(function (a, b) { return parseInt(a.slice(1), 10) - parseInt(b.slice(1), 10); }), cOn = 0, cOff = 0;
    M.tasks = ids.map(function (id) {
      var a = R.as[id], on = a.mode_on || { value: a.value, correct: a.correct }, off = a.mode_off || { value: 'NO ANSWER', correct: false, none: true };
      var tv = on.correct === true ? on.value : off.correct === true ? off.value : null;
      if (on.correct) cOn++; if (off.correct) cOff++;
      return { id: id, cp: a.checkpoint, on: on, off: off, truth: tv, ev: a.evidence, conf: a.confidence, grade: a.grade, cOn: cOn, cOff: cOff };
    });
    var n = M.tasks.length;
    M.n = n; M.okOn = cOn; M.okOff = cOff;
    M.accOn = n ? cOn / n : num(m.accuracy_total); M.accOff = n ? cOff / n : num(o.accuracy_total);
    var truth = {}; (s.nodes || []).forEach(function (x) { truth[x.id] = x.truth_behaviour; });
    var tte = m.time_to_eject || {}, ejected = Array.isArray(m.ejected) ? m.ejected : null;
    M.att = (s.nodes || []).filter(function (x) { return x.truth_behaviour && x.truth_behaviour !== 'honest'; }).map(function (x) {
      var id = x.id, st = firstEv(function (e) { return e.kind === 'turn' && e.node === id; });
      var fe = firstEv(function (e) { return e.node === id && (e.kind === 'evidence' || (e.kind === 'trust' && (e.severity === 'alert' || e.severity === 'warn'))); });
      var ej = firstEv(function (e) { return e.kind === 'eject' && /EJECTED/.test(e.text) && e.node === id; });
      var sg = ej && /signed by (\w+) and (\w+)/.exec(ej.text), start = st ? st.t : null, endT = ej ? ej.t : M.t;
      var acc = countEv(function (e) { return e.kind === 'processing' && new RegExp('from ' + id + '\\b').test(e.text) && e.t <= endT && (start == null || e.t >= start); });
      var rej = countEv(function (e) { return e.kind === 'evidence' && e.node === id; });
      return { id: id, beh: x.truth_behaviour, start: start, fe: fe, catcher: fe && /^([A-Z]\d|HQ)\b/.exec(fe.text), proof: fe && (fe.why || fe.text), ej: ej, signers: sg ? sg[1] + ' and ' + sg[2] : null,
        det: fe && start != null ? fe.t - start : null, ejT: num(tte[id]) != null ? tte[id] : (ej && start != null ? ej.t - start : null), acc: acc, rej: rej, done: !!ej || (ejected && ejected.indexOf(id) >= 0) };
    });
    M.caught = M.att.filter(function (a) { return a.done; }).length;
    M.falseEj = ejected ? ejected.filter(function (id) { return truth[id] === 'honest'; }).length : null;
    // resilience from samples
    var bB = [], bN = [], mB = [], mN = [], kill = null, take = null, iv = [], cur = null;
    R.samples.forEach(function (x) {
      (x.bo ? bB : bN).push(x.dr); (x.bo ? mB : mN).push(x.md);
      if (x.hq === 'down' && kill == null) kill = x.t;
      if (x.hq === 'down' && x.as && x.as !== 'HQ' && take == null) take = x.t;
      if (x.bo && !cur) { cur = [x.t, x.t]; iv.push(cur); } else if (x.bo) cur[1] = x.t; else cur = null;
    });
    M.iv = iv; M.dB = avg(bB); M.dN = avg(bN); M.mB = avg(mB); M.mN = avg(mN); M.kill = kill; M.take = take;
    M.forged = num(m.forged_rejected) != null ? m.forged_rejected : countEv(function (e) { return e.kind === 'forged'; });
    M.audit = num(m.audit) != null ? m.audit : (R.ev.length || null);
    // timeline
    var T = [];
    M.att.forEach(function (a) {
      if (a.start != null) T.push({ t: a.start, k: 'atk', l: a.id + ' (' + a.beh + ') starts attacking' });
      if (a.fe) T.push({ t: a.fe.t, k: 'det', l: 'first evidence against ' + a.id });
      if (a.ej) T.push({ t: a.ej.t, k: 'ej', l: a.id + ' ejected' });
    });
    R.ev.forEach(function (e) { if (e.kind === 'forged') T.push({ t: e.t, k: 'frg', l: (/ASSESSMENT|TASKING/.exec(e.text) || ['A'])[0].toLowerCase() === 'a' ? 'forged message rejected' : 'forged ' + /ASSESSMENT|TASKING/.exec(e.text)[0] + ' rejected' }); });
    if (kill != null) T.push({ t: kill, k: 'hq', l: 'HQ killed' });
    if (take != null) T.push({ t: take, k: 'tk', l: 'takeover by ' + (R.samples.filter(function (x) { return x.t === take; })[0] || {}).as });
    T.sort(function (a, b) { return a.t - b.t; }); M.tl = T;
    return M;
  }

  function costOf(t) {
    var tv = t.truth, off = t.off.value;
    if (t.off.none) return 'no answer at ' + t.cp + ': without trust there is no failover, so the question went unanswered';
    if (!tv) return t.cp + ' was wrongly reported as ' + off;
    if (off === 'CLEAR' && tv !== 'CLEAR') return 'a ' + tv.toLowerCase() + ' at ' + t.cp + ' would have been walked into';
    if (tv === 'CLEAR') return 'a safe route past ' + t.cp + ' would have been abandoned';
    return t.cp + ' wrongly reported as ' + off + ' instead of ' + tv;
  }

  function timelineSVG(M) {
    var W = 1000, x = function (t) { return 40 + Math.min(1, t / END) * 920; }, h = '', i, lane = { atk: 30, frg: 30, det: 58, ej: 58, hq: 86, tk: 86 }, col = { atk: '#ff3355', det: '#ffb020', ej: '#39ff88', frg: '#ff4dd2', hq: '#ffd166', tk: '#4cc9ff' };
    var last = {}, leg = '';
    h += '<svg viewBox="0 0 1000 150" class="tlsvg">';
    M.iv.forEach(function (v) { h += '<rect x="' + x(v[0]) + '" y="20" width="' + Math.max(3, x(v[1] + 1) - x(v[0])) + '" height="86" fill="rgba(255,51,85,0.13)"/><text x="' + (x(v[0]) + 4) + '" y="116" class="tlbo">BLACKOUT T+' + v[0] + ' to ' + v[1] + '</text>'; });
    h += '<line x1="40" y1="128" x2="960" y2="128" stroke="#28485c"/>';
    for (i = 0; i <= END; i += 60) h += '<line x1="' + x(i) + '" y1="124" x2="' + x(i) + '" y2="132" stroke="#28485c"/><text x="' + x(i) + '" y="145" class="tlax">' + i + '</text>';
    M.tl.forEach(function (e, j) {
      var y = lane[e.k], px = x(e.t); if (last[y] != null && px - last[y] < 20) y += 14; last[lane[e.k]] = px;
      h += '<circle cx="' + px + '" cy="' + y + '" r="8" fill="' + col[e.k] + '" opacity=".92"/><text x="' + px + '" y="' + (y + 3.5) + '" class="tlnum">' + (j + 1) + '</text>';
      leg += '<div><b style="background:' + col[e.k] + '">' + (j + 1) + '</b> T+' + Math.round(e.t) + ' ' + esc(e.l) + '</div>';
    });
    return h + '</svg><div class="tlleg">' + (leg || '<div class="dim">no events yet</div>') + '</div>';
  }

  function accSVG(M) {
    var n = M.n, i, h = '<svg viewBox="0 0 1000 190" class="accsvg"><line x1="50" y1="30" x2="960" y2="30" stroke="#16303f"/><line x1="50" y1="150" x2="960" y2="150" stroke="#28485c"/><text x="46" y="34" class="tlax" style="text-anchor:end">100%</text><text x="46" y="154" class="tlax" style="text-anchor:end">0%</text>';
    if (!n) return h + '<text x="500" y="95" class="tlax" text-anchor="middle">no assessments yet</text></svg>';
    var X = function (i) { return n === 1 ? 500 : 70 + i * (870 / (n - 1)); }, Y = function (v) { return 150 - v * 120; }, pa = '', pb = '';
    M.tasks.forEach(function (t, k) {
      var a = t.cOn / (k + 1), b = t.cOff / (k + 1);
      if (t.off.correct === false) h += '<line x1="' + X(k) + '" y1="' + Y(a) + '" x2="' + X(k) + '" y2="' + Y(b) + '" stroke="#ff3355" stroke-dasharray="3 3" stroke-width="2"/>';
      pa += X(k) + ',' + Y(a) + ' '; pb += X(k) + ',' + Y(b) + ' ';
      h += '<text x="' + X(k) + '" y="168" class="tlax" text-anchor="middle">' + esc(t.id) + '</text><text x="' + X(k) + '" y="182" text-anchor="middle" class="' + (t.off.correct ? 'okc' : 'bdc') + '">' + (t.off.correct ? '✔' : '✘') + '</text>';
    });
    h += '<polyline points="' + pa + '" fill="none" stroke="#39ff88" stroke-width="3"/><polyline points="' + pb + '" fill="none" stroke="#ff3355" stroke-width="3"/>';
    M.tasks.forEach(function (t, k) { h += '<circle cx="' + X(k) + '" cy="' + Y(t.cOn / (k + 1)) + '" r="4" fill="#39ff88"/><circle cx="' + X(k) + '" cy="' + Y(t.cOff / (k + 1)) + '" r="4" fill="#ff3355"/>'; });
    return h + '</svg>';
  }

  function render() {
    var M = build(), h = '', ok = M.accOn != null;
    var head = M.prog ? 'SO FAR: ' : '';
    h += '<div class="rhead">' + (M.prog ? '<span class="rprog">IN PROGRESS · T+' + Math.floor(M.t) + ' of ' + END + '</span>' : '<span class="rdone">RUN COMPLETE</span>') + '<h1>' + head + (ok ? 'Trust turned ' + pct(M.accOff) + ' accuracy into ' + pct(M.accOn) : 'No assessments yet') + '</h1>' +
      '<p>' + (M.n ? 'With trust ON the mesh answered <b>' + M.okOn + ' of ' + M.n + '</b> questions correctly; without it, <b>' + M.okOff + ' of ' + M.n + '</b>. ' : '') +
      (M.att.length ? '<b>' + M.caught + ' of ' + M.att.length + '</b> attackers ' + (M.prog ? 'caught so far' : 'were ejected') + (M.falseEj != null ? ', <b>' + M.falseEj + '</b> honest nodes wrongly ejected' : '') + '. ' : '') +
      (M.kill != null ? 'HQ was lost at T+' + M.kill + (num(M.m.accuracy_post_hq_loss) != null ? ' and accuracy afterwards was <b>' + pct(M.m.accuracy_post_hq_loss) + '</b>.' : '.') : '') + '</p></div>';
    h += '<section>' + tag('TECHNICAL EXECUTION') + '<h2>What happened</h2>' + timelineSVG(M) + '</section>';
    h += '<section>' + tag('TECHNICAL EXECUTION') + '<h2>Accuracy per task: <i class="g">trust ON</i> vs <i class="r">trust OFF</i></h2>' + accSVG(M) + '<div class="costs">';
    M.tasks.forEach(function (t) { if (t.off.correct === false) h += '<div class="cost">' + esc(t.id) + ' · OFF said <b>' + esc(t.off.value) + '</b>' + (t.truth ? ', truth <b>' + esc(t.truth) + '</b>' : '') + ' → cost: ' + esc(costOf(t)) + '</div>'; });
    h += (M.tasks.some(function (t) { return t.off.correct === false; }) ? '' : '<div class="dim">no wrong answers from trust OFF yet</div>') + '</div>';
    h += '<div class="tasks">' + M.tasks.map(function (t) {
      var rows = (t.ev || []).map(function (e) { return '<tr><td>' + esc(e.author) + '</td><td>' + esc(e.value) + '</td><td>' + Math.round((e.weight || 0) * 100) + '%</td><td>' + esc(e.grade) + '</td><td>' + esc(e.note) + '</td></tr>'; }).join('');
      return '<details><summary>' + esc(t.id) + ' · ' + esc(t.cp) + ' · ON ' + esc(t.on.value) + (t.on.correct ? ' ✔' : ' ✘') + ' · OFF ' + esc(t.off.value) + (t.off.correct ? ' ✔' : ' ✘') + '</summary>' +
        (rows ? '<table class="evt"><tr><th>from</th><th>said</th><th>weight</th><th>grade</th><th>why</th></tr>' + rows + '</table>' : '<div class="dim">no evidence detail supplied</div>') + '</details>'; }).join('') + '</div></section>';
    h += '<section>' + tag('SECURITY AND ROBUSTNESS') + '<h2>Attackers</h2><div class="cards">' + (M.att.map(function (a) {
      return '<div class="card"><h3>' + esc(a.id) + ' <small>' + esc(a.beh) + '</small></h3>' +
        '<div>Caught by <b>' + (a.catcher ? esc(a.catcher[1]) : '-') + '</b>' + (a.signers ? ', ejected by <b>' + esc(a.signers) + '</b>' : '') + '</div>' +
        '<div class="proof">' + esc(a.proof || 'no proof line yet') + '</div>' +
        '<div class="kv"><span>time to detect</span><b>' + dash(a.det, ' s') + '</b><span>time to eject</span><b>' + dash(a.ejT, ' s') + '</b>' +
        '<span>' + (a.beh === 'tamperer' ? 'altered reports rejected' : 'reports accepted before ejection') + '</span><b>' + (a.beh === 'tamperer' ? a.rej : a.acc) + '</b></div>' + (a.done ? '' : '<div class="dim">still active</div>') + '</div>'; }).join('') || '<div class="dim">no attackers in this run</div>') + '</div></section>';
    h += '<section>' + tag('SECURITY AND ROBUSTNESS') + tag('GOING DARK') + tag('INNOVATION') + '<h2>Resilience</h2><div class="kvg">' +
      kv('delivery ratio in blackout', M.dB != null ? pct(M.dB) : '-') + kv('delivery ratio normally', M.dN != null ? pct(M.dN) : '-') +
      kv('median delay in blackout', dash(M.mB != null ? Math.round(M.mB) : null, ' s')) + kv('median delay normally', dash(M.mN != null ? Math.round(M.mN) : null, ' s')) +
      kv('HQ takeover time', M.kill != null && M.take != null ? (M.take - M.kill) + ' s' : '-') + kv('accuracy after HQ loss', pct(num(M.m.accuracy_post_hq_loss))) + '</div></section>';
    var ov = M.m.overload || {};
    h += '<section>' + tag('SECURITY AND ROBUSTNESS') + tag('DATA HANDLING') + '<h2>Integrity</h2><div class="kvg">' + kv('forged messages rejected', dash(M.forged)) + kv('false ejections (target 0)', dash(M.falseEj)) +
      kv('reports graded', dash(num(M.m.graded))) + kv('audit entries', dash(M.audit)) + kv('auto-processed', dash(num(ov.processed))) + kv('flagged for review', dash(num(ov.flagged))) + '</div></section>';
    h += '<section>' + tag('IMPACT AND FEASIBILITY') + '<h2>Honest limits</h2><ul class="lim"><li>A colluding majority of nodes would outvote the honest ones.</li><li>Fake identities (many nodes made by one attacker) are not handled.</li><li>Stolen leader keys would let an attacker co-sign ejections.</li><li>A compromised HQ is not covered: takeover only handles an HQ that goes silent.</li><li>Everything here is simulated, with synthetic data, one scripted scenario of ' + END + ' s, and no real radios yet.</li></ul></section>';
    bodyEl.innerHTML = h; root.classList.toggle('prog', M.prog);
    return M;
  }
  function kv(k, v) { return '<div class="kvi"><span>' + k + '</span><b>' + v + '</b></div>'; }

  function open() { isOpen = true; root.classList.add('on'); render(); clearInterval(timer); timer = setInterval(function () { if (R.last && R.last.t < END - 0.5) render(); }, 1500); }
  function close() { isOpen = false; root.classList.remove('on'); clearInterval(timer); }
  NJ.openReport = open; NJ.toggleReport = function () { if (isOpen) close(); else open(); };

  function download() {
    var M = build(), blob = new Blob([JSON.stringify({ app: 'NIGHTJAR report', in_progress: M.prog, sim_t: M.t, accuracy_on: M.accOn, accuracy_off: M.accOff, attackers: M.att.map(function (a) { return { id: a.id, behaviour: a.beh, caught_by: a.catcher && a.catcher[1], ejected_by: a.signers, time_to_detect_s: a.det, time_to_eject_s: a.ejT, proof: a.proof }; }),
      blackout_windows: M.iv, hq_killed_at: M.kill, takeover_at: M.take, forged_rejected: M.forged, false_ejections: M.falseEj, metrics_on: M.m, metrics_off: M.o,
      assessments: Object.keys(R.as).map(function (k) { return R.as[k]; }), events: R.ev }, null, 2)], { type: 'application/json' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'nightjar-report-T' + Math.floor(M.t) + '.json';
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
  }

  root = document.getElementById('report'); bodyEl = document.getElementById('rbody');
  document.getElementById('rclose').onclick = close;
  document.getElementById('rdl').onclick = download;
  document.getElementById('rprint').onclick = function () { render(); window.print(); };
  document.getElementById('rrestart').onclick = function () { close(); NJ.restart('RESTARTING DEMO'); NJ.cmd({ cmd: 'reset' }); };
  window.addEventListener('keydown', function (ev) {
    var t = ev.target && ev.target.tagName;
    if (ev.ctrlKey || ev.metaKey || ev.altKey || t === 'SELECT' || t === 'INPUT') return;
    if (ev.key === 'r' || ev.key === 'R') NJ.toggleReport(); else if (ev.key === 'Escape' && isOpen) close();
  });
  var qs = new URLSearchParams(location.search);
  if (qs.get('report')) setTimeout(open, 600);
  if (qs.get('rscroll')) setInterval(function () { if (isOpen) bodyEl.scrollTop = parseInt(qs.get('rscroll'), 10); }, 700);
})();
