/* Assessments panel (side window tab): value, confidence, grade, ON/OFF badges, tick/cross vs truth. */
(function () {
  'use strict';
  var list = document.getElementById('alist'), count = document.getElementById('acount'), sig = '', known = {};

  function esc(t) { return String(t == null ? '' : t).replace(/[&<>]/g, function (c) { return c === '&' ? '&amp;' : c === '<' ? '&lt;' : '&gt;'; }); }
  function mark(ok) { return ok === true ? '<u class="yes">✔</u>' : ok === false ? '<u class="no">✘</u>' : ''; }
  function badge(label, m) {
    if (!m) return '<span class="bdg none">' + label + ' –</span>';
    return '<span class="bdg ' + (m.correct === true ? 'good' : m.correct === false ? 'bad' : '') + '">' + label + ' <b>' + esc(m.value) + '</b> ' + mark(m.correct) + '</span>';
  }
  function card(a, fresh) {
    var conf = a.confidence != null ? Math.round(a.confidence * 100) + '%' : '--';
    return '<div class="acard' + (fresh ? ' fresh' : '') + '">' +
      '<div class="ahead"><span class="cpn">' + esc(a.checkpoint) + '</span><span class="aval">' + esc(a.value) + '</span>' + mark(a.correct) + '</div>' +
      '<div class="ameta"><span>' + esc(a.task_id) + (a.rev > 1 ? ' rev ' + a.rev : '') + '</span><span>conf <b>' + conf + '</b></span><span>grade <b class="grade">' + esc(a.grade) + '</b></span></div>' +
      '<div class="abdg">' + badge('TRUST ON', a.mode_on) + badge('TRUST OFF', a.mode_off) + '</div></div>';
  }

  NJ.onSnap.push(function (s) {
    var as = s.assessments || [], k = JSON.stringify(as), i, h = '', fresh;
    if (k === sig) return;
    sig = k; count.textContent = as.length ? '(' + as.length + ')' : '';
    for (i = as.length - 1; i >= 0; i--) {
      k = as[i].task_id + ':' + as[i].rev; fresh = !known[k] && NJ.snap0done;
      known[k] = 1; h += card(as[i], fresh);
      if (fresh && NJ.cpPulse) NJ.cpPulse[as[i].checkpoint] = performance.now();
    }
    NJ.snap0done = true;
    list.innerHTML = h || '<div class="aempty">No assessments yet.<br>HQ publishes one when it holds 4 reports, or after 120 s.</div>';
  });
  NJ.onReset.push(function () { known = {}; sig = ''; NJ.snap0done = false; });
})();
