/* Assessments panel (side window tab): value, confidence, grade, ON/OFF badges, tick/cross vs truth. */
(function () {
  'use strict';
  var list = document.getElementById('alist'), count = document.getElementById('acount') || {}, sig = '', known = {};

  function esc(t) { return String(t == null ? '' : t).replace(/[&<>]/g, function (c) { return c === '&' ? '&amp;' : c === '<' ? '&lt;' : '&gt;'; }); }
  function mark(ok) { return ok === true ? '<u class="yes">✔</u>' : ok === false ? '<u class="no">✘</u>' : ''; }
  function badge(label, m) {
    if (!m) return '<span class="bdg none">' + label + ' –</span>';
    return '<span class="bdg ' + (m.correct === true ? 'good' : m.correct === false ? 'bad' : '') + '">' + label + ' <b>' + esc(m.value) + '</b> ' + mark(m.correct) + '</span>';
  }
  var open = {}, cache = [];
  function drawer(a) {
    var ev = a.evidence, i, mean = 0, h = '', e, down, w;
    if (!Array.isArray(ev) || !ev.length) return '<div class="edrawer"><div class="eno">No evidence detail for this assessment.</div></div>';
    ev = ev.slice().sort(function (x, y) { return (y.weight || 0) - (x.weight || 0); });
    for (i = 0; i < ev.length; i++) mean += ev[i].weight || 0; mean /= ev.length;
    h = '<div class="edrawer"><div class="esum">' + ev.length + ' reports fused into <b>' + esc(a.value) + '</b>. Weight = trust squared, capped per cluster and per author.</div>' +
      '<div class="erow ehead"><span>FROM</span><span>SAID</span><span>WEIGHT</span><span>GRADE</span></div>';
    for (i = 0; i < ev.length; i++) {
      e = ev[i]; w = Math.round((e.weight || 0) * 100);
      down = /down-?weight|contradict|reject|low trust|discount/i.test(e.note || '') || ((e.weight || 0) < mean * 0.6) || (e.value !== a.value);
      h += '<div class="erow' + (down ? ' down' : '') + '"><span class="ea">' + esc(e.author) + '</span><span class="ev">' + esc(e.value) + '</span>' +
        '<span class="ew"><i style="width:' + Math.min(100, w * 2) + '%"></i><b>' + w + '%</b></span><span class="eg">' + esc(e.grade) + '</span></div>' +
        '<div class="enote' + (down ? ' down' : '') + '">' + (down ? '\u25BC down-weighted: ' : '') + esc(e.note || (down ? 'low weight' : '')) + '</div>';
    }
    return h + '</div>';
  }
  function card(a, fresh) {
    var conf = a.confidence != null ? Math.round(a.confidence * 100) + '%' : '--';
    var k = a.task_id + ':' + a.rev, isOpen = !!open[k];
    return '<div class="acard' + (fresh ? ' fresh' : '') + (isOpen ? ' open' : '') + '" data-k="' + esc(k) + '">' +
      '<div class="ahead"><span class="cpn">' + esc(a.checkpoint) + '</span><span class="aval">' + esc(a.value) + '</span>' + mark(a.correct) + '</div>' +
      '<div class="ameta"><span>' + esc(a.task_id) + (a.rev > 1 ? ' rev ' + a.rev : '') + '</span><span>conf <b>' + conf + '</b></span><span>grade <b class="grade">' + esc(a.grade) + '</b></span></div>' +
      '<div class="abdg">' + badge('TRUST ON', a.mode_on) + badge('TRUST OFF', a.mode_off) + '</div>' +
      '<div class="eopen">' + (isOpen ? '\u25B2 hide evidence' : '\u25BC show evidence') + '</div>' + (isOpen ? drawer(a) : '') + '</div>';
  }

  NJ.onSnap.push(function (s) {
    var as = s.assessments || [], k = JSON.stringify(as), i, h = '', fresh;
    if (k === sig) return;
    sig = k; count.textContent = as.length ? '(' + as.length + ')' : ''; cache = as;
    for (i = as.length - 1; i >= 0; i--) {
      k = as[i].task_id + ':' + as[i].rev; fresh = !known[k] && NJ.snap0done;
      known[k] = 1; if (fresh) freshSet[k] = true;
      if (fresh && NJ.cpPulse) NJ.cpPulse[as[i].checkpoint] = performance.now();
    }
    NJ.snap0done = true; render();
  });
  var freshSet = {}, qopen = new URLSearchParams(location.search).get('open');
  function render() {
    var i, h = '', k;
    if (qopen) { cache.forEach(function (a) { if (a.task_id === qopen && open[a.task_id + ':' + a.rev] === undefined) open[a.task_id + ':' + a.rev] = true; }); }
    for (i = cache.length - 1; i >= 0; i--) { k = cache[i].task_id + ':' + cache[i].rev; h += card(cache[i], freshSet[k]); freshSet[k] = false; }
    list.innerHTML = h || '<div class="aempty">No assessments yet.<br>An assessment appears once enough reports have been graded.</div>';
  }
  list.addEventListener('click', function (ev) {
    var c = ev.target.closest && ev.target.closest('.acard'); if (!c) return;
    open[c.dataset.k] = !open[c.dataset.k]; var st = list.scrollTop; render(); list.scrollTop = st;
  });
  NJ.onReset.push(function () { known = {}; open = {}; cache = []; sig = ''; NJ.snap0done = false; });
})();
