/* Activity log side window (SPEC section 19 + layout amendment). Fed by NJ.onEvent. */
(function () {
  'use strict';
  var STAGES = ['direction', 'collection', 'processing', 'analysis', 'dissemination', 'feedback'], MAXLN = 500;
  var app = document.getElementById('app'), body = document.getElementById('logbody'), chipsEl = document.getElementById('chips');
  var nodef = document.getElementById('nodef'), stat = document.getElementById('logstat'), jump = document.getElementById('jump');
  var simple = true, modeBtn = document.getElementById('modebtn'), side = document.getElementById('side');
  var stageOn = {}, nodeRe = null, hover = false, stuck = true, pending = 0, shown = 0, total = 0, chipEls = {}, allChip;

  function esc(t) { return String(t).replace(/[&<>]/g, function (c) { return c === '&' ? '&amp;' : c === '<' ? '&lt;' : '&gt;'; }); }
  function imp(e) {
    var k = e.kind, tx = e.text || '';
    if (e.severity === 'alert') return true;
    if (e.severity === 'ok' && !/^(processing|report|tasking|ack)$/.test(k)) return true;
    if (/^(assessment|eject|blackout|turn|dispute|forged|authority|node)$/.test(k) || e.stage === 'analysis') return true;
    return (k === 'courier' || k === 'delivery') && /(delivered|reached)[^.]* (to|reached) HQ\b|reached HQ\b|to HQ\b/.test(tx) && !/picked up/.test(tx);
  }
  function plain(t) {
    return String(t).replace(/\s*\((report )?[rat]_[0-9a-f]{4,6}\)/g, '').replace(/\b[rat]_[0-9a-f]{4,6}\b\s*/g, '').replace(/\s{2,}/g, ' ').replace(/\s+([,.])/g, '$1');
  }
  function passes(el) {
    if (simple && el.dataset.imp !== '1') return false;
    if (el.dataset.god === '1' && !NJ.god) return false;
    var any = false, k;
    for (k in stageOn) if (stageOn[k]) { any = true; break; }
    if (any && !stageOn[el.dataset.stage]) return false;
    return !nodeRe || nodeRe.test(el.dataset.txt);
  }
  function dist() { return body.scrollHeight - body.scrollTop - body.clientHeight; }
  function toBottom() { body.scrollTop = body.scrollHeight; stuck = true; pending = 0; sync(); }
  function sync() {
    stat.textContent = hover ? 'PAUSED' : shown + ' / ' + total;
    stat.className = hover ? 'hold' : '';
    var away = dist() > 40;
    jump.classList.toggle('show', away);
    jump.textContent = '▼ ' + (pending ? pending + ' new, ' : '') + 'jump to latest';
  }
  function addChip(name) {
    var c = document.createElement('span');
    c.className = 'chip'; c.textContent = name.toUpperCase();
    c.onclick = function () { stageOn[name] = !stageOn[name]; refilter(); };
    chipsEl.appendChild(c); chipEls[name] = c;
  }
  function refilter() {
    var i, el, any = false, k;
    shown = 0;
    for (i = 0; i < body.children.length; i++) {
      el = body.children[i]; var ok = passes(el); el.classList.toggle('hid', !ok); if (ok) shown++;
    }
    for (k in chipEls) { chipEls[k].classList.toggle('on', !!stageOn[k]); if (stageOn[k]) any = true; }
    allChip.classList.toggle('on', !any && !nodeRe);
    nodef.textContent = NJ.sel ? 'NODE ' + NJ.sel + '  [click to clear]' : 'click a node on the map to filter';
    nodef.className = NJ.sel ? 'on' : '';
    toBottom();
  }
  function add(e) {
    var el = document.createElement('div'), sev = /^(info|ok|warn|alert)$/.test(e.severity) ? e.severity : 'info', st = e.stage || 'system';
    var why = e.why || e.detail || '';
    if (!chipEls[st]) addChip(st);
    el.className = 'ln ' + sev; el.dataset.stage = st; el.dataset.imp = imp(e) ? '1' : '0'; el.dataset.god = (e.kind === 'turn' || /hidden from the normal view/.test(why)) ? '1' : '0'; el.dataset.full = e.text; el.dataset.plain = plain(e.text); el.dataset.txt = (e.node || '') + ' ' + e.text;
    el.innerHTML = '<div class="m"><span>T+' + Math.floor(e.t) + '</span><span>' + esc((e.stage ? st : (e.kind || st)).toUpperCase()) + '</span><span class="n">' +
      esc(e.node || '') + '</span></div><div class="x">' + esc(simple ? plain(e.text) : e.text) + '</div>' + (why ? '<div class="why">why: ' + esc(why) + '</div>' : '');
    if (NJ.audit.length < 20000) NJ.audit.push(e);
    total++;
    var ok = passes(el);
    if (!ok) el.classList.add('hid'); else { shown++; if (!(stuck && !hover)) pending++; }
    body.appendChild(el);
    while (body.children.length > MAXLN) { if (!body.firstChild.classList.contains('hid')) shown--; body.removeChild(body.firstChild); total--; }
    if (stuck && !hover) body.scrollTop = body.scrollHeight;
    sync();
  }

  allChip = document.createElement('span'); allChip.className = 'chip on'; allChip.textContent = 'ALL';
  allChip.onclick = function () { stageOn = {}; NJ.setNode(null); refilter(); };
  chipsEl.appendChild(allChip);
  STAGES.forEach(addChip);
  NJ.onEvent.push(add);
  NJ.onSel.push(function (id) { nodeRe = id ? new RegExp('(^|[^A-Za-z0-9])' + id + '([^A-Za-z0-9]|$)') : null; refilter(); });
  NJ.audit = [];
  NJ.onReset.push(function () { NJ.audit = []; body.textContent = ''; total = shown = pending = 0; toBottom(); });
  nodef.onclick = function () { NJ.setNode(null); };
  function setMode(v) {
    var i, el;
    simple = v; side.classList.toggle('simple', v); modeBtn.classList.toggle('on', v); modeBtn.textContent = v ? 'IMPORTANT ONLY' : 'SHOWING ALL';
    for (i = 0; i < body.children.length; i++) { el = body.children[i]; el.querySelector('.x').textContent = v ? el.dataset.plain : el.dataset.full; }
    refilter();
  }
  modeBtn.onclick = function () { setMode(!simple); };
  document.getElementById('dlbtn').onclick = function () {
    var m = NJ.snap && NJ.snap.metrics ? NJ.snap.metrics.on : null, t = NJ.snap ? NJ.snap.t : 0;
    var blob = new Blob([JSON.stringify({ app: 'NIGHTJAR audit trail', exported_at_sim_t: t, events: NJ.audit, metrics_trust_on: m }, null, 2)], { type: 'application/json' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'nightjar-audit-T' + Math.floor(t) + '.json';
    document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
    NJ.toast && NJ.toast('saved ' + NJ.audit.length + ' audit entries');
  };
  NJ.onGod.push(function () { refilter(); });
  side.classList.add('simple');
  jump.onclick = toBottom;
  body.addEventListener('scroll', function () { stuck = dist() < 40; if (stuck) pending = 0; sync(); });
  body.addEventListener('mouseenter', function () { hover = true; sync(); });
  body.addEventListener('mouseleave', function () { hover = false; if (stuck) toBottom(); else sync(); });
  function toggle() { app.classList.toggle('collapsed'); }
  document.getElementById('hide').onclick = toggle;
  document.getElementById('reopen').onclick = toggle;
  window.addEventListener('keydown', function (ev) { if ((ev.key === 'l' || ev.key === 'L') && !ev.ctrlKey && !ev.metaKey) toggle(); });
  var qs = new URLSearchParams(location.search);
  if (qs.get('log') === '0') app.classList.add('collapsed');
  if (qs.get('node')) NJ.setNode(qs.get('node'));
  refilter();
})();
