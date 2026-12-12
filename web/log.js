/* Activity log panel (SPEC section 19) and the short teletype strip. Fed by NJ.onEvent. */
(function () {
  'use strict';
  var STAGES = ['direction', 'collection', 'processing', 'analysis', 'dissemination', 'feedback'], MAXLN = 500;
  var root = document.getElementById('log'), body = document.getElementById('logbody'), chipsEl = document.getElementById('chips');
  var nodef = document.getElementById('nodef'), stat = document.getElementById('logstat'), tele = document.getElementById('tele');
  var stageOn = {}, nodeRe = null, hover = false, shown = 0, total = 0, chipEls = {}, allChip;

  function esc(t) { return String(t).replace(/[&<>]/g, function (c) { return c === '&' ? '&amp;' : c === '<' ? '&lt;' : '&gt;'; }); }
  function passes(el) {
    var any = false, k;
    for (k in stageOn) if (stageOn[k]) { any = true; break; }
    if (any && !stageOn[el.dataset.stage]) return false;
    return !nodeRe || nodeRe.test(el.dataset.txt);
  }
  function status() {
    stat.textContent = hover ? 'PAUSED (hover)' : (shown === total ? total + ' events' : shown + ' / ' + total);
    stat.className = hover ? 'hold' : '';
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
      el = body.children[i]; el.classList.toggle('hid', !passes(el)); if (passes(el)) shown++;
    }
    for (k in chipEls) { chipEls[k].classList.toggle('on', !!stageOn[k]); if (stageOn[k]) any = true; }
    allChip.classList.toggle('on', !any && !nodeRe);
    nodef.textContent = NJ.sel ? 'NODE ' + NJ.sel + '  [x clear]' : 'click a node to filter';
    nodef.className = NJ.sel ? 'on' : '';
    status(); body.scrollTop = body.scrollHeight;
  }
  function add(e) {
    var el = document.createElement('div'), sev = /^(info|ok|warn|alert)$/.test(e.severity) ? e.severity : 'info', st = e.stage || 'system';
    var why = e.why || e.detail || '';
    if (!chipEls[st]) addChip(st);
    el.className = 'ln ' + sev; el.dataset.stage = st; el.dataset.txt = (e.node || '') + ' ' + e.text;
    el.innerHTML = '<span class="t">T+' + Math.floor(e.t) + '</span><span class="g">' + esc(st.toUpperCase()) + '</span><span class="n">' +
      esc(e.node || '') + '</span><span class="x">' + esc(e.text) + '</span>' + (why ? '<div class="why">why: ' + esc(why) + '</div>' : '');
    total++;
    if (!passes(el)) el.classList.add('hid'); else shown++;
    body.appendChild(el);
    while (body.children.length > MAXLN) { if (!body.firstChild.classList.contains('hid')) shown--; body.removeChild(body.firstChild); total--; }
    if (!hover) body.scrollTop = body.scrollHeight;
    status(); teleAdd(e, sev);
  }

  /* teletype strip: last 4 non-info lines, typed out */
  var queue = [], cur = null, pos = 0, lines = [];
  function teleAdd(e, sev) { if (sev !== 'info') { queue.push({ s: '[T+' + Math.floor(e.t) + '] ' + e.text, sev: sev }); if (queue.length > 6) queue.splice(0, queue.length - 4); } }
  setInterval(function () {
    var i, el;
    if (!cur) {
      if (!queue.length) return;
      cur = queue.shift(); pos = 0; el = document.createElement('div'); el.className = cur.sev; tele.appendChild(el); cur.el = el;
      while (tele.children.length > 3) tele.removeChild(tele.firstChild);
    }
    pos += queue.length > 2 ? 12 : 3; cur.el.textContent = cur.s.slice(0, pos);
    if (pos >= cur.s.length) cur = null;
  }, 28);

  allChip = document.createElement('span'); allChip.className = 'chip on'; allChip.textContent = 'ALL';
  allChip.onclick = function () { stageOn = {}; NJ.setNode(null); refilter(); };
  chipsEl.appendChild(allChip);
  STAGES.forEach(addChip);
  NJ.onEvent.push(add);
  NJ.onSel.push(function (id) { nodeRe = id ? new RegExp('(^|[^A-Za-z0-9])' + id + '([^A-Za-z0-9]|$)') : null; refilter(); });
  NJ.onReset.push(function () { body.textContent = ''; tele.textContent = ''; queue = []; cur = null; total = shown = 0; status(); });
  nodef.onclick = function () { NJ.setNode(null); };
  body.addEventListener('mouseenter', function () { hover = true; status(); });
  body.addEventListener('mouseleave', function () { hover = false; body.scrollTop = body.scrollHeight; status(); });
  window.addEventListener('keydown', function (ev) {
    if ((ev.key === 'l' || ev.key === 'L') && !ev.ctrlKey && !ev.metaKey) { root.classList.add('anim'); root.classList.toggle('big'); body.scrollTop = body.scrollHeight; }
  });
  refilter();
  var qs = new URLSearchParams(location.search);
  if (qs.get('logbig')) root.classList.add('big');
  if (qs.get('node')) NJ.setNode(qs.get('node'));
})();
