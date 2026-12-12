/* THREATS AND DEFENCES tab: each row's status lights from live events and metrics (no schema change). */
(function () {
  'use strict';
  var host = document.getElementById('tab-threats'), BEH = {}, ejected = {}, rows, st = {};
  var DEFS = [
    { id: 'tamper', beh: 'tamperer', name: 'Tampering', attack: 'A forwarding node quietly changes a report on its way.', defence: 'Every hop signs what it sends. A changed report breaks the signature, and the first node that changed it is blamed.' },
    { id: 'liar', beh: 'liar', name: 'Lying source', attack: 'A node reports the most harmful false value.', defence: 'Reports are weighted by earned trust and checked against independent sources. A contradicted source loses trust and is voted out.' },
    { id: 'sleeper', beh: 'sleeper', name: 'Sleeper', attack: 'A node behaves for a long time, then turns.', defence: 'Trust is never permanent. Once its reports are contradicted, its trust falls quickly and it is ejected.' },
    { id: 'forged', name: 'Forged message', attack: 'An outsider forges a message claiming to be HQ.', defence: 'Outsiders cannot sign as HQ, so a forged tasking or assessment fails the signature check and is dropped.' },
    { id: 'hq', name: 'HQ lost', attack: 'HQ goes offline.', defence: 'HQ is optional. After 30 s of silence the lowest-id live leader takes over tasking and assessments.' },
    { id: 'dark', name: 'Blackout', attack: 'The backbone is cut: no internet, no central link.', defence: 'Radio keeps each cluster working, and couriers carry signed bundles between clusters and HQ.' }
  ];
  var html = '<div id="thlist">' + DEFS.map(function (d) {
    return '<div class="throw" data-id="' + d.id + '"><div class="thmark">○</div><div class="thbody"><div class="thname">' + d.name + '<span class="thst">waiting</span></div>' +
      '<div class="thatk">' + d.attack + '</div><div class="thdef"><b>Defence:</b> ' + d.defence + '</div></div></div>';
  }).join('') + '</div>';
  host.innerHTML = html;
  rows = {}; DEFS.forEach(function (d) { rows[d.id] = host.querySelector('[data-id="' + d.id + '"]'); st[d.id] = { lvl: 0, t: null, note: '' }; });

  function set(id, lvl, t, note) {
    var s = st[id]; if (lvl <= s.lvl) return;
    s.lvl = lvl; s.t = t; s.note = note || '';
    var r = rows[id]; r.className = 'throw l' + lvl; r.querySelector('.thmark').textContent = lvl === 2 ? '✔' : '⚠';
    r.querySelector('.thst').textContent = (lvl === 2 ? 'defended' : 'attack seen') + ' · T+' + Math.floor(t) + (note ? ' · ' + note : '');
    r.classList.remove('flash'); void r.offsetWidth; r.classList.add('flash');
  }
  function behOf(id) { return BEH[id]; }

  NJ.onEvent.push(function (e) {
    var b = behOf(e.node), text = e.text || '', t = e.t, d;
    if (e.kind === 'forged') set('forged', 2, t, 'rejected by ' + (e.node || '-'));
    if (e.kind === 'blackout' && !/restor/i.test(text)) set('dark', 1, t);
    if ((e.kind === 'courier' || e.kind === 'delivery') && /HQ/.test(text) && /delivered|reached/.test(text) && NJ.snap && NJ.snap.blackout) set('dark', 2, t, 'courier delivered');
    if (e.kind === 'authority' && /offline|taken|down|silent/i.test(text) && !/takes over/i.test(text)) set('hq', 1, t);
    if (e.kind === 'authority' && /takes over/i.test(text)) set('hq', 2, t, text.split(' ')[0] + ' took over');
    if (e.kind === 'evidence' && /altered/i.test(text)) set('tamper', 1, t, 'caught: ' + e.node);
    if (e.node && (e.kind === 'trust' || e.kind === 'evidence' || e.kind === 'dispute') && (e.severity === 'alert' || e.severity === 'warn')) {
      for (d = 0; d < DEFS.length; d++) if (DEFS[d].beh && DEFS[d].beh === b) set(DEFS[d].id, 1, t, e.node);
    }
    if (e.kind === 'eject' && /EJECTED/.test(text) && e.node) {
      ejected[e.node] = true;
      for (d = 0; d < DEFS.length; d++) if (DEFS[d].beh && DEFS[d].beh === b) set(DEFS[d].id, 2, t, e.node + ' ejected');
    }
  });
  NJ.onSnap.push(function (s) {
    var i, n, a = s.authority || {}, m = (s.metrics && s.metrics.on) || {};
    for (i = 0; i < s.nodes.length; i++) { n = s.nodes[i]; if (n.truth_behaviour && n.truth_behaviour !== 'honest') BEH[n.id] = n.truth_behaviour; }
    if (s.blackout) set('dark', 1, s.t);
    if (a.hq === 'down') { set('hq', 1, s.t); if (a.assessor && a.assessor !== 'HQ') set('hq', 2, s.t, a.assessor + ' took over'); }
    if (typeof m.forged_rejected === 'number' && m.forged_rejected > 0) set('forged', 2, s.t);
  });
  NJ.onReset.push(function () {
    BEH = {}; ejected = {};
    DEFS.forEach(function (d) { var r = rows[d.id]; st[d.id] = { lvl: 0, t: null, note: '' }; r.className = 'throw'; r.querySelector('.thmark').textContent = '○'; r.querySelector('.thst').textContent = 'waiting'; });
  });
})();
