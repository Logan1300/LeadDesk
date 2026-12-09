/* LeadDesk front-end — plain JavaScript, no external libraries, works offline. */
'use strict';
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => (s ?? '').toString().replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const S = { meta: null, lq: { sort: 'score', dir: 'desc', page: 1, per_page: 50, dnc: '0' }, sel: new Set(), timers: [], jobSel: null };
const fmtN = n => (n ?? 0).toLocaleString('en-IN');
const fmtRs = n => '₹' + Math.round(n || 0).toLocaleString('en-IN');
const dt = s => s ? new Date(s.replace(' ', 'T')) : null;
function ago(s) {
  if (!s) return '';
  const d = dt(s), diff = (Date.now() - d) / 1000;
  if (diff < -86400) return 'in ' + Math.round(-diff / 86400) + 'd';
  if (diff < -3600) return 'in ' + Math.round(-diff / 3600) + 'h';
  if (diff < 0) return 'soon';
  if (diff < 60) return 'just now';
  if (diff < 3600) return Math.round(diff / 60) + 'm ago';
  if (diff < 86400) return Math.round(diff / 3600) + 'h ago';
  if (diff < 86400 * 30) return Math.round(diff / 86400) + 'd ago';
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: '2-digit' });
}
const fmtDate = s => s ? dt(s).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '';
const localISO = d => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);

async function api(path, opts = {}) {
  const o = { method: opts.method || (opts.body ? 'POST' : 'GET'), headers: {} };
  if (opts.body instanceof FormData) o.body = opts.body;
  else if (opts.body !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(opts.body); }
  let j;
  try { const r = await fetch(path, o); j = await r.json(); }
  catch (e) { j = { ok: false, error: 'Could not reach LeadDesk. Is the app still running?' }; }
  if (!j.ok && !opts.quiet) { toast(j.error || 'Something went wrong', true); throw new Error(j.error); }
  return j;
}
function toast(msg, isErr) {
  const t = document.createElement('div'); t.className = 'toast' + (isErr ? ' err' : ''); t.textContent = msg;
  $('#toasts').appendChild(t); setTimeout(() => t.remove(), isErr ? 6000 : 3200);
}
// Apple pattern: small, expected deletions happen at once with an Undo button instead of an "Are you sure?" box.
// The real delete is sent after 6 seconds (or straight away if the page is closed); Undo cancels it.
const PENDING_DEL = new Map();
function undoable(msg, key, url, el, after) {
  if (el) el.hidden = true;
  const t = document.createElement('div'); t.className = 'toast undo'; t.setAttribute('role', 'status');
  t.innerHTML = `<span>${esc(msg)}</span><button class="btn sm">Undo</button>`;
  const commit = async () => { if (!PENDING_DEL.has(key)) return; PENDING_DEL.delete(key); t.remove(); await api(url, { method: 'DELETE' }); after && after(); };
  PENDING_DEL.set(key, url); const timer = setTimeout(commit, 6000);
  $('button', t).onclick = () => { clearTimeout(timer); PENDING_DEL.delete(key); t.remove(); if (el) { el.hidden = false; $('button, input', el) && $('button, input', el).focus(); } };
  $('#toasts').appendChild(t);
}
addEventListener('pagehide', () => { for (const url of PENDING_DEL.values()) fetch(url, { method: 'DELETE', keepalive: true }); PENDING_DEL.clear(); });
const hidePending = root => $$('[data-del],[data-deltask]', root).forEach(b => { if (PENDING_DEL.has('task' + (b.dataset.del || b.dataset.deltask))) { const r = b.closest('tr, .contact-line'); if (r) r.hidden = true; } });
function modal(title, body, buttons = [], wide) {
  const bg = document.createElement('div'); bg.className = 'modal-bg';
  const from = document.activeElement, tid = 'mh' + Math.random().toString(36).slice(2, 8);
  bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="${tid}" style="${wide ? 'width:min(980px,100%)' : ''}"><div class="mh"><h3 id="${tid}">${title}</h3><button class="x" aria-label="Close">×</button></div>
    <div class="mb"></div><div class="mf"></div></div>`;
  const mb = $('.mb', bg); if (typeof body === 'string') mb.innerHTML = body; else mb.appendChild(body);
  const close = () => { bg.remove(); if (from && from.focus && document.contains(from)) from.focus(); };
  $('.x', bg).onclick = close;
  bg.addEventListener('mousedown', e => { if (e.target === bg) close(); });
  for (const b of buttons) {
    const el = document.createElement('button'); el.className = 'btn ' + (b.cls || ''); el.innerHTML = b.label;
    el.onclick = async () => { if (b.onClick) { el.disabled = true; try { const r = await b.onClick(bg); if (r !== false) close(); } catch (e) { } el.disabled = false; } else close(); };
    $('.mf', bg).appendChild(el);
  }
  if (!buttons.length) $('.mf', bg).remove();
  document.body.appendChild(bg);
  // macOS dialogs: Return presses the default (filled) button unless typing in a text area; focus starts inside the dialog
  const def = [...$$('.mf .btn', bg)].reverse().find(b => /\bpri\b|\bgreen\b|\bwa\b/.test(b.className));
  bg.addEventListener('keydown', e => { if (e.key === 'Enter' && def && !e.isComposing && !(e.target.tagName === 'TEXTAREA') && !e.target.closest('.mb button, .mb a')) { e.preventDefault(); def.click(); } });
  setTimeout(() => { const f = $('.mb input, .mb select, .mb textarea', bg) || def || $('.x', bg); f && f.focus(); }, 30);
  return bg;
}
const confirmBox = (msg, label = 'Confirm', cls = 'pri') => new Promise(res => {
  modal('Please Confirm', `<p>${msg}</p>`, [{ label: 'Cancel', onClick: () => res(false) }, { label, cls, onClick: () => res(true) }]);
});
S.adv = (() => { try { return localStorage.getItem('ld_adv') === '1'; } catch (e) { return false; } })();
function setAdv(on) { S.adv = !!on; try { localStorage.setItem('ld_adv', on ? '1' : '0'); } catch (e) { } }
function clearTimers() { S.timers.forEach(clearInterval); S.timers = []; }
function every(ms, fn) { S.timers.push(setInterval(fn, ms)); }

// ----------------------------------------------------------------- small render helpers
const seg = k => (S.meta.segments.find(s => s.key === k) || {}).label || k || '—';
const gradeChip = l => `<span class="grade ${esc(l.grade || 'D')}" title="Score ${l.score}">${esc(l.grade || 'D')}</span>`;
const stageChip = s => `<span class="st st-${esc((s || 'New').split(' ')[0])}">${esc(s || 'New')}</span>`;
const scoreBar = l => `<div class="scorebar">${gradeChip(l)}<div class="bar"><i style="width:${l.score || 0}%"></i></div><b>${l.score || 0}</b></div>`;
const srcLabel = k => (S.meta.source_labels || {})[k] || k;
const opt = (v, label, cur) => `<option value="${esc(v)}" ${String(cur) === String(v) ? 'selected' : ''}>${esc(label)}</option>`;
function cityOpts(cur) {
  const seen = new Set(), out = [];
  S.meta.cities.forEach(c => { const k = c.canonical || c.city; if (!seen.has(k)) { seen.add(k); out.push([k, c.country]); } });
  out.sort((a, b) => (a[1] === 'India' ? 0 : 1) - (b[1] === 'India' ? 0 : 1) || a[0].localeCompare(b[0]));
  return out.map(([k, c]) => opt(k, c === 'India' ? k : `${k} (${c})`, cur)).join('');
}
const countryOpts = (cur, blank) => (blank ? opt('', blank, cur) : '') + (S.meta.lead_countries || []).map(c => opt(c, c, cur)).join('');
const stars = (r, n) => r ? `<span title="${r}★ from ${fmtN(n || 0)} reviews">★ ${(+r).toFixed(1)}</span> <span class="muted">(${fmtN(n || 0)})</span>` : (n ? `<span class="muted">${fmtN(n)} reviews</span>` : '<span class="muted">—</span>');
function fullAddress(l) {
  const a = l.address || '', low = a.toLowerCase();
  const extra = [l.city, l.state, l.pincode, l.country && l.country !== 'India' ? l.country : null].filter(x => x && !low.includes(String(x).toLowerCase()));
  return [a, ...extra].filter(Boolean).join(', ') || '—';
}
const stageOptions = cur => S.meta.stages.map(s => opt(s, s, cur)).join('');
const segOptions = (cur, blank) => (blank ? opt('', blank, cur) : '') + S.meta.segments.map(s => opt(s.key, s.label, cur)).join('');
// where a lead is in the call plan: "Try 3 of 6 · due Thu", "Resting till …", "Stopped — no answer after 7 tries"
const PLAN_COLOR = { new: 'var(--ink2, #666)', trying: 'var(--amber)', resting: 'var(--label-2)', stopped: 'var(--red)', talking: 'var(--green)', closed: '' };
function planBadge(l, small) {
  const p = l.plan; if (!p || !p.label) return '';
  const icon = { new: '○', trying: '↻', resting: '⏸', stopped: '■', talking: '●' }[p.code] || '';
  return `<span class="plan-b" style="color:${PLAN_COLOR[p.code] || 'inherit'}${small ? ';font-size:12px' : ''}" title="Call plan">${icon} ${esc(p.label)}</span>`;
}
function hbars(items, max) {
  max = max || Math.max(1, ...items.map(i => i.n));
  return items.map(i => `<div class="hbar"><span class="lab" title="${esc(i.label)}">${esc(i.label)}</span><span class="trk"><i style="width:${(i.n / max * 100).toFixed(1)}%;${i.color ? 'background:' + i.color : ''}"></i></span><span class="num">${fmtN(i.n)}</span></div>`).join('');
}

// ----------------------------------------------------------------- router
const routes = {};
function route() {
  clearTimers();
  $$('.modal-bg').forEach(m => m.remove());
  if ($('#drawer').classList.contains('open')) { $('#drawer').classList.remove('open'); $('#scrim').classList.remove('on'); S.openLead = null; }
  const parts = location.hash.replace(/^#\/?/, '').split('/');
  const name = routes[parts[0]] ? parts[0] : 'dashboard';
  $$('#nav a').forEach(a => a.classList.toggle('on', a.dataset.r === name));
  $('#main').scrollTop = 0;
  routes[name](...parts.slice(1));
}
window.addEventListener('hashchange', route);

async function refreshBadges() {
  try {
    const t = await api('/api/tasks?scope=today', { quiet: true });
    const n = (t.rows || []).length; const el = $('#nav-tasks'); el.hidden = !n; el.textContent = n;
    const j = await api('/api/jobs', { quiet: true });
    const r = (j.rows || []).filter(x => ['queued', 'running', 'paused'].includes(x.status)).length;
    const e = $('#nav-jobs'); e.hidden = !r; e.textContent = r;
  } catch (e) { }
}

// =================================================================== DASHBOARD
routes.dashboard = async () => {
  const m = $('#main');
  m.innerHTML = `<div class="page-h"><h1>Dashboard</h1><span class="sub">${new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</span>
    <div class="right"><a class="btn" href="#/find"><i class="ico ico-search"></i> Find Leads</a><a class="btn pri" href="#/call"><i class="ico ico-phone"></i> Start Calling</a></div></div><div id="dash">Loading…</div>`;
  const d = await api('/api/dashboard');
  const stage = Object.fromEntries(d.by_stage.map(x => [x.k, x]));
  const grade = Object.fromEntries(d.by_grade.map(x => [x.k, x.n]));
  const setup = [];
  if (!S.meta.profile.phone) setup.push(`<a href="#/settings/profile">Add your phone number and business details</a> (used in emails and call scripts)`);
  if (!d.browser_ok) setup.push(`<a href="#/find">Test the search browser</a> — one click on the Find leads page, takes ~20 seconds`);
  if (!d.total) setup.push(`<a href="#/find">Run your first lead search</a> — pick keywords and cities, the app does the rest`);
  if (!d.email_configured) setup.push(`<a href="#/settings/email">Connect your email</a> to send cold emails and detect replies`);
  $('#dash').innerHTML = `
  ${d.email_alert ? `<div class="notice warn"><b>Email:</b> ${esc(d.email_alert)} <a href="#/email">Open email campaigns →</a></div>` : ''}
  ${setup.length ? `<div class="notice info"><b>Getting started</b><ol style="margin:6px 0 0 18px;padding:0">${setup.map(s => `<li>${s}</li>`).join('')}</ol></div>` : ''}
  <div class="grid g4">
    <div class="card kpi"><div class="l">Active leads</div><div class="v">${fmtN(d.total)}</div><div class="d muted">+${fmtN(d.new_7d)} this week · ${fmtN(d.with_mobile)} mobiles · ${fmtN(d.with_email)} emails</div></div>
    <div class="card kpi ${d.tasks_overdue ? 'warn' : ''}"><div class="l">Follow-ups due today</div><div class="v">${fmtN(d.tasks_due)}</div><div class="d ${d.tasks_overdue ? '' : 'muted'}">${d.tasks_overdue ? `<a href="#/tasks">${d.tasks_overdue} overdue →</a>` : 'nothing overdue'}</div></div>
    <div class="card kpi"><div class="l">Calls today / 7 days</div><div class="v">${fmtN(d.calls_today)} <span class="muted" style="font-size:16px">/ ${fmtN(d.calls_7d)}</span></div><div class="d muted">${fmtN(d.emails_today)} emails today · ${fmtN(d.replies_7d)} replies this week</div></div>
    <div class="card kpi"><div class="l">Open pipeline · Won</div><div class="v">${fmtRs(d.pipeline_value)}</div><div class="d muted">Won ${fmtRs(d.won_value)} · ${fmtN(d.monthly_kg_won)} kg/month</div></div>
  </div>
  <div class="grid g-side" style="margin-top:14px">
    <div class="card"><h3>Last 14 Days <small><span aria-hidden="true" style="color:var(--accent2)">■</span> calls &nbsp;<span aria-hidden="true" style="color:var(--blue)">■</span> emails &nbsp;<span aria-hidden="true" style="color:var(--label-3)">■</span> new leads</small></h3>${dailyChart(d.daily)}</div>
    <div class="card"><h3>Pipeline</h3>${hbars(S.meta.stages.map(s => ({ label: s, n: (stage[s] || {}).n || 0, color: s === 'Won' ? 'var(--green-v)' : s === 'Lost' ? 'var(--red-v)' : null })))}</div>
  </div>
  <div class="grid g3" style="margin-top:14px">
    <div class="card"><h3>Lead Quality</h3>${hbars(['A', 'B', 'C', 'D'].map(g => ({ label: 'Grade ' + g + (g === 'A' ? ' (call first)' : ''), n: grade[g] || 0, color: { A: 'var(--green-v)', B: 'var(--blue-v)', C: 'var(--orange-v)', D: 'var(--label-3)' }[g] })))}</div>
    <div class="card"><h3>By Segment</h3>${hbars(d.by_segment.slice(0, 8).map(x => ({ label: seg(x.k), n: x.n })))}</div>
    <div class="card"><h3>By Source</h3>${hbars(d.by_source.map(x => ({ label: srcLabel(x.k), n: x.n })))}${d.by_country.length > 1 ? `<h3 style="margin-top:14px">Countries</h3>${hbars(d.by_country.slice(0, 6).map(x => ({ label: x.k, n: x.n })))}` : ''}<h3 style="margin-top:14px">Top Cities</h3>${hbars(d.by_city.slice(0, 6).map(x => ({ label: x.k, n: x.n })))}</div>
  </div>
  <div class="grid g2" style="margin-top:14px">
    <div class="card"><h3>Hottest Leads to Work Next <small>highest score, not yet won/lost</small></h3>
      ${d.hot.length ? `<table class="tbl">${d.hot.map(l => `<tr><td>${scoreBar(l)}</td><td><span class="nm" data-lead="${l.id}">${esc(l.name)}</span><div class="sub">${esc(seg(l.segment))} · ${esc(l.city || '')}</div></td><td>${stageChip(l.stage)}</td></tr>`).join('')}</table>` : '<div class="empty">No leads yet</div>'}
    </div>
    <div class="card"><h3>Call Outcomes · Last 30 Days</h3>
      ${d.call_outcomes_30d.length ? hbars(d.call_outcomes_30d.map(x => ({ label: (S.meta.outcomes.find(o => o.key === x.k) || {}).label || x.k, n: x.n }))) : '<div class="empty">Log calls in Call mode to see this</div>'}
      <hr><div class="row small"><span>Email sending:</span>${d.sending_enabled ? '<span class="badge" style="background:var(--greenbg);color:var(--green)">ON</span>' : '<span class="badge">paused</span>'}
      <span class="muted">${d.active_enrollments} lead(s) in active sequences</span><a class="spacer"></a><a href="#/email">Manage →</a></div>
    </div>
  </div>`;
};
function dailyChart(days) {
  const W = 640, H = 170, pad = 22, bw = (W - pad * 2) / days.length;
  const max = Math.max(4, ...days.map(d => Math.max(d.calls, d.emails, d.leads)));
  const y = v => H - 20 - (v / max) * (H - 36);
  let s = `<svg class="svgchart" viewBox="0 0 ${W} ${H}" width="100%" preserveAspectRatio="none" style="height:180px">`;
  for (let i = 0; i <= 2; i++) { const v = Math.round(max * i / 2); s += `<line x1="${pad}" x2="${W - 4}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--separator)"/><text x="2" y="${y(v) + 3}">${v}</text>`; }
  days.forEach((d, i) => {
    const x = pad + i * bw + 3, w = (bw - 6) / 3;
    [[d.calls, 'var(--accent)'], [d.emails, 'var(--blue)'], [d.leads, 'var(--label-3)']].forEach(([v, c], k) => {
      s += `<rect x="${x + k * w}" y="${y(v)}" width="${w - 1}" height="${H - 20 - y(v)}" rx="2" style="fill:${c}"><title>${d.day}: ${v}</title></rect>`;
    });
    if (i % 2 === 0) s += `<text x="${x}" y="${H - 6}">${d.day.slice(8)}/${d.day.slice(5, 7)}</text>`;
  });
  return s + '</svg>';
}

// =================================================================== FIND LEADS
const F = { market: 'india', country: 'United Kingdom', extra: new Set(), keywords: new Set(), places: new Map(), limit: 40, skip: true, enrich: true, xIM: true, xJD: false, xMax: 40, prio: '1', allCities: false, state: '', dry: false };
const DRY = { grades: ['A', 'B', 'C'], streak: 25, kw_towns: 8 };   // "keep going until good leads run out"
F.places.set('Delhi|India', { label: 'Delhi', city: 'Delhi', country: 'India', region: 'Delhi', tier: 1 });
const SOURCE_NOTES = {
  indiamart: 'Searches IndiaMART directly — manufacturers, wholesalers & traders, many without Google listings',
  tradeindia: 'More manufacturers & exporters — GST, contact person',
  justdial: 'Local businesses; log in once in the browser window to see more numbers',
  web: 'Company websites found through web search — good for emails',
};
const placeKey = c => `${c.city}|${c.country}`;
routes.find = async () => {
  const m = $('#main');
  const [kw, cities] = await Promise.all([api('/api/keywords'), api('/api/cities')]);
  S.allKeywords = kw.rows; S.allCities = cities.rows;
  const st = (await api('/api/settings')).scraper || {};
  if (!F.defaultsLoaded) { F.xMax = st.crosscheck_max || 40; F.xIM = st.crosscheck_indiamart !== false; F.xJD = !!st.crosscheck_justdial; F.defaultsLoaded = true; }
  const bt = (await api('/api/dashboard', { quiet: true })).browser_ok;
  m.innerHTML = `<div class="page-h"><h1>Find Leads</h1><span class="sub">Google Maps is the main search engine. Indian B2B directories are used to verify and score.</span></div>
  ${bt ? '' : `<div class="notice info row"><span><b>First time?</b> Check that LeadDesk can open its search browser on this laptop (takes ~20 seconds).</span><span class="spacer"></span><button class="btn sm pri" id="f-bt">Test Browser</button></div>`}
  <div class="grid g-side">
    <div>
      <div class="card"><h3>1 · Market</h3>
        <div class="row"><div class="chips" id="f-mkt"><span class="chip" data-m="india">India</span><span class="chip" data-m="global">Global (exports)</span></div>
        <span id="f-countrybox" class="row"><span class="small muted">Country</span><select id="f-country"></select></span></div>
        <div id="f-mktnote" class="small muted" style="margin-top:8px"></div></div>
      <div class="card" style="margin-top:12px"><h3>2 · Where to search</h3>
        <div class="row" style="margin-bottom:8px"><span class="chip on" style="cursor:default">✓ Google Maps <span class="small muted" style="font-weight:400">— primary: name, phone, website, ★ rating &amp; review count</span></span></div>
        <details class="adv" id="f-srcbox" ${F.extra.size ? 'open' : ''}><summary>Also search other sites directly (optional)</summary><div class="chips" id="f-src" style="margin-top:8px"></div><div id="f-srcnote" class="small muted" style="margin-top:6px"></div></details></div>
      <div class="card" style="margin-top:12px"><h3>3 · What to search <small id="kwcount"></small></h3>
        <div class="row" style="margin-bottom:10px"><span class="small muted">Show:</span>
          <select id="f-prio">${opt('1', 'Top keywords only', F.prio)}${opt('2', 'Top + good', F.prio)}${opt('3', 'All keywords', F.prio)}</select>
          <span class="spacer"></span><button class="btn sm" id="kw-all">Select All Shown</button><button class="btn sm" id="kw-none">Clear</button><button class="btn sm" id="kw-top">Pick Top 10 Not Yet Searched</button><a class="btn sm ghost" href="#/keywords">Manage →</a></div>
        <div id="f-kw"></div>
        <div class="row" style="margin-top:8px"><input type="text" id="f-kwadd" placeholder="Missing a keyword? Type it, e.g. 'hing bulk buyer'" style="flex:1"><select id="f-kwseg" style="max-width:220px">${segOptions('other')}</select><button class="btn sm" id="f-kwaddb"><i class="ico ico-plus"></i> Add &amp; Select</button></div>
      </div>
      <div class="card" style="margin-top:12px"><h3>4 · Which cities <small id="citycount"></small></h3>
        <div class="row" style="margin-bottom:8px"><span id="f-statebox" class="row"><span class="small muted">Show</span><select id="f-state" style="max-width:260px"></select></span>
        <label class="check" id="f-allcbox"><input type="checkbox" id="f-allc" ${F.allCities ? 'checked' : ''}> show all, not just top cities</label><span class="spacer"></span>
        <button class="btn sm" id="c-none">Clear All</button><span id="c-presets"></span><a class="btn sm ghost" href="#/keywords/cities">Manage →</a></div>
        <div id="f-statebar"></div>
        <div class="chips" id="f-city"></div>
        <div class="row" style="margin-top:8px"><input type="text" id="f-cityadd" placeholder="Missing a city or area? e.g. 'Kirti Nagar, Delhi' or 'Leicester'" style="flex:1"><button class="btn sm" id="f-cityaddb"><i class="ico ico-plus"></i> Add &amp; Select</button></div>
      </div>
      <div class="card" style="margin-top:12px">
        <label class="check" style="display:block;margin-bottom:12px;padding:10px 12px;border:1px solid var(--line);border-radius:10px"><input type="checkbox" id="f-dry" ${F.dry ? 'checked' : ''}> <b>Keep going until good leads run out</b>
          <div class="small muted" style="margin:4px 0 0 22px">Searches every city you picked, biggest first, and stops by itself after 25 searches in a row bring no new A, B or C lead.
          A keyword that finds nothing good in its first 8 places is dropped. Best with a whole state and whole buyer types (“select all”).</div></label>
        <div class="row"><div id="f-est" class="muted"></div><span class="spacer"></span><button class="btn pri lg" id="f-go"><i class="ico ico-play"></i> Start Search</button></div>
        <details class="adv" ${S.adv ? 'open' : ''}><summary>Options <span class="muted" style="font-weight:400" id="f-optsum"></span></summary><div style="margin-top:8px">
        <label class="check"><input type="checkbox" id="f-enrich" ${F.enrich ? 'checked' : ''}> Visit their websites for emails, mobiles &amp; WhatsApp</label><br>
        <div id="f-xbox" style="margin-top:6px"><label class="check"><input type="checkbox" id="f-xim" ${F.xIM ? 'checked' : ''}> Cross-check B2B leads on <b>IndiaMART</b> — adds GST, TrustSEAL, business type, IndiaMART rating</label><br>
        <label class="check"><input type="checkbox" id="f-xjd" ${F.xJD ? 'checked' : ''}> Cross-check on <b>JustDial</b> — a second rating &amp; review count for local businesses</label>
        <div class="row small muted" style="margin:4px 0 0 22px">Check at most <input type="number" id="f-xmax" value="${F.xMax}" min="0" max="500" style="width:70px"> best leads per run (by score)</div></div>
        <div class="row" style="margin-top:8px"><label>Max results per search <input type="number" id="f-limit" value="${F.limit}" min="5" max="200" style="width:80px"> <span class="small muted">(5–200; Google Maps rarely shows more than ~120)</span></label>
        <label class="check"><input type="checkbox" id="f-skip" ${F.skip ? 'checked' : ''}> skip searches done in the last 30 days</label></div></div></details>
      </div>
    </div>
    <div>
      <div class="card"><h3>Search Jobs</h3><div id="jobs"></div></div>
      <div class="card" style="margin-top:12px"><h3>Live Log <small id="joblabel"></small></h3><div class="log" id="joblog">Pick a job to see what it is doing.</div></div>
    </div>
  </div>`;
  const countries = [...new Set(S.allCities.filter(c => c.country !== 'India').map(c => c.country))].sort();
  $('#f-country').innerHTML = opt('*', 'All countries (top cities)', F.country) + countries.map(c => opt(c, c, F.country)).join('');
  const inMarket = c => F.market === 'india' ? c.country === 'India' : c.country !== 'India' && (F.country === '*' || c.country === F.country);
  const renderMkt = () => {
    $$('#f-mkt .chip').forEach(c => c.classList.toggle('on', c.dataset.m === F.market));
    $('#f-countrybox').style.display = F.market === 'global' ? '' : 'none';
    $('#f-xbox').style.display = F.market === 'india' ? '' : 'none';
    $('#f-mktnote').innerHTML = F.market === 'india' ? 'Searches Indian cities. Leads get Indian phone formats, GST, and IndiaMART/JustDial cross-checks.'
      : '<b>Tip for exports:</b> start with <i>Importers &amp; food distributors</i> — one importer supplies hundreds of shops. Shops, restaurants and temples abroad usually buy through them, so ask them who their supplier is.';
    $('#c-presets').innerHTML = F.market === 'india' ? '<button class="btn sm" data-p="ncr">Delhi NCR</button> <button class="btn sm" data-p="hubs">Spice &amp; Namkeen Hubs</button> <button class="btn sm" data-p="mandis">Wholesale Markets</button>'
      : '<button class="btn sm" data-p="gulf">Gulf</button> <button class="btn sm" data-p="uk">UK</button> <button class="btn sm" data-p="na">USA + Canada</button> <button class="btn sm" data-p="sea">SE Asia + Oz</button> <button class="btn sm" data-p="africa">Africa</button>';
    $$('#c-presets [data-p]').forEach(b => b.onclick = () => preset(b.dataset.p));
  };
  const addPlace = c => F.places.set(placeKey({ city: c.name, country: c.country }), { label: c.name, city: c.city, country: c.country, region: c.region || '', tier: c.tier || 2 });
  const preset = p => {
    const pick = (fn) => S.allCities.filter(fn).forEach(addPlace);
    if (p === 'ncr') pick(c => c.country === 'India' && ['Delhi', 'Noida', 'Ghaziabad', 'Gurugram', 'Faridabad'].includes(c.name));
    if (p === 'hubs') pick(c => c.country === 'India' && ['Hathras', 'Bikaner', 'Ratlam', 'Indore', 'Rajkot', 'Unjha', 'Ahmedabad', 'Jaipur', 'Kochi'].includes(c.name));
    if (p === 'mandis') pick(c => c.country === 'India' && c.name.includes(','));
    const tier1 = cs => pick(c => cs.includes(c.country) && c.tier === 1);
    if (p === 'gulf') tier1(['United Arab Emirates', 'Saudi Arabia', 'Qatar', 'Oman', 'Kuwait', 'Bahrain']);
    if (p === 'uk') tier1(['United Kingdom']);
    if (p === 'na') tier1(['United States', 'Canada']);
    if (p === 'sea') tier1(['Singapore', 'Malaysia', 'Australia', 'New Zealand']);
    if (p === 'africa') tier1(['South Africa', 'Kenya', 'Tanzania', 'Uganda', 'Mauritius']);
    if (F.market === 'global') { F.allCities = true; $('#f-allc').checked = true; } else F.state = '';
    renderCity(); est();
  };
  const renderSrc = () => {
    const avail = F.market === 'india' ? ['indiamart', 'tradeindia', 'justdial', 'web'] : ['web'];
    [...F.extra].forEach(k => { if (!avail.includes(k)) F.extra.delete(k); });
    $('#f-src').innerHTML = avail.map(k => `<span class="chip ${F.extra.has(k) ? 'on' : ''}" data-k="${k}">${esc(srcLabel(k))}</span>`).join('');
    $('#f-srcnote').innerHTML = [...F.extra].map(k => `<b>${esc(srcLabel(k))}:</b> ${esc(SOURCE_NOTES[k] || '')}`).join('<br>');
    $$('#f-src .chip').forEach(c => c.onclick = () => { F.extra.has(c.dataset.k) ? F.extra.delete(c.dataset.k) : F.extra.add(c.dataset.k); renderSrc(); est(); });
  };
  const kwOk = k => k.active && k.priority <= +F.prio && (k.market === 'both' || k.market === F.market);
  const renderKw = () => {
    const groups = {};
    S.allKeywords.filter(kwOk).forEach(k => (groups[k.segment] = groups[k.segment] || []).push(k));
    [...F.keywords].forEach(k => { const row = S.allKeywords.find(x => x.keyword === k); if (row && !(row.market === 'both' || row.market === F.market)) F.keywords.delete(k); });
    const order = S.meta.segments.map(s => s.key);
    $('#f-kw').innerHTML = Object.keys(groups).sort((a, b) => order.indexOf(a) - order.indexOf(b)).map(g => {
      const sel = groups[g].filter(k => F.keywords.has(k.keyword)).length;
      return `<details class="kwgroup" ${sel ? 'open' : ''}><summary>${esc(seg(g))} <span class="badge">${sel}/${groups[g].length}</span><span class="spacer"></span><a class="small" data-all="${g}">select all</a></summary>
      <div class="chips">${groups[g].map(k => `<span class="chip ${F.keywords.has(k.keyword) ? 'on' : ''}" data-k="${esc(k.keyword)}" title="${k.last_run_at ? 'last searched ' + esc(k.last_run_at.slice(0, 10)) : 'never searched'}">${esc(k.keyword)}${k.last_run_at ? ' ✓' : ''}</span>`).join('')}</div></details>`;
    }).join('') || '<div class="empty">No keywords for this market yet — add one below.</div>';
    $$('#f-kw .chip').forEach(c => c.onclick = () => { const k = c.dataset.k; F.keywords.has(k) ? F.keywords.delete(k) : F.keywords.add(k); c.classList.toggle('on'); est(); });
    $$('#f-kw [data-all]').forEach(a => a.onclick = e => { e.preventDefault(); groups[a.dataset.all].forEach(k => F.keywords.add(k.keyword)); renderKw(); est(); });
  };
  const indiaStates = () => {
    const n = {};
    S.allCities.filter(c => c.active && c.country === 'India' && c.region).forEach(c => n[c.region] = (n[c.region] || 0) + 1);
    return Object.keys(n).sort().map(st => [st, n[st]]);
  };
  const stateRows = st => S.allCities.filter(c => c.active && c.country === 'India' && c.region === st)
    .sort((a, b) => a.tier - b.tier || a.name.localeCompare(b.name));
  const renderCity = () => {
    const india = F.market === 'india';
    $('#f-statebox').style.display = india ? '' : 'none';
    $('#f-allcbox').style.display = india ? 'none' : '';
    if (india) {
      const sel = n => [...F.places.values()].filter(pl => pl.region === n).length;
      $('#f-state').innerHTML = opt('', '⭐ Top cities (all India)', F.state) + indiaStates().map(([st, n]) => opt(st, `${st} — ${n} places${sel(st) ? ` (${sel(st)} selected)` : ''}`, F.state)).join('');
    }
    let list;
    if (india && F.state) list = stateRows(F.state);
    else list = S.allCities.filter(c => c.active && inMarket(c) && (india ? c.tier === 1 : (F.allCities || c.tier === 1)));
    const keys = new Set(list.map(c => placeKey({ city: c.name, country: c.country })));
    [...F.places.keys()].forEach(k => { const pl = F.places.get(k); if (!(india ? pl.country === 'India' : pl.country !== 'India')) F.places.delete(k); });
    // state bar: select a whole state in one click
    if (india && F.state) {
      const rows = stateRows(F.state), n = rows.length, on = rows.filter(c => F.places.has(placeKey({ city: c.name, country: c.country }))).length;
      const big = rows.filter(c => c.tier <= 2).length;
      $('#f-statebar').innerHTML = `<div class="notice info row" style="margin-bottom:8px"><span><b>${esc(F.state)}</b>: ${n} cities &amp; district towns, biggest first · ${on} selected</span><span class="spacer"></span>
        <button class="btn sm pri" data-st="all">Select All ${n}</button>${big && big < n ? `<button class="btn sm" data-st="big">Only the ${big} big cities</button>` : ''}<button class="btn sm" data-st="top25">Top 25</button>${on ? '<button class="btn sm" data-st="none">Clear This State</button>' : ''}</div>`;
      $$('#f-statebar [data-st]').forEach(b => b.onclick = () => {
        const a = b.dataset.st;
        rows.forEach(c => F.places.delete(placeKey({ city: c.name, country: c.country })));
        if (a === 'all') rows.forEach(addPlace);
        if (a === 'big') rows.filter(c => c.tier <= 2).forEach(addPlace);
        if (a === 'top25') rows.slice(0, 25).forEach(addPlace);
        renderCity(); est();
      });
    } else $('#f-statebar').innerHTML = '';
    // places selected elsewhere: individually, or one chip per state when many
    const extra = [...F.places.entries()].filter(([k]) => !keys.has(k));
    const byState = {};
    extra.forEach(([k, pl]) => (byState[pl.region || pl.country] = byState[pl.region || pl.country] || []).push([k, pl]));
    const multi = F.market === 'global' && F.country === '*';
    const extraChips = Object.entries(byState).map(([grp, items]) => items.length > 6
      ? `<span class="chip on" data-grp="${esc(grp)}" title="Click to remove these ${items.length}">${esc(grp)} · ${items.length} places ✕</span>`
      : items.map(([k, pl]) => `<span class="chip on" data-key="${esc(k)}">${esc(pl.label)}${multi || !india ? ` <span class="muted">· ${esc(pl.country)}</span>` : (F.state && pl.region && !pl.label.includes(',') ? ` <span class="muted">· ${esc(pl.region)}</span>` : '')}</span>`).join('')).join('')
      + (extra.length && F.state && list.length ? '<span style="flex-basis:100%;height:0"></span>' : '');
    $('#f-city').innerHTML = extraChips + (list.map(c => { const k = placeKey({ city: c.name, country: c.country }); return `<span class="chip ${F.places.has(k) ? 'on' : ''}" data-key="${esc(k)}" data-id="${c.id}"${c.tier <= 2 && india && F.state ? ' style="font-weight:600"' : ''}>${esc(c.name)}${multi ? ` <span class="muted">· ${esc(c.country)}</span>` : ''}</span>`; }).join('') || '<div class="muted small">No cities — add one below.</div>');
    $$('#f-city .chip[data-key]').forEach(ch => ch.onclick = () => {
      const k = ch.dataset.key;
      if (F.places.has(k)) F.places.delete(k);
      else { const c = S.allCities.find(x => x.id == ch.dataset.id); if (c) addPlace(c); }
      renderCity(); est();
    });
    $$('#f-city .chip[data-grp]').forEach(ch => ch.onclick = () => { byState[ch.dataset.grp].forEach(([k]) => F.places.delete(k)); renderCity(); est(); });
  };
  const est = () => {
    const nSrc = 1 + F.extra.size, n = nSrc * F.keywords.size * Math.max(1, F.places.size);
    const lim = +$('#f-limit').value || 40;
    // small towns return fewer places, so their searches finish sooner
    const secs = [...F.places.values()].reduce((t, pl) => t + 8 + Math.min(lim, (pl.tier || 2) >= 3 ? 15 : lim) * 2.5, 0) || (8 + lim * 2.5);
    const mins = Math.round(nSrc * F.keywords.size * secs / 60);
    const dur = mins < 60 ? mins + ' min' : mins < 60 * 24 ? (mins / 60).toFixed(1) + ' h' : (mins / 60 / 24).toFixed(1) + ' days nonstop';
    $('#kwcount').textContent = F.keywords.size + ' selected'; $('#citycount').textContent = F.places.size + ' selected';
    const optBits = [$('#f-enrich').checked ? 'websites ✓' : 'no website visits', F.market === 'india' && $('#f-xim').checked ? 'IndiaMART cross-check ✓' : '', `${lim} per search`, $('#f-skip').checked ? 'skip repeats' : ''].filter(Boolean);
    $('#f-optsum').textContent = '· ' + optBits.join(' · ');
    $('#f-est').innerHTML = n && F.places.size && F.dry ? `Up to <b>${fmtN(n)}</b> searches — <span style="color:var(--green)">stops by itself when good leads run out</span>`
      : n && F.places.size ? `<b>${fmtN(n)}</b> searches · roughly ${dur}`
      + (n > 300 ? `<div class="small" style="color:var(--amber);margin-top:4px">Big run: biggest cities go first with every keyword, then smaller towns. Stop whenever you like and press <b>Resume</b> later — finished searches are skipped.</div>`
        : n > 60 ? ' <span style="color:var(--amber)">— a long run; it can be stopped and resumed</span>' : '') : 'Pick at least one keyword and one city';
  };
  const all = () => { renderMkt(); renderSrc(); renderKw(); renderCity(); est(); };
  all();
  $$('#f-mkt .chip').forEach(c => c.onclick = () => { if (F.market === c.dataset.m) return; F.market = c.dataset.m; F.keywords.clear(); all(); });
  $('#f-country').onchange = e => { F.country = e.target.value; renderCity(); est(); };
  $('#f-prio').onchange = e => { F.prio = e.target.value; renderKw(); };
  $('#kw-none').onclick = () => { F.keywords.clear(); renderKw(); est(); };
  $('#kw-all').onclick = () => { const n0 = F.keywords.size; S.allKeywords.filter(kwOk).forEach(k => F.keywords.add(k.keyword)); renderKw(); est(); toast(`${F.keywords.size - n0} keywords added — ${F.keywords.size} selected`); };
  $('#kw-top').onclick = () => { S.allKeywords.filter(k => kwOk(k) && k.priority === 1 && !k.last_run_at).slice(0, 10).forEach(k => F.keywords.add(k.keyword)); renderKw(); est(); };
  $('#f-kwaddb').onclick = async () => {
    const v = $('#f-kwadd').value.trim().toLowerCase(); if (!v) return;
    await api('/api/keywords', { body: { keywords: v, segment: $('#f-kwseg').value, priority: 1, market: F.market } });
    S.allKeywords = (await api('/api/keywords')).rows; F.keywords.add(v); $('#f-kwadd').value = ''; renderKw(); est(); toast(`Keyword “${v}” saved`);
  };
  $('#f-allc').onchange = e => { F.allCities = e.target.checked; renderCity(); };
  $('#f-state').onchange = e => { F.state = e.target.value; renderCity(); };
  $('#c-none').onclick = () => { F.places.clear(); renderCity(); est(); };
  $('#f-cityaddb').onclick = async () => {
    const v = $('#f-cityadd').value.trim(); if (!v) return;
    let country = F.market === 'india' ? 'India' : F.country;
    if (country === '*') { country = prompt('Which country is “' + v + '” in?', 'United Kingdom'); if (!country) return; }
    await api('/api/cities', { body: { names: v, country, region: country === 'India' && F.market === 'india' ? F.state : '' } });
    S.allCities = (await api('/api/cities')).rows;
    const c = S.allCities.find(x => x.name === v && x.country.toLowerCase() === country.toLowerCase()) || S.allCities.find(x => x.name === v);
    if (c && F.market === 'india' && F.state && !c.region) { await api(`/api/cities/${c.id}`, { method: 'PATCH', body: { region: F.state } }); c.region = F.state; }
    if (c) addPlace(c);
    $('#f-cityadd').value = ''; renderCity(); est(); toast(`“${v}” saved to your cities`);
  };
  $('#f-limit').oninput = est; ['#f-enrich', '#f-xim', '#f-xjd', '#f-skip'].forEach(id => $(id).onchange = est);
  $('#f-dry').onchange = e => {
    F.dry = e.target.checked;
    if (F.dry && F.market === 'india' && F.state) {
      const rows = stateRows(F.state);
      if (!rows.some(c => F.places.has(placeKey({ city: c.name, country: c.country })))) { rows.forEach(addPlace); renderCity(); toast(`All ${rows.length} places in ${F.state} selected`); }
    }
    est();
  };
  $('#f-go').onclick = async () => {
    F.limit = Math.max(5, Math.min(200, +$('#f-limit').value || 40)); $('#f-limit').value = F.limit; F.skip = $('#f-skip').checked; F.enrich = $('#f-enrich').checked;
    F.xIM = $('#f-xim').checked; F.xJD = $('#f-xjd').checked; F.xMax = +$('#f-xmax').value;
    const params = {
      sources: ['google_maps', ...F.extra], keywords: [...F.keywords], places: [...F.places.values()], limit: F.limit,
      skip_recent_days: F.skip ? 30 : 0, enrich: F.enrich, market: F.market, until_dry: F.dry ? DRY : null,
      crosscheck: F.market === 'india' && (F.xIM || F.xJD) ? { crosscheck_indiamart: F.xIM, crosscheck_justdial: F.xJD, crosscheck_max: F.xMax } : null,
    };
    const r = await api('/api/jobs', { body: { type: 'scrape', params } });
    S.jobSel = r.id; toast('Search started — a browser window will open'); loadJobs(); refreshBadges();
  };
  if ($('#f-bt')) $('#f-bt').onclick = async () => { const r = await api('/api/jobs', { body: { type: 'browsertest', params: {} } }); S.jobSel = r.id; toast('Opening the browser… watch the log on the right'); loadJobs(); };
  loadJobs(); every(2500, loadJobs);
};
async function loadJobs() {
  const box = $('#jobs'); if (!box) return;
  const rows = ((await api('/api/jobs', { quiet: true })).rows || []).filter(j => j.type !== 'rescore');
  if (!S.jobSel && rows.length) S.jobSel = rows[0].id;
  box.innerHTML = rows.length ? rows.slice(0, 12).map(j => {
    const p = j.params || {}; const pct = j.total ? Math.round(j.progress / j.total * 100) : (j.status === 'done' ? 100 : 0);
    const nPl = (p.places || p.cities || []).length || 1;
    const title = j.type === 'scrape' ? `${(p.keywords || []).length} keyword(s) × ${nPl} place(s)${p.market === 'global' ? ' · Outside India' : ''} · ${(p.sources || []).map(srcLabel).join(', ')}` : j.type === 'enrich' ? `Enrich ${(p.ids || []).length || ''} lead(s) from websites` : j.type === 'browsertest' ? 'Browser test' : j.type === 'crosscheck' ? `Cross-check ${(p.ids || []).length} lead(s) on IndiaMART${(p.options || {}).crosscheck_justdial ? ' + JustDial' : ''}` : 'Rescore leads';
    const color = { running: 'var(--accent)', paused: 'var(--amber)', done: 'var(--green)', error: 'var(--red)', cancelled: 'var(--ink3)', queued: 'var(--blue)' }[j.status];
    return `<div class="job ${S.jobSel === j.id ? 'on' : ''}" data-id="${j.id}"><div class="row"><span class="t">#${j.id} ${esc(title)}</span><span class="spacer"></span><b class="small" style="color:${color}">${j.status}</b></div>
      <div class="progress" style="margin:6px 0"><i style="width:${pct}%"></i></div>
      <div class="row small muted"><span>${fmtN(j.added)} new · ${fmtN(j.merged)} merged</span><span class="spacer"></span><span>${esc(j.message || '')}</span>
      ${['queued', 'running', 'paused'].includes(j.status) ? `<button class="btn sm red" data-cancel="${j.id}">Stop</button>` : ''}
      ${j.type === 'scrape' && ['error', 'cancelled'].includes(j.status) && j.progress < j.total ? `<button class="btn sm pri" data-resume="${j.id}" title="Start again where it stopped; finished searches are skipped">Resume</button>` : ''}</div></div>`;
  }).join('') : '<div class="empty">No searches yet</div>';
  $$('.job', box).forEach(el => el.onclick = e => { if (e.target.dataset.cancel) return; S.jobSel = +el.dataset.id; loadJobs(); });
  $$('[data-resume]', box).forEach(b => b.onclick = async e => {
    e.stopPropagation();
    const r = await api(`/api/jobs/${b.dataset.resume}/resume`, { body: {} }); S.jobSel = r.id; toast('Resuming — finished searches will be skipped'); loadJobs();
  });
  $$('[data-cancel]', box).forEach(b => b.onclick = async () => { await api(`/api/jobs/${b.dataset.cancel}/cancel`, { body: {} }); toast('Stopping…'); loadJobs(); });
  if (S.jobSel) {
    const j = (await api(`/api/jobs/${S.jobSel}`, { quiet: true })).job;
    const lg = $('#joblog');
    if (j && lg) { const atBottom = lg.scrollTop + lg.clientHeight >= lg.scrollHeight - 30; lg.textContent = j.log || '(waiting to start…)'; if (atBottom) lg.scrollTop = lg.scrollHeight; $('#joblabel').textContent = '#' + j.id; }
  }
  const nav = $('#nav-jobs'); const r = rows.filter(x => ['queued', 'running', 'paused'].includes(x.status)).length; nav.hidden = !r; nav.textContent = r;
}

// =================================================================== LEADS
routes.leads = async (preset) => {
  if (preset) { const p = new URLSearchParams(preset); S.lq = { sort: 'score', dir: 'desc', page: 1, per_page: 50, dnc: '0' }; p.forEach((v, k) => S.lq[k] = v); }
  const m = $('#main');
  m.innerHTML = `<div class="page-h"><h1>Leads</h1><span class="sub" id="l-total"></span>
    <div class="right"><button class="btn" id="l-dup">Find Duplicates</button><button class="btn" id="l-exp"><i class="ico ico-download"></i> Export</button><button class="btn" id="l-cs" title="Printable PDF lists for your sales team, by category"><i class="ico ico-print"></i> Call Sheets</button><button class="btn pri" id="l-add"><i class="ico ico-plus"></i> Add Lead</button></div></div>
  <div class="filters ${S.moreFilters || hiddenFilterCount() ? '' : 'collapsed'}" id="l-filters">
    <input type="search" id="q-search" placeholder="Search name, phone, email, city, tag…" style="width:260px" value="${esc(S.lq.search || '')}">
    <select id="q-stage"><option value="">All stages</option>${stageOptions(S.lq.stage)}</select>
    <select id="q-grade"><option value="">All grades</option>${['A', 'B', 'C', 'D', 'A,B'].map(g => opt(g, g === 'A,B' ? 'A + B' : 'Grade ' + g, S.lq.grade)).join('')}</select>
    <select id="q-segment">${segOptions(S.lq.segment, 'All segments')}</select>
    <select id="q-session" title="Which lead search found them">${opt('', 'All leads till date', '')}</select>
    <button class="btn ghost sm" id="q-toggle"></button>
    <span class="more"><select id="q-city"><option value="">All cities</option>${cityOpts(S.lq.city)}</select>
    <select id="q-state">${opt('', 'All states', S.lq.state)}${(S.meta.lead_states || []).map(x => opt(x, x, S.lq.state)).join('')}</select>
    <select id="q-country">${countryOpts(S.lq.country, 'All countries')}</select>
    <select id="q-minr">${[['', 'Any rating'], ['3.5', '★ 3.5+'], ['4', '★ 4.0+'], ['4.3', '★ 4.3+'], ['4.5', '★ 4.5+']].map(([v, l]) => opt(v, l, S.lq.min_rating)).join('')}</select>
    <select id="q-minv">${[['', 'Any reviews'], ['10', '10+ reviews'], ['50', '50+ reviews'], ['200', '200+ reviews'], ['1000', '1,000+ reviews']].map(([v, l]) => opt(v, l, S.lq.min_reviews)).join('')}</select>
    <select id="q-source"><option value="">All sources</option>${Object.entries(S.meta.source_labels).map(([k, v]) => opt(k, v, S.lq.source)).join('')}</select>
    <select id="q-more"><option value="">More filters…</option>${[['relevance=check,likely', 'Unclear — check if hing buyer'], ['relevance=not', 'Not hing buyers'], ['has_email=1', 'Has email'], ['has_email=0', 'No email'], ['mobile=1', 'Has mobile (WhatsApp)'], ['has_website=0', 'No website'], ['not_enriched=1', 'Not enriched yet'], ['never_contacted=1', 'Never contacted'], ['followup=due', 'Follow-up due'], ['starred=1', 'Starred'], ['dnc=1', 'Do-not-contact list']].map(([v, l]) => opt(v, l, S.lq._more)).join('')}</select>
    </span><button class="btn ghost sm" id="q-reset">Reset</button>
  </div>
  <div id="bulk"></div>
  <div class="tbl-wrap"><table class="tbl" id="l-tbl"></table></div>
  <div class="pager" id="l-pager"></div>`;
  const set = (k, v) => { S.lq[k] = v; S.lq.page = 1; loadLeads(); };
  let t; $('#q-search').oninput = e => { clearTimeout(t); t = setTimeout(() => set('search', e.target.value), 300); };
  ['stage', 'grade', 'segment', 'city', 'source', 'country', 'state'].forEach(k => $('#q-' + k).onchange = e => set(k, e.target.value));
  sessionPicker($('#q-session'), S.lq, () => { S.lq.page = 1; loadLeads(); });
  $('#q-minr').onchange = e => set('min_rating', e.target.value); $('#q-minv').onchange = e => set('min_reviews', e.target.value);
  $('#q-more').onchange = e => {
    ['has_email', 'mobile', 'has_website', 'not_enriched', 'never_contacted', 'followup', 'starred', 'relevance'].forEach(k => delete S.lq[k]); S.lq.dnc = '0';
    S.lq._more = e.target.value; if (e.target.value) { const [k, v] = e.target.value.split('='); S.lq[k] = v; } S.lq.page = 1; loadLeads();
  };
  const tg = () => { const c = $('#l-filters').classList.contains('collapsed'); const n = hiddenFilterCount(); $('#q-toggle').textContent = c ? `More filters${n ? ` (${n})` : ''} ▾` : 'Fewer filters ▴'; };
  tg(); $('#q-toggle').onclick = () => { $('#l-filters').classList.toggle('collapsed'); S.moreFilters = !$('#l-filters').classList.contains('collapsed'); tg(); };
  $('#q-reset').onclick = () => { S.lq = { sort: 'score', dir: 'desc', page: 1, per_page: 50, dnc: '0' }; S.sel.clear(); routes.leads(); };
  $('#l-add').onclick = () => editLead(null);
  $('#l-exp').onclick = () => exportLeads();
  $('#l-cs').onclick = () => callSheetDialog(S.sel.size ? [...S.sel] : null);
  $('#l-dup').onclick = () => duplicates();
  loadLeads();
};
// Search sessions: each lead search is one session. "New" = first found by it; "again" = already in the list.
async function sessionPicker(sel, q, changed) {
  let r; try { r = await api('/api/sessions'); } catch (e) { return; }
  const d = x => x ? new Date(x.replace(' ', 'T')).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) : '';
  const cur = q.session ? 's' + q.session : q.again ? 'a' + q.again : '';
  sel.innerHTML = opt('', `All leads till date (${fmtN(r.total)})`, cur) + r.rows.filter(j => j.new || j.again).map(j => {
    const what = `${j.keywords === 1 ? j.kw_sample[0] : j.keywords + ' keywords'}, ${j.places === 1 ? j.place_sample[0] : j.places + ' places'}`;
    const g = ['A', 'B', 'C'].map(x => j.grades[x] ? `${x}${j.grades[x]}` : '').filter(Boolean).join(' ');
    return opt('s' + j.id, `#${j.id} · ${d(j.started_at || j.created_at)} · ${fmtN(j.new)} new${g ? ' (' + g + ')' : ''} · ${what}`, cur)
      + (j.again ? opt('a' + j.id, `#${j.id} · ${d(j.started_at || j.created_at)} · ${fmtN(j.again)} found again (already in list)`, cur) : '');
  }).join('') + (r.other ? `<option disabled>${fmtN(r.other)} more were added by hand or imported</option>` : '');
  sel.onchange = e => { const v = e.target.value; delete q.session; delete q.again;
    if (v[0] === 's') q.session = v.slice(1); else if (v[0] === 'a') q.again = v.slice(1); changed(); };
}
function hiddenFilterCount() { return ['city', 'state', 'country', 'min_rating', 'min_reviews', 'source', '_more'].filter(k => S.lq[k]).length; }
function lqString(extra = {}) {
  const p = new URLSearchParams(); Object.entries({ ...S.lq, ...extra }).forEach(([k, v]) => { if (v !== '' && v != null && !k.startsWith('_')) p.set(k, v); }); return p.toString();
}
async function loadLeads() {
  const r = await api('/api/leads?' + lqString());
  $('#l-total').textContent = `${fmtN(r.total)} lead(s)`;
  const cols = [['', ''], ['name', 'Business'], ['score', 'Score'], ['reviews', 'Rating'], ['stage', 'Stage'], ['city', 'City'], ['', 'Contact'], ['followup', 'Next step']];
  const allOn = r.rows.length && r.rows.every(l => S.sel.has(l.id));
  $('#l-tbl').innerHTML = `<thead><tr><th style="width:30px"><input type="checkbox" id="selall" ${allOn ? 'checked' : ''}></th>${cols.slice(1).map(([k, l]) => `<th class="${k ? 'sort' : ''}" data-s="${k}">${l}${S.lq.sort === k ? (S.lq.dir === 'asc' ? ' ↑' : ' ↓') : ''}</th>`).join('')}</tr></thead>
  <tbody>${r.rows.map(l => `<tr class="${S.sel.has(l.id) ? 'sel' : ''}">
    <td><input type="checkbox" data-sel="${l.id}" ${S.sel.has(l.id) ? 'checked' : ''}></td>
    <td><span class="star ${l.starred ? 'on' : ''}" data-star="${l.id}">★</span> <span class="nm" data-lead="${l.id}">${esc(l.name)}</span>
      <div class="sub">${esc(seg(l.segment))}${l.category ? ' · ' + esc(l.category) : ''}${l.tags ? ' · #' + esc(l.tags).replace(/,\s*/g, ' #') : ''}</div></td>
    <td>${scoreBar(l)}</td><td class="small" style="white-space:nowrap">${stars(l.rating, l.reviews)}</td><td>${stageChip(l.stage)}</td>
    <td>${esc(l.city || '')}<div class="sub">${esc(l.country && l.country !== 'India' ? l.country : (l.state || ''))}</div></td>
    <td class="small">${l.phone ? `<a href="tel:${esc(l.phone)}">${esc(l.phone_display)}</a>${l.phone_type === 'mobile' ? ' <span title="mobile"><i class="ico ico-phone"></i> </span>' : ''}` : '<span class="muted">no phone</span>'}
      <div style="max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${l.email ? `<span class="${l.email_status === 'bounced' ? 'muted' : ''}" title="${esc(l.email)} (${esc(l.email_status)})"><i class="ico ico-mail"></i> ${esc(l.email)}</span>` : (l.website ? `<span class="muted"><i class="ico ico-globe"></i> ${esc(l.domain || '')}</span>` : '')}</div></td>
    <td class="small" style="white-space:nowrap">${l.next_followup_at ? `<span style="color:${dt(l.next_followup_at) < new Date() ? 'var(--red);font-weight:600' : 'inherit'}">◷ ${fmtDate(l.next_followup_at)}</span>` : ''}
      <div>${planBadge(l, true) || `<span class="muted">${l.last_contacted_at ? 'contacted ' + ago(l.last_contacted_at) : 'not contacted yet'}</span>`}</div></td></tr>`).join('')}</tbody>`;
  if (!r.rows.length) $('#l-tbl').innerHTML += `<tr><td colspan="8"><div class="empty">${S.lq.search ? `<b>No Results for “${esc(S.lq.search)}”</b>Check the spelling or try a new search.` : `<b>No Leads Match</b><a href="#/find">Find leads</a> or <a href="#/import">import a list</a>.`}</div></td></tr>`;
  $$('#l-tbl th.sort').forEach(th => th.onclick = () => { const k = th.dataset.s; S.lq.dir = S.lq.sort === k && S.lq.dir === 'desc' ? 'asc' : 'desc'; S.lq.sort = k; loadLeads(); });
  $$('#l-tbl tbody tr').forEach(tr => tr.onclick = e => {
    if (e.target.closest('input, a, .star, button, select, [data-lead]')) return;
    const nm = $('[data-lead]', tr); if (nm) openLead(+nm.dataset.lead);
  });
  $$('[data-sel]').forEach(c => c.onchange = () => { const id = +c.dataset.sel; c.checked ? S.sel.add(id) : S.sel.delete(id); c.closest('tr').classList.toggle('sel', c.checked); renderBulk(r.total); });
  $('#selall').onchange = e => { r.rows.forEach(l => e.target.checked ? S.sel.add(l.id) : S.sel.delete(l.id)); loadLeads(); };
  $$('[data-star]').forEach(s => s.onclick = async () => { const on = !s.classList.contains('on'); await api(`/api/leads/${s.dataset.star}`, { method: 'PATCH', body: { starred: on ? 1 : 0 } }); s.classList.toggle('on', on); });
  const pages = Math.ceil(r.total / r.per_page);
  $('#l-pager').innerHTML = pages > 1 ? `<button class="btn sm" ${r.page <= 1 ? 'disabled' : ''} id="pg-prev"><i class="ico ico-back"></i> Prev</button><span>Page ${r.page} of ${pages}</span><button class="btn sm" ${r.page >= pages ? 'disabled' : ''} id="pg-next">Next →</button>
    <select id="pg-per">${[50, 100, 250, 500].map(n => opt(n, n + ' per page', r.per_page)).join('')}</select>` : '';
  if (pages > 1) { $('#pg-prev').onclick = () => { S.lq.page--; loadLeads(); }; $('#pg-next').onclick = () => { S.lq.page++; loadLeads(); }; $('#pg-per').onchange = e => { S.lq.per_page = +e.target.value; S.lq.page = 1; loadLeads(); }; }
  renderBulk(r.total);
}
function renderBulk(total) {
  const n = S.sel.size; const b = $('#bulk'); if (!b) return;
  if (!n) { b.innerHTML = ''; return; }
  b.innerHTML = `<div class="bulkbar"><b>${n} selected</b>
    <select id="b-stage" class="btn sm"><option value="">Move to stage…</option>${stageOptions('')}</select>
    <button class="btn sm" data-b="call"><i class="ico ico-phone"></i> Call These</button><button class="btn sm" data-b="enroll"><i class="ico ico-mail"></i> Add to Email Sequence</button>
    <button class="btn sm" data-b="tag"><i class="ico ico-tag"></i> Tag</button><select id="b-seg" class="btn sm"><option value="">Set segment…</option>${segOptions('')}</select>
    <button class="btn sm" data-b="enrich"><i class="ico ico-refresh"></i> Enrich</button><button class="btn sm" data-b="xcheck" title="Look these up on IndiaMART (and JustDial) for GST, TrustSEAL, ratings"><i class="ico ico-check"></i> Cross-Check</button><button class="btn sm" data-b="export"><i class="ico ico-download"></i> Export</button><button class="btn sm" data-b="callsheet"><i class="ico ico-print"></i> Call Sheet</button>
    ${n >= 2 ? '<button class="btn sm" data-b="merge"><i class="ico ico-merge"></i> Merge</button>' : ''}<button class="btn sm" data-b="dnc"><i class="ico ico-block"></i> Do Not Contact</button><button class="btn sm" data-b="delete"><i class="ico ico-trash"></i> Delete</button>
    <span class="spacer"></span><a style="cursor:pointer" data-b="all">Select all ${fmtN(total)} matching</a><a style="color:var(--label-2);cursor:pointer" data-b="none">Clear</a></div>`;
  const ids = () => [...S.sel];
  const done = (msg) => { toast(msg); S.sel.clear(); loadLeads(); };
  $('#b-stage').onchange = async e => { if (!e.target.value) return; await api('/api/leads/bulk', { body: { ids: ids(), action: 'stage', value: e.target.value } }); done('Stage updated'); };
  $('#b-seg').onchange = async e => { if (!e.target.value) return; await api('/api/leads/bulk', { body: { ids: ids(), action: 'segment', value: e.target.value } }); done('Segment updated'); };
  $$('[data-b]', b).forEach(el => el.onclick = async () => {
    const a = el.dataset.b;
    if (a === 'none') { S.sel.clear(); loadLeads(); }
    else if (a === 'all') { const r = await api('/api/leads?' + lqString({ ids_only: 1 })); r.ids.forEach(i => S.sel.add(i)); loadLeads(); }
    else if (a === 'call') { S.callIds = ids(); location.hash = '#/call/selected'; }
    else if (a === 'export') { location.href = '/api/export?ids=' + ids().join(',') + '&format=xlsx'; }
    else if (a === 'callsheet') { callSheetDialog(ids()); }
    else if (a === 'enrich') { const r = await api('/api/leads/bulk', { body: { ids: ids(), action: 'enrich' } }); done(`Enriching ${r.count} lead(s) in the background — see Find leads → jobs`); }
    else if (a === 'xcheck') {
      modal('Cross-Check on Indian Directories', `<p>Look up the ${n} selected lead(s) on <b>IndiaMART</b> to add GST number, TrustSEAL, nature of business, contact person and IndiaMART rating. Leads outside India are skipped.</p><label class="check"><input type="checkbox" id="xc-jd"> Also check <b>JustDial</b> (adds a second rating &amp; review count)</label><p class="small muted">Runs in the browser window in the background — see Find leads → Search jobs.</p>`,
        [{ label: 'Cancel' }, { label: 'Start Cross-Check', cls: 'pri', onClick: async bg => { await api('/api/leads/bulk', { body: { ids: ids(), action: 'crosscheck', value: $('#xc-jd', bg).checked } }); done('Cross-check started'); } }]);
    }
    else if (a === 'tag') { const v = prompt('Tag(s) to add, comma separated (e.g. "diwali-2026, hot")'); if (v) { await api('/api/leads/bulk', { body: { ids: ids(), action: 'tag', value: v } }); done('Tagged'); } }
    else if (a === 'dnc') { if (await confirmBox(`Mark ${n} lead(s) as do-not-contact? They will be removed from email sequences and call queues.`)) { await api('/api/leads/bulk', { body: { ids: ids(), action: 'dnc' } }); done('Marked do-not-contact'); } }
    else if (a === 'delete') { if (await confirmBox(`Delete ${n} lead(s) permanently, with their history?`, 'Delete', 'red')) { await api('/api/leads/bulk', { body: { ids: ids(), action: 'delete' } }); done('Deleted'); } }
    else if (a === 'merge') { if (await confirmBox(`Merge ${n} leads into the first selected one? Their phones, emails and history are combined.`)) { await api('/api/leads/bulk', { body: { ids: ids(), action: 'merge' } }); done('Merged'); } }
    else if (a === 'enroll') enrollModal(ids());
  });
}
async function enrollModal(ids) {
  const seqs = (await api('/api/sequences')).rows;
  if (!seqs.length) { toast('Create an email sequence first (Email campaigns)', true); return; }
  const es = (await api('/api/settings')).email;
  modal(`Add ${ids.length} lead(s) to an email sequence`, `
    ${!es.username ? '<div class="notice warn">Email is not connected yet. Leads will wait in the sequence until you connect your mailbox in Settings → Email and switch sending on.</div>' : ''}
    ${es.username && !es.sending_enabled ? '<div class="notice warn">Sending is paused. Switch it on in Email campaigns when you are ready.</div>' : ''}
    <div class="field"><label class="f">Sequence</label><select id="en-seq">${seqs.map(s => opt(s.id, s.name + (s.active ? '' : ' (paused)'))).join('')}</select></div>
    <p class="small muted">Leads without an email, on the do-not-contact list, with bounced emails, or already in this sequence are skipped automatically. Emails go out one at a time within your sending window and daily limit, and each lead's sequence stops as soon as they reply.</p>`,
    [{ label: 'Cancel' }, { label: 'Add to Sequence', cls: 'pri', onClick: async bg => { const r = await api('/api/leads/bulk', { body: { ids, action: 'enroll', value: $('#en-seq', bg).value } }); toast(`${r.added} added, ${r.skipped} skipped`); S.sel.clear(); if ($('#l-tbl')) loadLeads(); } }]);
}
// ------------------------------------------------------------------ printable call sheets (PDF) for the sales team
async function downloadSheet(qs) {
  toast('Making the PDF…');
  let r;
  try { r = await fetch('/api/callsheet?' + qs); } catch (e) { toast('Could not reach LeadDesk. Is the app still running?', true); return false; }
  const type = r.headers.get('content-type') || '';
  if (type.includes('application/json')) { const j = await r.json(); toast(j.error || 'Could not make the call sheet', true); return false; }
  if (type.includes('text/html')) { const w = window.open('', '_blank'); if (w) { w.document.write(await r.text()); w.document.close(); } toast('Press Ctrl+P and choose “Save as PDF”', true); return true; }
  const blob = await r.blob(), a = document.createElement('a');
  const name = ((r.headers.get('content-disposition') || '').match(/filename="?([^"]+)"?/) || [])[1] || 'call-sheet.pdf';
  a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove();
  const left = +(r.headers.get('x-left-out') || 0), nos = r.headers.get('x-sheets') || '';
  toast(`Ready: ${r.headers.get('x-leads') || ''} leads${nos ? ` · sheet no. ${nos.split(',').join(', ')}` : ''}${left ? ` (${left} without a phone number left out)` : ''}`);
  return true;
}

// =================================================================== CALL SHEETS (today's calls, results back in, call plan)
const SHEET_RESULTS = [['int', 'Interested', 'var(--green)'], ['sample', 'Wants sample / rates', 'var(--green)'], ['cb', 'Call back', 'var(--orange)'],
  ['na', 'No answer / busy', 'var(--label-2)'], ['ni', 'Not interested', 'var(--red)'], ['wn', 'Wrong number', 'var(--red)']];
routes.sheets = async (id) => {
  if (id) return sheetEntry(+id);
  const m = $('#main');
  const r = await api('/api/sheets');
  let C = { fmt: 'standard', lang: 'en', callers: '', per: 30 };
  try { C = Object.assign(C, JSON.parse(localStorage.getItem('ld.today') || '{}')); } catch (e) { }
  const c = r.counts, p = r.plan;
  m.innerHTML = `<div class="page-h"><h1>Call Sheets</h1><span class="sub">Print today's calls for your team, then type the ticked results back in — LeadDesk plans every next call.</span></div>
  <div class="grid g2">
    <div class="card"><h3>Today's Calls</h3>
      <div class="stats-row">
        <div><b style="color:${c.late ? 'var(--red)' : 'inherit'}">${fmtN(c.due)}</b><span>follow-ups due${c.late ? ` (${fmtN(c.late)} late)` : ''}</span></div>
        <div><b>${fmtN(c.fresh)}</b><span>fresh leads not called yet (A ${fmtN(c.fresh_by_grade.A)} · B ${fmtN(c.fresh_by_grade.B)} · C ${fmtN(c.fresh_by_grade.C)})</span></div>
        <div><b>${fmtN(c.trying)}</b><span>being tried (no answer yet)</span></div></div>
      <p class="small muted" style="margin:10px 0">A sheet has every follow-up that is due first, then fresh A, then B, then C leads (D never), grouped by category. Each row shows its grade, which try it is and when to call (morning or afternoon).</p>
      <div class="row" style="gap:10px;flex-wrap:wrap">
        <label class="small">Callers <input type="text" id="t-callers" value="${esc(C.callers)}" placeholder="e.g. Amit, Rahul (optional)" style="width:220px"></label>
        <label class="small">Leads per caller <input type="number" id="t-per" value="${C.per}" min="5" max="200" style="width:70px"></label></div>
      <div class="row" style="gap:10px;margin-top:8px;flex-wrap:wrap">
        <label class="small">Layout <select id="t-fmt">${[['standard', 'Standard'], ['detailed', 'Detailed'], ['minimal', 'Minimal']].map(([k, l]) => opt(k, l, C.fmt)).join('')}</select></label>
        <label class="small">Language <select id="t-lang">${[['en', 'English'], ['hi', 'हिंदी'], ['both', 'English + हिंदी']].map(([k, l]) => opt(k, l, C.lang)).join('')}</select></label>
        <span class="spacer"></span><button class="btn" id="t-prev">Preview</button><button class="btn pri" id="t-go"><i class="ico ico-print"></i> Print Today's Sheets</button></div>
      <p class="small muted" style="margin:8px 0 0">Fresh leads follow your Leads page filters (e.g. only grade A + B, or one category). Leads that are Won, Lost, stopped or do-not-call are never included.</p>
    </div>
    <div class="card"><h3>The Call Plan <span class="small muted" style="font-weight:400">— effort by grade, for leads that don't pick up</span></h3>
      ${['A', 'B', 'C'].map(g => { const p = r.plans[g]; return `<div class="plan-row"><span class="gb g${g}">${g}</span><div class="plan-steps">
        ${r.described[g].map((d, i) => `<span${i + 1 === p.wa_after ? ' class="wa-after"' : ''}><b>Try ${i + 1}${i + 1 === p.wa_after ? ' + WhatsApp' : ''}</b>${esc(d)}</span>`).join('')}
        ${p.rest_days && p.retry.length ? `<span class="rest"><b>Rest</b>${p.rest_days} days</span><span><b>+${p.retry.length} tries</b>after rest</span>` : ''}<span class="stop"><b>Stop</b></span></div></div>`; }).join('')}
      <div class="plan-row"><span class="gb gD">D</span><div class="small muted" style="padding-top:6px">Never called, printed or messaged — kept in your list and looked at again only if their details change. ${c.skipped_d ? `<b>${fmtN(c.skipped_d)}</b> leads skipped.` : ''}</div></div>
      <p class="small muted" style="margin:10px 0 6px"><i class="ico ico-chat"></i> = one plain WhatsApp introduction after that try is missed. Main calling time <b>3–5:30 pm</b>, backup <b>10–11 am</b> (Indian pickup is lowest 11 am–3 pm); Saturdays mornings only; no Sundays or the lead's weekly closing day. “Busy” is redialled ~2 h later and doesn't use up a try. Enquiries (tag <i>enquiry</i>) always get the A plan.
        Why: 93% of leads that became customers were first reached by the 6th call; for cold lists the sweet spot is ~3 tries, 1–2 days apart — so effort falls with the grade.</p>
      <p class="small" style="margin:6px 0">Right now: <b>${fmtN(c.resting)}</b> resting · <b>${fmtN(c.stopped)}</b> stopped (<a href="#/leads">see Leads</a>)</p>
      <details class="adv"><summary>Change a plan</summary><div style="margin-top:8px">
        <div class="small muted" style="margin-bottom:6px">Write each try as day + M (morning) or A (afternoon), e.g. <code>1M 1A 3A 5M</code>. Day 1 = the first call.</div>
        ${['A', 'B', 'C'].map(g => { const p = r.plans[g]; return `<div class="row" style="gap:8px;margin-bottom:6px;align-items:center"><b style="width:18px">${g}</b>
          <input type="text" id="cp-steps-${g}" value="${p.steps.join(' ')}" style="width:190px" title="Tries">
          <label class="small">rest <input type="number" id="cp-rest-${g}" value="${p.rest_days}" min="0" max="365" style="width:60px"> days</label>
          <label class="small">then <input type="text" id="cp-retry-${g}" value="${p.retry.join(' ')}" style="width:80px" placeholder="—"></label>
          <button class="btn sm" data-cps="${g}">Save ${g}</button></div>`; }).join('')}
        <div class="row" style="margin-top:8px"><span class="spacer"></span><button class="btn sm" id="cp-def">Back to the Research Plans</button></div></div></details>
    </div>
  </div>
  <div class="card" style="margin-top:12px"><h3>Printed Sheets <span class="small muted" style="font-weight:400">— when a sheet comes back, open it and tick the results</span></h3>
    ${r.rows.length ? `<table class="tbl"><thead><tr><th>No.</th><th>Printed</th><th>Caller</th><th>Kind</th><th>Leads</th><th>Results</th><th></th></tr></thead><tbody>
      ${r.rows.map(x => `<tr><td><b>${x.id}</b></td><td>${fmtDate(x.created_at)}</td><td>${esc(x.caller || '—')}</td><td class="small">${x.kind === 'today' ? "Today's calls" : 'From Leads page'} · ${esc(x.fmt)}</td><td>${x.n}</td>
        <td>${x.entered_at ? `<span style="color:var(--green)">✓ entered ${ago(x.entered_at)}</span>` : '<span class="muted">not yet</span>'}</td>
        <td style="text-align:right"><a class="btn sm ${x.entered_at ? '' : 'pri'}" href="#/sheets/${x.id}">${x.entered_at ? 'Open' : 'Enter results'}</a></td></tr>`).join('')}</tbody></table>`
      : '<div class="empty">No sheets printed yet. Print today’s calls above, or use Call Sheets on the Leads page.</div>'}
  </div>`;
  const qs = () => {
    C = { fmt: $('#t-fmt').value, lang: $('#t-lang').value, callers: $('#t-callers').value.trim(), per: Math.max(5, Math.min(200, +$('#t-per').value || 30)) };
    try { localStorage.setItem('ld.today', JSON.stringify(C)); } catch (e) { }
    return lqString({ page: '', per_page: '', ids: '' }) + `&today=1&per_caller=${C.per}&fmt=${C.fmt}&lang=${C.lang}&callers=${encodeURIComponent(C.callers)}`;
  };
  $('#t-prev').onclick = () => window.open('/api/callsheet?' + qs() + '&as=html', '_blank');
  $('#t-go').onclick = async () => { if (await downloadSheet(qs())) routes.sheets(); };
  const savePlan = async body => { await api('/api/callplan', { body }); toast('Call plan saved — it applies from the next call'); routes.sheets(); };
  $$('[data-cps]').forEach(b => b.onclick = () => { const g = b.dataset.cps; savePlan({ grade: g, steps: $('#cp-steps-' + g).value, rest_days: +$('#cp-rest-' + g).value, retry: $('#cp-retry-' + g).value }); });
  $('#cp-def').onclick = () => savePlan({ reset: 'all' });
};
async function sheetEntry(id) {
  const m = $('#main');
  const r = await api(`/api/sheets/${id}`);
  const sh = r.sheet;
  const R = {};   // lead id -> {result, tries, followup_at, note}
  m.innerHTML = `<div class="page-h"><h1>Sheet no. ${sh.id}</h1><span class="sub">${esc(sh.caller || 'No caller name')} · printed ${fmtDate(sh.created_at)} · ${r.rows.length} leads${sh.entered_at ? ` · <span style="color:var(--green)">results entered ${ago(sh.entered_at)}</span>` : ''}</span>
    <div class="right"><a class="btn" href="#/sheets"><i class="ico ico-back"></i> All Sheets</a></div></div>
    ${sh.entered_at ? '<div class="notice warn">Results for this sheet were already entered. Entering them again logs the calls a second time — only do this for rows you missed.</div>' : ''}
    <div class="card"><p class="small muted" style="margin-top:0">Go down the paper sheet: tap what was ticked for each row (rows left empty are skipped — not called). Set <b>When</b> to the M / A they ticked, so LeadDesk learns which hours work. For “Call back”, add the date they gave. If they called twice that day, set Tries to 2.</p>
    <table class="tbl entry"><thead><tr><th>#</th><th>Business</th><th>Result</th><th>When</th><th>Tries</th><th>Next call</th><th>Note</th></tr></thead><tbody>
    ${r.rows.map(x => x.gone ? `<tr><td>${x.n}</td><td colspan="5" class="muted">${esc(x.name)}</td></tr>` : `<tr data-id="${x.id}"><td class="muted">${x.n}</td>
      <td><b>${esc(x.name)}</b><div class="small muted">${esc(x.phone || '')} · ${esc(x.city || '')} · ${x.plan && x.plan.label ? esc(x.plan.label) : esc(x.stage || '')}</div></td>
      <td><div class="res-pick">${SHEET_RESULTS.map(([k, l]) => `<button class="rp" data-r="${k}" title="${l}">${l}</button>`).join('')}</div></td>
      <td><select class="e-when" style="width:96px" title="When the call was made (ticked M / A on the sheet)"><option value="M" ${x.window === 'M' ? 'selected' : ''}>Morning</option><option value="A" ${x.window !== 'M' ? 'selected' : ''}>Afternoon</option><option value="">Not sure</option></select></td>
      <td><select class="e-tries" style="width:54px"><option>1</option><option>2</option><option>3</option></select></td>
      <td><input type="date" class="e-fu" style="width:140px"></td>
      <td><input type="text" class="e-note" placeholder="e.g. owner back Monday" style="width:100%"></td></tr>`).join('')}</tbody></table>
    <div class="row" style="margin-top:12px"><span id="e-count" class="muted small"></span><span class="spacer"></span><button class="btn pri" id="e-save">Save Results</button></div></div>`;
  const count = () => { const n = Object.values(R).filter(x => x.result).length; $('#e-count').textContent = `${n} of ${r.rows.length} rows filled`; };
  $$('tr[data-id]').forEach(tr => {
    const id = +tr.dataset.id;
    $$('.rp', tr).forEach(b => b.onclick = () => {
      const on = !b.classList.contains('on');
      $$('.rp', tr).forEach(x => x.classList.remove('on')); if (on) b.classList.add('on');
      R[id] = Object.assign(R[id] || {}, { result: on ? b.dataset.r : null }); count();
    });
  });
  count();
  $('#e-save').onclick = async () => {
    const results = $$('tr[data-id]').map(tr => {
      const x = R[+tr.dataset.id]; if (!x || !x.result) return null;
      const fu = $('.e-fu', tr).value;
      return { lead_id: +tr.dataset.id, result: x.result, when: $('.e-when', tr).value, tries: +$('.e-tries', tr).value, note: $('.e-note', tr).value, followup_at: fu ? fu + ' 16:00:00' : '' };
    }).filter(Boolean);
    if (!results.length) { toast('Tap a result on at least one row', true); return; }
    $('#e-save').disabled = true;
    const j = await api(`/api/sheets/${id}/results`, { body: { results } });
    toast(`Saved ${j.saved} result(s) — next calls are planned`); location.hash = '#/sheets';
  };
}
function callSheetDialog(ids) {
  let C = { fmt: 'standard', lang: 'en', callers: '' };
  try { C = Object.assign(C, JSON.parse(localStorage.getItem('ld.callsheet') || '{}')); } catch (e) { }
  const fromSel = ids && ids.length;
  const total = ($('#l-total') && $('#l-total').textContent) || '';
  const formats = [
    ['standard', 'Standard', 'For everyday calling', 'A4 sideways · about 8 a page · business, contact person, area, phone · boxes for 3 tries and the result · next call date · notes'],
    ['detailed', 'Detailed', 'For important leads', 'A4 upright · 4 a page · contact person, all numbers, address, Google rating, last call and notes · result boxes and space for monthly need'],
    ['minimal', 'Minimal', 'For quick calling rounds', 'A4 upright · about 25 a page · only business, city, phone, a “called” box and a notes line'],
  ];
  const body = `<p style="margin-top:0">${fromSel ? `The <b>${ids.length}</b> lead${ids.length > 1 ? 's' : ''} you ticked` : `The leads matching your current filters <span class="muted">(${esc(total)})</span>`}, grouped by category, best leads first.
      Leads that are <b>Won</b>, <b>Lost / not interested</b>, grade <b>D</b>, stopped, marked do-not-call or without a phone number are left out.</p>
    <div class="cs-fmts">${formats.map(([k, l, w, d]) => `<label class="cs-fmt ${C.fmt === k ? 'on' : ''}"><input type="radio" name="cs-fmt" value="${k}" ${C.fmt === k ? 'checked' : ''}>
      <b>${l}</b> <span class="muted small">— ${w}</span><div class="small muted" style="margin-top:4px">${d}</div></label>`).join('')}</div>
    <div class="row" style="margin-top:14px;align-items:center"><b style="width:110px">Language</b>
      <div class="chips" id="cs-lang">${[['en', 'English'], ['hi', 'हिंदी (Hindi)'], ['both', 'English + हिंदी']].map(([k, l]) => `<span class="chip ${C.lang === k ? 'on' : ''}" data-l="${k}">${l}</span>`).join('')}</div></div>
    <div class="row" style="margin-top:12px;align-items:flex-start"><b style="width:110px;padding-top:8px">Callers</b>
      <div style="flex:1"><input type="text" id="cs-callers" value="${esc(C.callers)}" placeholder="Optional, e.g. Amit, Rahul, Pooja" style="width:100%">
      <div class="small muted" style="margin-top:4px">Leave empty for one sheet. With names, the leads are shared out fairly (each gets a similar mix of good leads) and every caller gets their own pages with their name on top.</div></div></div>`;
  const qs = () => {
    C.fmt = $('input[name=cs-fmt]:checked', bg).value; C.callers = $('#cs-callers', bg).value.trim();
    try { localStorage.setItem('ld.callsheet', JSON.stringify(C)); } catch (e) { }
    const base = fromSel ? 'ids=' + ids.join(',') + '&sort=score&dir=desc' : lqString({ page: '', per_page: '' });
    return `${base}&fmt=${C.fmt}&lang=${C.lang}&callers=${encodeURIComponent(C.callers)}`;
  };
  const bg = modal('Call Sheets for Your Sales Team', body, [
    { label: 'Preview', onClick: () => { window.open('/api/callsheet?' + qs() + '&as=html', '_blank'); return false; } },
    { label: 'Download PDF', cls: 'pri', onClick: async () => (await downloadSheet(qs())) ? undefined : false },
  ]);
  $$('input[name=cs-fmt]', bg).forEach(i => i.onchange = () => $$('.cs-fmt', bg).forEach(l => l.classList.toggle('on', $('input', l).checked)));
  $$('#cs-lang [data-l]', bg).forEach(c => c.onclick = () => { C.lang = c.dataset.l; $$('#cs-lang .chip', bg).forEach(x => x.classList.toggle('on', x === c)); });
}
function exportLeads() {
  modal('Export Leads', `<p>Exports the leads matching your current filters (${$('#l-total')?.textContent || ''}).</p>`,
    [{ label: 'CSV', onClick: () => { location.href = '/api/export?' + lqString({ format: 'csv' }); } },
    { label: 'Excel (.xlsx)', cls: 'pri', onClick: () => { location.href = '/api/export?' + lqString({ format: 'xlsx' }); } }]);
}
async function duplicates() {
  const r = await api('/api/duplicates');
  const box = document.createElement('div');
  box.innerHTML = r.groups.length ? r.groups.map((g, i) => `<div class="card" style="margin-bottom:10px;padding:12px"><div class="row small muted" style="margin-bottom:6px">Possible duplicates — ${esc(g.reason)}: <b>${esc(g.key)}</b></div>
    ${g.leads.map((l, j) => `<label class="contact-line"><input type="radio" name="keep${i}" value="${l.id}" ${j === 0 ? 'checked' : ''}> ${gradeChip(l)} <b>${esc(l.name)}</b> <span class="muted small">${esc(l.city || '')} · ${esc(l.phone_display || '')} · ${esc(l.email || '')} · ${stageChip(l.stage)}</span></label>`).join('')}
    <div class="row"><span class="spacer"></span><button class="btn sm pri" data-g="${i}">Merge into Selected</button></div></div>`).join('') : '<div class="empty"><b>No Duplicates</b>Every lead is listed once.</div>';
  const bg = modal('Duplicate Finder', box, [], true);
  $$('[data-g]', box).forEach(b => b.onclick = async () => {
    const g = r.groups[+b.dataset.g]; const keep = +$(`input[name=keep${b.dataset.g}]:checked`, box).value;
    await api('/api/duplicates/merge', { body: { keep, ids: g.ids.filter(x => x !== keep) } }); b.closest('.card').remove(); toast('Merged');
    if ($('#l-tbl')) loadLeads();
  });
}

// =================================================================== LEAD DRAWER
document.addEventListener('click', e => { const el = e.target.closest('[data-lead]'); if (el) { e.preventDefault(); openLead(+el.dataset.lead); } });
$('#scrim').onclick = closeLead;
document.addEventListener('keydown', e => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 'f') {
    const q = $('#main input[type=search], #main #q-search, #main input[placeholder^="Search"]');
    if (q) { e.preventDefault(); q.focus(); q.select(); return; }
  }
  if (mod && e.key === ',') { e.preventDefault(); location.hash = '#/settings'; return; }
  if (e.key !== 'Escape') return;
  const mods = $$('.modal-bg'); if (mods.length) { mods[mods.length - 1].remove(); return; }
  if ($('#drawer').classList.contains('open')) closeLead();
});
function closeLead() { $('#drawer').classList.remove('open'); $('#scrim').classList.remove('on'); S.openLead = null; if ($('#l-tbl')) loadLeads(); if ($('#kanban')) routes.pipeline(); }
async function openLead(id) {
  S.openLead = id;
  $('#drawer').classList.add('open'); $('#scrim').classList.add('on');
  $('#drawer').innerHTML = '<div class="db">Loading…</div>';
  const l = (await api(`/api/leads/${id}`)).lead;
  renderLead(l);
}
const ACT_ICON = Object.fromEntries(Object.entries({ call: 'phone', email: 'mail', whatsapp: 'chat', note: 'edit', meeting: 'user', sample: 'box', stage: 'arrow', system: 'gear', reply: 'reply' }).map(([k, v]) => [k, `<i class="ico ico-${v}"></i>`]));
function renderLead(l) {
  const d = $('#drawer');
  const outcomes = S.meta.outcomes;
  const sig = Object.entries(l.signals || {}).map(([k, v]) => `<span class="badge" title="${esc(k)}">${esc(v)}</span>`).join(' ');
  const soc = Object.entries(l.socials || {}).map(([k, v]) => `<a href="${esc(v)}" target="_blank">${esc(k)}</a>`).join(' · ');
  const bd = l.score_breakdown || [];
  const grp = g => bd.filter(x => x[2] === g).map(x => `<li><span>${esc(x[0])}</span><span class="p ${x[1] < 0 ? 'neg' : 'pos'}">${x[1] > 0 ? '+' : ''}${x[1]}</span></li>`).join('');
  d.innerHTML = `<div class="dh"><div class="row"><span class="star ${l.starred ? 'on' : ''}" id="d-star" style="font-size:20px">★</span>
      <h2 style="margin:0;font-size:19px">${esc(l.name)}</h2><button class="x" id="d-close">×</button></div>
      <div class="row" style="margin-top:6px">${scoreBar(l)}<span class="badge">${esc(seg(l.segment))}</span>
        <select id="d-stage" style="padding:3px 8px">${stageOptions(l.stage)}</select>
        ${l.do_not_contact ? '<span class="badge" style="background:var(--redbg);color:var(--red)">Do not contact</span>' : ''}
        ${planBadge(l)}<span class="spacer"></span><span class="small muted">${(l.sources || []).map(srcLabel).join(' + ')} · added ${ago(l.created_at)}</span></div>
      <div class="row" style="margin-top:10px">
        ${l.phone ? `<a class="btn pri" href="tel:${esc(l.phone)}"><i class="ico ico-phone"></i> Call ${esc(l.phone_display)}</a>` : ''}
        ${l.wa ? `<button class="btn wa" id="d-wa"><i class="ico ico-chat"></i> WhatsApp</button>` : ''}
        ${l.email ? `<button class="btn" id="d-mail"><i class="ico ico-mail"></i> Email</button>` : ''}
        ${l.website ? `<a class="btn" href="${esc(l.website)}" target="_blank"><i class="ico ico-globe"></i> Website</a>` : ''}
        ${l.source_url ? `<a class="btn ghost" href="${esc(l.source_url)}" target="_blank"><i class="ico ico-external"></i> Listing</a>` : ''}
        <span class="spacer"></span>${(l.country || 'India') === 'India' ? `<button class="btn ghost" id="d-xc" title="Look them up on IndiaMART / JustDial for GST, TrustSEAL and a second rating"><i class="ico ico-check"></i> Cross-Check${l.crosschecked_at ? ' again' : ''}</button>` : ''}<button class="btn ghost" id="d-enrich" title="Visit their website for emails / phones"><i class="ico ico-refresh"></i> Enrich</button><button class="btn ghost" id="d-edit"><i class="ico ico-edit"></i> Edit</button><button class="btn ghost red" id="d-del"><i class="ico ico-trash"></i> </button></div></div>
  <div class="db">
    <div class="grid g2">
      <div class="card"><h3>Contact</h3>
        <div class="contact-line"><span class="k">Person</span>${esc(l.contact_person || '—')}${l.designation ? ` <span class="muted small">(${esc(l.designation)})</span>` : ''}</div>
        <div class="contact-line"><span class="k">Hing buyer?</span><select id="d-rel" style="padding:2px 6px">${opt('', 'Decide automatically', l.relevant ?? '')}${opt(1, 'Yes — a buyer', l.relevant ?? '')}${opt(0, 'No — not a buyer (grade D)', l.relevant ?? '')}</select>
          <div class="muted small" style="margin-top:2px">${esc(((bd.find(x => x[2] === 'flag' && /hing buyer|Unclear|Probably/i.test(x[0])) || [''])[0]))}</div></div>
        <div class="contact-line"><span class="k">Closed on</span><select id="d-off" style="padding:2px 6px">${opt('', 'Open every day (Sunday off)', l.weekly_off ?? '')}${['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'].map((d, i) => opt(i, d, l.weekly_off ?? '')).join('')}</select> <span class="muted small">no calls planned that day</span></div>
        <div class="contact-line"><span class="k">Phone</span>${l.phone ? `<a href="tel:${esc(l.phone)}">${esc(l.phone_display)}</a> <span class="muted small">${esc(l.phone_type || '')}</span>` : '—'}</div>
        ${l.phone2 ? `<div class="contact-line"><span class="k">Phone 2</span><a href="tel:${esc(l.phone2)}">${esc(l.phone2_display)}</a></div>` : ''}
        <div class="contact-line"><span class="k">Email</span>${l.email ? `${esc(l.email)} <span class="badge">${esc(l.email_status)}</span>` : '—'}</div>
        ${l.email2 ? `<div class="contact-line"><span class="k">Email 2</span>${esc(l.email2)}</div>` : ''}
        <div class="contact-line"><span class="k">Address</span><span>${esc(fullAddress(l))}</span></div>
        ${l.gstin ? `<div class="contact-line"><span class="k">GSTIN</span><span class="mono">${esc(l.gstin)}</span></div>` : ''}
        ${l.category ? `<div class="contact-line"><span class="k">Category</span>${esc(l.category)}</div>` : ''}
        ${Object.keys(l.ratings || {}).length ? `<div class="contact-line"><span class="k">Ratings</span><span>${Object.entries(l.ratings).map(([k, v]) => `${stars(v.rating, v.reviews)} <span class="small muted">${esc(srcLabel(k))}</span>`).join(' &nbsp;·&nbsp; ')}</span></div>` : (l.rating ? `<div class="contact-line"><span class="k">Rating</span>${stars(l.rating, l.reviews)}</div>` : '')}
        ${soc ? `<div class="contact-line"><span class="k">Social</span>${soc}</div>` : ''}
        ${sig ? `<div style="margin-top:6px">${sig}</div>` : ''}
        ${l.description ? `<div class="small muted" style="margin-top:8px;max-height:90px;overflow:auto">${esc(l.description)}</div>` : ''}
      </div>
      <div class="card why"><h3>Why This Score <small>${l.score}/100 · grade ${l.grade}</small></h3>
        <div class="small muted">Fit ${l.fit_score}/40</div><ul>${grp('fit')}</ul>
        <div class="small muted" style="margin-top:6px">Reputation ${l.rep_score ?? 0}/11 <span title="Review count shows how busy/big they are; stars are smoothed so a 5★ from 3 reviews doesn't beat 4.5★ from 900">ⓘ</span></div><ul>${grp('reputation')}</ul>
        <div class="small muted" style="margin-top:6px">Reachability ${l.reach_score}/15</div><ul>${grp('reach')}</ul>
        <div class="small muted" style="margin-top:6px">Engagement ${l.engagement_score}</div><ul>${grp('engagement') || '<li class="muted">No responses logged yet</li>'}</ul>
      </div>
    </div>
    <div class="card" style="margin-top:12px"><h3>Deal</h3><div class="form-grid">
      <div class="field"><label class="f">Monthly hing need (kg)</label><input type="number" id="d-kg" value="${l.monthly_volume_kg ?? ''}"></div>
      <div class="field"><label class="f">Deal value (₹ / month)</label><input type="number" id="d-val" value="${l.deal_value ?? ''}"></div>
      <div class="field"><label class="f">Product interest</label><input type="text" id="d-prod" value="${esc(l.product_interest || '')}" placeholder="Hing Powder / Dana / Premium"></div>
      <div class="field"><label class="f">Price quoted</label><input type="text" id="d-price" value="${esc(l.price_quoted || '')}" placeholder="e.g. ₹2,400/kg"></div>
      <div class="field"><label class="f">Tags</label><input type="text" id="d-tags" value="${esc(l.tags || '')}" placeholder="comma separated"></div>
      <div class="field"><label class="f">Next follow-up</label><input type="datetime-local" id="d-fu" value="${l.next_followup_at ? l.next_followup_at.replace(' ', 'T').slice(0, 16) : ''}"></div>
      <div class="field full"><label class="f">Notes</label><textarea id="d-notes" rows="2">${esc(l.notes || '')}</textarea></div>
    </div><div class="row"><span class="spacer"></span><button class="btn sm pri" id="d-savedeal">Save</button></div></div>
    <div class="card" style="margin-top:12px"><h3>Log an Interaction</h3>
      <div class="tabs" id="d-acttype">${[['call', 'Call'], ['whatsapp', 'WhatsApp'], ['meeting', 'Meeting'], ['sample', 'Sample Sent'], ['note', 'Note']].map(([k, v], i) => `<a href="#" data-t="${k}" class="${i === 0 ? 'on' : ''}">${v}</a>`).join('')}</div>
      <div class="outcomes" id="d-out">${outcomes.map(o => `<span class="chip" data-o="${o.key}">${esc(o.label)}</span>`).join('')}</div>
      <textarea id="d-body" rows="2" placeholder="What happened? (who you spoke to, what they buy, price, etc.)" style="margin-top:8px"></textarea>
      <div class="row" style="margin-top:8px"><span class="small muted">Follow up:</span>
        <select id="d-fumode">${opt('auto', 'Automatic (based on outcome)')}${opt('none', 'No follow-up')}${opt('1', 'Tomorrow')}${opt('3', 'In 3 days')}${opt('7', 'In a week')}${opt('30', 'In a month')}${opt('custom', 'Pick date…')}</select>
        <input type="datetime-local" id="d-fudt" hidden><span class="spacer"></span><button class="btn pri" id="d-log">Save</button></div>
    </div>
    <div class="card" style="margin-top:12px"><h3>Tasks</h3><div id="d-tasks">${(l.tasks || []).map(t => `<div class="contact-line"><input type="checkbox" data-task="${t.id}" ${t.done ? 'checked' : ''}><span style="${t.done ? 'text-decoration:line-through;color:var(--ink3)' : ''}">${esc(t.title)}</span><span class="spacer"></span><span class="small ${!t.done && dt(t.due_at) < new Date() ? '' : 'muted'}" style="${!t.done && dt(t.due_at) < new Date() ? 'color:var(--red)' : ''}">${fmtDate(t.due_at)}</span><button class="btn sm ghost" data-deltask="${t.id}">×</button></div>`).join('') || '<div class="muted small">No tasks</div>'}</div>
      <div class="row" style="margin-top:8px"><input type="text" id="d-tt" placeholder="New task, e.g. Send rate list" style="flex:1"><input type="datetime-local" id="d-tdue" value="${localISO(new Date(Date.now() + 86400000)).slice(0, 11)}11:00"><button class="btn sm" id="d-tadd">Add</button></div></div>
    ${(l.enrollments || []).length ? `<div class="card" style="margin-top:12px"><h3>Email Sequences</h3>${l.enrollments.map(e => `<div class="contact-line"><b>${esc(e.seq_name)}</b><span class="badge">${esc(e.status)}</span><span class="small muted">step ${e.step_index + 1}${e.next_send_at && e.status === 'active' ? ' · next ' + fmtDate(e.next_send_at) : ''}</span><span class="spacer"></span>${e.status === 'active' ? `<button class="btn sm" data-enstop="${e.id}">Stop</button>` : ''}</div>`).join('')}</div>` : ''}
    <div class="card" style="margin-top:12px"><h3>History</h3><ul class="tl">${(l.activities || []).map(a => `<li><div class="ic">${ACT_ICON[a.type] || '•'}</div><div style="flex:1;min-width:0">
      <div class="ttl">${esc(a.type === 'stage' ? 'Stage: ' + a.subject : (a.type[0].toUpperCase() + a.type.slice(1)) + (a.outcome ? ' — ' + ((outcomes.find(o => o.key === a.outcome) || {}).label || a.outcome.replace('_', ' ')) : '') + (a.subject && a.type !== 'stage' ? ' · ' + a.subject : ''))}</div>
      <div class="meta">${fmtDate(a.created_at)} · ${ago(a.created_at)} <a href="#" data-delact="${a.id}" class="muted" style="margin-left:6px">delete</a></div>${a.body ? `<div class="body">${esc(a.body)}</div>` : ''}</div></li>`).join('') || '<li class="muted">No history yet</li>'}</ul></div>
  </div>`;
  const reload = async () => renderLead((await api(`/api/leads/${l.id}`)).lead);
  $('#d-close').onclick = closeLead;
  $('#d-star').onclick = async () => { await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { starred: l.starred ? 0 : 1 } }); reload(); };
  $('#d-rel').onchange = async e => { renderLead((await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { relevant: e.target.value === '' ? null : +e.target.value } })).lead); toast('Saved — grade updated'); };
  $('#d-off').onchange = async e => { renderLead((await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { weekly_off: e.target.value === '' ? null : +e.target.value } })).lead); toast('Saved — no calls will be planned on that day'); };
  $('#d-stage').onchange = async e => { renderLead((await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { stage: e.target.value } })).lead); toast('Stage updated'); };
  $('#d-edit').onclick = () => editLead(l);
  $('#d-del').onclick = async () => { if (await confirmBox(`Delete <b>${esc(l.name)}</b> and its history?`, 'Delete', 'red')) { await api(`/api/leads/${l.id}`, { method: 'DELETE' }); toast('Deleted'); closeLead(); } };
  $('#d-enrich').onclick = async e => { e.target.disabled = true; e.target.textContent = 'Visiting Website…'; const r = await api(`/api/leads/${l.id}/enrich`, { body: {} }); toast((r.log || []).slice(-1)[0] || 'Done'); renderLead(r.lead); };
  if ($('#d-xc')) $('#d-xc').onclick = async () => { await api('/api/leads/bulk', { body: { ids: [l.id], action: 'crosscheck', value: true } }); toast('Cross-check started in the browser window — the score updates when it finishes'); };
  if ($('#d-wa')) $('#d-wa').onclick = () => whatsappModal(l);
  if ($('#d-mail')) $('#d-mail').onclick = () => composeModal(l);
  $('#d-savedeal').onclick = async () => {
    const fu = $('#d-fu').value;
    renderLead((await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { monthly_volume_kg: $('#d-kg').value || null, deal_value: $('#d-val').value || null, product_interest: $('#d-prod').value, price_quoted: $('#d-price').value, tags: $('#d-tags').value, notes: $('#d-notes').value, next_followup_at: fu ? fu.replace('T', ' ') + ':00' : null } })).lead); toast('Saved');
  };
  let actType = 'call', outcome = null;
  $$('#d-acttype a').forEach(a => a.onclick = e => { e.preventDefault(); actType = a.dataset.t; $$('#d-acttype a').forEach(x => x.classList.toggle('on', x === a)); $('#d-out').style.display = actType === 'call' || actType === 'whatsapp' ? '' : 'none'; });
  $$('#d-out .chip').forEach(c => c.onclick = () => { outcome = outcome === c.dataset.o ? null : c.dataset.o; $$('#d-out .chip').forEach(x => x.classList.toggle('on', x.dataset.o === outcome)); });
  $('#d-fumode').onchange = e => { $('#d-fudt').hidden = e.target.value !== 'custom'; };
  $('#d-log').onclick = async () => {
    const body = { type: actType, outcome: (actType === 'call' || actType === 'whatsapp') ? outcome : null, body: $('#d-body').value, ...followupFrom($('#d-fumode').value, $('#d-fudt').value) };
    if (actType === 'call' && !outcome && !body.body) { toast('Pick an outcome or write a note', true); return; }
    renderLead((await api(`/api/leads/${l.id}/activity`, { body })).lead); toast('Logged');
  };
  $$('[data-task]').forEach(c => c.onchange = async () => { await api(`/api/tasks/${c.dataset.task}`, { method: 'PATCH', body: { done: c.checked } }); reload(); });
  $$('[data-deltask]').forEach(b => { b.setAttribute('aria-label', 'Delete task'); b.onclick = () => undoable('Task deleted', 'task' + b.dataset.deltask, `/api/tasks/${b.dataset.deltask}`, b.closest('.contact-line'), refreshBadges); });
  hidePending($('#drawer'));
  $('#d-tadd').onclick = async () => { const t = $('#d-tt').value.trim(); if (!t) return; await api('/api/tasks', { body: { lead_id: l.id, title: t, due_at: $('#d-tdue').value } }); reload(); };
  $$('[data-enstop]').forEach(b => b.onclick = async () => { await api(`/api/enrollments/${b.dataset.enstop}/stop`, { body: {} }); reload(); });
  $$('[data-delact]').forEach(a => a.onclick = async e => { e.preventDefault(); if (await confirmBox('Delete this history entry?')) { await api(`/api/activities/${a.dataset.delact}`, { method: 'DELETE' }); reload(); } });
}
function followupFrom(mode, custom) {
  if (mode === 'auto') return { auto_followup: true };
  if (mode === 'none') return { auto_followup: false };
  if (mode === 'custom') return custom ? { followup_at: custom.replace('T', ' ') + ':00', auto_followup: false } : { auto_followup: false };
  const d = new Date(Date.now() + (+mode) * 86400000); d.setHours(11, 0, 0, 0);
  return { followup_at: localISO(d).replace('T', ' ') + ':00', auto_followup: false };
}
function editLead(l) {
  const n = !l; l = l || { stage: 'New', segment: '' };
  const f = (k, label, type = 'text', full) => `<div class="field ${full ? 'full' : ''}"><label class="f">${label}</label>${type === 'area' ? `<textarea id="e-${k}" rows="2">${esc(l[k] || '')}</textarea>` : `<input type="${type}" id="e-${k}" value="${esc(l[k] ?? '')}">`}</div>`;
  modal(n ? 'Add Lead' : 'Edit Lead', `<div class="form-grid">${f('name', 'Business name *', 'text', true)}${f('contact_person', 'Contact person')}${f('designation', 'Designation')}
    ${f('phone', 'Phone')}${f('phone2', 'Phone 2')}${f('email', 'Email', 'email')}${f('email2', 'Email 2', 'email')}${f('website', 'Website')}${f('whatsapp', 'WhatsApp number')}
    ${f('address', 'Address', 'area', true)}${f('city', 'City')}${f('state', 'State / region')}
    <div class="field"><label class="f">Country</label><input type="text" id="e-country" list="e-countries" value="${esc(l.country || 'India')}"><datalist id="e-countries">${S.meta.countries.map(c => `<option value="${esc(c)}">`).join('')}</datalist></div>
    ${f('pincode', 'Pincode / postcode')}${f('gstin', 'GSTIN')}${f('category', 'Category')}${f('rating', 'Rating (stars)', 'number')}${f('reviews', 'Number of reviews', 'number')}
    <div class="field"><label class="f">Segment</label><select id="e-segment">${segOptions(l.segment, n ? 'Detect automatically' : null)}</select></div>
    ${f('tags', 'Tags')}${n ? `<div class="field"><label class="f">Stage</label><select id="e-stage">${stageOptions('New')}</select></div>` : `<div class="field"><label class="f">Email status</label><select id="e-email_status">${['unknown', 'found', 'verified', 'guessed', 'bounced'].map(s => opt(s, s, l.email_status)).join('')}</select></div>`}
    ${f('notes', 'Notes', 'area', true)}
    ${n ? '' : `<label class="check full"><input type="checkbox" id="e-dnc" ${l.do_not_contact ? 'checked' : ''}> Do not contact (removes from calls &amp; emails)</label>`}</div>`,
    [{ label: 'Cancel' }, {
      label: n ? 'Add Lead' : 'Save', cls: 'pri', onClick: async bg => {
        const keys = ['name', 'contact_person', 'designation', 'phone', 'phone2', 'email', 'email2', 'website', 'whatsapp', 'address', 'city', 'state', 'country', 'pincode', 'gstin', 'category', 'segment', 'tags', 'notes', 'stage', 'email_status', 'rating', 'reviews'];
        const body = {}; keys.forEach(k => { const el = $('#e-' + k, bg); if (el) body[k] = el.value; });
        if (!body.name) { toast('Business name is required', true); return false; }
        if (n) { if (!body.segment) delete body.segment; ['rating', 'reviews'].forEach(k => { if (!body[k]) delete body[k]; }); const r = await api('/api/leads', { body }); toast(r.result === 'merged' ? 'Already existed — merged the new details' : 'Lead added'); openLead(r.id); }
        else { body.do_not_contact = $('#e-dnc', bg).checked ? 1 : 0; delete body.stage; renderLead((await api(`/api/leads/${l.id}`, { method: 'PATCH', body })).lead); toast('Saved'); }
      }
    }]);
}
async function whatsappModal(l, after) {
  const tpls = (await api('/api/templates')).rows.filter(t => t.channel === 'whatsapp');
  const bg = modal('WhatsApp ' + esc(l.name), `<div class="field"><label class="f">Template</label><select id="w-t">${opt('', '— blank —')}${tpls.map(t => opt(t.id, t.name)).join('')}</select></div>
    <div class="field"><label class="f">Message (edit freely)</label><textarea id="w-body" rows="7"></textarea></div><p class="small muted">Opens WhatsApp (app or web) with this message ready to send, and logs it on the lead.</p>`,
    [{ label: 'Cancel' }, {
      label: 'Open WhatsApp', cls: 'wa', onClick: async bg => {
        const txt = $('#w-body', bg).value; window.open(l.wa.split('?')[0] + '?text=' + encodeURIComponent(txt), '_blank');
        const r = await api(`/api/leads/${l.id}/activity`, { body: { type: 'whatsapp', body: txt, auto_followup: false } }); if (S.openLead === l.id) renderLead(r.lead); if (after) after();
      }
    }]);
  const load = async () => { const id = $('#w-t', bg).value; if (!id) return; const r = await api(`/api/leads/${l.id}/render?template_id=${id}`); $('#w-body', bg).value = r.body; };
  const mk = (l.country || 'India') === 'India' ? 'india' : 'global';
  const first = tpls.find(t => t.market === mk) || tpls.find(t => !t.market) || tpls[0];
  $('#w-t', bg).onchange = load; if (first) { $('#w-t', bg).value = first.id; load(); }
}
async function composeModal(l) {
  const tpls = (await api('/api/templates')).rows.filter(t => t.channel === 'email');
  const ai = (await api('/api/ai/status', { quiet: true })).settings || {};
  const bg = modal('Email ' + esc(l.name), `<div class="form-grid"><div class="field"><label class="f">Template</label><select id="c-t">${opt('', '— blank —')}${tpls.map(t => opt(t.id, t.name)).join('')}</select></div>
    <div class="field"><label class="f">To</label><input type="email" id="c-to" value="${esc(l.email || '')}"></div>
    <div class="field full"><label class="f">Subject</label><input type="text" id="c-subj"></div>
    <div class="field full"><label class="f">Message</label><textarea id="c-body" rows="14"></textarea></div></div>
    ${ai.enabled ? '<div class="row"><input type="text" id="c-instr" placeholder="AI instruction, e.g. shorter, mention their Jain menu" style="flex:1"><button class="btn sm" id="c-ai"><i class="ico ico-sparkle"></i> Rewrite with Local AI</button></div>' : '<p class="small muted">Tip: turn on Local AI in Settings to rewrite emails on your own laptop.</p>'}`,
    [{ label: 'Cancel' }, {
      label: 'Send Now', cls: 'pri', onClick: async bg => {
        await api(`/api/leads/${l.id}/email`, { body: { to: $('#c-to', bg).value, subject: $('#c-subj', bg).value, body: $('#c-body', bg).value } });
        toast('Email sent'); if (S.openLead === l.id) openLead(l.id);
      }
    }], true);
  const load = async () => { const id = $('#c-t', bg).value; if (!id) return; const r = await api(`/api/leads/${l.id}/render?template_id=${id}`); $('#c-subj', bg).value = r.subject; $('#c-body', bg).value = r.body; };
  $('#c-t', bg).onchange = load;
  const mk = (l.country || 'India') === 'India' ? 'india' : 'global';
  const fits = tpls.filter(t => !t.market || t.market === mk);
  const best = fits.find(t => t.name.startsWith('Intro') && t.market === mk && (t.segment || '').split(',').includes(l.segment)) || fits.find(t => t.name.startsWith('Intro') && t.market === mk) || fits[0] || tpls[0]; if (best) { $('#c-t', bg).value = best.id; load(); }
  if ($('#c-ai', bg)) $('#c-ai', bg).onclick = async e => { e.target.disabled = true; e.target.textContent = 'Thinking… (runs on your laptop)'; try { const r = await api(`/api/leads/${l.id}/ai_rewrite`, { body: { subject: $('#c-subj', bg).value, body: $('#c-body', bg).value, instruction: $('#c-instr', bg).value } }); $('#c-subj', bg).value = r.subject; $('#c-body', bg).value = r.body; } catch (x) { } e.target.disabled = false; e.target.textContent = 'Rewrite with Local AI'; };
}

// =================================================================== PIPELINE
routes.pipeline = async () => {
  const m = $('#main');
  if (!$('#kanban')) m.innerHTML = `<div class="page-h"><h1>Pipeline</h1><span class="sub">Drag cards between stages</span><div class="right">
    <select id="p-seg" style="width:auto">${segOptions(S.pseg || '', 'All segments')}</select><select id="p-grade"><option value="">All grades</option>${['A', 'B', 'C', 'D'].map(g => opt(g, 'Grade ' + g, S.pgrade)).join('')}</select></div></div><div class="kanban" id="kanban"></div>`;
  $('#p-seg').onchange = e => { S.pseg = e.target.value; routes.pipeline(); };
  $('#p-grade').onchange = e => { S.pgrade = e.target.value; routes.pipeline(); };
  const r = await api('/api/pipeline?' + new URLSearchParams({ segment: S.pseg || '', grade: S.pgrade || '' }));
  $('#kanban').innerHTML = r.columns.map(c => `<div class="kcol" data-stage="${esc(c.stage)}"><div class="kh">${stageChip(c.stage)}<small>${fmtN(c.count)}${c.value ? ' · ' + fmtRs(c.value) : ''}</small></div>
    <div class="kb">${c.rows.map(l => `<div class="kcard" draggable="true" data-id="${l.id}"><div class="n">${esc(l.name)}</div><div class="m">${gradeChip(l)}<span>${l.score}</span><span>· ${esc(l.city || '')}</span>${l.deal_value ? `<span class="spacer"></span><b>${fmtRs(l.deal_value)}</b>` : ''}</div>
    ${l.next_followup_at ? `<div class="m" style="margin-top:3px;${dt(l.next_followup_at) < new Date() ? 'color:var(--red)' : ''}">◷ ${fmtDate(l.next_followup_at)}</div>` : ''}</div>`).join('')}${c.count > c.rows.length ? `<div class="small muted" style="padding:4px">+${c.count - c.rows.length} more (see Leads)</div>` : ''}</div></div>`).join('');
  $$('.kcard').forEach(k => { k.ondragstart = e => e.dataTransfer.setData('text/plain', k.dataset.id); k.onclick = () => openLead(+k.dataset.id); });
  $$('.kcol').forEach(col => {
    col.ondragover = e => { e.preventDefault(); col.classList.add('over'); };
    col.ondragleave = () => col.classList.remove('over');
    col.ondrop = async e => { e.preventDefault(); col.classList.remove('over'); const id = e.dataTransfer.getData('text/plain'); await api(`/api/leads/${id}`, { method: 'PATCH', body: { stage: col.dataset.stage } }); toast('Moved to ' + col.dataset.stage); routes.pipeline(); };
  });
};

// =================================================================== CALL MODE
const C = { ids: [], i: 0, stats: { calls: 0, interested: 0 }, q: { grade: 'A,B', followup: '' } };
routes.call = async (mode) => {
  const m = $('#main');
  if (mode === 'selected' && S.callIds) { C.ids = S.callIds; C.i = 0; S.callIds = null; C.stats = { calls: 0, interested: 0 }; return callScreen(); }
  if (C.ids.length && C.i < C.ids.length && mode !== 'new') return callScreen();
  m.innerHTML = `<div class="page-h"><h1>Call Mode</h1><span class="sub">A focused calling session: next lead, script, one-click outcome, automatic follow-ups.</span></div>
  <div class="card" style="max-width:760px"><h3>Who Should I Call?</h3><div class="form-grid">
    <div class="field"><label class="f">Grade</label><select id="cq-grade">${[['A', 'A only'], ['A,B', 'A and B'], ['A,B,C', 'A, B and C'], ['', 'Everyone']].map(([v, l]) => opt(v, l, C.q.grade)).join('')}</select></div>
    <div class="field"><label class="f">Segment</label><select id="cq-segment">${segOptions(C.q.segment || '', 'All segments')}</select></div>
    <div class="field"><label class="f">City</label><select id="cq-city"><option value="">All cities</option>${cityOpts(C.q.city)}</select></div>
    <div class="field"><label class="f">Country</label><select id="cq-country">${countryOpts(C.q.country || '', 'All countries')}</select></div>
    <div class="field"><label class="f">Minimum rating</label><select id="cq-minr">${[['', 'Any'], ['4', '★ 4.0+'], ['4.3', '★ 4.3+']].map(([v, l]) => opt(v, l, C.q.min_rating || '')).join('')}</select></div>
    <div class="field"><label class="f">Stage</label><select id="cq-stage"><option value="">Any open stage</option>${S.meta.stages.filter(s => !['Won', 'Lost'].includes(s)).map(s => opt(s, s, C.q.stage)).join('')}</select></div>
    <label class="check"><input type="checkbox" id="cq-due" ${C.q.followup ? 'checked' : ''}> Only follow-ups due today</label>
    <label class="check"><input type="checkbox" id="cq-mob" ${C.q.mobile ? 'checked' : ''}> Only mobiles (WhatsApp-able)</label></div>
    <p class="small muted">Order: follow-ups due now first, then never-called leads by score, then everyone else. Unanswered calls are retried automatically (morning ↔ afternoon); after 5 in a row a lead rests for 3 weeks. No calls on Sundays.</p>
    <div class="row"><span id="cq-count" class="muted"></span><span class="spacer"></span><button class="btn pri lg" id="cq-go"><i class="ico ico-phone"></i> Start Calling</button></div></div>
  <div class="card" style="max-width:760px;margin-top:12px"><h3>Keyboard Shortcuts</h3><div class="small">
    <span class="kbd">1</span>–<span class="kbd">0</span> pick outcome · <span class="kbd">Ctrl</span>+<span class="kbd">Enter</span> save &amp; next · <span class="kbd">Alt</span>+<span class="kbd">S</span> skip · <span class="kbd">Alt</span>+<span class="kbd">W</span> WhatsApp</div></div>`;
  const read = () => { C.q = { grade: $('#cq-grade').value, segment: $('#cq-segment').value, city: $('#cq-city').value, country: $('#cq-country').value, min_rating: $('#cq-minr').value, stage: $('#cq-stage').value, followup: $('#cq-due').checked ? 'due' : '', mobile: $('#cq-mob').checked ? '1' : '' }; };
  const count = async () => { read(); const r = await api('/api/call_queue?' + new URLSearchParams(Object.fromEntries(Object.entries(C.q).filter(([, v]) => v)))); C.ids = r.ids; $('#cq-count').textContent = `${r.count} lead(s) in the queue`; };
  $$('#main select, #main input').forEach(el => el.onchange = count); count();
  $('#cq-go').onclick = async () => { await count(); if (!C.ids.length) { toast('No leads match — loosen the filters', true); return; } C.i = 0; C.stats = { calls: 0, interested: 0 }; callScreen(); };
};
async function callScreen() {
  const m = $('#main');
  if (C.i >= C.ids.length) {
    m.innerHTML = `<div class="card" style="max-width:600px;margin:40px auto;text-align:center"><h2>Session Complete</h2><p>${C.stats.calls} call(s) logged · ${C.stats.interested} interested</p><div class="row" style="justify-content:center"><a class="btn" href="#/tasks">See Follow-Ups</a><a class="btn pri" href="#/call/new">New Session</a></div></div>`;
    C.ids = []; return;
  }
  const id = C.ids[C.i];
  const [lr, sr] = await Promise.all([api(`/api/leads/${id}`), api(`/api/call_script/${id}`)]);
  const l = lr.lead; const outs = S.meta.outcomes;
  const last = (l.activities || []).filter(a => ['call', 'note', 'whatsapp', 'reply', 'email', 'meeting'].includes(a.type)).slice(0, 4);
  m.innerHTML = `<div class="page-h"><h1>Call Mode</h1><span class="sub">${C.i + 1} of ${C.ids.length} · ${C.stats.calls} logged · ${C.stats.interested} interested</span>
    <div class="right"><button class="btn" id="cm-skip">Skip <span class="kbd">Alt+S</span></button><a class="btn ghost" href="#/call/new">End Session</a></div></div>
  <div class="progress" style="margin-bottom:14px"><i style="width:${(C.i / C.ids.length * 100).toFixed(1)}%"></i></div>
  <div class="callwrap"><div>
    <div class="card"><div class="row">${scoreBar(l)}<span class="badge">${esc(seg(l.segment))}</span>${stageChip(l.stage)}<span class="spacer"></span><a href="#" data-lead="${l.id}" class="small">Open full record →</a></div>
      <h2 class="callname" style="margin-top:8px">${esc(l.name)}</h2>
      <div class="muted">${esc(l.category || '')} · ${esc(l.city || '')}${l.state ? ', ' + esc(l.state) : ''}${l.rating ? ` · ★ ${l.rating}${l.reviews ? ` (${fmtN(l.reviews)})` : ''}` : ''}</div>
      <div class="row" style="margin:14px 0"><a class="bigphone" href="tel:${esc(l.phone)}"><i class="ico ico-phone"></i> ${esc(l.phone_display)}</a>${l.phone2 ? `<a href="tel:${esc(l.phone2)}" class="muted">alt: ${esc(l.phone2_display)}</a>` : ''}
        <span class="spacer"></span>${l.wa ? '<button class="btn wa" id="cm-wa"><i class="ico ico-chat"></i> WhatsApp <span class="kbd" style="background:rgba(255,255,255,.22);color:inherit">Alt+W</span></button>' : ''}${l.email ? '<button class="btn" id="cm-mail"><i class="ico ico-mail"></i> Email</button>' : ''}</div>
      ${l.contact_person ? `<div><i class="ico ico-user" aria-hidden="true"></i> Ask for <b>${esc(l.contact_person)}</b>${l.designation ? ' (' + esc(l.designation) + ')' : ''}</div>` : '<div class="muted small">Ask for the owner / purchase manager and note their name below.</div>'}
      ${l.last_contacted_at ? `<div class="small muted" style="margin-top:4px">Last contact ${ago(l.last_contacted_at)}${l.call_attempts ? ` · <b style="color:var(--amber)">${l.call_attempts} unanswered call(s) in a row</b> — try WhatsApp too?` : ''} · ${planBadge(l, true)}</div>` : ''}
      ${last.length ? `<div style="margin-top:10px">${last.map(a => `<div class="small"><b>${esc(a.type)}${a.outcome ? ' · ' + esc(a.outcome.replace('_', ' ')) : ''}</b> <span class="muted">${ago(a.created_at)}</span> ${esc((a.body || '').slice(0, 160))}</div>`).join('')}</div>` : ''}
    </div>
    <div class="card" style="margin-top:12px"><h3>Outcome</h3>
      <div class="outcomes" id="cm-out">${outs.map((o, i) => `<span class="chip" data-o="${o.key}"><span class="kbd">${(i + 1) % 10}</span> ${esc(o.label)}</span>`).join('')}</div>
      <textarea id="cm-note" rows="3" placeholder="Notes: who you spoke to, current supplier, grade they use, price they pay…" style="margin-top:10px"></textarea>
      <div class="form-grid" style="margin-top:6px"><div class="field"><label class="f">Contact person</label><input type="text" id="cm-person" value="${esc(l.contact_person || '')}"></div>
      <div class="field"><label class="f">Monthly hing need (kg)</label><input type="number" id="cm-kg" value="${l.monthly_volume_kg ?? ''}"></div></div>
      <div class="row"><span class="small muted">Follow up:</span><select id="cm-fu">${opt('auto', 'Automatic (based on outcome)')}${opt('none', 'No follow-up')}${opt('1', 'Tomorrow')}${opt('3', 'In 3 days')}${opt('7', 'In a week')}${opt('30', 'In a month')}${opt('custom', 'Pick date…')}</select>
      <input type="datetime-local" id="cm-fudt" hidden><span class="spacer"></span><button class="btn pri lg" id="cm-save">Save &amp; Next <span class="kbd" style="background:rgba(255,255,255,.22);color:inherit">Ctrl+Enter</span></button></div>
    </div></div>
    <div><div class="card"><h3>Call Script <small>${esc(seg(l.segment))}</small></h3>${sr.tips ? `<div class="notice info small">${esc(sr.tips)}</div>` : ''}<div class="script">${esc(sr.script || 'Add a call script in Email campaigns → Templates (channel: call script).')}</div></div>
    ${l.description ? `<div class="card" style="margin-top:12px"><h3>About Them</h3><div class="small muted" style="max-height:160px;overflow:auto">${esc(l.description)}</div></div>` : ''}
    <div class="card why" style="margin-top:12px"><h3>Why They're in Your Queue</h3><ul>${(l.score_breakdown || []).slice(0, 8).map(x => `<li><span>${esc(x[0])}</span><span class="p ${x[1] < 0 ? 'neg' : 'pos'}">${x[1] > 0 ? '+' : ''}${x[1]}</span></li>`).join('')}</ul></div></div></div>`;
  let outcome = null;
  const pick = k => { outcome = outcome === k ? null : k; $$('#cm-out .chip').forEach(x => x.classList.toggle('on', x.dataset.o === outcome)); };
  $$('#cm-out .chip').forEach(c => c.onclick = () => pick(c.dataset.o));
  $('#cm-fu').onchange = e => { $('#cm-fudt').hidden = e.target.value !== 'custom'; };
  const next = () => { C.i++; callScreen(); };
  const save = async () => {
    if (!outcome && !$('#cm-note').value.trim()) { toast('Pick an outcome first', true); return; }
    await api(`/api/leads/${l.id}/activity`, { body: { type: 'call', outcome, body: $('#cm-note').value, contact_person: $('#cm-person').value, monthly_volume_kg: $('#cm-kg').value, ...followupFrom($('#cm-fu').value, $('#cm-fudt').value) } });
    C.stats.calls++; if (['interested', 'sample_requested', 'price_asked'].includes(outcome)) C.stats.interested++;
    toast('Logged'); next();
  };
  $('#cm-save').onclick = save; $('#cm-skip').onclick = next;
  if ($('#cm-wa')) $('#cm-wa').onclick = () => whatsappModal(l);
  if ($('#cm-mail')) $('#cm-mail').onclick = () => composeModal(l);
  document.onkeydown = e => {
    if (!$('#cm-save') || $('.modal-bg')) return;
    const typing = ['TEXTAREA', 'INPUT', 'SELECT'].includes(document.activeElement.tagName);
    if (e.ctrlKey && e.key === 'Enter') { e.preventDefault(); save(); }
    else if (e.altKey && (e.key === 's' || e.key === 'S')) { e.preventDefault(); next(); }
    else if (e.altKey && (e.key === 'w' || e.key === 'W') && $('#cm-wa')) { e.preventDefault(); whatsappModal(l); }
    else if (!typing && /^[0-9]$/.test(e.key)) { const o = outs[(+e.key + 9) % 10]; if (o) pick(o.key); }
  };
}

// =================================================================== TASKS / FOLLOW-UPS
routes.tasks = async (scope = 'today') => {
  const m = $('#main');
  m.innerHTML = `<div class="page-h"><h1>Follow-Ups</h1><div class="right"><a class="btn pri" href="#/call/new"><i class="ico ico-phone"></i> Call Due Follow-Ups</a></div></div>
  <div class="tabs">${[['today', 'Due today'], ['overdue', 'Overdue'], ['upcoming', 'Upcoming'], ['done', 'Done']].map(([k, l]) => `<a href="#/tasks/${k}" class="${scope === k ? 'on' : ''}">${l}</a>`).join('')}</div><div id="t-list"></div>`;
  const r = await api('/api/tasks?scope=' + scope);
  $('#t-list').innerHTML = r.rows.length ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th></th><th>Due</th><th>Task</th><th>Lead</th><th>Phone</th><th></th></tr></thead><tbody>${r.rows.map(t => `<tr>
    <td><input type="checkbox" data-done="${t.id}" ${t.done ? 'checked' : ''}></td>
    <td class="small" style="${!t.done && dt(t.due_at) < new Date() ? 'color:var(--red);font-weight:600' : ''}">${fmtDate(t.due_at)}<div class="muted">${ago(t.due_at)}</div></td>
    <td>${esc(t.title)}</td>
    <td>${t.lead_id ? `<span class="nm" data-lead="${t.lead_id}">${esc(t.lead_name || '')}</span><div class="sub">${t.grade ? gradeChip(t) : ''} ${esc(t.city || '')} ${t.stage ? stageChip(t.stage) : ''}</div>` : ''}</td>
    <td class="small">${t.phone ? `<a href="tel:${esc(t.phone)}">${esc(t.phone_display)}</a>` : ''} ${t.wa ? `<a href="${esc(t.wa)}" target="_blank"><i class="ico ico-chat"></i> </a>` : ''}</td>
    <td>${t.done ? '' : `<button class="btn sm" data-snooze="${t.id}">+1 Day</button>`} <button class="btn sm ghost" data-del="${t.id}">×</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="card empty"><b>All Done</b>No tasks here.</div>';
  $$('[data-done]').forEach(c => c.onchange = async () => { await api(`/api/tasks/${c.dataset.done}`, { method: 'PATCH', body: { done: c.checked } }); routes.tasks(scope); refreshBadges(); });
  $$('[data-snooze]').forEach(b => b.onclick = async () => { const d = new Date(Date.now() + 86400000); d.setHours(11, 0, 0, 0); await api(`/api/tasks/${b.dataset.snooze}`, { method: 'PATCH', body: { due_at: localISO(d) } }); routes.tasks(scope); refreshBadges(); });
  $$('[data-del]').forEach(b => { b.setAttribute('aria-label', 'Delete task'); b.onclick = () => undoable('Task deleted', 'task' + b.dataset.del, `/api/tasks/${b.dataset.del}`, b.closest('tr'), refreshBadges); });
  hidePending($('#main'));
};

// =================================================================== EMAIL CAMPAIGNS
routes.email = async (tab = 'sequences') => {
  const m = $('#main');
  const st = await api('/api/settings'); const es = st.email;
  const log = await api('/api/email/log');
  m.innerHTML = `<div class="page-h"><h1>Email Campaigns</h1><span class="sub">Sent from your own mailbox, at a human pace</span></div>
  ${log.alert ? `<div class="notice warn">${esc(log.alert)}</div>` : ''}
  ${!es.username ? `<div class="notice warn">Your mailbox is not connected yet. <a href="#/settings/email">Connect Gmail / Zoho / Outlook →</a> You can still build templates and sequences now.</div>` : ''}
  <div class="card" style="margin-bottom:14px"><div class="row"><label class="check" style="font-weight:600"><input type="checkbox" id="em-on" ${es.sending_enabled ? 'checked' : ''} ${es.username ? '' : 'disabled'}> Automatic sending ${es.sending_enabled ? '<span class="badge" style="background:var(--greenbg);color:var(--green)">ON</span>' : '<span class="badge">paused</span>'}</label>
    <span class="muted small">${log.sent_today}/${log.limit} sent today${log.ramp && log.limit < log.target ? ` (warming up → ${log.target}/day)` : ''} · window ${esc(es.window_start)}–${esc(es.window_end)} · ${es.min_gap_sec}–${es.max_gap_sec}s apart · stops on reply</span>
    <span class="spacer"></span><button class="btn sm" id="em-next" ${es.username ? '' : 'disabled'}>Send Next Due Email Now</button><button class="btn sm" id="em-inbox" ${es.username ? '' : 'disabled'}>Check Inbox for Replies</button><a class="btn sm ghost" href="#/settings/email">Settings</a></div></div>
  <div class="tabs">${[['sequences', 'Sequences'], ['templates', 'Templates'], ['outbox', 'Sent'], ['replies', 'Replies']].map(([k, l]) => `<a href="#/email/${k}" class="${tab === k ? 'on' : ''}">${l}</a>`).join('')}</div><div id="em-body"></div>`;
  $('#em-on').onchange = async e => {
    if (e.target.checked && !(await confirmBox(`Start sending? Up to <b>${es.daily_limit}</b> emails per day will go out from <b>${esc(es.from_email || es.username)}</b> to leads in active sequences, between ${es.window_start} and ${es.window_end}.`, 'Start sending'))) { e.target.checked = false; return; }
    await api('/api/settings/email', { body: { sending_enabled: e.target.checked } }); toast(e.target.checked ? 'Sending switched on' : 'Sending paused'); routes.email(tab);
  };
  $('#em-next').onclick = async () => { const r = await api('/api/email/send_next', { body: {} }); toast(r.result.sent ? 'Sent 1 email' : (r.result.error || 'Nothing due right now (or daily limit reached)'), !!r.result.error); routes.email(tab); };
  $('#em-inbox').onclick = async () => { const r = await api('/api/email/check_inbox', { body: {} }); toast(`${r.result.replies} replies, ${r.result.optouts} opt-outs, ${r.result.bounces} bounces found`); routes.email(tab); };
  const body = $('#em-body');
  if (tab === 'sequences') return seqTab(body);
  if (tab === 'templates') return tplTab(body);
  if (tab === 'outbox') {
    body.innerHTML = log.rows.length ? `<div class="tbl-wrap"><table class="tbl"><thead><tr><th>When</th><th>Lead</th><th>To</th><th>Subject</th><th>Status</th></tr></thead><tbody>${log.rows.map(r => `<tr><td class="small">${fmtDate(r.sent_at)}</td><td><span class="nm" data-lead="${r.lead_id}">${esc(r.name || '')}</span></td><td class="small">${esc(r.to_addr)}</td><td>${esc(r.subject)}</td><td>${r.status === 'sent' ? '<span class="badge" style="background:var(--greenbg);color:var(--green)">sent</span>' : `<span class="badge" style="background:var(--redbg);color:var(--red)" title="${esc(r.error)}">error</span> <span class="small muted">${esc((r.error || '').slice(0, 80))}</span>`}</td></tr>`).join('')}</tbody></table></div>` : '<div class="card empty">No emails sent yet</div>';
  }
  if (tab === 'replies') {
    const r = await api('/api/email/replies');
    body.innerHTML = r.rows.length ? r.rows.map(a => `<div class="card" style="margin-bottom:10px"><div class="row"><span class="nm" data-lead="${a.lead_id}" style="font-weight:700;cursor:pointer">${esc(a.name)}</span><span class="badge">${esc(a.outcome)}</span><span class="spacer"></span><span class="small muted">${fmtDate(a.created_at)}</span></div><div class="small" style="font-weight:600;margin:4px 0">${esc(a.subject || '')}</div><div class="small muted" style="white-space:pre-wrap;max-height:120px;overflow:auto">${esc(a.body || '')}</div></div>`).join('') : '<div class="card empty">No replies detected yet. Replies are picked up from your inbox automatically every few minutes.</div>';
  }
};
async function seqTab(body) {
  const [seqs, tpls] = await Promise.all([api('/api/sequences'), api('/api/templates')]);
  const tname = id => id === 'auto' ? 'Best intro for their segment (auto)' : ((tpls.rows.find(t => t.id == id) || {}).name || '(deleted template)');
  body.innerHTML = `<div class="row" style="margin-bottom:10px"><span class="muted small">A sequence is a series of emails. Each lead moves through the steps on its own schedule and stops automatically if they reply, bounce, say STOP, or you mark them Won/Lost.</span><span class="spacer"></span><button class="btn pri" id="sq-new"><i class="ico ico-plus"></i> New Sequence</button></div>
  ${seqs.rows.map(s => `<div class="card" style="margin-bottom:12px"><div class="row"><h3 style="margin:0">${esc(s.name)}</h3>${s.active ? '<span class="badge" style="background:var(--greenbg);color:var(--green)">active</span>' : '<span class="badge">paused</span>'}
    <span class="spacer"></span>${Object.entries(s.stats).map(([k, v]) => `<span class="badge">${v} ${esc(k)}</span>`).join(' ')}</div>
    <div class="steps-list" style="margin-top:10px">${s.steps.map((st, i) => `<div class="step"><b>Day ${st.day}</b><span class="muted">→</span>${esc(tname(st.template_id))}</div>`).join('')}</div>
    <div class="row"><button class="btn sm pri" data-enr="${s.id}"><i class="ico ico-plus"></i> Add Leads</button><button class="btn sm" data-view="${s.id}">View Leads</button><button class="btn sm" data-edit="${s.id}">Edit</button>
    <button class="btn sm" data-tog="${s.id}">${s.active ? 'Pause' : 'Activate'}</button><span class="spacer"></span><button class="btn sm red" data-del="${s.id}">Delete</button></div></div>`).join('')}`;
  $('#sq-new').onclick = () => seqEditor(null, tpls.rows);
  $$('[data-edit]').forEach(b => b.onclick = () => seqEditor(seqs.rows.find(s => s.id == b.dataset.edit), tpls.rows));
  $$('[data-tog]').forEach(b => b.onclick = async () => { const s = seqs.rows.find(x => x.id == b.dataset.tog); await api('/api/sequences', { body: { ...s, active: !s.active } }); routes.email('sequences'); });
  $$('[data-del]').forEach(b => b.onclick = async () => { if (await confirmBox('Delete this sequence and stop all its emails?', 'Delete', 'red')) { await api('/api/sequences/' + b.dataset.del, { method: 'DELETE' }); routes.email('sequences'); } });
  $$('[data-enr]').forEach(b => b.onclick = () => quickEnroll(+b.dataset.enr));
  $$('[data-view]').forEach(b => b.onclick = async () => {
    const r = await api(`/api/sequences/${b.dataset.view}/enrollments`);
    const box = document.createElement('div');
    box.innerHTML = r.rows.length ? `<table class="tbl"><thead><tr><th>Lead</th><th>Email</th><th>Status</th><th>Step</th><th>Next send</th><th></th></tr></thead><tbody>${r.rows.map(e => `<tr><td><span class="nm" data-lead="${e.lead_id}">${esc(e.name)}</span></td><td class="small">${esc(e.email || '')}</td><td><span class="badge">${esc(e.status)}</span></td><td>${e.step_index + 1}</td><td class="small">${e.status === 'active' ? fmtDate(e.next_send_at) : ''}</td><td>${e.status === 'active' ? `<button class="btn sm" data-es="${e.id}">Stop</button>` : ['stopped', 'error'].includes(e.status) ? `<button class="btn sm" data-er="${e.id}">Resume</button>` : ''}</td></tr>`).join('')}</tbody></table>` : '<div class="empty">No leads in this sequence yet</div>';
    const bg = modal('Leads in Sequence', box, [], true);
    $$('[data-es]', box).forEach(x => x.onclick = async () => { await api(`/api/enrollments/${x.dataset.es}/stop`, { body: {} }); bg.remove(); toast('Stopped'); });
    $$('[data-er]', box).forEach(x => x.onclick = async () => { await api(`/api/enrollments/${x.dataset.er}/resume`, { body: {} }); bg.remove(); toast('Resumed'); });
  });
}
function seqEditor(s, tpls) {
  s = s || { name: '', active: 1, steps: [{ day: 0, template_id: 'auto' }] };
  const etpl = tpls.filter(t => t.channel === 'email');
  const box = document.createElement('div');
  const draw = () => {
    box.innerHTML = `<div class="field"><label class="f">Name</label><input type="text" id="sq-name" value="${esc(s.name)}"></div>
    <div class="steps-list">${s.steps.map((st, i) => `<div class="step"><span>Day</span><input type="number" min="0" value="${st.day}" data-day="${i}" style="width:70px"><select data-tpl="${i}" style="flex:1">${opt('auto', 'Best intro for their segment (auto)', st.template_id)}${etpl.map(t => opt(t.id, t.name, st.template_id)).join('')}</select><button class="btn sm ghost" data-rm="${i}">×</button></div>`).join('')}</div>
    <button class="btn sm" id="sq-add"><i class="ico ico-plus"></i> Add Step</button><p class="small muted">Day = days after the lead was added to the sequence. Follow-ups are sent as replies in the same email thread.</p>`;
    $$('[data-day]', box).forEach(el => el.oninput = () => s.steps[+el.dataset.day].day = +el.value);
    $$('[data-tpl]', box).forEach(el => el.onchange = () => s.steps[+el.dataset.tpl].template_id = el.value === 'auto' ? 'auto' : +el.value);
    $$('[data-rm]', box).forEach(el => el.onclick = () => { s.steps.splice(+el.dataset.rm, 1); draw(); });
    $('#sq-add', box).onclick = () => { const last = s.steps[s.steps.length - 1]; s.steps.push({ day: (last ? last.day : 0) + 4, template_id: (etpl.find(t => t.name.startsWith('Follow')) || etpl[0] || {}).id }); draw(); };
    $('#sq-name', box).oninput = e => s.name = e.target.value;
  };
  draw();
  modal(s.id ? 'Edit sequence' : 'New sequence', box, [{ label: 'Cancel' }, { label: 'Save', cls: 'pri', onClick: async () => { s.steps.sort((a, b) => a.day - b.day); await api('/api/sequences', { body: s }); routes.email('sequences'); } }]);
}
function quickEnroll(seqId) {
  const box = document.createElement('div');
  box.innerHTML = `<p class="small muted">Pick which leads to add. Only leads with an email address are added.</p><div class="form-grid">
    <div class="field"><label class="f">Grade</label><select id="qe-grade">${[['A', 'A only'], ['A,B', 'A and B'], ['A,B,C', 'A, B, C'], ['', 'All']].map(([v, l]) => opt(v, l, 'A,B')).join('')}</select></div>
    <div class="field"><label class="f">Segment</label><select id="qe-seg">${segOptions('', 'All segments')}</select></div>
    <div class="field"><label class="f">City</label><select id="qe-city"><option value="">All</option>${cityOpts('')}</select></div>
    <div class="field"><label class="f">Stage</label><select id="qe-stage">${opt('New', 'New only')}${opt('New,Contacted,Follow-up', 'New + contacted + follow-up')}</select></div></div>
    <div id="qe-count" class="muted"></div>`;
  let ids = [];
  const count = async () => { const p = { grade: $('#qe-grade', box).value, segment: $('#qe-seg', box).value, city: $('#qe-city', box).value, stage: $('#qe-stage', box).value, has_email: '1', ids_only: '1' }; const r = await api('/api/leads?' + new URLSearchParams(Object.fromEntries(Object.entries(p).filter(([, v]) => v)))); ids = r.ids; $('#qe-count', box).textContent = `${ids.length} lead(s) with email match`; };
  modal('Add Leads to Sequence', box, [{ label: 'Cancel' }, { label: 'Add', cls: 'pri', onClick: async () => { if (!ids.length) { toast('No leads match', true); return false; } const r = await api('/api/leads/bulk', { body: { ids, action: 'enroll', value: seqId } }); toast(`${r.added} added, ${r.skipped} skipped (already in / no email / opted out)`); routes.email('sequences'); } }]);
  $$('select', box).forEach(s => s.onchange = count); count();
}
async function tplTab(body) {
  const tpls = (await api('/api/templates')).rows;
  const ch = { email: 'Email', whatsapp: 'WhatsApp', call_script: 'Call script' };
  body.innerHTML = `<div class="grid g-side"><div>${Object.keys(ch).map(c => `<div class="card" style="margin-bottom:12px"><h3>${ch[c]} templates</h3>${tpls.filter(t => t.channel === c).map(t => `<div class="contact-line" style="box-shadow:inset 0 -.5px 0 var(--separator)"><a href="#" data-t="${t.id}"><b>${esc(t.name)}</b></a>${t.market ? `<span class="badge">${t.market === 'india' ? 'India' : 'Global'}</span>` : ''}<span class="small muted">${t.segment ? esc(t.segment.split(',').map(seg).join(', ')) : 'all segments'}</span></div>`).join('') || '<div class="muted small">None yet</div>'}</div>`).join('')}
    <button class="btn pri" id="tp-new"><i class="ico ico-plus"></i> New Template</button></div>
    <div class="card"><h3>Personalisation Variables</h3><div class="small">Write <span class="mono">{{ variable }}</span> to insert details. <span class="mono">{Hi|Hello|Namaste}</span> picks one at random (spintax) so every email is slightly different.<br><br>
    ${[...S.meta.template_vars, 'country'].map(v => `<span class="badge mono" style="margin:2px">{{ ${v} }}</span>`).join('')}
    <br><br><b>hook</b> is a ready-made sentence for the lead's segment (edit them in Settings → Email hooks). <b>ai_line</b> asks your local AI model to write an opening line from their website (needs Local AI on).<br><br>
    Conditions work too: <span class="mono">{% if lead.city %}in {{ lead.city }}{% endif %}</span></div></div></div>`;
  $$('[data-t]', body).forEach(a => a.onclick = e => { e.preventDefault(); tplEditor(tpls.find(t => t.id == a.dataset.t)); });
  $('#tp-new').onclick = () => tplEditor(null);
}
function tplEditor(t) {
  t = t || { name: '', channel: 'email', segment: '', subject: '', body: '' };
  const segs = new Set((t.segment || '').split(',').filter(Boolean));
  const box = document.createElement('div');
  box.innerHTML = `<div class="grid g2"><div><div class="form-grid"><div class="field"><label class="f">Name</label><input type="text" id="tp-name" value="${esc(t.name)}"></div>
    <div class="field"><label class="f">Channel</label><select id="tp-ch">${opt('email', 'Email', t.channel)}${opt('whatsapp', 'WhatsApp', t.channel)}${opt('call_script', 'Call script', t.channel)}</select></div>
    <div class="field"><label class="f">Use for leads in</label><select id="tp-mk">${opt('', 'Any market', t.market || '')}${opt('india', 'India', t.market)}${opt('global', 'Outside India', t.market)}</select></div></div>
    <div class="field"><label class="f">Use for segments (none = all)</label><div class="chips" id="tp-segs">${S.meta.segments.map(s => `<span class="chip ${segs.has(s.key) ? 'on' : ''}" data-s="${s.key}">${esc(s.label)}</span>`).join('')}</div></div>
    <div class="field" id="tp-subjf"><label class="f">Subject</label><input type="text" id="tp-subj" value="${esc(t.subject || '')}"></div>
    <div class="field"><label class="f">Body</label><textarea id="tp-body" rows="16" class="mono" style="font-size:12.5px">${esc(t.body || '')}</textarea></div></div>
    <div><div class="row"><b>Preview</b><span class="small muted" id="tp-pl"></span><span class="spacer"></span><button class="btn sm" id="tp-ref">↻ Refresh</button></div><div class="small" style="margin:6px 0"><b id="tp-ps"></b></div><pre class="tpl" id="tp-pb" style="max-height:60vh;overflow:auto"></pre></div></div>`;
  const prev = async () => { try { const r = await api('/api/templates/preview', { body: { subject: $('#tp-subj', box).value, body: $('#tp-body', box).value } }); $('#tp-ps', box).textContent = r.subject; $('#tp-pb', box).textContent = r.body; $('#tp-pl', box).textContent = 'for ' + r.lead_name; } catch (e) { } };
  $$('#tp-segs .chip', box).forEach(c => c.onclick = () => { segs.has(c.dataset.s) ? segs.delete(c.dataset.s) : segs.add(c.dataset.s); c.classList.toggle('on'); });
  const chf = () => { $('#tp-subjf', box).style.display = $('#tp-ch', box).value === 'email' ? '' : 'none'; };
  $('#tp-ch', box).onchange = chf; chf();
  $('#tp-ref', box).onclick = prev; let tm; $('#tp-body', box).oninput = $('#tp-subj', box).oninput = () => { clearTimeout(tm); tm = setTimeout(prev, 500); };
  const btns = [{ label: 'Cancel' }];
  if (t.id) btns.unshift({ label: 'Delete', cls: 'red', onClick: async () => { if (await confirmBox('Delete this template?', 'Delete', 'red')) { await api('/api/templates/' + t.id, { method: 'DELETE' }); routes.email('templates'); } else return false; } });
  if (t.id) btns.push({ label: 'Duplicate', onClick: async () => { await api('/api/templates', { body: { name: t.name + ' (copy)', channel: t.channel, market: t.market, segment: t.segment, subject: t.subject, body: t.body } }); routes.email('templates'); } });
  btns.push({ label: 'Save', cls: 'pri', onClick: async () => { await api('/api/templates', { body: { id: t.id, name: $('#tp-name', box).value || 'Untitled', channel: $('#tp-ch', box).value, market: $('#tp-mk', box).value, segment: [...segs].join(','), subject: $('#tp-subj', box).value, body: $('#tp-body', box).value } }); toast('Template saved'); routes.email('templates'); } });
  modal(t.id ? 'Edit template' : 'New template', box, btns, true);
  prev();
}

// =================================================================== KEYWORDS & CITIES
const MKT = { india: 'India', global: 'Global', both: 'Both' };
routes.keywords = async (tab = 'keywords') => {
  const m = $('#main');
  m.innerHTML = `<div class="page-h"><h1>Keywords &amp; Cities</h1><span class="sub">What the lead finder searches for, and where</span></div>
  <div class="tabs"><a href="#/keywords/keywords" class="${tab === 'keywords' ? 'on' : ''}">Keywords</a><a href="#/keywords/cities" class="${tab === 'cities' ? 'on' : ''}">Cities &amp; areas</a></div><div id="kc"></div>`;
  return tab === 'cities' ? citiesTab($('#kc')) : keywordsTab($('#kc'));
};
async function keywordsTab(box) {
  const rows = (await api('/api/keywords')).rows;
  S.kwMkt = S.kwMkt || '';
  box.innerHTML = `<div class="grid g-side"><div>
    <div class="filters"><input type="search" id="kw-q" placeholder="Search keywords…" style="width:220px"><select id="kw-fm">${opt('', 'All markets', S.kwMkt)}${Object.entries(MKT).map(([k, v]) => opt(k, v, S.kwMkt)).join('')}</select><span class="muted small" id="kw-n"></span></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>On</th><th>Keyword</th><th>Market</th><th>Segment</th><th>Priority</th><th>Last searched</th><th></th></tr></thead><tbody id="kw-body"></tbody></table></div></div>
  <div class="card"><h3>Add Missing Keywords</h3><textarea id="kw-new" rows="6" placeholder="One per line, e.g.&#10;jain food caterers&#10;sambar powder manufacturer&#10;indian grocery wholesale"></textarea>
    <div class="form-grid" style="margin-top:8px"><div class="field"><label class="f">Market</label><select id="kw-mk">${Object.entries(MKT).map(([k, v]) => opt(k, v, 'india')).join('')}</select></div>
    <div class="field"><label class="f">Priority</label><select id="kw-pr">${opt(1, 'Top')}${opt(2, 'Good')}${opt(3, 'Extra')}</select></div>
    <div class="field full"><label class="f">Segment (helps classify &amp; score what it finds)</label><select id="kw-seg">${segOptions('other')}</select></div></div>
    <button class="btn pri" id="kw-add">Add</button>
    <hr><div class="small muted"><b>Tips</b><br>• Each keyword is combined with each city you pick, e.g. “namkeen manufacturer” + Bikaner.<br>• Hindi words work well on Google Maps in India: “masala udyog”, “achar”, “bhojanalaya”.<br>• Abroad, use local trade words: “foodstuff trading” (Gulf), “cash and carry” (UK), “indo pak grocery” (USA).<br>• Mark a keyword <b>Both</b> to use it in India and abroad.</div></div></div>`;
  const draw = () => {
    const q = $('#kw-q').value.toLowerCase();
    const list = rows.filter(k => (!S.kwMkt || k.market === S.kwMkt) && (!q || k.keyword.includes(q)));
    $('#kw-n').textContent = `${list.length} of ${rows.length}`;
    $('#kw-body').innerHTML = list.map(k => `<tr><td><input type="checkbox" data-act="${k.id}" ${k.active ? 'checked' : ''}></td><td>${esc(k.keyword)}</td>
      <td><select data-mk="${k.id}">${Object.entries(MKT).map(([v, l]) => opt(v, l, k.market)).join('')}</select></td>
      <td><select data-seg="${k.id}">${segOptions(k.segment)}</select></td><td><select data-pr="${k.id}">${[1, 2, 3].map(p => opt(p, ['', 'Top', 'Good', 'Extra'][p], k.priority)).join('')}</select></td>
      <td class="small muted">${k.last_run_at ? ago(k.last_run_at) : 'never'}</td><td><button class="btn sm ghost" data-del="${k.id}">×</button></td></tr>`).join('');
    const patch = (id, body) => { api(`/api/keywords/${id}`, { method: 'PATCH', body }); Object.assign(rows.find(r => r.id == id), body); };
    $$('[data-act]', box).forEach(c => c.onchange = () => patch(c.dataset.act, { active: c.checked ? 1 : 0 }));
    $$('[data-mk]', box).forEach(c => c.onchange = () => patch(c.dataset.mk, { market: c.value }));
    $$('[data-seg]', box).forEach(c => c.onchange = () => patch(c.dataset.seg, { segment: c.value }));
    $$('[data-pr]', box).forEach(c => c.onchange = () => patch(c.dataset.pr, { priority: +c.value }));
    $$('[data-del]', box).forEach(b => b.onclick = async () => { await api(`/api/keywords/${b.dataset.del}`, { method: 'DELETE' }); rows.splice(rows.findIndex(r => r.id == b.dataset.del), 1); draw(); });
  };
  draw();
  $('#kw-q').oninput = draw; $('#kw-fm').onchange = e => { S.kwMkt = e.target.value; draw(); };
  $('#kw-add').onclick = async () => { const r = await api('/api/keywords', { body: { keywords: $('#kw-new').value, segment: $('#kw-seg').value, priority: $('#kw-pr').value, market: $('#kw-mk').value } }); toast(`${r.added} added`); routes.keywords('keywords'); };
}
async function citiesTab(box) {
  const rows = (await api('/api/cities')).rows;
  const countries = [...new Set(rows.map(r => r.country))].sort((a, b) => a === 'India' ? -1 : b === 'India' ? 1 : a.localeCompare(b));
  S.cityC = S.cityC || 'India';
  box.innerHTML = `<div class="grid g-side"><div>
    <div class="filters"><select id="ct-c">${countries.map(c => opt(c, `${c} (${rows.filter(r => r.country === c).length})`, S.cityC)).join('')}</select>
      <select id="ct-st"></select><input type="search" id="ct-q" placeholder="Search…" style="width:200px"></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>On</th><th>Search as</th><th>City</th><th>Region</th><th>Priority</th><th></th></tr></thead><tbody id="ct-body"></tbody></table></div></div>
  <div class="card"><h3>Add Missing Cities or Areas</h3><div class="field"><label class="f">Country</label><input type="text" id="ct-country" list="ct-countries" value="${esc(S.cityC)}"><datalist id="ct-countries">${S.meta.countries.map(c => `<option value="${esc(c)}">`).join('')}</datalist></div>
    <div class="field"><label class="f">Cities / areas — one per line</label><textarea id="ct-new" rows="6" placeholder="Leicester&#10;Wembley, London&#10;Kirti Nagar, Delhi"></textarea></div>
    <div class="form-grid"><div class="field"><label class="f">Region / state (optional)</label><input type="text" id="ct-region"></div><div class="field"><label class="f">Priority</label><select id="ct-tier">${opt(1, 'Top')}${opt(2, 'Good')}${opt(3, 'Extra')}</select></div></div>
    <button class="btn pri" id="ct-add">Add</button>
    <hr><div class="small muted"><b>Why areas?</b> Google Maps shows at most ~120 places per search. Searching “Southall, London” or “Khari Baoli, Delhi” separately finds far more businesses than the whole city at once. Any city in any country works — type the country name as it's usually written.</div></div></div>`;
  const drawStates = () => {
    const sts = [...new Set(rows.filter(r => r.country === S.cityC && r.region).map(r => r.region))].sort();
    $('#ct-st').style.display = sts.length > 1 ? '' : 'none';
    if (!sts.includes(S.cityS)) S.cityS = '';
    $('#ct-st').innerHTML = opt('', 'All states / regions', S.cityS) + sts.map(x => opt(x, `${x} (${rows.filter(r => r.country === S.cityC && r.region === x).length})`, S.cityS)).join('');
  };
  drawStates();
  $('#ct-st').onchange = e => { S.cityS = e.target.value; draw(); };
  const draw = () => {
    const q = $('#ct-q').value.toLowerCase();
    const list = rows.filter(r => r.country === S.cityC && (!S.cityS || r.region === S.cityS) && (!q || r.name.toLowerCase().includes(q)))
      .sort((a, b) => a.tier - b.tier || a.name.localeCompare(b.name));
    $('#ct-body').innerHTML = list.map(c => `<tr><td><input type="checkbox" data-act="${c.id}" ${c.active ? 'checked' : ''}></td><td>${esc(c.name)}</td><td>${esc(c.city || '')}</td><td class="small muted">${esc(c.region || '')}</td>
      <td><select data-tier="${c.id}">${[1, 2, 3].map(t => opt(t, ['', 'Top', 'Good', 'Extra'][t], c.tier)).join('')}</select></td><td><button class="btn sm ghost" data-del="${c.id}">×</button></td></tr>`).join('') || '<tr><td colspan="6" class="empty">No cities</td></tr>';
    $$('[data-act]', box).forEach(c => c.onchange = () => api(`/api/cities/${c.dataset.act}`, { method: 'PATCH', body: { active: c.checked ? 1 : 0 } }));
    $$('[data-tier]', box).forEach(c => c.onchange = () => api(`/api/cities/${c.dataset.tier}`, { method: 'PATCH', body: { tier: +c.value } }));
    $$('[data-del]', box).forEach(b => b.onclick = async () => { await api(`/api/cities/${b.dataset.del}`, { method: 'DELETE' }); rows.splice(rows.findIndex(r => r.id == b.dataset.del), 1); draw(); });
  };
  draw();
  $('#ct-c').onchange = e => { S.cityC = e.target.value; S.cityS = ''; $('#ct-country').value = S.cityC; drawStates(); draw(); };
  $('#ct-q').oninput = draw;
  $('#ct-add').onclick = async () => {
    const country = $('#ct-country').value.trim() || 'India';
    const r = await api('/api/cities', { body: { names: $('#ct-new').value, country, region: $('#ct-region').value || (country === S.cityC ? S.cityS : ''), tier: $('#ct-tier').value } });
    toast(`${r.added} added`); S.cityC = country; S.meta = await api('/api/meta'); routes.keywords('cities');
  };
}

// =================================================================== IMPORT & CAPTURE
routes.import = async () => {
  const m = $('#main');
  const bm = `javascript:(function(){var u='http://localhost:${S.meta.port}/capture';var w=window.open(u,'leaddesk_capture','width=820,height=680');var d={html:document.documentElement.outerHTML,url:location.href,title:document.title};var sent=false;function h(e){if(e.data==='leaddesk-ready'&&!sent){sent=true;w.postMessage(d,'*');}}window.addEventListener('message',h);var n=0;var t=setInterval(function(){n++;if(sent||n>60){clearInterval(t);return;}try{w.postMessage({ping:1},'*')}catch(e){}},250);})();`;
  m.innerHTML = `<div class="page-h"><h1>Import &amp; Capture</h1></div>
  <div class="grid g2">
    <div class="card"><h3><i class="ico ico-download"></i> Capture from any page you're browsing</h3>
      <p>Drag this button to your browser's bookmarks bar:</p><p><a class="bookmarklet" href="${esc(bm)}" onclick="event.preventDefault();alert('Drag me to your bookmarks bar, then click it while viewing an IndiaMART, JustDial, TradeIndia or Google Maps page.')"><i class="ico ico-download"></i> Send to LeadDesk</a></p>
      <ol class="small" style="padding-left:18px"><li>Open IndiaMART / JustDial / TradeIndia / Google Maps (or any business website) in your normal browser, logged in as usual.</li>
      <li>Search and scroll so the results you want are on screen.</li><li>Click <b><i class="ico ico-download"></i> Send to LeadDesk</b> — a small window shows the businesses found; click Save.</li></ol>
      <p class="small muted">This is the most reliable way to collect leads from sites that block automated searches: you browse normally, LeadDesk just reads the page you are already looking at. Keep LeadDesk running while you use it.</p></div>
    <div class="card"><h3><i class="ico ico-upload"></i> Import Excel / CSV</h3><p class="small muted">Your old lead lists, call sheets, or exports from other tools. Columns like Name / Company, Phone / Mobile, Email, City, Address, Website, GST are detected automatically. Duplicates are merged.</p>
      <input type="file" id="im-file" accept=".csv,.xlsx,.xlsm"><div class="row" style="margin-top:8px"><input type="text" id="im-tag" placeholder="Tag these leads (optional), e.g. old-list-2025" style="flex:1"><button class="btn pri" id="im-go">Import</button></div><div id="im-res" class="small" style="margin-top:8px"></div></div>
    <div class="card"><h3><i class="ico ico-copy"></i> Paste text</h3><p class="small muted">Select a results page (Ctrl+A), copy (Ctrl+C) and paste here — or paste any list of businesses. Each block with a phone number or email becomes a lead.</p>
      <textarea id="pa-text" rows="9" placeholder="Shree Ganesh Masala&#10;Naya Bazar, Delhi&#10;98100 11223&#10;&#10;Kumar Hing Bhandar ..."></textarea>
      <div class="row" style="margin-top:8px"><input type="text" id="pa-city" placeholder="City (if not in the text)"><span class="spacer"></span><button class="btn" id="pa-prev">Preview</button><button class="btn pri" id="pa-go">Import</button></div><div id="pa-res" class="small" style="margin-top:8px"></div></div>
    <div class="card"><h3><i class="ico ico-merge"></i> Clean up duplicates</h3><p class="small muted">The same business often appears on Google Maps, IndiaMART and JustDial. LeadDesk merges matches automatically by phone, email, website, and name + city. Use this to review anything that slipped through.</p><button class="btn" id="dup-go">Find Duplicates</button></div>
  </div>`;
  $('#im-go').onclick = async () => {
    const f = $('#im-file').files[0]; if (!f) { toast('Choose a file first', true); return; }
    const fd = new FormData(); fd.append('file', f); fd.append('tag', $('#im-tag').value);
    $('#im-res').textContent = 'Importing…'; const r = await api('/api/import', { body: fd });
    $('#im-res').innerHTML = `✓ <b>${r.added}</b> new, <b>${r.merged}</b> merged into existing. Columns used: ${Object.entries(r.mapped).map(([k, v]) => `${esc(k)} → ${esc(v)}`).join(', ')}. <a href="#/leads">View leads →</a>`;
  };
  $('#pa-prev').onclick = async () => { const r = await api('/api/import/paste', { body: { text: $('#pa-text').value, preview: true } }); $('#pa-res').innerHTML = r.rows.length ? `<b>${r.rows.length} found:</b><br>` + r.rows.slice(0, 30).map(x => `• ${esc(x.name)} — ${esc((x.phones || [])[0] || '')} ${esc((x.emails || [])[0] || '')} ${esc(x.city || '')}`).join('<br>') : 'Nothing found — each business needs a phone number or email.'; };
  $('#pa-go').onclick = async () => { const r = await api('/api/import/paste', { body: { text: $('#pa-text').value, city: $('#pa-city').value } }); $('#pa-res').innerHTML = `✓ ${r.added} new, ${r.merged} merged (${r.found} found). <a href="#/leads">View leads →</a>`; };
  $('#dup-go').onclick = duplicates;
};

// =================================================================== SETTINGS
routes.settings = async (tab = 'profile') => {
  const m = $('#main');
  const s = await api('/api/settings');
  const basic = [['profile', 'Business profile'], ['email', 'Email'], ['phone', 'Phone App'], ['backup', 'Backup']];
  const adv = [['finding', 'Lead finding'], ['scoring', 'Lead scoring'], ['hooks', 'Email hooks'], ['ai', 'Local AI']];
  if (adv.some(([k]) => k === tab)) setAdv(true);
  const tabs = S.adv ? [...basic.slice(0, 3), ...adv, basic[3]] : basic;
  m.innerHTML = `<div class="page-h"><h1>Settings</h1><div class="right"><label class="check small" title="Shows lead-finding, scoring, email hook and AI settings, and the technical email options"><input type="checkbox" id="adv-on" ${S.adv ? 'checked' : ''}> Show advanced settings</label></div></div>
    <div class="tabs">${tabs.map(([k, l]) => `<a href="#/settings/${k}" class="${tab === k ? 'on' : ''}">${l}</a>`).join('')}</div><div id="set" style="max-width:900px"></div>`;
  $('#adv-on').onchange = e => { setAdv(e.target.checked); routes.settings(adv.some(([k]) => k === tab) && !S.adv ? 'profile' : tab); };
  const box = $('#set');
  const inp = (grp, k, label, type = 'text', help = '') => `<div class="field"><label class="f">${label}</label><input type="${type}" data-g="${grp}" data-k="${k}" value="${esc(s[grp][k] ?? '')}">${help ? `<div class="small muted">${help}</div>` : ''}</div>`;
  const chk = (grp, k, label, help = '') => `<div class="field"><label class="check"><input type="checkbox" data-g="${grp}" data-k="${k}" ${s[grp][k] ? 'checked' : ''}> ${label}</label>${help ? `<div class="small muted" style="margin-left:22px">${help}</div>` : ''}</div>`;
  const collect = grp => { const o = {}; $$(`[data-g="${grp}"]`, box).forEach(el => { o[el.dataset.k] = el.type === 'checkbox' ? el.checked : el.type === 'number' ? +el.value : el.value; }); return o; };
  const saveBtn = (grp, after) => { $('#save', box).onclick = async () => { await api('/api/settings/' + grp, { body: collect(grp) }); toast('Saved'); S.meta = (await api('/api/meta')); $('#brand-co').textContent = S.meta.profile.company || 'Lead engine'; if (after) after(); }; };
  if (tab === 'phone') return phoneTab(box);
  if (tab === 'profile') {
    box.innerHTML = `<div class="card"><h3>Your Business</h3><p class="small muted">Used in email templates, WhatsApp messages and call scripts.</p><div class="form-grid">
      ${inp('profile', 'company', 'Company name')}${inp('profile', 'sender_name', 'Your name')}${inp('profile', 'phone', 'Phone / WhatsApp')}${inp('profile', 'email', 'Business email')}
      ${inp('profile', 'website', 'Website')}${inp('profile', 'city', 'City')}<div class="full">${inp('profile', 'products', 'What you sell (one line)', 'text', 'e.g. "Hing Powder, Hing Dana and Hing Premium"')}</div></div><button class="btn pri" id="save">Save</button></div>`;
    saveBtn('profile');
  }
  if (tab === 'email') {
    const e = s.email;
    box.innerHTML = `<div class="card"><h3>Connect Your Mailbox</h3>
      <div class="notice info small"><b>Gmail:</b> turn on 2-Step Verification, then create an <b>App password</b> (Google Account → Security → App passwords) and paste it below — not your normal password.<br><b>Zoho Mail (India):</b> use smtp.zoho.in; if you have 2FA, create an app-specific password in Zoho Accounts.<br>Your password stays in the local database on this laptop only.</div>
      <div class="form-grid"><div class="field"><label class="f">Provider</label><select id="prov">${Object.keys(s.presets).map(p => opt(p, { gmail: 'Gmail / Google Workspace', zoho_in: 'Zoho Mail (India, .in)', zoho: 'Zoho Mail (.com)', outlook: 'Outlook / Microsoft 365', custom: 'Other (custom SMTP)' }[p], e.provider)).join('')}</select></div><div></div>
      ${inp('email', 'username', 'Your email address')}${inp('email', 'password', 'App password', 'password')}
      ${inp('email', 'from_name', 'Name shown to recipients')}${inp('email', 'daily_limit', 'Max emails per day (after warm-up)', 'number', 'Recommended: 30. A new mailbox starts at 15/day and climbs automatically.')}</div>
      <details class="adv" ${S.adv ? 'open' : ''}><summary>Advanced email settings</summary><div class="form-grid" style="margin-top:10px">
      ${inp('email', 'from_email', 'From email (if different from login)')}${inp('email', 'reply_to', 'Reply-to (optional)')}
      ${inp('email', 'smtp_host', 'SMTP server')}${inp('email', 'smtp_port', 'SMTP port', 'number')}${inp('email', 'imap_host', 'IMAP server (for replies)')}${inp('email', 'imap_port', 'IMAP port', 'number')}
      <div class="full">${chk('email', 'imap_enabled', 'Check inbox for replies, STOP and bounces')}${chk('email', 'bcc_self', 'BCC myself on every email')}${chk('email', 'ramp_enabled', 'Warm-up: start low and increase the daily limit gradually', 'Starts at the number below and adds a few emails every few days until it reaches your max. Protects a new mailbox from spam filters.')}</div>
      ${inp('email', 'ramp_start', 'Warm-up: emails per day at the start', 'number')}${inp('email', 'ramp_step', 'Warm-up: add this many…', 'number')}
      ${inp('email', 'ramp_every_days', '…every this many days', 'number')}${inp('email', 'bounce_pause_pct', 'Pause sending if bounces exceed (%)', 'number')}
      ${inp('email', 'min_gap_sec', 'Min seconds between emails', 'number')}${inp('email', 'max_gap_sec', 'Max seconds between emails', 'number')}
      ${inp('email', 'window_start', 'Send from (e.g. 10:00)')}${inp('email', 'window_end', 'Send until (e.g. 18:30)')}
      <div class="field full"><label class="f">Send on</label><div class="chips">${['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d, i) => `<label class="chip"><input type="checkbox" class="sday" value="${i}" ${(e.send_days || []).map(Number).includes(i) ? 'checked' : ''}> ${d}</label>`).join('')}</div></div>
      <div class="full">${inp('email', 'optout_text', 'Opt-out line (added to every email as {{ optout }})')}</div>${inp('email', 'default_greeting', 'Greeting when no contact name is known')}</div></details>
      <div class="row" style="margin-top:12px"><button class="btn pri" id="save">Save</button><button class="btn" id="etest">Save &amp; Test Connection</button><span id="eres" class="small"></span></div></div>`;
    $('#prov').onchange = ev => { const p = s.presets[ev.target.value] || {}; Object.entries(p).forEach(([k, v]) => { const el = $(`[data-g=email][data-k=${k}]`, box); if (el) el.value = v; }); };
    const save = async () => { const o = collect('email'); o.provider = $('#prov').value; o.send_days = $$('.sday', box).filter(x => x.checked).map(x => +x.value); if (!o.from_name) o.from_name = s.profile.sender_name; await api('/api/settings/email', { body: o }); toast('Saved'); };
    $('#save').onclick = save;
    $('#etest').onclick = async () => { await save(); $('#eres').textContent = 'Testing…'; const r = await api('/api/email/test', { body: {} }); $('#eres').innerHTML = Object.entries(r.result).map(([k, v]) => `${k.toUpperCase()}: <b style="color:${v === 'ok' ? 'var(--green)' : 'var(--red)'}">${esc(v)}</b>`).join(' · '); };
  }
  if (tab === 'finding') {
    box.innerHTML = `<div class="card"><h3>Browser</h3>
      ${chk('scraper', 'headless', 'Run the browser hidden', 'Leave this off at first: with a visible window you can log in to IndiaMART / JustDial and solve any “are you human?” checks yourself. LeadDesk never tries to get around them.')}
      <div class="field"><label class="f">Browser to use</label><select data-g="scraper" data-k="browser_channel">${[['auto', 'Automatic (Edge or Chrome already on this PC)'], ['msedge', 'Microsoft Edge'], ['chrome', 'Google Chrome'], ['', 'Built-in Chromium (run: python -m playwright install chromium)']].map(([v, l]) => opt(v, l, s.scraper.browser_channel)).join('')}</select></div>
      <div class="form-grid">${inp('scraper', 'delay_min', 'Min pause between pages (sec)', 'number')}${inp('scraper', 'delay_max', 'Max pause between pages (sec)', 'number')}</div>
      <p class="small muted">Slower = friendlier to the sites and less likely to be blocked. 2–5 seconds is a good, human-like pace.</p></div>
      <div class="card" style="margin-top:12px"><h3>Depth</h3>
      ${chk('scraper', 'maps_open_each_place', 'Google Maps: open every place for phone + website', 'Slower but much more complete.')}
      ${chk('scraper', 'open_profiles', 'IndiaMART / TradeIndia / JustDial: open company profile pages', 'Adds GST, contact person, turnover, employees, year established.')}
      ${inp('scraper', 'max_profiles_per_search', 'Max profile pages to open per search', 'number')}
      ${chk('scraper', 'find_websites', 'Find missing websites through web search', 'Then visits the website for emails and mobile numbers.')}
      <hr><b class="small">Cross-check (India)</b>
      ${chk('scraper', 'crosscheck_indiamart', 'Cross-check B2B leads on IndiaMART by default', 'After a Google Maps search, the best leads are looked up on IndiaMART for GST, TrustSEAL, business type and rating.')}
      ${chk('scraper', 'crosscheck_justdial', 'Also cross-check on JustDial by default', 'Adds a second rating and review count — useful for caterers, restaurants and shops.')}
      ${inp('scraper', 'crosscheck_max', 'Max leads to cross-check per search run', 'number')}
      ${chk('scraper', 'guess_emails', 'Guess info@company-domain when no email is found', 'Only if the domain accepts email (needs: pip install dnspython). Guessed emails are marked and score lower; bounces are detected automatically.')}
      <button class="btn pri" id="save">Save</button></div>`;
    saveBtn('scraper');
  }
  if (tab === 'scoring') {
    const sc = s.scoring, rc = sc.reputation;
    box.innerHTML = `<div class="card"><h3>How Leads Are Scored (0–100)</h3><p class="small">
      <b>Fit (up to 40)</b> — segment weight below + size signals (Pvt Ltd, factory, chains, TrustSEAL, ISO/FSSAI) + hing-relevant words on their website/listing + priority city + GST + found on several directories. <i>Google-Maps-only leads aren't marked down for the GST / directory points that were never checked: their Fit is judged out of what Maps can show.</i><br>
      <b>Reputation (up to 11)</b> — a small part, by research: star rating <i>and</i> number of reviews, from Google Maps first (else JustDial / IndiaMART).<br>
      <b>Reachability (up to 15)</b> — mobile/WhatsApp, company email, website, named contact person.<br>
      <b>Engagement (−30 to +30)</b> — stage reached and responses: interested, sample requested, replies; minus for not interested, wrong number, repeated no-answers.<br>
      Grades: <b>A</b> ≥ ${sc.thresholds.A}, <b>B</b> ≥ ${sc.thresholds.B}, <b>C</b> ≥ ${sc.thresholds.C}, else D.<br>
      <b>First, a gate: is it a hing buyer?</b> Judged from the business’s own Google category, name and description — never from the keyword searched. Another trade (cement, furniture, pharmacy, clinic, salon…) → grade D. Unclear (“Pharmaceutical company”, no type listed) → at most C. A general “Manufacturer / Wholesaler” found by a food search → at most B until a call confirms. Change any lead with “Hing buyer? Yes / No” on the lead.</p></div>
      <div class="card" style="margin-top:12px"><h3>Reputation: Stars + Reviews</h3>
      <p class="small muted">Review count shows how busy (and how big a hing buyer) a business is, so it earns points on a rising curve: 10 → 100 → 1,000 reviews each add a similar step. Factories, wholesalers and importers get few Google reviews even when large, so they reach full points much sooner than shops and restaurants. Stars are <b>smoothed</b>: every business starts with a few imaginary average reviews, so 5.0★ from 3 reviews can't beat 4.5★ from 900.</p>
      <div class="form-grid">
        <div class="field"><label class="f">Max points for review count</label><input type="number" data-r="volume_max" value="${rc.volume_max}" min="0" max="20"></div>
        <div class="field"><label class="f">Reviews for full points — shops, hotels, restaurants</label><input type="number" data-r="volume_full_at" value="${rc.volume_full_at}" min="10"></div>
        <div class="field"><label class="f">Reviews for full points — factories, wholesalers, importers</label><input type="number" data-r="volume_full_at_b2b" value="${rc.volume_full_at_b2b ?? 150}" min="10"></div>
        <div class="field"><label class="f">Max points for stars</label><input type="number" data-r="stars_max" value="${rc.stars_max}" min="0" max="20"></div>
        <div class="field"><label class="f">Penalty for poor rating (below 3.3★, 20+ reviews)</label><input type="number" data-r="poor_penalty" value="${rc.poor_penalty}" min="0" max="15"></div>
        <div class="field"><label class="f">Stars that earn 0 points (at or below)</label><input type="number" step="0.1" data-r="stars_floor" value="${rc.stars_floor}"></div>
        <div class="field"><label class="f">Stars that earn full points (at or above)</label><input type="number" step="0.1" data-r="stars_top" value="${rc.stars_top}"></div>
        <div class="field"><label class="f">Smoothing: imaginary reviews</label><input type="number" data-r="prior_reviews" value="${rc.prior_reviews}" min="0"></div>
        <div class="field"><label class="f">…at rating</label><input type="number" step="0.1" data-r="prior_rating" value="${rc.prior_rating}"></div>
      </div>
      <div class="small"><b>Examples with these settings</b></div><table class="tbl" id="rep-ex" style="margin-top:6px"></table></div>
      <div class="card" style="margin-top:12px"><h3>Segment Weights <small>0–30: how valuable each type of buyer is for you</small></h3>
      ${S.meta.segments.map(g => `<div class="hbar"><span class="lab">${esc(g.label)}</span><input type="range" min="0" max="30" value="${sc.segment_weights[g.key] ?? 5}" data-w="${g.key}" style="flex:1"><span class="num" id="wv-${g.key}">${sc.segment_weights[g.key] ?? 5}</span></div>`).join('')}</div>
      <div class="card" style="margin-top:12px"><h3>Priority Cities <small>+3 points (e.g. close to you for delivery)</small></h3><textarea id="sc-cities" rows="3">${esc((sc.priority_cities || []).join(', '))}</textarea>
      <div class="form-grid" style="margin-top:10px">${['A', 'B', 'C'].map(g => `<div class="field"><label class="f">Grade ${g} from score</label><input type="number" id="th-${g}" value="${sc.thresholds[g]}"></div>`).join('')}</div>
      <button class="btn pri" id="save">Save &amp; Rescore All Leads</button></div>`;
    const readRc = () => { const o = {}; $$('[data-r]', box).forEach(i => o[i.dataset.r] = +i.value); return o; };
    const repPts = (r, n, c, b2b) => {
      if (!r && !n) return [0, 0];
      const full = b2b ? (c.volume_full_at_b2b || 150) : c.volume_full_at;
      const vol = n ? Math.round(Math.min(c.volume_max, c.volume_max * Math.log10(1 + n) / Math.log10(1 + Math.max(2, full)))) : 0;
      let st = 0;
      if (r) { const adj = (n * r + c.prior_reviews * c.prior_rating) / (n + c.prior_reviews || 1); st = Math.round(c.stars_max * Math.min(1, Math.max(0, (adj - c.stars_floor) / Math.max(0.1, c.stars_top - c.stars_floor)))); if (adj < 3.3 && n >= 20) st = -c.poor_penalty; }
      return [vol, st];
    };
    const ex = () => {
      const c = readRc();
      const rows = [[4.4, 40, 'Masala factory (B2B)', 1], [4.2, 150, 'Big wholesaler (B2B)', 1], [5.0, 3, 'Tiny new shop', 0], [4.3, 250, 'Busy restaurant', 0], [4.4, 1200, 'Big, popular hotel', 0], [2.8, 300, 'Busy but poorly rated', 0], [0, 0, 'No Google reviews', 0]];
      $('#rep-ex').innerHTML = `<thead><tr><th>Business</th><th>Rating</th><th>Review pts</th><th>Star pts</th><th>Reputation</th></tr></thead><tbody>${rows.map(([r, n, l, b2b]) => { const [v, st] = repPts(r, n, c, b2b); return `<tr><td>${l}</td><td>${r ? stars(r, n) : '—'}</td><td>${v}</td><td>${st}</td><td><b>${v + st}</b></td></tr>`; }).join('')}</tbody>`;
    };
    ex(); $$('[data-r]', box).forEach(i => i.oninput = ex);
    $$('[data-w]', box).forEach(r => r.oninput = () => $('#wv-' + r.dataset.w).textContent = r.value);
    $('#save').onclick = async () => {
      const w = {}; $$('[data-w]', box).forEach(r => w[r.dataset.w] = +r.value);
      await api('/api/settings/scoring', { body: { segment_weights: w, reputation: readRc(), priority_cities: $('#sc-cities').value.split(',').map(x => x.trim()).filter(Boolean), thresholds: { A: +$('#th-A').value, B: +$('#th-B').value, C: +$('#th-C').value } } });
      toast('Saved — rescoring in the background');
    };
  }
  if (tab === 'hooks') {
    box.innerHTML = `<div class="card"><h3>Segment Hooks <small>inserted into emails as {{ hook }}</small></h3><p class="small muted">One or two sentences that speak to why <i>that kind of business</i> should care about your hing. This is what makes a template feel personal without AI.</p>
      ${S.meta.segments.map(g => `<div class="field"><label class="f">${esc(g.label)}</label><textarea data-h="${g.key}" rows="2">${esc(s.hooks[g.key] || '')}</textarea></div>`).join('')}<button class="btn pri" id="save">Save</button></div>`;
    $('#save').onclick = async () => { const h = {}; $$('[data-h]', box).forEach(t => h[t.dataset.h] = t.value); await api('/api/settings/hooks', { body: h }); toast('Saved'); };
  }
  if (tab === 'ai') {
    const st = await api('/api/ai/status', { quiet: true });
    box.innerHTML = `<div class="card"><h3>Local AI (Optional, Free, Private)</h3>
      <p class="small">LeadDesk can use a small AI model running <b>on your own laptop</b> through <a href="https://ollama.com" target="_blank">Ollama</a> — no API keys, no per-email cost, nothing leaves your computer. It writes a personalised first line from the lead's website (<span class="mono">{{ ai_line }}</span>) and can rewrite an email in the compose window.</p>
      <ol class="small"><li>Install Ollama from ollama.com</li><li>Open a terminal and run: <span class="mono">ollama pull ${esc(st.gpu ? st.gpu.recommended : 'qwen2.5:3b')}</span> (≈2 GB; uses your graphics card if you have one)</li><li>Tick “Enable” below and save.</li></ol>
      <div class="notice ${st.reachable ? (st.model_ok ? 'ok' : 'warn') : 'warn'} small">${st.reachable ? `Ollama is running. Models installed: ${esc((st.models || []).join(', ') || 'none')}. ${st.model_ok ? '' : 'The selected model is not installed yet.'}` : 'Ollama is not reachable at the address below (not installed or not running). Everything else in LeadDesk works without it.'}</div>
      ${chk('ai', 'enabled', 'Enable local AI')}<div class="form-grid">${inp('ai', 'url', 'Ollama address')}${inp('ai', 'model', 'Model name', 'text', 'Recommended for this laptop: ' + st.gpu.recommended)}</div>
      <button class="btn pri" id="save">Save</button></div>
      <div class="card" style="margin-top:12px"><h3>Your Graphics Card</h3>
      ${st.gpu.gpus.length ? st.gpu.gpus.map(g => `<div class="notice ok small" style="margin:0 0 8px"><b>${esc(g.name)}</b> — ${(g.vram_mb / 1024).toFixed(1)} GB video memory (driver ${esc(g.driver)}). Ollama uses it automatically.</div>`).join('')
        : '<div class="notice warn small" style="margin:0 0 8px">No NVIDIA card detected (or its driver is missing). The AI still works on the processor, just slower. Laptop with a GTX 1650? Install the latest NVIDIA driver from nvidia.com.</div>'}
      <table class="tbl small"><thead><tr><th>Model</th><th>Download</th><th></th></tr></thead><tbody>${st.gpu.suggestions.map(m => `<tr><td class="mono">${esc(m.model)}${m.model === st.gpu.recommended ? ' <span class="badge">best fit</span>' : ''}</td><td>${m.size_gb} GB</td><td>${esc(m.note)}</td></tr>`).join('')}</tbody></table>
      <p class="small muted">Download a model once in Command Prompt: <span class="mono">ollama pull ${esc(st.gpu.recommended)}</span> — then put its name above and save.</p>
      ${st.gpu.loaded && st.gpu.loaded.length ? `<div class="small">In memory now: ${st.gpu.loaded.map(m => `${esc(m.name)} (${m.size_gb} GB, ${m.on_gpu_pct}% on the graphics card)`).join(', ')}</div>` : ''}
      <button class="btn" id="ai-test" ${st.reachable ? '' : 'disabled'}><i class="ico ico-bolt"></i> Test Speed</button><div id="ai-res" class="small" style="margin-top:8px"></div></div>`;
    saveBtn('ai', () => routes.settings('ai'));
    $('#ai-test').onclick = async e => {
      e.target.disabled = true; $('#ai-res').textContent = 'Asking your local AI… (the first time loads the model, 10–40 s)';
      const t = await api('/api/ai/speedtest', { body: {} }); e.target.disabled = false;
      $('#ai-res').innerHTML = t.ok ? `<div class="notice ${t.on_gpu_pct >= 90 ? 'ok' : 'warn'}" style="margin:0"><b>${t.tokens_per_sec ?? '?'} words-pieces per second</b> · ${t.on_gpu_pct == null ? '' : t.on_gpu_pct >= 90 ? 'running fully on your graphics card' : t.on_gpu_pct > 0 ? `only ${t.on_gpu_pct}% fits on the graphics card — pick a smaller model for speed` : 'running on the processor (no graphics card used)'}<br><i>“${esc(t.text)}”</i></div>` : `<div class="notice warn" style="margin:0">${esc(t.error)}</div>`;
    };
  }
  if (tab === 'backup') {
    box.innerHTML = `<div class="card"><h3>Backup</h3><p class="small muted">All your leads, history, templates and settings live in one file on this laptop:<br><span class="mono">${esc(s.db_path)}</span><br>Download a backup regularly (e.g. weekly) and keep it on Google Drive or a pen drive.</p>
      <a class="btn pri" href="/api/backup"><i class="ico ico-download"></i> Download Backup</a></div>
      <div class="card" style="margin-top:12px"><h3>Restore</h3><p class="small muted">Replaces all current data with a backup file. A safety copy of the current data is kept next to the database.</p>
      <input type="file" id="rs-file" accept=".db"><button class="btn red" id="rs-go">Restore</button></div>
      <div class="card" style="margin-top:12px"><h3>Rescore</h3><p class="small muted">Recalculate every lead's score (runs automatically when you change scoring settings).</p><button class="btn" id="rsc">Rescore All Leads</button></div>`;
    $('#rs-go').onclick = async () => { const f = $('#rs-file').files[0]; if (!f) return; if (!(await confirmBox('Replace ALL current data with this backup?', 'Restore', 'red'))) return; const fd = new FormData(); fd.append('file', f); await api('/api/restore', { body: fd }); toast('Restored'); location.hash = '#/dashboard'; };
    $('#rsc').onclick = async () => { await api('/api/rescore', { body: {} }); toast('Rescoring in the background'); };
  }
};

// =================================================================== boot
(async function boot() {
  S.meta = await api('/api/meta');
  $('#brand-co').textContent = S.meta.profile.company || 'Lead engine';
  route(); refreshBadges(); setInterval(refreshBadges, 30000);
})();
