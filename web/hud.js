/* Intel ribbon (six stage chips with live counts), ejection banner, link-lost overlay. */
(function () {
  'use strict';
  var STAGES = ['direction', 'collection', 'processing', 'analysis', 'dissemination', 'feedback'];
  var rib = document.getElementById('ribbon'), chips = {}, counts = {}, hit = {}, cur = '';

  STAGES.forEach(function (st, i) {
    var c = document.createElement('div');
    c.className = 'rchip'; c.innerHTML = '<span>' + st.toUpperCase() + '</span><b>0</b>';
    rib.appendChild(c); chips[st] = c; counts[st] = -1;
    if (i < STAGES.length - 1) { var a = document.createElement('i'); a.textContent = '›'; rib.appendChild(a); }
  });

  NJ.onEvent.push(function (e) { if (chips[e.stage]) hit[e.stage] = true; });
  var PROBLEM = { direction: 'What do we need to know, and who can observe it?', collection: 'Which sources can we trust to observe?',
    processing: 'Which reports are genuine, and how reliable?', analysis: 'What do conflicting reports add up to?',
    dissemination: 'How does the answer reach everyone, even offline?', feedback: 'Did we get it right? Trust is updated.' };
  var tag = document.getElementById('stagetag'), tagStage = '';
  NJ.onSnap.push(function (s) {
    var st = s.cycle && s.cycle.stage;
    if (st && PROBLEM[st] && st !== tagStage) { tagStage = st; tag.classList.add('on'); tag.firstChild.textContent = st.toUpperCase(); tag.lastChild.textContent = PROBLEM[st]; }
  });
  NJ.onSnap.push(function (s) {
    var cy = s.cycle || {}, cn = cy.counts || {}, k, st = cy.stage;
    for (k in chips) {
      if (cn[k] !== counts[k] && cn[k] != null) { counts[k] = cn[k]; chips[k].lastChild.textContent = cn[k]; }
    }
    if (st !== cur) { cur = st; for (k in chips) chips[k].classList.toggle('cur', k === st); }
  });
  NJ.onFrame.push(function () {
    var k, c;
    for (k in hit) {
      if (!hit[k]) continue;
      hit[k] = false; c = chips[k]; c.classList.remove('hit'); void c.offsetWidth; c.classList.add('hit');
    }
  });

  var ban = document.getElementById('ejbanner'), banT = 0;
  NJ.onEject.push(function (n) {
    ban.innerHTML = n.id + ' EJECTED<small>REVOCATION CO-SIGNED BY LEADERS' + (n.tte != null ? ' \u00B7 TIME TO EJECT ' + n.tte + ' s' : '') + '</small>';
    ban.classList.add('on'); clearTimeout(banT); banT = setTimeout(function () { ban.classList.remove('on'); }, 5000);
  });

  /* tiny legend of link technologies (from links[].tech), encrypted-packet lock */
  var legend = document.getElementById('legend'), legSig = '';
  NJ.onSnap.push(function (s) {
    var seen = {}, h = '', i, l, k, anyEnc = false;
    for (i = 0; i < NJ.links.length; i++) {
      l = NJ.links[i]; if (!l.tech) continue;
      k = l.tech + '|' + (l.kind === 'backbone' ? 'bb' : l.courier ? 'cr' : 'rd');
      if (!seen[k]) { seen[k] = true; h += '<div><i class="' + (l.kind === 'backbone' ? 'bb' : l.courier ? 'cr' : '') + '"></i>' + l.tech.replace(/&/g, '&amp;').replace(/</g, '&lt;') + '</div>'; }
    }
    for (i = 0; i < NJ.packets.length; i++) if (NJ.packets[i].encrypted) { anyEnc = true; break; }
    if (h && (anyEnc || legSig.indexOf('lock') >= 0)) h += '<div><i class="lk">\uD83D\uDD12</i>encrypted bundle</div>';
    if (h !== legSig) { legSig = h; legend.innerHTML = h; }
  });
})();
