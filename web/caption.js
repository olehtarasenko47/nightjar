/* Story caption: one line under the ribbon saying what is happening now, derived from important events. */
(function () {
  'use strict';
  var el = document.getElementById('caption'), txt = el.querySelector('span'), dot = el.querySelector('i');
  var HOLD = 3200, pend = [], cur = { p: -1 }, shownAt = 0, dark = false, lastIdle = '';
  var IDLE = { direction: 'HQ is tasking the field cells to observe checkpoints', collection: 'Field cells are observing and signing reports',
    processing: 'HQ is checking signatures and grading the reports', analysis: 'HQ is fusing reports into an assessment',
    dissemination: 'Assessments are spreading through the mesh', feedback: 'Every node re-checks HQ’s work and updates its trust' };

  function two(t) { var m = /signed by (\w+) and (\w+)/.exec(t); return m ? m[1] + ' and ' + m[2] : 'the leaders'; }
  function derive(e) {
    var k = e.kind, t = e.text || '', n = e.node || '', m, sev = e.severity;
    if (e.why && /hidden from the normal view/.test(e.why) || k === 'turn') return null;
    if (k === 'blackout') return /restor/i.test(t) ? { p: 8, s: 'ok', t: 'Signal restored: backbone is back, links re-sync' } : { p: 8, s: 'alert', t: 'No signal: couriers carry reports between clusters' };
    if (k === 'eject' && /EJECTED/.test(t)) return { p: 9, s: 'alert', t: n + ' ejected by ' + two(t) + ': the network stops trusting it' };
    if (k === 'eject' && /proposes/.test(t)) return { p: 6, s: 'warn', t: t.split(' ')[0] + ' proposes ejecting ' + n };
    if (k === 'eject') return { p: 6, s: 'warn', t: t.split(' ')[0] + ' co-signs the ejection of ' + n };
    if (k === 'evidence' && /altered/.test(t)) return { p: 7, s: 'alert', t: n + ' is altering reports in transit' };
    if (k === 'evidence') return { p: 6, s: 'warn', t: 'Evidence against ' + n + ': ' + t.replace(/^\w+ /, '') };
    if (k === 'trust' && /quorum verdict/.test(t)) return { p: 5, s: sev, t: n + '’s reports are contradicted by the quorum' };
    if (k === 'trust') return { p: 4, s: sev, t: t.split(':')[0].replace(' at ', ': ') };
    if (k === 'dispute') return { p: 5, s: 'warn', t: t.replace(/ T\d+ rev \d+/, ' HQ’s assessment').replace('HQ said', 'HQ said') };
    if (k === 'assessment') return { p: 4, s: 'ok', t: (/= (\w+)/.exec(t) ? 'HQ assesses ' + /(CP\d)/.exec(t)[1] + ' as ' + /= (\w+)/.exec(t)[1] : 'HQ published an assessment') };
    if ((k === 'courier' || k === 'delivery') && /HQ/.test(t) && /delivered|reached/.test(t) && !/picked/.test(t) && /K\d/.test(t))
      return { p: 3, s: 'ok', t: (/K\d/.exec(t)[0]) + ' courier delivered reports to HQ' };
    return null;
  }
  function show(c) {
    cur = c; shownAt = performance.now(); txt.textContent = c.t; el.className = 'cap ' + (c.s || 'info'); el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
  }
  NJ.onEvent.push(function (e) {
    var c = derive(e); if (!c) return;
    if (NJ.snap && e.t < NJ.snap.t - 6) return;
    pend.push(c); if (pend.length > 6) pend.sort(function (a, b) { return b.p - a.p; }), pend.length = 4;
  });
  NJ.onSnap.push(function (s) {
    var d = !!s.blackout, st = s.cycle && s.cycle.stage;
    dark = d;
    if (cur.p < 0 && !pend.length && IDLE[st] && IDLE[st] !== lastIdle) { lastIdle = IDLE[st]; txt.textContent = IDLE[st]; el.className = 'cap info'; }
  });
  NJ.onFrame.push(function (ms) {
    var i, best = -1;
    if (!pend.length) {
      if (cur.p >= 0 && ms - shownAt > 14000) { cur = { p: -1 }; lastIdle = ''; if (dark) { txt.textContent = 'No signal: couriers carry reports between clusters'; el.className = 'cap alert'; } }
      return;
    }
    if (ms - shownAt < HOLD && !(pend[0] && pend.some(function (c) { return c.p > cur.p + 2; }))) return;
    for (i = 0; i < pend.length; i++) if (best < 0 || pend[i].p > pend[best].p || (pend[i].p === pend[best].p && i > best)) best = i;
    show(pend[best]); pend.splice(0, pend.length);
  });
  NJ.onReset.push(function () { pend = []; cur = { p: -1 }; lastIdle = ''; txt.textContent = ''; });
})();
