/* NIGHTJAR mock feed: scripted fake snapshots following SPEC section 9.
   Every snapshot is a pure function of sim time t, so ?mockt=214 can seek. */
(function () {
  'use strict';
  var R = 170, END = 540;
  var POS = { HQ: [500, 350], A1: [190, 140], A2: [100, 205], A3: [262, 222], A4: [112, 82],
    B1: [810, 140], B2: [720, 200], B3: [880, 220], B4: [905, 95],
    C1: [500, 590], C2: [400, 632], C3: [600, 636], C4: [500, 668] };
  var IDS = Object.keys(POS).concat(['K1', 'K2']);
  var CPS = [{ id: 'CP1', x: 325, y: 195 }, { id: 'CP2', x: 470, y: 105 }, { id: 'CP3', x: 640, y: 210 },
    { id: 'CP4', x: 335, y: 470 }, { id: 'CP5', x: 690, y: 470 }, { id: 'CP6', x: 500, y: 495 }];
  var BASE_TRUTH = ['CLEAR', 'PATROL', 'CLEAR', 'CLEAR', 'PATROL', 'CLEAR'];
  var TASK_CP = [1, 2, 5, 4, 6, 3, 1, 3, 2, 4, 5, 6];
  var REPORTERS = { 1: ['A1', 'A2', 'A3'], 2: ['A1', 'B2', 'B4'], 3: ['B1', 'B2', 'B3', 'B4'],
    4: ['A3', 'C1', 'C2'], 5: ['B3', 'C1', 'C3'], 6: ['C1', 'C3', 'C4'] };
  var OFF_WRONG = [4, 5, 6, 7, 9, 10, 11], ON_WRONG = [4];
  var GRADES = ['B2', 'B1', 'A1', 'C3', 'B2', 'A1', 'A1', 'B1', 'A1', 'A1', 'A2', 'A1'];
  var LEADER = { A: 'A1', B: 'B1', C: 'C1' };
  var DEF = { A3: { kind: 'tamperer', start: 100, ej: 150 }, B2: { kind: 'liar', start: 150, ej: 188 },
    C3: { kind: 'sleeper', start: 330, ej: 405 } };
  var DEFSP = [{ t: 265, from: 'HQ', to: 'B1', kind: 'ASSESSMENT' }, { t: 395, from: 'HQ', to: 'C1', kind: 'TASKING' }];
  var S;

  function reset() {
    S = { t: 0, speed: 3, paused: false, view: 'on', autoplay: true, manual: null, extra: [],
      script: JSON.parse(JSON.stringify(DEF)), sent: {}, hqDown: null, offline: {}, spoofs: JSON.parse(JSON.stringify(DEFSP)) };
  }
  reset();

  function h(n) { n = Math.imul(n ^ (n >>> 15), 2246822519); n = Math.imul(n ^ (n >>> 13), 3266489917);
    return ((n ^ (n >>> 16)) >>> 0) / 4294967296; }
  function hex(n) { return (Math.floor(h(n) * 65535) + 4096).toString(16); }
  function blackout(t) { return S.manual !== null ? S.manual : (S.autoplay && t >= 200 && t < 320); }
  function truth(i, t) { return (i === 2 && t >= 200 && t < 320) ? 'CONVOY' : BASE_TRUTH[i]; }

  /* couriers walk A1 -> HQ -> B1 -> HQ -> C1 -> HQ at 20 u/s with 5 s pauses */
  function tour(order, off) {
    var segs = [], per = 0, n = order.length;
    for (var i = 0; i < n; i++) {
      var a = POS[order[i]], b = POS[order[(i + 1) % n]], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      segs.push({ a: a, b: b, dur: len / 20 }); per += 5 + len / 20;
    }
    return { segs: segs, per: per, off: off };
  }
  var TOURS = { K1: tour(['A1', 'HQ', 'B1', 'HQ', 'C1', 'HQ'], 0) };
  TOURS.K2 = tour(['HQ', 'C1', 'HQ', 'B1', 'HQ', 'A1'], TOURS.K1.per * 0.37);
  function courierAt(id, t) {
    var T = TOURS[id], u = (((t + T.off) % T.per) + T.per) % T.per;
    for (var i = 0; i < T.segs.length; i++) {
      var s = T.segs[i];
      if (u < 5) return s.a;
      u -= 5;
      if (u < s.dur) { var f = u / s.dur; return [s.a[0] + (s.b[0] - s.a[0]) * f, s.a[1] + (s.b[1] - s.a[1]) * f]; }
      u -= s.dur;
    }
    return T.segs[0].a;
  }
  function posAt(id, t) { return POS[id] || courierAt(id, t); }

  function trustOf(id, t, k) {
    var base = 0.86 + 0.06 * Math.sin(t / 17 + k * 1.7), sc = S.script[id];
    if (!sc || t < sc.start) return base;
    if (t >= sc.ej) return 0.1 + 0.02 * Math.sin(t / 5);
    var f = (t - sc.start) / (sc.ej - sc.start);
    return base + (0.12 - base) * f * (2 - f);
  }
  function ejectedAt(id, t) { var sc = S.script[id]; return !!sc && S.view === 'on' && t >= sc.ej; }

  function radioAt(s) {
    var out = [];
    for (var i = 0; i < IDS.length; i++) for (var j = i + 1; j < IDS.length; j++) {
      var a = posAt(IDS[i], s), b = posAt(IDS[j], s);
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) <= R) out.push([IDS[i], IDS[j]]);
    }
    return out;
  }

  function wave(id, ej, bo) {
    var L = LEADER[id.charAt(0)], out = [], k = 0, cl = id.charAt(0), others = ['A1', 'B1', 'C1'];
    IDS.forEach(function (m) {
      if (m.charAt(0) === cl && m !== id && m !== L) out.push(['r' + id + (k++), L, m, ej, ej + 2]);
    });
    out.push(['r' + id + 'h', L, 'HQ', ej, ej + 2]);
    others.forEach(function (o) {
      if (o === L) return;
      out.push(['r' + id + o, 'HQ', o, ej + 2, ej + 4]);
      IDS.forEach(function (m) { if (m.charAt(0) === o.charAt(0) && m !== o) out.push(['r' + id + o + m, o, m, ej + 4, ej + 6]); });
    });
    return out;
  }

  function packetsAt(t) {
    var out = [], s0 = Math.floor(t), s, k;
    for (s = Math.max(0, s0 - 2); s <= s0; s++) {
      var pairs = radioAt(s), dark = blackout(s);
      var cand = pairs.slice();
      if (!dark) cand.push(['HQ', 'A1'], ['HQ', 'B1'], ['HQ', 'C1']);
      for (k = 0; k < 4; k++) {
        var p = cand[Math.floor(h(s * 13 + k + 1) * cand.length)];
        if (!p || (ejectedAt(p[0], s) || ejectedAt(p[1], s)) || S.offline[p[0]] || S.offline[p[1]] || (hqGone(s) && (p[0] === 'HQ' || p[1] === 'HQ'))) continue;
        var rev = h(s * 17 + k) < 0.5, r2 = h(s * 29 + k);
        out.push({ id: 'p' + s + '_' + k, from: rev ? p[1] : p[0], to: rev ? p[0] : p[1],
          type: r2 < 0.6 ? 'REPORT' : r2 < 0.75 ? 'TASKING' : r2 < 0.9 ? 'ASSESSMENT' : 'REPORT',
          sent: s, arrive: s + 2, tampered: false, encrypted: !(r2 >= 0.6 && r2 < 0.75) });
      }
      var a3 = S.script.A3;
      if (a3 && a3.kind === 'tamperer' && s >= a3.start && s < a3.ej && s % 3 === 0 && S.view === 'on')
        out.push({ id: 'x' + s, from: 'A3', to: s % 6 ? 'A1' : 'A2', type: 'REPORT', sent: s, arrive: s + 2, tampered: true });
    }
    S.spoofs.forEach(function (sp) {
      if (t >= sp.t && t < sp.t + 3) out.push({ id: 'f' + sp.t, from: sp.from, to: sp.to, type: sp.kind || 'REPORT', sent: sp.t, arrive: sp.t + 3, tampered: false, forged: true, encrypted: false });
    });
    if (S.view === 'on') Object.keys(S.script).forEach(function (id) {
      var sc = S.script[id];
      if (t < sc.ej || t > sc.ej + 6) return;
      wave(id, sc.ej).forEach(function (w) {
        if (t >= w[3] && t < w[4]) out.push({ id: w[0], from: w[1], to: w[2], type: 'REVOCATION', sent: w[3], arrive: w[4], tampered: false });
      });
    });
    return out;
  }

  var EV = (function () {
    var ev = [];
    function E(t, stage, text, node, sev, kind, auto, why) {
      var e = { t: t, kind: kind || 'info', stage: stage, text: text, node: node || '', severity: sev || 'info', auto: !!auto };
      if (why) e.why = why;
      ev.push(e);
    }
    for (var k = 1; k <= 12; k++) {
      var t0 = 5 + 45 * (k - 1), cp = TASK_CP[k - 1], rs = REPORTERS[cp];
      E(t0, 'direction', 'HQ tasked CP' + cp + ' (T' + k + '), signed TASKING flooded', 'HQ');
      rs.forEach(function (r, j) {
        E(t0 + 8 + j * 5, 'collection', r + ' filed REPORT r_' + hex(k * 31 + j) + ' on CP' + cp, r);
      });
      E(t0 + 34, 'processing', 'HQ verified ' + rs.length + ' signatures, graded reports for T' + k, 'HQ');
      E(t0 + 40, 'analysis', 'HQ published ASSESSMENT T' + k + ' on CP' + cp + ' grade ' + GRADES[k - 1], 'HQ', 'ok', 'info', false,
        rs.length + ' reports from ' + Math.min(3, rs.length) + ' clusters; weights = trust^2, cluster cap 1.0, no report above 40% of total');
      E(t0 + 42, 'dissemination', 'ASSESSMENT T' + k + ' flooded to 14 nodes', 'HQ');
      E(t0 + 46, 'feedback', 'Nodes re-verified T' + k + ' and updated trust tables', '');
    }
    E(100, '', 'A3 (tamperer) starts altering reports it forwards and dropping some', 'A3', 'warn', 'turn', true, 'scripted scenario; hidden from the normal view');
    E(150, '', 'B2 (liar) starts reporting the most harmful false value', 'B2', 'warn', 'turn', true, 'scripted scenario; hidden from the normal view');
    E(330, '', 'C3 (sleeper) wakes up and starts lying', 'C3', 'warn', 'turn', true, 'scripted scenario; hidden from the normal view');
    E(112, 'processing', 'A4 rejected r_2f by C3: A3 altered it in transit', 'A3', 'alert', 'evidence', true, 'author signature failed; A3 is the first forwarder to declare the altered body hash (hop 2 of 2); trust penalty 8 applied');
    E(126, 'feedback', 'A1 now trusts A3 at 0.52 (was 0.79): altered a bundle in transit', 'A3', 'alert', 'trust', true);
    E(138, 'feedback', 'A3 dropped 2 reports: no ACK, A1 blames custodian A3', 'A3', 'warn', 'evidence', true);
    E(146, 'feedback', 'A1 proposes ejecting A3 (trust 0.28, evidence 10)', 'A3', 'alert', 'eject', true);
    E(150, 'feedback', 'A3 EJECTED: revocation signed by A1 and B1, now spreading to all nodes', 'A3', 'alert', 'eject', true);
    E(163, 'feedback', 'HQ now trusts B2 at 0.33 (was 0.47): CP4 report said CLEAR, quorum verdict CONVOY', 'B2', 'alert', 'trust', true,
      'B2 said CLEAR, 3 trusted sources from 2 clusters said CONVOY: lie penalty +6 on B2');
    E(175, 'feedback', 'B1 proposes ejecting B2 (trust 0.33, evidence 11)', 'B2', 'alert', 'eject', true);
    E(188, 'feedback', 'B2 EJECTED: revocation signed by B1 and A1, now spreading to all nodes', 'B2', 'alert', 'eject', true);
    E(200, 'dissemination', 'BLACKOUT: backbone down, clusters isolated, couriers carry bundles', 'HQ', 'alert', 'blackout', true);
    E(212, 'dissemination', 'K1 picked up 3 bundles at A1', 'K1', 'info', 'info', true);
    E(246, 'dissemination', 'K1 delivered 3 reports to HQ by courier', 'K1', 'ok', 'info', true);
    E(268, 'processing', 'Forged ASSESSMENT claiming to be from HQ rejected by B1: signature does not match', 'B1', 'alert', 'forged', true,
      'The author signature was not made with HQ\u2019s key, so the message was dropped at the first hop');
    E(398, 'processing', 'Forged TASKING claiming to be from HQ rejected by C1: signature does not match', 'C1', 'alert', 'forged', true,
      'The author signature was not made with HQ\u2019s key, so the message was dropped at the first hop');
    E(320, 'dissemination', 'Backbone restored, links re-synced', 'HQ', 'ok', 'blackout', true);
    E(350, 'feedback', 'HQ now trusts C3 at 0.40 (was 0.77): CP6 report said CLEAR, quorum verdict CONVOY', 'C3', 'warn', 'trust', true);
    E(372, 'feedback', 'C1 now trusts C3 at 0.27 (was 0.40): CP6 report said CLEAR, quorum verdict CONVOY', 'C3', 'alert', 'trust', true);
    E(405, 'feedback', 'C3 EJECTED: revocation signed by C1 and A1, now spreading to all nodes', 'C3', 'alert', 'eject', true);
    var KIND = ['collection', 'dissemination', 'processing', 'feedback'], cells = IDS.filter(function (x) { return x !== 'HQ' && x.charAt(0) !== 'K'; });
    for (var f = 3, j = 0; f < END; f += 1 + h(j * 7 + 1), j++) {
      var a = cells[Math.floor(h(j * 3 + 2) * cells.length)], b = cells[Math.floor(h(j * 5 + 4) * cells.length)], q = Math.floor(h(j + 11) * 4), rid = 'r_' + hex(j);
      var tt = Math.floor(f), cpn = 1 + Math.floor(h(j + 17) * 6);
      if (q === 0) E(tt, 'collection', a + ' created REPORT ' + rid + ' on CP' + cpn + ': ' + BASE_TRUTH[cpn - 1], a);
      else if (q === 1) E(tt, 'dissemination', (h(j) < 0.5 ? 'K1' : 'K2') + ' handed 2 bundles to ' + a + ' at pickup', a);
      else if (q === 2) E(tt, 'processing', 'HQ processed report ' + rid + ' from ' + a + ' for T' + (1 + Math.floor(tt / 45)) + ' (CP' + cpn + '): ' + BASE_TRUTH[cpn - 1] + ', source reliability B', 'HQ', 'ok', 'processing');
      else E(tt, 'feedback', b + ' raised trust in ' + a + ' to 0.' + (80 + Math.floor(h(j) * 15)), b, 'info', 'info', false,
        'report ' + rid + ' corroborated by 2 independent trusted sources: a +1');
    }
    ev.sort(function (a, b) { return a.t - b.t; });
    ev.forEach(function (e, i) { e.seq = i + 1; });
    return ev;
  })();

  function hqGone(t) { return S.hqDown !== null && t >= S.hqDown; }
  function evidence(k, t0, cpi, verdict, on) {
    var rs = REPORTERS[TASK_CP[k - 1]], tr = truth(cpi, t0), out = [], cl = {}, tot = 0, cnt = {};
    rs.forEach(function (r) {
      var sc = S.script[r], lie = sc && t0 + 10 >= sc.start && t0 + 10 < sc.ej && sc.kind !== 'tamperer', T = on ? trustOf(r, t0 + 10, IDS.indexOf(r)) : 1;
      var v = lie ? (tr === 'CLEAR' ? 'CONVOY' : 'CLEAR') : tr;
      out.push({ a: r, v: v, T: T, w: T * T }); cl[r.charAt(0)] = (cl[r.charAt(0)] || 0) + T * T; cnt[v] = (cnt[v] || 0) + 1;
    });
    out.forEach(function (o) { var c = cl[o.a.charAt(0)]; if (on && c > 1) o.w /= c; tot += o.w; });
    return out.map(function (o) {
      var share = Math.min(0.4, o.w / tot), L = o.T >= 0.85 ? 'A' : o.T >= 0.7 ? 'B' : o.T >= 0.5 ? 'C' : o.T >= 0.35 ? 'D' : o.T >= 0.2 ? 'E' : 'F';
      var note = !on ? 'counted equally (trust OFF)' : o.v !== verdict ? 'contradicted by the quorum: down-weighted, trust ' + o.T.toFixed(2)
        : o.T < 0.35 ? 'trust only ' + o.T.toFixed(2) + ', being ejected' : share >= 0.4 ? 'share capped at 40% of total weight' : 'corroborated by ' + (cnt[o.v] - 1) + ' other source(s)';
      return { author: o.a, value: o.v, weight: Math.round(share * 100) / 100, grade: L + (o.v !== verdict ? 5 : cnt[o.v] >= 3 ? 1 : cnt[o.v] === 2 ? 2 : 3), note: note };
    });
  }
  function assessments(t) {
    var out = [];
    for (var k = 1; k <= 12; k++) {
      var t0 = 5 + 45 * (k - 1), ta = t0 + 40;
      if (ta > t) break;
      var cpi = TASK_CP[k - 1] - 1, tr = truth(cpi, t0), wrong = tr === 'CLEAR' ? 'CONVOY' : 'CLEAR';
      var onOk = !(S.autoplay && ON_WRONG.indexOf(k) >= 0), offOk = !(S.autoplay && OFF_WRONG.indexOf(k) >= 0);
      var onV = onOk ? tr : wrong, offV = offOk ? tr : wrong, on = S.view === 'on';
      out.push({ task_id: 'T' + k, checkpoint: 'CP' + (cpi + 1), value: on ? onV : offV,
        confidence: on ? (onOk ? 0.8 + 0.15 * h(k) : 0.58) : 0.7 + 0.2 * h(k + 9), grade: GRADES[k - 1],
        correct: on ? onOk : offOk, rev: k === 4 ? 2 : 1,
        mode_on: { value: onV, correct: onOk }, mode_off: { value: offV, correct: offOk },
        evidence: evidence(k, t0, cpi, on ? onV : offV, on) });
    }
    return out;
  }

  function acc(all, key) {
    var n = all.length, c = 0, i, r = 0, rn = Math.min(4, n);
    for (i = 0; i < n; i++) if (all[i][key].correct) c++;
    for (i = n - rn; i < n; i++) if (all[i][key].correct) r++;
    return { total: n ? c / n : 1, rolling: rn ? r / rn : 1 };
  }

  function snapshot(t) {
    var dark = blackout(t), on = S.view === 'on', k, nodes = [], all = assessments(t);
    for (k = 0; k < IDS.length; k++) {
      var id = IDS[k], p = posAt(id, t), sc = S.script[id], cour = id.charAt(0) === 'K';
      var tr = on ? trustOf(id, t, k) : 0.9, tc = on ? trustOf(id, t - 3, k) : 0.9, ej = ejectedAt(id, t);
      nodes.push({ id: id, x: p[0], y: p[1], role: id === 'HQ' ? 'hq' : cour ? 'courier' : 'cell',
        cluster: cour || id === 'HQ' ? '' : id.charAt(0), leader: id.charAt(1) === '1' && !cour,
        state: ej ? 'ejected' : tc >= 0.6 ? 'ok' : tc >= 0.35 ? 'doubt' : 'hostile',
        truth_behaviour: sc && t >= sc.start ? (sc.kind === 'sleeper' ? 'sleeper' : sc.kind) : 'honest',
        trust_hq: Math.min(1, tr + 0.03), trust_consensus: tc, ejected: ej, online: !S.offline[id] && !(id === 'HQ' && hqGone(t)),
        store: Math.floor((cour ? 8 : 4) + (cour ? 3 : 2.5) * (1 + Math.sin(t / 9 + k))) });
    }
    var links = radioAt(t).map(function (p) {
      var cour = p[0].charAt(0) === 'K' || p[1].charAt(0) === 'K';
      return { a: p[0], b: p[1], kind: 'radio', tech: cour ? 'Courier, store-and-forward' : 'LoRa 868 MHz mesh', active: !ejectedAt(p[0], t) && !ejectedAt(p[1], t) && !S.offline[p[0]] && !S.offline[p[1]] };
    });
    ['A1', 'B1', 'C1'].forEach(function (l) { links.push({ a: 'HQ', b: l, kind: 'backbone', tech: 'Fibre backbone', active: !dark && !hqGone(t) }); });
    var evs = EV.filter(function (e) { return e.t <= t && (!e.auto || (S.autoplay && on)); })
      .concat(S.extra.filter(function (e) { return e.t <= t; })).sort(function (a, b) { return a.t - b.t || a.seq - b.seq; });
    var counts = { direction: 0, collection: 0, processing: 0, analysis: 0, dissemination: 0, feedback: 0 };
    evs.forEach(function (e) { if (counts[e.stage] !== undefined) counts[e.stage]++; });
    var aOn = acc(all, 'mode_on'), aOff = acc(all, 'mode_off'), ej = [], tte = {};
    Object.keys(S.script).forEach(function (id) {
      if (t >= S.script[id].ej) { ej.push(id); tte[id] = S.script[id].ej - S.script[id].start; }
    });
    var dl = dark ? 0.22 : 0, extra = { graded: 0, processed: 0, flagged: 0, post: null }, post = [];
    all.forEach(function (a) { extra.graded += a.evidence.length; if (S.hqDown !== null && 5 + 45 * (parseInt(a.task_id.slice(1), 10) - 1) + 40 > S.hqDown) post.push(a.mode_on.correct ? 1 : 0); });
    evs.forEach(function (e) { if (e.stage === 'processing') extra.processed++; if (e.severity === 'alert' || e.severity === 'warn') extra.flagged++; });
    extra.processed += extra.graded; if (post.length) extra.post = post.reduce(function (x, y) { return x + y; }, 0) / post.length;
    return { v: 1, t: Math.round(t * 100) / 100, speed: S.speed, blackout: dark, mode: 'pair',
      world: { w: 1000, h: 700, checkpoints: CPS.map(function (c, i) { return { id: c.id, x: c.x, y: c.y, truth: truth(i, t) }; }) },
      nodes: nodes, links: links, packets: packetsAt(t), events: evs,
      cycle: { stage: evs.length ? evs[evs.length - 1].stage : 'direction', counts: counts },
      assessments: all.slice(-8),
      authority: { hq: hqGone(t) ? 'down' : 'up', assessor: hqGone(t) && t >= S.hqDown + 30 ? 'A1' : 'HQ' },
      metrics: {
        on: { forged_rejected: S.spoofs.filter(function (sp) { return t >= sp.t + 3; }).length, graded: extra.graded, audit: evs.length,
          overload: { processed: extra.processed, flagged: extra.flagged }, accuracy_post_hq_loss: extra.post,
          accuracy_rolling: aOn.rolling, accuracy_total: aOn.total, delivery_ratio: 0.84 - dl + 0.03 * Math.sin(t / 23),
          median_delay_s: dark ? 62 : 24, ejected: ej, time_to_eject: tte },
        off: { accuracy_rolling: aOff.rolling, accuracy_total: aOff.total, delivery_ratio: 0.83 - dl + 0.03 * Math.sin(t / 19),
          median_delay_s: dark ? 66 : 25, ejected: [], time_to_eject: {} } } };
  }

  function note(text, node, sev, kind, stage) {
    S.extra.push({ seq: 100000 + S.extra.length, t: S.t, kind: kind || 'info', stage: stage || 'dissemination', text: text, node: node || '', severity: sev || 'info' });
  }
  function cmd(c) {
    if (c.cmd === 'go_dark') { S.manual = true; note('BLACKOUT: backbone down, clusters isolated', 'HQ', 'alert', 'blackout'); }
    else if (c.cmd === 'restore') { S.manual = false; note('Backbone restored, links re-synced', 'HQ', 'ok', 'blackout'); }
    else if (c.cmd === 'speed') S.speed = c.value > 0 ? c.value : S.speed;
    else if (c.cmd === 'view') S.view = c.value;
    else if (c.cmd === 'pause') S.paused = c.value === undefined ? !S.paused : !!c.value;
    else if (c.cmd === 'autoplay') { S.autoplay = !!c.value; S.script = c.value ? JSON.parse(JSON.stringify(DEF)) : {}; S.spoofs = c.value ? JSON.parse(JSON.stringify(DEFSP)) : []; }
    else if (c.cmd === 'reset') reset();
    else if (c.cmd === 'kill_hq') {
      if (S.hqDown === null) {
        S.hqDown = S.t; note('HQ taken offline: no central tasking or assessment', 'HQ', 'alert', 'authority', 'direction');
        S.extra.push({ seq: 100000 + S.extra.length, t: S.t + 30, kind: 'authority', stage: 'direction', node: 'A1', severity: 'ok',
          text: 'HQ silent for 30 s: A1 (lowest-id live leader) takes over tasking and assessments', why: 'Every node fuses locally; the assessor role passes to the lowest-id live leader' });
      }
    } else if (c.cmd === 'spoof') {
      var kind = c.kind === 'TASKING' ? 'TASKING' : 'ASSESSMENT', to = ['A1', 'B1', 'C1'][S.spoofs.length % 3];
      S.spoofs.push({ t: S.t, from: 'HQ', to: to, kind: kind });
      S.extra.push({ seq: 100000 + S.extra.length, t: S.t + 3, kind: 'forged', stage: 'processing', node: to, severity: 'alert',
        text: 'Forged ' + kind + ' claiming to be from HQ rejected by ' + to + ': signature does not match', why: 'The author signature was not made with HQ\u2019s key' });
    } else if ((c.cmd === 'offline' || c.cmd === 'node_offline') && POS[c.node]) {
      if (c.value === false) delete S.offline[c.node]; else S.offline[c.node] = true;
      note(c.node + (c.value === false ? ' is back online' : ' went offline'), c.node, c.value === false ? 'ok' : 'warn', 'node');
    }
    else if (c.cmd === 'turn' && POS[c.node]) {
      if (c.behaviour === 'honest') delete S.script[c.node];
      else S.script[c.node] = { kind: c.behaviour, start: S.t, ej: S.t + (c.behaviour === 'tamperer' ? 50 : c.behaviour === 'liar' ? 38 : 75) };
      note('Operator turned ' + c.node + ': now behaving as ' + c.behaviour, c.node, 'warn', 'turn');
    }
  }

  function deliver(s) {
    var out = [];
    for (var i = 0; i < s.events.length && out.length < 60; i++)
      if (!S.sent[s.events[i].seq]) { S.sent[s.events[i].seq] = 1; out.push(s.events[i]); }
    s.events = out; return s;
  }

  window.NJMock = {
    cmd: cmd, snapshot: snapshot, end: END,
    seek: function (t) { S.t = t; EV.forEach(function (e) { if (e.t < t - 40) S.sent[e.seq] = 1; }); },
    pause: function (p) { S.paused = p; },
    start: function (cb) {
      cb(deliver(snapshot(S.t)));
      return setInterval(function () {
        if (!S.paused) S.t = Math.min(END, S.t + 0.05 * S.speed);
        cb(deliver(snapshot(S.t)));
      }, 50);
    }
  };
})();
