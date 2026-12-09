/* LeadDesk phone app — talks to LeadDesk on your laptop. Plain JavaScript, no outside libraries. */
'use strict';
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => (s ?? '').toString().replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmtN = n => (n ?? 0).toLocaleString('en-IN');
const fmtRs = n => '₹' + Math.round(n || 0).toLocaleString('en-IN');
// laptop times have no time zone: shift them by the laptop↔phone clock difference measured on each status check
let SKEW = 0; try { SKEW = +JSON.parse(localStorage.getItem('ld.skew')) || 0; } catch (e) { }
const dt = s => s ? new Date(Date.parse(String(s).replace(' ', 'T')) + SKEW) : null;
const pad2 = n => String(n).padStart(2, '0');
const localISO = d0 => { const d = new Date(d0.getTime() - (typeof SKEW === 'number' ? SKEW : 0)); return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}T${pad2(d.getHours())}:${pad2(d.getMinutes())}`; };
const uid = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const buzz = (ms = 12) => { try { navigator.vibrate && navigator.vibrate(ms); } catch (e) { } };
const isIOS = /iPhone|iPad|iPod/.test(navigator.userAgent);
const standalone = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

function ago(s) {
  if (!s) return '';
  const d = typeof s === 'number' ? new Date(s) : dt(s), diff = (Date.now() - d) / 1000;
  if (diff < -86400) return 'in ' + Math.round(-diff / 86400) + 'd';
  if (diff < -3600) return 'in ' + Math.round(-diff / 3600) + 'h';
  if (diff < -60) return 'in ' + Math.round(-diff / 60) + ' min';
  if (diff < 60) return 'just now';
  if (diff < 3600) return Math.round(diff / 60) + ' min ago';
  if (diff < 86400) return Math.round(diff / 3600) + 'h ago';
  if (diff < 86400 * 30) return Math.round(diff / 86400) + 'd ago';
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });
}
const fmtTime = s => s ? dt(s).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' }) : '';
const fmtDay = s => {
  if (!s) return '';
  const d = dt(s), t = new Date(); const tom = new Date(); tom.setDate(t.getDate() + 1);
  if (d.toDateString() === t.toDateString()) return 'Today ' + fmtTime(s);
  if (d.toDateString() === tom.toDateString()) return 'Tomorrow ' + fmtTime(s);
  return d.toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' }) + ', ' + fmtTime(s);
};

// ------------------------------------------------------------------ icons
const P = {
  home: 'M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z', search: 'M11 4a7 7 0 1 0 0 14a7 7 0 0 0 0-14zM20 20l-4-4',
  list: 'M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01', cal: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4', more: 'M5 12h.01M12 12h.01M19 12h.01',
  phone: 'M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2', chat: 'M4 5h16v11H9l-5 4z',
  mail: 'M3 6h18v12H3zM3 7l9 6 9-6', pin: 'M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12zM12 7.5a2 2 0 1 0 0 4a2 2 0 0 0 0-4',
  star: 'M12 3l2.8 5.8 6.2.9-4.5 4.4 1.1 6.2L12 17.3l-5.6 3 1.1-6.2L3 9.7l6.2-.9z', refresh: 'M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7',
  back: 'M15 5l-7 7 7 7', mic: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3',
  laptop: 'M5 5h14v10H5zM2 19h20', bell: 'M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4', share: 'M12 3v12M7 8l5-5 5 5M5 13v7h14v-7',
  plus: 'M12 5v14M5 12h14', check: 'M5 12l5 5 9-10', x: 'M6 6l12 12M18 6L6 18', clock: 'M12 7v5l3 2M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18',
  play: 'M7 5l12 7-12 7z', lock: 'M6 11h12v9H6zM8 11V8a4 4 0 0 1 8 0v3', user: 'M12 12a4 4 0 1 0 0-8a4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0',
  edit: 'M4 20h4L19 9l-4-4L4 16z', skip: 'M6 5l9 7-9 7zM18 5v14', globe: 'M12 3a9 9 0 1 0 0 18a9 9 0 0 0 0-18zM3 12h18M12 3c3 3.5 3 14.5 0 18M12 3c-3 3.5-3 14.5 0 18',
  bolt: 'M13 3L5 14h6l-1 7 8-11h-6z', shield: 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', download: 'M12 4v11M7 10l5 5 5-5M5 20h14',
  filter: 'M4 5h16l-6 8v6l-4-2v-4z', sort: 'M7 4v16M3 16l4 4 4-4M17 20V4M13 8l4-4 4 4', trash: 'M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13',
  inbox: 'M3 13l3-8h12l3 8v6H3zM3 13h5l1 3h6l1-3h5', robot: 'M7 8h10v10H7zM12 4v4M9.5 12h.01M14.5 12h.01M10 15h4', contacts: 'M5 4h14v16H5zM9 9.5a3 3 0 1 0 6 0a3 3 0 0 0-6 0M8 17a4 4 0 0 1 8 0',
};
const ic = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${P[n] || ''}"/></svg>`;

// ------------------------------------------------------------------ local storage
const LS = {
  get(k, d = null) { try { const v = localStorage.getItem('ld.' + k); return v === null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('ld.' + k, JSON.stringify(v)); } catch (e) { } },
  del(k) { try { localStorage.removeItem('ld.' + k); } catch (e) { } },
};
const S = { token: LS.get('token'), meta: LS.get('meta'), status: null, timers: [], net: 'ok', lastRoute: null };

// ------------------------------------------------------------------ talking to the laptop
class NetErr extends Error { constructor(kind, msg) { super(msg); this.kind = kind; } }
const CACHE_MAX = 60;
function cachePut(path, j) {
  try {
    const idx = LS.get('cidx', []).filter(p => p !== path); idx.unshift(path);
    while (idx.length > CACHE_MAX) LS.del('c:' + idx.pop());
    LS.set('cidx', idx); LS.set('c:' + path, { at: Date.now(), j });
  } catch (e) { }
}
const cacheGet = path => LS.get('c:' + path);

async function rawFetch(path, opts) {
  let r;
  try { r = await fetch(path, { ...opts, redirect: 'manual', credentials: 'same-origin', cache: 'no-store' }); }
  catch (e) { throw new NetErr(navigator.onLine === false ? 'offline' : 'network', 'No connection'); }
  if (r.type === 'opaqueredirect' || r.status === 0 || (r.status >= 300 && r.status < 400)) throw new NetErr('login', 'Sign in again');
  const ct = r.headers.get('content-type') || '';
  if (!ct.includes('json')) {
    if (r.status >= 500 || r.status === 404) throw new NetErr('laptop', 'Laptop not reachable');
    return r;  // a file (export)
  }
  const j = await r.json();
  if (j.ld === 'laptop_offline') throw new NetErr('laptop', j.error);
  if (r.status === 401 && j.ld === 'unpaired') throw new NetErr('unpaired', j.error);
  if (r.status === 403 && ['no_access', 'access_invalid'].includes(j.ld)) throw new NetErr('login', j.error);
  if (r.status === 403 && j.ld === 'off') throw new NetErr('off', j.error);
  if (r.status === 429) throw new NetErr('blocked', j.error);
  j._status = r.status;
  return j;
}

function headers(json, rid) {
  const h = {};
  if (S.token) h.Authorization = 'Bearer ' + S.token;
  if (json) h['Content-Type'] = 'application/json';
  if (rid) h['X-Request-Id'] = rid;
  return h;
}

function setNet(kind) {
  const was = S.net; S.net = kind || 'ok';
  if (was !== S.net) renderBanner();
  if (S.net === 'ok' && was !== 'ok') flushOutbox();
}

async function api(path, o = {}) {
  const method = o.method || (o.body !== undefined ? 'POST' : 'GET');
  const rid = method === 'GET' ? null : (o.rid || uid());
  try {
    const j = await rawFetch(path, { method, headers: headers(o.body !== undefined, rid), body: o.body !== undefined ? JSON.stringify(o.body) : undefined });
    setNet('ok');
    if (j instanceof Response) return j;
    if (!j.ok) { if (!o.quiet) toast(j.error || 'Something went wrong', true); throw new NetErr('app', j.error); }
    if (method === 'GET' && o.cache !== false) cachePut(path, j);
    return j;
  } catch (e) {
    if (!(e instanceof NetErr) || e.kind === 'app') throw e;
    if (e.kind === 'unpaired') { signOutLocal(); throw e; }
    setNet(e.kind);
    if (method === 'GET') {
      const c = cacheGet(path);
      if (c) return { ...c.j, _stale: c.at };
    } else if (o.queue) {
      const box = LS.get('outbox', []); box.push({ rid, path, method, body: o.body, label: o.queue, at: Date.now() }); LS.set('outbox', box);
      renderBanner(); toast('Saved on the phone — will sync when the laptop is reachable');
      return { ok: true, queued: true };
    }
    if (!o.quiet) toast(netMsg(e.kind), true);
    throw e;
  }
}
const netMsg = k => ({ offline: 'You are offline', network: 'Could not reach the laptop', laptop: 'The laptop is not reachable right now', login: 'Please sign in again', off: 'Remote access is switched off on the laptop', blocked: 'Too many failed attempts — try again later' }[k] || 'Connection problem');

let flushing = false;
async function flushOutbox() {
  if (flushing) return; flushing = true;
  try {
    let box = LS.get('outbox', []);
    while (box.length) {
      const it = box[0];
      try {
        const j = await rawFetch(it.path, { method: it.method, headers: headers(true, it.rid), body: JSON.stringify(it.body) });
        if (j && j.ok === false) toast(`Could not sync “${it.label}”: ${j.error}`, true);
      } catch (e) { if (e instanceof NetErr && e.kind !== 'app') break; }
      box = LS.get('outbox', []).filter(x => x.rid !== it.rid); LS.set('outbox', box);
    }
    if (!box.length) renderBanner();
  } finally { flushing = false; }
}

// ------------------------------------------------------------------ ui helpers
function toast(msg, err) {
  const t = document.createElement('div'); if (err) { t.className = 'err'; t.setAttribute('role', 'alert'); } t.textContent = msg;
  $('#toast').appendChild(t); setTimeout(() => t.remove(), err ? 5000 : 2800);
}
function sheet(html, onOpen) {
  const sh = $('#sheet'); S.sheetFrom = document.activeElement;
  sh.innerHTML = '<div class="grab" aria-hidden="true"></div>' + html; sh.scrollTop = 0; sh.style.transform = '';
  sh.classList.add('on'); $('#scrim').classList.add('on'); document.body.style.overflow = 'hidden';
  sh.setAttribute('tabindex', '-1'); setTimeout(() => sh.focus({ preventScroll: true }), 50);
  // drag down (from the top of the sheet) to dismiss, like iOS: past 25 % of its height or a quick flick closes it
  let y0 = null, t0 = 0, dy = 0;
  sh.onpointerdown = e => { if (sh.scrollTop > 0 || e.target.closest('input, textarea, select, button, a, .chips.scroll')) return; y0 = e.clientY; t0 = Date.now(); dy = 0; sh.style.transition = 'none'; };
  sh.onpointermove = e => { if (y0 == null) return; dy = Math.max(0, e.clientY - y0); if (dy > 4) sh.style.transform = `translateY(${dy}px)`; };
  sh.onpointerup = sh.onpointercancel = () => { if (y0 == null) return; sh.style.transition = ''; const fast = dy / Math.max(1, Date.now() - t0) > .5;
    y0 = null; if (dy > sh.offsetHeight * .25 || (fast && dy > 30)) { sh.style.transform = ''; closeSheet(); } else sh.style.transform = ''; };
  if (onOpen) onOpen(sh);
  return sh;
}
addEventListener('keydown', e => { if (e.key === 'Escape' && $('#sheet') && $('#sheet').classList.contains('on')) closeSheet(); });
// Text is selected only by pressing and holding. Some phones (e.g. Chrome's "Touch to Search") select the word
// you tap; a quick tap (< 0.45 s, barely moved) clears any selection that appears right after it.
(() => {
  let down = 0, x = 0, y = 0, lastTap = 0;
  addEventListener('pointerdown', e => { down = Date.now(); x = e.clientX; y = e.clientY; }, { passive: true, capture: true });
  addEventListener('pointerup', e => {
    if (Date.now() - down < 450 && Math.abs(e.clientX - x) < 10 && Math.abs(e.clientY - y) < 10) {
      lastTap = Date.now();
      if (!e.target.closest('input, textarea, select, [contenteditable]')) setTimeout(clearTapSel, 0);
    }
  }, { passive: true, capture: true });
  function clearTapSel() {
    const s = getSelection(), a = document.activeElement;
    if (!s || s.isCollapsed || (a && a.matches('input, textarea, [contenteditable]'))) return;
    s.removeAllRanges();
  }
  document.addEventListener('selectionchange', () => { if (Date.now() - lastTap < 800) clearTapSel(); });
})();
function closeSheet() { $('#sheet').classList.remove('on'); $('#scrim').classList.remove('on'); document.body.style.overflow = ''; S.sheetClose && S.sheetClose(); S.sheetClose = null;
  if (S.sheetFrom && S.sheetFrom.focus && document.contains(S.sheetFrom)) S.sheetFrom.focus({ preventScroll: true }); S.sheetFrom = null; }
const confirmSheet = (title, text, label = 'Confirm', cls = 'pri') => new Promise(res => {
  sheet(`<h3>${title}</h3><p class="muted">${text}</p><div class="row" style="margin-top:16px"><button class="btn grow" id="cf-no">Cancel</button><button class="btn ${cls} grow" id="cf-yes">${label}</button></div>`, sh => {
    $('#cf-no', sh).onclick = () => { S.sheetClose = null; closeSheet(); res(false); };
    $('#cf-yes', sh).onclick = () => { S.sheetClose = null; closeSheet(); res(true); };
    S.sheetClose = () => res(false);
  });
});
// Replace an element's content only when it actually changed (no flicker, no lost taps or scroll).
function paint(el, html) { if (!el) return false; if (el._html === html) return false; el._html = html; el.innerHTML = html; return true; }
function every(ms, fn) { S.timers.push(setInterval(() => { if (!document.hidden) fn(); }, ms)); }
function clearTimers() { S.timers.forEach(clearInterval); S.timers = []; }
const opt = (v, l, cur) => `<option value="${esc(v)}" ${String(v) === String(cur) ? 'selected' : ''}>${esc(l)}</option>`;
const gradeBox = l => `<span class="grade ${esc(l.grade || 'D')}">${esc(l.grade || 'D')}</span>`;
const stageChip = s => s ? `<span class="stage ${esc(String(s).replace(/\s/g, '-'))}">${esc(s)}</span>` : '';
const segLabel = k => ((S.meta && S.meta.segments) || []).find(s => s.key === k)?.label || k || '';
const telHref = p => 'tel:' + String(p || '').replace(/[^\d+]/g, '');

function topbar(title, { back, sub, right = '' } = {}) {
  document.body.classList.toggle('detail', !!back);   // detail screens: small centred title; top-level screens: large title
  paint($('#top'), `${back ? `<button class="iconbtn" id="tb-back" aria-label="Back">${ic('back')}</button>` : ''}
    <div class="grow"><h1 class="ell">${esc(title)}</h1>${sub ? `<div class="sub ell">${esc(sub)}</div>` : ''}</div>${right}`);
  if (back) $('#tb-back').onclick = () => (history.length > 1 ? history.back() : go(typeof back === 'string' ? back : '#/home'));
  // a long large title (e.g. the business name) steps down to the Title 1 size instead of being cut off
  const h = $('#top h1'); if (!back && h) { h.classList.remove('fit', 'wrap'); if (h.scrollWidth > h.clientWidth + 1) h.classList.add('fit'); if (h.scrollWidth > h.clientWidth + 1) h.classList.add('wrap'); }
}
const go = h => { location.hash = h; };

function renderBanner() {
  const b = $('#banner'); if (!b) return;
  const box = LS.get('outbox', []);
  let h = '';
  if (S.net === 'login') h = `<div class="notice warn">${ic('lock')}<div class="grow">Your Cloudflare sign-in has expired.</div><button class="btn sm pri" id="bn-login">Sign in</button></div>`;
  else if (S.net === 'off') h = `<div class="notice bad">${ic('laptop')}<div class="grow">Remote access is switched off on the laptop. Switch it on in LeadDesk → Settings → Phone app.</div></div>`;
  else if (S.net === 'laptop') h = `<div class="notice warn">${ic('laptop')}<div class="grow"><b>Laptop not reachable.</b> Is it switched on, awake, and is LeadDesk running? Showing saved data.</div></div>`;
  else if (S.net === 'offline' || S.net === 'network') h = `<div class="notice warn">${ic('globe')}<div class="grow"><b>No internet.</b> Showing saved data.</div></div>`;
  else if (S.net === 'blocked') h = `<div class="notice bad">${ic('shield')}<div class="grow">Too many failed attempts from this network. Try again in 30 minutes.</div></div>`;
  if (box.length) h += `<div class="notice info">${ic('refresh')}<div class="grow">${box.length} change${box.length > 1 ? 's' : ''} waiting to sync with the laptop.</div><button class="btn sm" id="bn-sync">Sync Now</button></div>`;
  b.innerHTML = h;
  if ($('#bn-login')) $('#bn-login').onclick = () => { location.href = '/m/?signin=' + Date.now() + location.hash; };
  if ($('#bn-sync')) $('#bn-sync').onclick = () => flushOutbox();
}

// ------------------------------------------------------------------ voice notes (Hindi or English)
function micButton(textarea) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return '';
  return `<button type="button" class="iconbtn mic" data-mic="${textarea}" aria-label="Speak your note">${ic('mic')}</button>`;
}
function bindMics(root) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return;
  $$('[data-mic]', root).forEach(b => b.onclick = () => {
    const ta = $('#' + b.dataset.mic, root);
    if (S.rec) { S.rec.stop(); return; }
    const rec = new SR(); rec.lang = LS.get('voiceLang', 'en-IN'); rec.interimResults = false; rec.continuous = false;
    S.rec = rec; b.classList.add('on'); buzz();
    rec.onresult = e => { const t = [...e.results].map(r => r[0].transcript).join(' '); ta.value = (ta.value ? ta.value.trim() + ' ' : '') + t; ta.dispatchEvent(new Event('input')); };
    rec.onerror = e => { if (e.error === 'not-allowed') toast('Allow the microphone to speak notes', true); };
    rec.onend = () => { b.classList.remove('on'); S.rec = null; };
    rec.start();
  });
}

// ------------------------------------------------------------------ router
const routes = {};
const NAV = [['home', 'Home', 'home'], ['find', 'Find', 'search'], ['leads', 'Leads', 'list'], ['agenda', 'Follow-ups', 'cal'], ['more', 'More', 'more']];
function renderNav(active) {
  const due = S.status ? (S.status.counts.due_today || 0) : 0;
  paint($('#nav'), NAV.map(([k, l, i]) => `<a href="#/${k}" class="${active === k ? 'on' : ''}"${active === k ? ' aria-current="page"' : ''} aria-label="${l}${k === 'agenda' && due ? `, ${due} due` : ''}">${ic(i)}<span>${l}</span>${k === 'agenda' && due ? `<span class="cnt" aria-hidden="true">${due > 99 ? '99+' : due}</span>` : ''}</a>`).join(''));
  // iOS: tapping the tab you are already on scrolls back to the top
  $$('#nav a').forEach(a => a.onclick = e => { if (a.classList.contains('on') && location.hash.split('?')[0] === a.getAttribute('href')) { e.preventDefault(); scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); } });
}
async function route() {
  if (S.rec) S.rec.stop();
  clearTimers(); closeSheet();
  document.body.classList.remove('calling', 'nonav');
  const hash = location.hash || '#/home';
  if (!S.token) { renderPair(); return; }
  if (locked()) { renderLock(); return; }
  const [path, qs] = hash.slice(2).split('?');
  const [name, ...args] = path.split('/');
  const q = Object.fromEntries(new URLSearchParams(qs || ''));
  const navKey = { home: 'home', find: 'find', job: 'find', jobs: 'find', leads: 'leads', lead: 'leads', agenda: 'agenda', call: 'agenda', more: 'more', replies: 'more', add: 'leads', settings: 'more' }[name] || 'home';
  renderNav(navKey);
  const fn = routes[name] || routes.home;
  const main = $('#main'), same = hash === S.lastRoute, keepY = window.scrollY;
  S.scrollMem = S.scrollMem || {};
  if (S.lastRoute) S.scrollMem[S.lastRoute] = keepY;
  const backY = ['leads', 'agenda', 'jobs'].includes(name) ? (S.scrollMem[hash] || 0) : 0;
  const seq = S.routeSeq = (S.routeSeq || 0) + 1;
  main._html = null;
  if (S.mainObs) S.mainObs.disconnect();
  clearTimeout(S.loadT);
  if (!same) {
    // Keep the old screen (dimmed) until the new one draws itself — never wipe a screen that is being built.
    main.classList.add('busy');
    S.mainObs = new MutationObserver(() => { S.mainObs.disconnect(); main.classList.remove('busy'); window.scrollTo(0, backY); });
    S.mainObs.observe(main, { childList: true });
    // slow connection: a thin moving bar at the top shows it is working
    S.loadT = setTimeout(() => { if (S.routeSeq === seq) document.body.classList.add('loading'); }, 300);
  }
  S.lastRoute = hash;
  const done = () => {
    if (S.routeSeq !== seq) return;
    clearTimeout(S.loadT); if (S.mainObs) S.mainObs.disconnect();
    document.body.classList.remove('loading'); main.classList.remove('busy'); window.scrollTo(0, same ? keepY : backY);
  };
  try { await fn(args, q); done(); }
  catch (e) {
    done();
    if (e instanceof NetErr && e.kind === 'unpaired') return;
    $('#main').innerHTML = `<div class="empty"><b>Could not load this screen</b>${esc(e instanceof NetErr && e.kind !== 'app' ? netMsg(e.kind) : (e && e.message) || 'Something went wrong')}<div style="margin-top:14px"><button class="btn" id="rt-retry">Try Again</button></div></div>`;
    $('#rt-retry').onclick = route;
  }
  renderBanner();
}

// ================================================================== PAIRING
function signOutLocal() {
  S.token = null; LS.del('token'); LS.del('outbox'); LS.del('cidx');
  Object.keys(localStorage).filter(k => k.startsWith('ld.c:')).forEach(k => localStorage.removeItem(k));
  go('#/home'); route();
}
function renderPair(code = '') {
  $('#top').innerHTML = ''; $('#nav').innerHTML = ''; $('#banner').innerHTML = '';
  document.body.classList.add('nonav');
  const iosNotInstalled = isIOS && !standalone();
  $('#main').innerHTML = `<div class="center-screen" style="min-height:auto;padding-top:calc(var(--safe-t) + 40px)">
    <img class="logo" src="/m/icons/maskable-192.png" alt="" width="64" height="64">
    <h1>Connect to Your Laptop</h1>
    <p class="muted">On the laptop open <b>LeadDesk → Settings → Phone app</b> and tap <b>Pair a phone</b>. Scan the QR code with this phone's camera, or type the 8-letter code here.</p>
    ${iosNotInstalled ? `<div class="notice info">${ic('share')}<div><b>iPhone:</b> first tap the Share button in Safari and choose <b>Add to Home Screen</b>. Open LeadDesk from the new icon, then pair inside the app — notifications only work there.</div></div>` : ''}
    <div class="field"><label class="f" for="pc">Pairing code</label><input id="pc" class="codebox" type="text" maxlength="9" autocomplete="one-time-code" autocapitalize="characters" spellcheck="false" value="${esc(code)}" placeholder="ABCD 2345"></div>
    <div class="field"><label class="f" for="pn">Name for this phone</label><input id="pn" type="text" placeholder="e.g. Manuraj's phone" value="${esc(LS.get('devname', ''))}"></div>
    <button class="btn pri big block" id="pgo">Connect</button>
    <p class="small faint" style="margin-top:18px">${ic('shield', 'sm')} The code works once, for 10 minutes. This phone then gets its own key, which you can sign out from the laptop at any time.</p>
  </div>`;
  const pc = $('#pc');
  pc.oninput = () => { const v = pc.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 8); pc.value = v.length > 4 ? v.slice(0, 4) + ' ' + v.slice(4) : v; };
  pc.oninput();
  $('#pgo').onclick = async () => {
    const c = pc.value.replace(/\s/g, '');
    if (c.length !== 8) { toast('The code has 8 letters and numbers', true); return; }
    $('#pgo').disabled = true;
    try {
      const r = await api('/api/m/pair', { body: { code: c, name: $('#pn').value } });
      S.token = r.token; LS.set('token', r.token); LS.set('devname', r.device.name);
      buzz(30); toast('Connected to your laptop');
      history.replaceState(null, '', '/m/#/home'); await boot(true);
    } catch (e) { $('#pgo').disabled = false; }
  };
}

// ================================================================== APP LOCK (optional PIN)
async function pinHash(pin, salt) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(pin), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', salt: new TextEncoder().encode(salt), iterations: 150000, hash: 'SHA-256' }, key, 256);
  return btoa(String.fromCharCode(...new Uint8Array(bits)));
}
function locked() { const p = LS.get('pin'); return !!(p && S.locked); }
function renderLock() {
  $('#top').innerHTML = ''; $('#nav').innerHTML = ''; document.body.classList.add('nonav');
  let entry = '';
  $('#main').innerHTML = `<div class="center-screen" style="text-align:center"><div class="logo" style="margin:0 auto">${ic('lock')}</div><h1>LeadDesk Is Locked</h1><p class="muted">Enter your 4-digit app PIN</p>
    <div class="pins">${'<i></i>'.repeat(4)}</div><div class="pad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, '', 0, '⌫'].map(k => `<button ${k === '' ? 'style="visibility:hidden"' : ''} data-k="${k}">${k}</button>`).join('')}</div></div>`;
  const paint = () => $$('.pins i').forEach((d, i) => d.classList.toggle('on', i < entry.length));
  $$('.pad button').forEach(b => b.onclick = async () => {
    const k = b.dataset.k; buzz(8);
    if (k === '⌫') entry = entry.slice(0, -1); else if (entry.length < 4) entry += k;
    paint();
    if (entry.length === 4) {
      const p = LS.get('pin');
      if (await pinHash(entry, p.salt) === p.hash) { S.locked = false; route(); }
      else { entry = ''; paint(); buzz([40, 60, 40]); toast('Wrong PIN', true); }
    }
  });
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { LS.set('hiddenAt', Date.now()); return; }
  const p = LS.get('pin');
  if (p && Date.now() - (LS.get('hiddenAt') || 0) > (p.after || 60) * 1000) { S.locked = true; route(); return; }
  afterCallCheck();
  if (S.net !== 'ok' || LS.get('outbox', []).length) flushOutbox();
});

// ================================================================== CALL TRACKING (works from any screen)
function callLead(l, onLogged, session) {
  if (!l.phone) { toast('No phone number for this lead', true); return; }
  LS.set('pendingCall', { id: l.id, name: l.name, at: Date.now(), session: !!session });
  S.onLogged = onLogged || null;
  buzz(20);
  location.href = telHref(l.phone);
}
function afterCallCheck() {
  const pc = LS.get('pendingCall');
  if (!pc) return;
  const secs = Math.round((Date.now() - pc.at) / 1000);
  if (secs < 4) return;  // still in the dialer animation
  LS.del('pendingCall');
  if (secs > 4 * 3600) return;
  let after = S.onLogged;
  if (!after && pc.session) after = outcome => {  // the phone closed the app while you were in the dialer: carry on the session
    const ses = LS.get('session'); if (!ses) return;
    ses.calls++; if (['interested', 'sample_requested', 'price_asked'].includes(outcome)) ses.interested++; ses.i++; LS.set('session', ses); route();
  };
  outcomeSheet({ id: pc.id, name: pc.name }, { secs, after, saveLabel: pc.session ? 'Save & next' : 'Save' });
}
function outcomeSheet(l, { secs = null, after = null, saveLabel = 'Save' } = {}) {
  const outs = (S.meta && S.meta.outcomes) || [];
  const tone = k => ['interested', 'sample_requested', 'price_asked'].includes(k) ? 'pos' : ['call_back', 'no_answer', 'busy', 'switched_off'].includes(k) ? 'mid' : 'neg';
  let outcome = null;
  sheet(`<h3>How Did It Go?</h3><div class="lead-sub">${esc(l.name)}${secs != null ? ` <span class="timer">· call ${Math.floor(secs / 60)}:${pad2(secs % 60)}</span>` : ''}</div>
    <div class="tiles">${outs.map(o => `<button class="tile t-${tone(o.key)}" data-o="${o.key}">${esc(o.label)}</button>`).join('')}</div>
    <div class="field withmic"><label class="f" for="oc-note">Notes</label><textarea id="oc-note" rows="3" placeholder="Who you spoke to, their supplier, grade, price they pay…"></textarea>${micButton('oc-note')}</div>
    <div class="row"><div class="field grow"><label class="f" for="oc-person">Contact person</label><input id="oc-person" type="text" value="${esc(l.contact_person || '')}"></div>
    <div class="field" style="width:120px"><label class="f" for="oc-kg">Hing kg/month</label><input id="oc-kg" type="number" inputmode="decimal" value="${l.monthly_volume_kg ?? ''}"></div></div>
    <div class="field"><label class="f" for="oc-fu">Next follow-up</label><select id="oc-fu">${opt('auto', 'Automatic (based on the outcome)')}${opt('none', 'No follow-up')}${opt('1', 'Tomorrow 11 am')}${opt('3', 'In 3 days')}${opt('7', 'In a week')}${opt('30', 'In a month')}${opt('custom', 'Pick a date and time…')}</select>
    <input id="oc-dt" type="datetime-local" style="margin-top:8px" hidden></div>
    <button class="btn pri big block" id="oc-save">${saveLabel}</button>`, sh => {
    $$('.tile', sh).forEach(t => t.onclick = () => { outcome = outcome === t.dataset.o ? null : t.dataset.o; buzz(); $$('.tile', sh).forEach(x => x.classList.toggle('on', x.dataset.o === outcome)); });
    $('#oc-fu', sh).onchange = e => { $('#oc-dt', sh).hidden = e.target.value !== 'custom'; };
    bindMics(sh);
    if (!l.contact_person && l.id) api(`/api/leads/${l.id}`, { quiet: true }).then(r => { if (r.lead.contact_person && !$('#oc-person', sh).value) $('#oc-person', sh).value = r.lead.contact_person; if (r.lead.monthly_volume_kg && !$('#oc-kg', sh).value) $('#oc-kg', sh).value = r.lead.monthly_volume_kg; }).catch(() => { });
    $('#oc-save', sh).onclick = async () => {
      const note = $('#oc-note', sh).value.trim();
      if (!outcome && !note) { toast('Pick what happened, or write a note', true); return; }
      const body = { type: 'call', outcome, body: note, contact_person: $('#oc-person', sh).value, monthly_volume_kg: $('#oc-kg', sh).value, ...followupFrom($('#oc-fu', sh).value, $('#oc-dt', sh).value) };
      $('#oc-save', sh).disabled = true;
      try { await api(`/api/leads/${l.id}/activity`, { body, queue: 'call with ' + l.name }); } catch (e) { $('#oc-save', sh).disabled = false; return; }
      closeSheet(); buzz(25); toast('Call logged');
      if (after) after(outcome); else if (location.hash.startsWith('#/lead/')) route();
    };
  });
}
function followupFrom(mode, custom) {
  if (mode === 'auto') return {};
  if (mode === 'none') return { auto_followup: false };
  if (mode === 'custom') return custom ? { followup_at: custom.replace('T', ' ') } : {};
  const d = new Date(); d.setDate(d.getDate() + +mode); d.setHours(11, 0, 0, 0);
  if (d.getDay() === 0) d.setDate(d.getDate() + 1);
  return { followup_at: localISO(d).replace('T', ' ') };
}

// ================================================================== HOME
routes.home = async () => {
  topbar((S.status && S.status.profile.company) || 'LeadDesk', { right: `<button class="iconbtn" id="h-ref" aria-label="Refresh">${ic('refresh')}</button>` });
  $('#h-ref').onclick = () => { buzz(); routes.home(); };
  const draw = async () => {
    const [s, hot] = await Promise.all([api('/api/m/status', { quiet: true }), hotLeads()]);
    if (!location.hash.startsWith('#/home') && location.hash !== '') return;
    S.status = s; renderNav('home'); S.homeLive = !!s.job;
    if (!s._stale && s.time) { SKEW = Math.round((Date.now() - Date.parse(s.time.replace(' ', 'T'))) / 900000) * 900000; LS.set('skew', SKEW); }
    topbar(s.profile.company || 'LeadDesk', { right: `<button class="iconbtn" id="h-ref" aria-label="Refresh">${ic('refresh')}</button>` });
    $('#h-ref').onclick = () => { buzz(); draw(); };
    const c = s.counts, j = s.job, b = s.power.battery;
    const stale = s._stale;
    const pct = j && j.total ? Math.round(j.progress / j.total * 100) : null;
    const changed = paint($('#main'), `
    ${pushPrompt()}
    <div class="machine">
      <div class="head"><span class="dot ${stale ? 'off' : j && j.status === 'paused' ? 'warn' : 'live'}"></span>
        <div class="grow"><div class="name ell">${esc(s.laptop)}</div><div class="meta">${stale ? 'Last seen ' + ago(stale) : 'Online'}${b ? ` · battery ${b.percent}%${b.plugged ? ' charging' : ''}` : ''}${s.power.keep_awake !== 'off' ? ' · stays awake' + (s.power.keep_awake === 'jobs' ? ' during searches' : '') : ''}</div></div>
        ${ic('laptop')}</div>
      ${j ? `<div class="job"><div class="row"><div class="grow what ell">${esc(j.summary)}</div><a href="#/job/${j.id}" style="color:inherit;opacity:.8" class="small">Details</a></div>
        <div class="bar"><i style="width:${pct ?? 5}%"></i></div>
        <div class="meta">${esc(j.message || 'Working…')}${pct != null ? ` · ${j.progress}/${j.total}${j.type === 'scrape' ? ' searches' : ''} (${pct}%)` : ''}${j.type === 'scrape' ? ` · ${fmtN(j.added)} new so far` : ''}</div>
        ${j.type === 'scrape' ? `<div class="row" style="margin-top:8px;gap:8px"><a class="btn sm grow" href="#/leads?session=${j.id}">See Its Leads</a><button class="btn sm red grow" id="h-stop" data-j="${j.id}">Stop</button></div>` : ''}
        ${j.status === 'paused' ? `<div class="needs">✋ A website is asking “are you human?”. Solve it in the browser window on the laptop.</div>` : ''}</div>`
      : `<div class="job meta">${s.queued ? `${s.queued} search${s.queued > 1 ? 'es' : ''} waiting to start.` : `No search running. ${fmtN(s.total_leads)} leads in your list.`}</div>`}
      ${b && !b.plugged && b.percent <= 25 ? `<div class="needs">Battery ${b.percent}% — plug the laptop in to keep LeadDesk reachable.</div>` : ''}
    </div>
    <div class="row" style="margin-top:12px">
      <a class="btn pri big grow" href="#/call">${ic('phone')} Start Calling${c.due_today ? ` (${c.due_today} due)` : ''}</a>
      <a class="btn big" href="#/find" aria-label="New search">${ic('search')}</a>
    </div>
    <div class="section-h"><h2>Today</h2></div>
    <div class="stats">
      <div data-go="#/agenda"><b class="${c.overdue ? 'alert' : ''}">${fmtN(c.due_today)}</b><span>follow-ups${c.overdue ? `, ${c.overdue} late` : ''}</span></div>
      <div data-go="#/leads?grade=A&new=1"><b>${fmtN(c.new_a)}</b><span>new A leads</span></div>
      <div data-go="#/replies"><b>${fmtN(c.replies)}</b><span>replies</span></div>
      <div data-go="#/agenda"><b>${fmtN(c.calls_today)}</b><span>calls today</span></div>
    </div>
    ${hot.length ? `<div class="section-h"><h2>Call These First</h2><a href="#/leads?grade=A,B">See all</a></div><div class="list" id="h-recent">${hot.map(leadRow).join('')}</div>` : ''}
    ${s.email.configured ? `<div class="section-h"><h2>Emails</h2></div>
    <div class="list"><label class="switch"><div class="grow"><div class="t" style="font-weight:600">Automatic sending</div><div class="small muted">${s.email.sent_today}/${s.email.limit} sent today · ${fmtN(s.email.active)} leads in sequences</div></div><input type="checkbox" id="h-email" ${s.email.enabled ? 'checked' : ''}></label>
      ${s.email.alert ? `<div class="item"><div class="notice warn" style="margin:0">${esc(s.email.alert)}</div></div>` : ''}</div>` : ''}
    <a class="btn block" style="margin-top:16px" href="#/add">${ic('plus', 'sm')} Add a Lead</a>`);
    if (!changed) return;
    if ($('#h-recent')) bindLeadRows($('#h-recent'));
    if ($('#h-stop')) $('#h-stop').onclick = () => stopSearch($('#h-stop').dataset.j, draw);
    $$('[data-go]').forEach(d => d.onclick = () => go(d.dataset.go));
    if ($('#h-email')) $('#h-email').onchange = async e => {
      const on = e.target.checked;
      if (on && !(await confirmSheet('Start sending emails?', `Up to ${s.email.limit} emails today will go out from your mailbox to leads in active sequences, at a human pace.`, 'Start Sending'))) { e.target.checked = false; return; }
      try { await api('/api/m/email_sending', { body: { on } }); toast(on ? 'Email sending is on' : 'Email sending paused'); } catch (x) { e.target.checked = !on; }
    };
    bindPushPrompt();
  };
  await draw();
  // every 5 s while a search runs, otherwise every 30 s — and only redraw when something changed
  let tick = 0;
  every(5000, async () => { tick++; if ((location.hash === '' || location.hash.startsWith('#/home')) && (S.homeLive || tick % 6 === 0)) { try { await draw(); } catch (e) { } } });
};
async function stopSearch(id, after) {
  if (!(await confirmSheet('Stop this search?', 'Leads found so far are kept. You can resume it later and it skips the searches already done.', 'Stop Search', 'red'))) return;
  try { await api(`/api/jobs/${id}/cancel`, { body: {} }); toast('Stopping on your laptop…'); } catch (e) { return; }
  if (after) after();
}
async function hotLeads() {
  try { return (await api('/api/leads?sort=score&dir=desc&per_page=5&stage=New,Contacted,Follow-up,Interested&grade=A,B', { quiet: true })).rows || []; }
  catch (e) { return []; }
}

// ------------------------------------------------------------------ push notifications
function pushSupported() { return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window; }
function pushPrompt() {
  if (LS.get('pushAsked') === 'later' && Date.now() - (LS.get('pushLaterAt') || 0) < 3 * 86400000) return '';
  if (!pushSupported()) return isIOS && !standalone() ? `<div class="notice info">${ic('bell')}<div class="grow small">To get alerts on iPhone, add LeadDesk to your Home Screen (Share → Add to Home Screen) and open it from there.</div></div>` : '';
  if (Notification.permission === 'granted' && LS.get('pushOn')) return '';
  if (Notification.permission === 'denied') return '';
  return `<div class="notice info" id="pp">${ic('bell')}<div class="grow small"><b>Get alerts on this phone</b> when a search finishes, a lead replies or a follow-up is due.</div><div><button class="btn sm pri" id="pp-on">Turn on</button><button class="btn sm ghost" id="pp-later">Later</button></div></div>`;
}
function bindPushPrompt() {
  if ($('#pp-on')) $('#pp-on').onclick = async () => { if (await enablePush()) $('#pp').remove(); };
  if ($('#pp-later')) $('#pp-later').onclick = () => { LS.set('pushAsked', 'later'); LS.set('pushLaterAt', Date.now()); $('#pp').remove(); };
}
function b64ToU8(b64) { const s = atob((b64 + '='.repeat((4 - b64.length % 4) % 4)).replace(/-/g, '+').replace(/_/g, '/')); return Uint8Array.from(s, c => c.charCodeAt(0)); }
async function enablePush() {
  if (!pushSupported()) { toast('This browser cannot show notifications', true); return false; }
  try {
    const perm = await Notification.requestPermission();
    if (perm !== 'granted') { toast('Notifications were not allowed. You can allow them in the phone settings.', true); return false; }
    const me = await api('/api/m/me');
    const reg = await navigator.serviceWorker.ready;
    let sub = await reg.pushManager.getSubscription();
    if (sub) { const cur = sub.options && sub.options.applicationServerKey; if (cur && btoa(String.fromCharCode(...new Uint8Array(cur))) !== btoa(String.fromCharCode(...b64ToU8(me.vapid)))) { await sub.unsubscribe(); sub = null; } }
    if (!sub) sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToU8(me.vapid) });
    await api('/api/m/push', { body: { subscription: sub.toJSON() } });
    LS.set('pushOn', true); toast('Alerts are on'); return true;
  } catch (e) { if (!(e instanceof NetErr)) toast('Could not turn on alerts: ' + e.message, true); return false; }
}
async function disablePush() {
  try { const reg = await navigator.serviceWorker.ready; const sub = await reg.pushManager.getSubscription(); if (sub) await sub.unsubscribe(); } catch (e) { }
  await api('/api/m/push', { method: 'DELETE' }); LS.set('pushOn', false);
}

// ================================================================== FIND (new search)
const F = Object.assign({ market: 'india', keywords: [], places: [], extra: [], enrich: true, xIM: true, xJD: false, xMax: 40, limit: 40, skip: true, kwFilter: '', dry: false }, LS.get('find', {}));
const DRY = { grades: ['A', 'B', 'C'], streak: 25, kw_towns: 8 };   // "keep going until good leads run out"
const saveF = () => LS.set('find', { ...F, kwFilter: '' });
const placeKey = p => p.label + '|' + p.country;
const toPlace = c => ({ label: c.name, city: c.city, country: c.country, region: c.region || '', tier: c.tier || 2 });
routes.find = async () => {
  topbar('Find Leads', { right: `<a class="iconbtn" href="#/jobs" aria-label="Searches">${ic('robot')}</a>` });
  // Open at once from the copy saved on the phone; refresh it quietly in the background.
  const cached = cacheGet('/api/m/search_options');
  let o = cached && cached.j && cached.j.cities ? cached.j : null;
  const fresh = api('/api/m/search_options', { quiet: !!o });
  if (!o) o = await fresh;
  S.opts = o;
  if (!LS.get('findDefaults')) { F.xIM = o.defaults.crosscheck_indiamart; F.xJD = o.defaults.crosscheck_justdial; F.xMax = o.defaults.crosscheck_max; LS.set('findDefaults', 1); }
  if (F.area === undefined) F.area = F.state ? 's:' + F.state : '';
  const m = $('#main');
  m.innerHTML = `
    <div id="f-live"></div>
    <div id="f-saved"></div>
    <div class="step"><span class="n">1</span><h2 class="grow">What to Look for</h2><button class="btn sm ghost" id="kw-all">All</button><button class="btn sm ghost" id="kw-top">Top 10</button></div>
    <div class="pickline"><span id="kwn" class="grow ell"></span><button class="linkbtn" id="kw-clear">Clear</button></div>
    <input type="search" id="kw-q" placeholder="Filter, or type a new keyword" value="${esc(F.kwFilter)}" enterkeyhint="search" autocomplete="off" spellcheck="false" aria-label="Filter keywords">
    <div class="card" style="margin-top:10px;padding:4px 14px" id="kw-groups"></div>
    <div class="step"><span class="n">2</span><h2 class="grow">Where</h2></div>
    <div class="seg" id="f-mkt"><button data-m="india">India</button><button data-m="global">Abroad</button></div>
    <select id="f-area" style="margin-top:10px"></select>
    <div id="f-areabar" class="row" style="margin-top:8px;gap:6px;flex-wrap:wrap"></div>
    <div class="pickline"><span id="cn" class="grow ell"></span><button class="linkbtn" id="c-view">See All</button><button class="linkbtn" id="c-clear">Clear</button></div>
    <input type="search" id="c-q" placeholder="Find a city or area, or type a new one" enterkeyhint="search" autocomplete="off" spellcheck="false" aria-label="Find a city">
    <div class="chips" id="c-list" style="margin-top:10px"></div>
    <label class="switch card" id="f-drybox" style="margin-top:18px"><div class="grow"><b>Keep going until good leads run out</b>
      <div class="small muted">Searches every place you picked, biggest first, and stops by itself after 25 searches in a row bring no new A, B or C lead. Pick a whole state for this.</div></div><input type="checkbox" id="f-dry" ${F.dry ? 'checked' : ''}></label>
    <details class="fold card" id="f-optbox" style="margin-top:12px"><summary>${ic('filter', 'sm')} Options <span class="faint small ell" id="f-optsum" style="font-weight:400"></span></summary><div style="margin-top:6px" id="f-opts"></div></details>
    <div class="sticky-go"><div class="grow est" id="f-est"></div><button class="btn pri" id="f-go">${ic('play', 'sm')} Start</button></div>`;

  const inMarket = c => F.market === 'india' ? c.country === 'India' : c.country !== 'India';
  const kwOk = k => k.market === 'both' || k.market === F.market || (!k.market && F.market === 'india');
  const cKey = c => c.name + '|' + c.country;
  const picked = c => F.places.some(p => placeKey(p) === cKey(c));
  const groupsFor = () => o.city_groups.filter(g => g.market === F.market);
  const areaRows = () => {
    const a = F.area || '';
    if (a.startsWith('s:')) return o.cities.filter(c => c.country === 'India' && c.region === a.slice(2)).sort((x, y) => x.tier - y.tier || x.name.localeCompare(y.name));
    if (a.startsWith('c:')) return o.cities.filter(c => c.country === a.slice(2)).sort((x, y) => x.tier - y.tier || x.name.localeCompare(y.name));
    if (a.startsWith('g:')) {
      const g = groupsFor().find(x => x.key === a.slice(2));
      if (g) return o.cities.filter(ct => g.names ? ct.country === 'India' && g.names.includes(ct.name) : g.areas ? ct.country === 'India' && ct.name.includes(',') : (g.countries || []).includes(ct.country) && ct.tier === 1);
    }
    return o.cities.filter(c => inMarket(c) && c.tier === 1);
  };

  // ---- saved & recent searches (folded away, only when there are any)
  const drawSaved = () => {
    const n = o.presets.length + o.recent.length;
    $('#f-saved').innerHTML = n ? `<details class="fold card" style="margin:6px 0 4px"><summary>${ic('clock', 'sm')} Saved &amp; recent searches <span class="badge">${n}</span></summary>
      ${o.presets.length ? `<div class="list" style="margin-top:10px">${o.presets.map(p => `<div class="item" data-p="${p.id}"><div class="grow"><div class="t ell">${esc(p.name)}</div><div class="s ell">${esc(presetSummary(p))}</div></div><button class="btn sm" data-run="${p.id}">${ic('play', 'sm')} Run</button></div>`).join('')}</div>` : ''}
      ${o.recent.length ? `<div class="small faint" style="margin:12px 2px 4px">Recent — tap to load</div><div class="list">${o.recent.map((r, i) => `<div class="item" data-i="${i}"><div class="grow"><div class="t ell">${esc(r.summary)}</div><div class="s">${ago(r.at)} · ${fmtN(r.added)} new</div></div></div>`).join('')}</div>` : ''}</details>` : '';
    $$('#f-saved [data-run]').forEach(b => b.onclick = async e => { e.stopPropagation(); const r = await api(`/api/m/presets/${b.dataset.run}/run`, { body: {} }); toast('Search started on the laptop'); go('#/job/' + r.job_id); });
    $$('#f-saved [data-p]').forEach(it => it.onclick = () => presetSheet(o.presets.find(p => p.id == it.dataset.p), o));
    $$('#f-saved [data-i]').forEach(it => it.onclick = () => { loadParams(o.recent[it.dataset.i].params); drawAll(); toast('Loaded — check it and press Start'); });
  };

  // ---- step 1: keywords (chips light up in place, nothing moves)
  const kwCount = () => {
    $('#kwn').innerHTML = F.keywords.length ? `<b>${F.keywords.length} picked:</b> ${esc(F.keywords.join(', '))}` : '<span class="faint">Nothing picked yet — open a buyer type below</span>';
    $('#kw-clear').hidden = !F.keywords.length;
  };
  const groupBadge = det => {
    if (!det) return;
    const b = det.querySelector('.badge'), btn = det.querySelector('[data-gall]');
    const all = det.querySelectorAll('[data-k]').length, sel = det.querySelectorAll('[data-k].on').length;
    if (b) { b.textContent = (sel ? sel + ' / ' : '') + all; b.classList.toggle('on', !!sel); }
    if (btn) btn.textContent = sel === all ? 'Unpick All' : 'Pick All ' + all;
  };
  const drawKw = () => {
    F.keywords = F.keywords.filter(k => { const row = o.keywords.find(x => x.keyword === k); return !row || kwOk(row); });
    kwCount();
    const q = F.kwFilter.trim().toLowerCase();
    const rows = o.keywords.filter(k => kwOk(k) && (!q || k.keyword.includes(q)));
    const groups = {};
    rows.forEach(k => (groups[k.segment] = groups[k.segment] || []).push(k));
    const order = o.segments.map(s => s.key);
    const openNow = new Set($$('#kw-groups details[open]').map(d => d.dataset.g));
    let html = Object.keys(groups).sort((a, b) => order.indexOf(a) - order.indexOf(b)).map(g => {
      const sel = groups[g].filter(k => F.keywords.includes(k.keyword)).length;
      return `<details class="kwgroup" data-g="${esc(g)}" ${q || openNow.has(g) ? 'open' : ''}><summary><span class="grow">${esc(segLabel(g))}</span><span class="badge ${sel ? 'on' : ''}">${sel ? sel + ' / ' : ''}${groups[g].length}</span></summary>
        <div class="chips"><button class="btn sm pick" data-gall="${esc(g)}">${sel === groups[g].length ? 'Unpick All' : 'Pick All ' + groups[g].length}</button>${groups[g].map(k => `<span class="chip ${F.keywords.includes(k.keyword) ? 'on' : ''} ${k.last_run_at ? 'done' : ''}" data-k="${esc(k.keyword)}">${esc(k.keyword)}</span>`).join('')}</div></details>`;
    }).join('');
    if (q && !o.keywords.some(k => k.keyword === q)) html = `<div class="kwgroup"><button class="btn sm pri" id="kw-add">${ic('plus', 'sm')} Add “${esc(q)}” as a new keyword</button></div>` + html;
    $('#kw-groups').innerHTML = html || '<div class="empty small">No keywords match.</div>';
    $$('#kw-groups [data-k]').forEach(c => c.onclick = () => {
      const k = c.dataset.k, on = !F.keywords.includes(k);
      F.keywords = on ? [...F.keywords, k] : F.keywords.filter(x => x !== k);
      c.classList.toggle('on', on); buzz(6);
      groupBadge(c.closest('details'));
      kwCount(); est();
    });
    $$('#kw-groups [data-gall]').forEach(btn => btn.onclick = () => {
      const det = btn.closest('details'), chips = [...det.querySelectorAll('[data-k]')], allOn = chips.every(c => c.classList.contains('on'));
      chips.forEach(c => { const k = c.dataset.k; c.classList.toggle('on', !allOn); F.keywords = F.keywords.filter(x => x !== k); if (!allOn) F.keywords.push(k); });
      buzz(); groupBadge(det); kwCount(); est();
    });
    if ($('#kw-add')) $('#kw-add').onclick = async () => {
      await api('/api/keywords', { body: { keywords: q, segment: 'other', priority: 1, market: F.market } });
      o.keywords.push({ keyword: q, segment: 'other', priority: 1, market: F.market }); F.keywords.push(q); F.kwFilter = ''; $('#kw-q').value = ''; drawKw(); est(); toast(`Keyword “${q}” saved`);
    };
  };

  // ---- step 2: places
  const placeCount = () => {
    const grp = {}; F.places.forEach(p => { const g = p.region || p.country; grp[g] = (grp[g] || 0) + 1; });
    const parts = Object.entries(grp).map(([g, n]) => `${esc(g)} ${n}`);
    $('#cn').innerHTML = F.places.length ? `<b>${F.places.length} place${F.places.length > 1 ? 's' : ''}:</b> ${parts.join(', ')}` : '<span class="faint">No places picked yet</span>';
    $('#c-clear').hidden = $('#c-view').hidden = !F.places.length;
  };
  const drawArea = () => {
    $$('#f-mkt button').forEach(b => b.classList.toggle('on', b.dataset.m === F.market));
    const india = F.market === 'india';
    const gopts = groupsFor().map(g => opt('g:' + g.key, g.label, F.area)).join('');
    let rest = '';
    if (india) {
      const counts = {}; o.cities.filter(c => c.country === 'India' && c.region).forEach(c => counts[c.region] = (counts[c.region] || 0) + 1);
      rest = `<optgroup label="A whole state">${Object.keys(counts).sort().map(st => opt('s:' + st, `${st} (${counts[st]})`, F.area)).join('')}</optgroup>`;
    } else {
      const counts = {}; o.cities.filter(c => c.country !== 'India').forEach(c => counts[c.country] = (counts[c.country] || 0) + 1);
      rest = `<optgroup label="A country">${Object.keys(counts).sort().map(c => opt('c:' + c, `${c} (${counts[c]})`, F.area)).join('')}</optgroup>`;
    }
    $('#f-area').innerHTML = opt('', india ? 'Top cities of India' : 'Top cities abroad', F.area) + (gopts ? `<optgroup label="Ready-made groups">${gopts}</optgroup>` : '') + rest;
    if (!$$('#f-area option').some(x => x.selected && x.value === F.area)) { F.area = ''; $('#f-area').value = ''; }
  };
  const drawBar = () => {
    const rows = areaRows(), allOn = rows.length && rows.every(picked);
    const big = rows.filter(c => c.tier <= 2).length;
    let h = rows.length ? `<button class="btn sm pick" data-a="all">${allOn ? 'Unpick These ' + rows.length : 'Pick All ' + rows.length}</button>` : '';
    if ((F.area || '').startsWith('s:') && !allOn) {
      if (big && big < rows.length) h += `<button class="btn sm" data-a="big">${big} Big Cities</button>`;
      if (rows.length > 25) h += `<button class="btn sm" data-a="top25">Top 25</button>`;
    }
    $('#f-areabar').innerHTML = h;
    $$('#f-areabar [data-a]').forEach(b => b.onclick = () => {
      const keys = new Set(rows.map(cKey));
      F.places = F.places.filter(p => !keys.has(placeKey(p)));
      if (!allOn) (b.dataset.a === 'all' ? rows : b.dataset.a === 'big' ? rows.filter(c => c.tier <= 2) : rows.slice(0, 25)).forEach(c => F.places.push(toPlace(c)));
      buzz(); drawList(); est();
    });
  };
  const drawList = () => {
    F.places = F.places.filter(p => F.market === 'india' ? p.country === 'India' : p.country !== 'India');
    placeCount(); drawBar();
    const qRaw = ($('#c-q').value || '').trim(), q = qRaw.toLowerCase();
    const list = q ? o.cities.filter(c => inMarket(c) && (c.name.toLowerCase().includes(q) || (c.city || '').toLowerCase().includes(q))).slice(0, 40) : areaRows().slice(0, 400);
    const showCountry = F.market === 'global' && !(F.area || '').startsWith('c:');
    let html = list.map(c => `<span class="chip ${picked(c) ? 'on' : ''}" data-c="${c.id}">${esc(c.name)}${showCountry ? ` <span class="small" style="opacity:.6">${esc(c.country)}</span>` : q && c.region && F.market === 'india' && !c.name.includes(',') ? ` <span class="small" style="opacity:.6">${esc(c.region)}</span>` : ''}</span>`).join('');
    if (q && !o.cities.some(c => c.name.toLowerCase() === q && inMarket(c))) html = `<button class="btn sm pri" id="c-add">${ic('plus', 'sm')} Add “${esc(qRaw)}”</button>` + html;
    $('#c-list').innerHTML = html || '<span class="small faint">Type to find more cities.</span>';
    $$('#c-list [data-c]').forEach(ch => ch.onclick = () => {
      const c = o.cities.find(x => x.id == ch.dataset.c), on = !picked(c);
      F.places = on ? [...F.places, toPlace(c)] : F.places.filter(p => placeKey(p) !== cKey(c));
      ch.classList.toggle('on', on); buzz(6); placeCount(); drawBar(); est();
    });
    if ($('#c-add')) $('#c-add').onclick = async () => {
      const a = F.area || '';
      const country = F.market === 'india' ? 'India' : a.startsWith('c:') ? a.slice(2) : '';
      if (!country) { toast('Pick the country first (in the list above)', true); return; }
      const region = country === 'India' && a.startsWith('s:') ? a.slice(2) : '';
      await api('/api/cities', { body: { names: qRaw, country, region } });
      const o2 = await api('/api/m/search_options'); o.cities = o2.cities;
      const c = o.cities.find(x => x.name.toLowerCase() === q && x.country === country);
      F.places.push(c ? toPlace(c) : { label: qRaw, city: qRaw, country, region });
      $('#c-q').value = ''; drawList(); est(); toast(`“${qRaw}” saved to your cities`);
    };
  };
  const pickedSheet = () => {
    const grp = {}; F.places.forEach(p => (grp[p.region || p.country] = grp[p.region || p.country] || []).push(p));
    sheet(`<h3>Places Picked</h3><div class="list" style="margin-top:10px">${Object.entries(grp).map(([g, ps]) => `<div class="item"><div class="grow"><div class="t">${esc(g)} · ${ps.length}</div><div class="s">${esc(ps.slice(0, 12).map(p => p.label).join(', '))}${ps.length > 12 ? '…' : ''}</div></div><button class="btn sm" data-rmg="${esc(g)}">Remove</button></div>`).join('')}</div>`, sh => {
      $$('[data-rmg]', sh).forEach(b => b.onclick = () => { F.places = F.places.filter(p => (p.region || p.country) !== b.dataset.rmg); b.closest('.item').remove(); drawList(); est(); if (!F.places.length) closeSheet(); });
    });
  };

  // ---- options (folded)
  const drawOpts = () => {
    const extraAvail = F.market === 'india' ? [['indiamart', 'IndiaMART'], ['tradeindia', 'TradeIndia'], ['justdial', 'JustDial'], ['web', 'Web search']] : [['web', 'Web search']];
    F.extra = F.extra.filter(x => extraAvail.some(([k]) => k === x));
    $('#f-opts').innerHTML = `<div class="field"><label class="f" for="o-limit">Results per search — type any number from 5 to 200</label>
      <input id="o-limit" type="number" inputmode="numeric" min="5" max="200" step="1" value="${F.limit}">
      <div class="small muted" style="margin-top:4px">Google Maps rarely shows more than about 120 businesses for one search. More results = longer searches.</div></div>
      <div class="list" style="border:0">
      <label class="switch"><div class="grow">Visit their websites <div class="small muted">for emails, mobiles &amp; WhatsApp</div></div><input type="checkbox" id="o-enrich" ${F.enrich ? 'checked' : ''}></label>
      ${F.market === 'india' ? `<label class="switch"><div class="grow">Cross-check on IndiaMART <div class="small muted">GST, TrustSEAL, business type</div></div><input type="checkbox" id="o-xim" ${F.xIM ? 'checked' : ''}></label>
      <label class="switch"><div class="grow">Cross-check on JustDial <div class="small muted">a second rating</div></div><input type="checkbox" id="o-xjd" ${F.xJD ? 'checked' : ''}></label>` : ''}
      <label class="switch"><div class="grow">Skip searches done in the last 30 days</div><input type="checkbox" id="o-skip" ${F.skip ? 'checked' : ''}></label></div>
      <div class="field" style="margin-top:8px"><label class="f">Also search these sites (Google Maps is always searched)</label><div class="chips">${extraAvail.map(([k, l]) => `<span class="chip ${F.extra.includes(k) ? 'on' : ''}" data-x="${k}">${l}</span>`).join('')}</div></div>
      <button class="btn block" id="f-save" style="margin-top:12px">${ic('clock', 'sm')} Save This Search / Run It on a Schedule</button>`;
    const bindc = (id, k) => { if ($(id)) $(id).onchange = e => { F[k] = e.target.checked; est(); }; };
    bindc('#o-enrich', 'enrich'); bindc('#o-xim', 'xIM'); bindc('#o-xjd', 'xJD'); bindc('#o-skip', 'skip');
    $('#o-limit').oninput = e => { const v = parseInt(e.target.value, 10); if (v >= 5 && v <= 200) { F.limit = v; est(); } };
    $('#o-limit').onchange = e => { F.limit = Math.max(5, Math.min(200, parseInt(e.target.value, 10) || 40)); e.target.value = F.limit; est(); };
    $$('#f-opts [data-x]').forEach(c => c.onclick = () => { const k = c.dataset.x; F.extra = F.extra.includes(k) ? F.extra.filter(x => x !== k) : [...F.extra, k]; c.classList.toggle('on'); est(); });
    $('#f-save').onclick = () => { if (!F.keywords.length || !F.places.length) { toast('Pick keywords and places first', true); return; } presetSheet(null, o, buildParams()); };
  };
  const est = () => {
    const n = (1 + F.extra.length) * F.keywords.length * F.places.length;
    const mins = Math.round(n * (0.6 + F.limit / 60) * (F.enrich ? 1.6 : 1));
    const dur = mins < 60 ? Math.max(1, mins) + ' min' : mins < 1440 ? (mins / 60).toFixed(1) + ' hours' : (mins / 1440).toFixed(1) + ' days';
    $('#f-est').innerHTML = n ? (F.dry ? `Up to <b>${n.toLocaleString('en-IN')}</b> searches<div class="small" style="color:var(--green)">stops by itself when good leads run out</div>`
      : `<b>${n.toLocaleString('en-IN')}</b> search${n > 1 ? 'es' : ''} · about ${dur}${n > 60 ? '<div class="small" style="color:var(--amber)">Long run: you can stop it and Resume later</div>' : ''}`) : (!F.keywords.length ? 'Step 1: pick what to look for' : 'Step 2: pick places');
    $('#f-go').disabled = !n;
    $('#f-optsum').textContent = [F.limit + ' results', F.enrich && 'websites', F.market === 'india' && F.xIM && 'IndiaMART', F.market === 'india' && F.xJD && 'JustDial', ...F.extra].filter(Boolean).join(' · ');
    saveF();
  };
  const drawAll = () => { drawSaved(); drawArea(); drawKw(); drawList(); drawOpts(); est(); };

  $$('#f-mkt button').forEach(b => b.onclick = () => { if (F.market === b.dataset.m) return; F.market = b.dataset.m; F.area = ''; $('#c-q').value = ''; drawAll(); });
  $('#f-area').onchange = e => { F.area = e.target.value; $('#c-q').value = ''; drawList(); };
  let kt, ct;
  $('#kw-q').oninput = e => { clearTimeout(kt); kt = setTimeout(() => { F.kwFilter = e.target.value; drawKw(); }, 200); };
  $('#c-q').oninput = () => { clearTimeout(ct); ct = setTimeout(drawList, 200); };
  $('#kw-top').onclick = () => {
    const add = o.keywords.filter(k => kwOk(k) && k.priority === 1 && !k.last_run_at && !F.keywords.includes(k.keyword)).slice(0, 10).map(k => k.keyword);
    if (!add.length) { toast('No new top keywords left — pick from the list'); return; }
    F.keywords.push(...add); buzz(); drawKw(); est(); toast(`${add.length} keywords added`);
  };
  $('#kw-clear').onclick = () => { F.keywords = []; drawKw(); est(); };
  $('#kw-all').onclick = () => { const add = o.keywords.filter(k => kwOk(k) && !F.keywords.includes(k.keyword)).map(k => k.keyword); F.keywords.push(...add); buzz(); drawKw(); est(); toast(`${F.keywords.length} keywords picked`); };
  $('#c-clear').onclick = () => { F.places = []; drawList(); est(); };
  $('#c-view').onclick = pickedSheet;
  $('#f-dry').onchange = e => {
    F.dry = e.target.checked;
    if (F.dry && (F.area || '').startsWith('s:')) {
      const rows = areaRows();
      if (!rows.some(picked)) { rows.forEach(c => F.places.push(toPlace(c))); drawList(); toast(`All ${rows.length} places in ${F.area.slice(2)} picked`); }
    }
    est();
  };
  $('#f-go').onclick = async () => {
    $('#f-go').disabled = true;
    try { const r = await api('/api/jobs', { body: { type: 'scrape', params: buildParams() } }); buzz(30); toast('Search sent to your laptop'); go('#/job/' + r.id); }
    catch (e) { $('#f-go').disabled = false; }
  };
  drawAll();
  // the search running on the laptop right now: progress + Stop, refreshed every 5 s
  const live = async () => {
    let st; try { st = await api('/api/m/status', { quiet: true, cache: false }); } catch (e) { return; }
    const j = st.job, box = $('#f-live'); if (!box) return;
    const pct = j && j.total ? Math.round(j.progress / j.total * 100) : 0;
    paint(box, j && j.type === 'scrape' ? `<div class="card" style="margin-bottom:10px"><div class="row"><div class="grow"><b>Running now</b><div class="small muted ell">${esc(j.summary)}</div></div><a class="small" href="#/job/${j.id}">Details</a></div>
      <div class="bar" style="margin-top:8px"><i style="width:${Math.max(4, pct)}%"></i></div>
      <div class="small muted" style="margin-top:4px">${esc(j.message || 'Working…')} · ${j.progress}/${j.total} (${pct}%) · ${fmtN(j.added)} new</div>
      <div class="row" style="margin-top:8px;gap:8px"><a class="btn sm grow" href="#/leads?session=${j.id}">See Its Leads</a><button class="btn sm red grow" id="fl-stop">Stop</button></div></div>`
      : (st.queued ? `<div class="notice small">${st.queued} search${st.queued > 1 ? 'es' : ''} waiting to start on the laptop.</div>` : ''));
    if ($('#fl-stop')) $('#fl-stop').onclick = () => stopSearch(j.id, live);
  };
  live(); every(5000, live);
  // the fresh list from the laptop (new keywords/cities, ticks for searches already done)
  if (cached) fresh.then(n => {
    if (!n || n._stale || !location.hash.startsWith('#/find')) return;
    const sig = x => [x.keywords.length, x.cities.length, x.presets.length, x.recent.length, x.keywords.filter(k => k.last_run_at).length].join();
    const changed = sig(n) !== sig(o);
    Object.assign(o, n); S.opts = o;
    if (changed) { drawSaved(); drawKw(); drawList(); }
  }).catch(() => { });
};
function buildParams() {
  return {
    sources: ['google_maps', ...F.extra], keywords: [...F.keywords], places: [...F.places], limit: F.limit, skip_recent_days: F.skip ? 30 : 0,
    enrich: F.enrich, market: F.market, until_dry: F.dry ? DRY : null,
    crosscheck: F.market === 'india' && (F.xIM || F.xJD) ? { crosscheck_indiamart: F.xIM, crosscheck_justdial: F.xJD, crosscheck_max: F.xMax } : null,
  };
}
function loadParams(p) {
  F.market = p.market || ((p.places || [])[0]?.country && p.places[0].country !== 'India' ? 'global' : 'india');
  F.keywords = [...(p.keywords || [])]; F.places = (p.places || []).map(x => typeof x === 'string' ? { label: x, city: x, country: 'India' } : x);
  F.extra = (p.sources || []).filter(s => s !== 'google_maps'); F.limit = Math.max(5, Math.min(200, p.limit || 40)); F.dry = !!p.until_dry; F.enrich = p.enrich !== false; F.skip = (p.skip_recent_days ?? 30) > 0;
  if (p.crosscheck) { F.xIM = !!p.crosscheck.crosscheck_indiamart; F.xJD = !!p.crosscheck.crosscheck_justdial; F.xMax = p.crosscheck.crosscheck_max || 40; } else { F.xIM = F.xJD = false; }
  saveF();
}
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
function presetSummary(p) {
  const pr = p.params || {};
  const what = `${(pr.keywords || []).length} keyword${(pr.keywords || []).length === 1 ? '' : 's'} × ${(pr.places || []).length} place${(pr.places || []).length === 1 ? '' : 's'}`;
  if (!p.active || !p.days.length || !p.time) return what + (p.last_run_at ? ` · last run ${ago(p.last_run_at)}` : '');
  const days = p.days.length === 7 ? 'Every day' : p.days.length === 6 && !p.days.includes(6) ? 'Mon–Sat' : 'Every ' + p.days.map(d => DAYS[d]).join(', ');
  return `${days} at ${p.time} · ${what}`;
}
function presetSheet(p, o, params) {
  const isNew = !p;
  p = p || { name: '', days: [0], time: '09:00', active: 0 };
  let days = [...(p.days || [])];
  sheet(`<h3>${isNew ? 'Save this search' : esc(p.name)}</h3><div class="lead-sub">${isNew ? 'Run it again with one tap — or let your laptop run it on a schedule.' : esc(presetSummary(p))}</div>
    <div class="field"><label class="f" for="ps-name">Name</label><input id="ps-name" type="text" value="${esc(p.name)}" placeholder="e.g. Monday namkeen makers"></div>
    <div class="list"><label class="switch"><div class="grow"><b>Auto-pilot</b><div class="small muted">Your laptop starts this search by itself</div></div><input type="checkbox" id="ps-on" ${p.active ? 'checked' : ''}></label></div>
    <div id="ps-sched" style="margin-top:12px" ${p.active ? '' : 'hidden'}>
      <div class="chips" id="ps-days">${DAYS.map((d, i) => `<span class="chip ${days.includes(i) ? 'on' : ''}" data-d="${i}">${d}</span>`).join('')}</div>
      <div class="field" style="margin-top:12px"><label class="f" for="ps-time">At</label><input id="ps-time" type="time" value="${esc(p.time || '09:00')}"></div>
      <p class="small muted">The laptop must be on and LeadDesk open. If it was off, the search runs when LeadDesk starts the same day.</p></div>
    <div class="row" style="margin-top:14px">${isNew ? '' : `<button class="btn red" id="ps-del">${ic('trash', 'sm')}</button><button class="btn" id="ps-load">Edit Search</button>`}<button class="btn pri grow" id="ps-save">Save</button></div>`, sh => {
    $('#ps-on', sh).onchange = e => { $('#ps-sched', sh).hidden = !e.target.checked; };
    $$('#ps-days [data-d]', sh).forEach(c => c.onclick = () => { const d = +c.dataset.d; days = days.includes(d) ? days.filter(x => x !== d) : [...days, d].sort(); c.classList.toggle('on'); });
    $('#ps-save', sh).onclick = async () => {
      const body = { name: $('#ps-name', sh).value.trim() || 'My search', active: $('#ps-on', sh).checked, days, time: $('#ps-time', sh).value };
      if (body.active && !days.length) { toast('Pick at least one day', true); return; }
      if (isNew) await api('/api/m/presets', { body: { ...body, params } }); else await api(`/api/m/presets/${p.id}`, { method: 'PATCH', body });
      closeSheet(); toast(body.active ? 'Saved — auto-pilot is on' : 'Search saved'); routes.find();
    };
    if (!isNew) {
      $('#ps-del', sh).onclick = async () => { closeSheet(); if (await confirmSheet('Delete this saved search?', esc(p.name), 'Delete', 'red')) { await api(`/api/m/presets/${p.id}`, { method: 'DELETE' }); routes.find(); } };
      $('#ps-load', sh).onclick = async () => {
        loadParams(p.params); closeSheet(); await routes.find(); $('#f-optbox').open = true; toast('Change it, then tap Save in Options to update it');
        $('#f-save').onclick = async () => { await api(`/api/m/presets/${p.id}`, { method: 'PATCH', body: { params: buildParams() } }); toast('Saved search updated'); routes.find(); };
      };
    }
  });
}

// ================================================================== JOBS
routes.jobs = async () => {
  topbar('Searches', { back: '#/find' });
  const r = await api('/api/jobs');
  const rows = r.rows.filter(j => j.type !== 'rescore');
  $('#main').innerHTML = rows.length ? `<div class="list">${rows.map(j => `<div class="item" data-j="${j.id}"><div class="grow"><div class="t ell">${esc(jobTitle(j))}</div>
    <div class="s">${jobState(j)} · ${ago(j.created_at)}${j.type === 'scrape' ? ` · ${fmtN(j.added)} new` : ''}</div></div>${ic('back', 'sm" style="transform:rotate(180deg)')}</div>`).join('')}</div>`
    : `<div class="empty"><b>No searches yet</b>Start one from Find.</div>`;
  $$('[data-j]').forEach(it => it.onclick = () => go('#/job/' + it.dataset.j));
};
function jobTitle(j) {
  const p = j.params || {};
  if (j.type === 'scrape') { const k = p.keywords || [], pl = p.places || p.cities || []; return `${k.length === 1 ? k[0] : k.length + ' keywords'} in ${pl.length === 1 ? (pl[0].label || pl[0]) : pl.length + ' places'}`; }
  return { enrich: 'Website enrichment', crosscheck: 'Cross-check', browsertest: 'Browser test' }[j.type] || j.type;
}
const jobState = j => ({ queued: 'Waiting', running: 'Running', paused: '✋ Needs you', done: 'Finished', error: 'Stopped', cancelled: 'Cancelled' }[j.status] || j.status);
routes.job = async ([id]) => {
  topbar('Search', { back: '#/jobs' });
  const draw = async () => {
    const r = await api(`/api/m/job/${id}`);
    const j = r.job, live = ['queued', 'running', 'paused'].includes(j.status);
    const pct = j.total ? Math.round(j.progress / j.total * 100) : 0;
    topbar(jobTitle(j), { back: '#/jobs', sub: jobState(j) + (j.started_at ? ' · started ' + ago(j.started_at) : '') });
    const logOpen = $('#j-log') && $('#j-log').open;
    const changed = paint($('#main'), `
      <div class="card">
        ${live ? `<div class="bar"><i style="width:${Math.max(4, pct)}%"></i></div><div class="small muted">${esc(j.message || (j.status === 'queued' ? 'Waiting for the laptop to start it…' : 'Working…'))}${j.total ? ` · ${j.progress}/${j.total}` : ''}</div>` : `<div class="small muted">${esc(j.message || '')}</div>`}
        ${j.status === 'paused' ? `<div class="notice warn" style="margin:12px 0 0">✋ A website is asking “are you human?”. Solve it in the browser window on the laptop — the search waits up to 4 minutes.</div>` : ''}
        <div class="stats" style="margin-top:12px;grid-template-columns:repeat(3,1fr)"><div><b>${fmtN(j.found)}</b><span>found</span></div><div><b>${fmtN(j.added)}</b><span>new</span></div><div><b>${fmtN(j.merged)}</b><span>updated</span></div></div>
        ${live ? `<button class="btn red block" style="margin-top:12px" id="j-cancel">Stop This Search</button>` : ''}
        ${j.type === 'scrape' && j.added ? `<a class="btn block" style="margin-top:8px" href="#/leads?session=${j.id}">See Its ${fmtN(j.added)} new leads</a>` : ''}
        ${!live && j.type === 'scrape' && ['error', 'cancelled'].includes(j.status) && j.progress < j.total ? `<button class="btn pri block" style="margin-top:12px" id="j-resume">Resume — Skip Finished Searches</button>` : ''}
      </div>
      ${r.leads.length ? `<div class="section-h"><h2>New Leads</h2><span class="small muted">best first</span></div><div class="list">${r.leads.map(leadRow).join('')}</div>
        <div class="row" style="margin-top:10px"><button class="btn grow" id="j-call">${ic('phone', 'sm')} Call These</button><button class="btn grow" id="j-share">${ic('share', 'sm')} Share Excel</button></div>` : ''}
      <details class="fold card" id="j-log" style="margin-top:14px" ${logOpen ? 'open' : ''}><summary>Laptop log</summary><div class="log" style="margin-top:10px">${esc(j.log || 'Nothing yet.')}</div></details>`);
    if (!changed) return live;
    bindLeadRows($('#main'));
    if ($('#j-resume')) $('#j-resume').onclick = async () => { const r = await api(`/api/jobs/${id}/resume`, { body: {} }); toast('Resuming on your laptop'); go('#/job/' + r.id); };
    if ($('#j-cancel')) $('#j-cancel').onclick = async () => { if (await confirmSheet('Stop this search?', 'Leads found so far are kept.', 'Stop Search', 'red')) { await api(`/api/jobs/${id}/cancel`, { body: {} }); draw(); } };
    if ($('#j-call')) $('#j-call').onclick = () => startSession(r.leads.filter(l => l.phone).map(l => l.id), 'New leads from this search');
    if ($('#j-share')) $('#j-share').onclick = () => shareExcel(`ids=${r.leads.map(l => l.id).join(',')}`, 'new-leads');
    return live;
  };
  if (await draw()) every(3000, async () => { try { if (!(await draw())) clearTimers(); } catch (e) { } });
};

// ================================================================== LEADS
const L = Object.assign({ search: '', grade: '', stage: '', mobile: '', followup: '', starred: '', never: '', market: '', session: '', sessionName: '', state: '', segment: '', sort: 'score' }, LS.get('lq', {}));
function leadRow(l) {
  const due = l.next_followup_at && dt(l.next_followup_at) <= new Date(new Date().setHours(23, 59, 59));
  return `<div class="item" data-lead="${l.id}">${gradeBox(l)}<div class="grow"><div class="t ell">${l.starred ? '★ ' : ''}${esc(l.name)}</div>
    <div class="s ell">${esc([l.city, segLabel(l.segment)].filter(Boolean).join(' · '))}${l.rating ? ` · ★${l.rating}${l.reviews ? ` (${fmtN(l.reviews)})` : ''}` : ''}</div>
    <div class="row" style="gap:6px;margin-top:3px">${l.stage && l.stage !== 'New' ? stageChip(l.stage) : ''}${due ? `<span class="badge" style="color:var(--red)">${ic('clock', 'sm" style="width:13px;height:13px')} due</span>` : ''}${l.phone_type === 'mobile' ? '<span class="badge">mobile</span>' : ''}</div></div>
    <div class="num faint" style="font-weight:700">${l.score ?? ''}</div></div>`;
}
function bindLeadRows(root) { $$('[data-lead]', root).forEach(it => it.onclick = () => go('#/lead/' + it.dataset.lead)); }
function leadQuery(extra = {}) {
  const p = new URLSearchParams({ sort: L.sort, dir: L.sort === 'name' ? 'asc' : 'desc', dnc: '0', ...extra });
  if (L.search) p.set('search', L.search);
  if (L.grade) p.set('grade', L.grade);
  if (L.stage) p.set('stage', L.stage);
  if (L.state) p.set('state', L.state);
  if (L.segment) p.set('segment', L.segment);
  if (L.mobile) p.set('mobile', '1');
  if (L.followup) p.set('followup', 'due');
  if (L.starred) p.set('starred', '1');
  if (L.never) p.set('never_contacted', '1');
  if (L.market) p.set('market', L.market);
  if (L.session) p.set(L.session[0] === 'a' ? 'again' : 'session', L.session.slice(1));
  return p.toString();
}
routes.leads = async (_, q) => {
  if (q.session) Object.assign(L, { session: 's' + q.session, sessionName: 'Search #' + q.session, grade: '', stage: '', search: '' });
  if (q.grade) { Object.assign(L, { grade: q.grade, stage: '', mobile: '', followup: '', starred: '', never: '', search: '' }); if (q.new) L.sort = 'created'; }
  topbar('Leads', { right: `<button class="iconbtn" id="l-share" aria-label="Share as Excel">${ic('share')}</button><a class="iconbtn" href="#/add" aria-label="Add lead">${ic('plus')}</a>` });
  const stages = (S.meta && S.meta.stages) || [];
  $('#main').innerHTML = `<input type="search" id="l-q" placeholder="Search name, phone, city, notes…" value="${esc(L.search)}" enterkeyhint="search" autocomplete="off" autocorrect="off" spellcheck="false" aria-label="Search leads">
    <div class="chips scroll" style="margin-top:10px" id="l-f"></div>
    <div class="row small muted" style="margin:4px 2px 8px"><span id="l-n" class="grow"></span><select id="l-sort" style="width:auto;min-height:34px;padding:4px 10px;font-size:16px">${[['score', 'Best score'], ['created', 'Newest'], ['followup', 'Follow-up date'], ['contacted', 'Last contacted'], ['rating', 'Rating'], ['reviews', 'Most reviews'], ['name', 'Name']].map(([k, l]) => opt(k, l, L.sort)).join('')}</select></div>
    <div id="l-list"></div>`;
  const filters = [['grade', 'A', 'Grade A'], ['grade', 'A,B', 'A + B'], ['followup', '1', 'Follow-up due'], ['mobile', '1', 'Has mobile'], ['never', '1', 'Never contacted'], ['starred', '1', '★ Starred'], ['market', 'global', 'Abroad']];
  const drawF = () => {
    $('#l-f').innerHTML = `<span class="chip ${L.session ? 'on' : ''}" id="l-sess">${L.session ? esc(L.sessionName) : 'All searches'} ▾</span>` + filters.map(([k, v, l]) => `<span class="chip ${L[k] === v ? 'on' : ''}" data-k="${k}" data-v="${v}">${l}</span>`).join('') +
      `<span class="chip ${L.stage ? 'on' : ''}" id="l-stage">${L.stage ? esc(L.stage) : 'Stage'} ▾</span>` +
      `<span class="chip ${L.state ? 'on' : ''}" id="l-state">${L.state ? esc(L.state) : 'State'} ▾</span>` +
      `<span class="chip ${L.segment ? 'on' : ''}" id="l-seg">${L.segment ? esc(segLabel(L.segment)) : 'Business type'} ▾</span>`;
    const pick = (title, key, items) => sheet(`<h3>${title}</h3><div class="list" style="margin-top:10px">${items.map(([v, t]) => `<div class="item" data-pv="${esc(v)}"><div class="grow t">${esc(t)}</div>${L[key] === v ? ic('check') : ''}</div>`).join('')}</div>`, sh => {
      $$('[data-pv]', sh).forEach(it => it.onclick = () => { L[key] = it.dataset.pv; closeSheet(); drawF(); load(true); });
    });
    $('#l-state').onclick = () => pick('State', 'state', [['', 'All states'], ...((S.meta && S.meta.lead_states) || []).map(x => [x, x])]);
    $('#l-seg').onclick = () => pick('Business type', 'segment', [['', 'All types'], ...((S.meta && S.meta.segments) || []).map(x => [x.key, x.label])]);
    $('#l-sess').onclick = async () => {
      let r; try { r = await api('/api/sessions'); } catch (e) { return; }
      const d = x => x ? new Date(x.replace(' ', 'T')).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) : '';
      const items = [['', 'All leads till date', `${fmtN(r.total)} leads`]];
      r.rows.filter(j => j.new || j.again).forEach(j => {
        const g = ['A', 'B', 'C'].map(x => j.grades[x] ? `${x} ${j.grades[x]}` : '').filter(Boolean).join(' · ');
        items.push(['s' + j.id, `Search #${j.id} · ${d(j.started_at || j.created_at)} — new`, `${fmtN(j.new)} new${g ? ' · ' + g : ''} · ${j.keywords} keyword${j.keywords > 1 ? 's' : ''}, ${j.places} place${j.places > 1 ? 's' : ''}`]);
        if (j.again) items.push(['a' + j.id, `Search #${j.id} · ${d(j.started_at || j.created_at)} — found again`, `${fmtN(j.again)} already in your list`]);
      });
      sheet(`<h3>Which Search?</h3><div class="list" style="margin-top:10px">${items.map(([v, t, sub]) => `<div class="item" data-ss="${v}" data-n="${esc(t)}"><div class="grow"><div class="t">${esc(t)}</div><div class="s">${esc(sub)}</div></div>${L.session === v ? ic('check') : ''}</div>`).join('')}</div>`, sh => {
        $$('[data-ss]', sh).forEach(it => it.onclick = () => { L.session = it.dataset.ss; L.sessionName = it.dataset.n.replace(/ · .*— /, ' · '); closeSheet(); drawF(); load(true); });
      });
    };
    $$('#l-f [data-k]').forEach(c => c.onclick = () => { const k = c.dataset.k; L[k] = L[k] === c.dataset.v ? '' : c.dataset.v; buzz(6); drawF(); load(true); });
    $('#l-stage').onclick = () => sheet(`<h3>Stage</h3><div class="list" style="margin-top:10px">${['', ...stages].map(s => `<div class="item" data-s="${esc(s)}"><div class="grow t">${s ? esc(s) : 'Any stage'}</div>${L.stage === s ? ic('check') : ''}</div>`).join('')}</div>`, sh => {
      $$('[data-s]', sh).forEach(it => it.onclick = () => { L.stage = it.dataset.s; closeSheet(); drawF(); load(true); });
    });
  };
  let page = 1, rows = [], seq = 0;
  const load = async reset => {
    LS.set('lq', L);
    if (reset) { page = 1; rows = []; }
    const my = ++seq;
    const r = await api('/api/leads?' + leadQuery({ page, per_page: 30 }));
    if (my !== seq) return;   // an older, slower answer — ignore it
    rows = rows.concat(r.rows);
    $('#l-n').textContent = `${fmtN(r.total)} lead${r.total === 1 ? '' : 's'}${r._stale ? ' (saved copy)' : ''}`;
    $('#l-list').innerHTML = rows.length ? `<div class="list">${rows.map(leadRow).join('')}</div>${rows.length < r.total ? `<button class="btn block" style="margin-top:10px" id="l-more">Show More</button>` : ''}`
      : (L.search ? `<div class="empty"><i class="ico ico-search big" aria-hidden="true"></i><b>No Results for “${esc(L.search)}”</b>Check the spelling or try a new search.</div>`
                  : `<div class="empty"><i class="ico ico-list big" aria-hidden="true"></i><b>No Leads Match</b>Try fewer filters, or find new leads from the Find tab.</div>`);
    bindLeadRows($('#l-list'));
    if ($('#l-more')) $('#l-more').onclick = () => { page++; load(); };
  };
  let t;
  $('#l-q').oninput = e => { clearTimeout(t); t = setTimeout(() => { L.search = e.target.value.trim(); load(true); }, 300); };
  $('#l-sort').onchange = e => { L.sort = e.target.value; load(true); };
  $('#l-share').onclick = () => shareExcel(leadQuery(), 'leads');
  drawF(); await load(true);
};
async function shareExcel(qs, name) {
  toast('Preparing Excel on the laptop…');
  try {
    const r = await api('/api/export?format=xlsx&' + qs, { cache: false });
    const blob = await r.blob();
    const file = new File([blob], `${name}-${new Date().toISOString().slice(0, 10)}.xlsx`, { type: blob.type });
    if (navigator.canShare && navigator.canShare({ files: [file] })) { await navigator.share({ files: [file], title: 'Leads from LeadDesk' }); return; }
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = file.name; document.body.appendChild(a); a.click(); a.remove();
  } catch (e) { if (e && e.name !== 'AbortError' && !(e instanceof NetErr)) toast('Could not share: ' + e.message, true); }
}

// ================================================================== LEAD
routes.lead = async ([id]) => {
  topbar('Lead', { back: '#/leads' });
  const r = await api(`/api/leads/${id}`);
  const l = r.lead;
  S.lead = l;
  topbar(l.name, { back: '#/leads', sub: [l.city, segLabel(l.segment)].filter(Boolean).join(' · ') });
  const tasks = (l.tasks || []).filter(t => !t.done);
  const acts = (l.activities || []).filter(a => a.type !== 'system' || a.subject);
  const mapQ = encodeURIComponent([l.name, l.address || '', l.city || ''].join(' '));
  $('#main').innerHTML = `
    <div class="row lead-head" style="margin:4px 0 12px">${gradeBox(l)}<div class="grow"><div class="row" style="gap:6px">${stageChip(l.stage)}<span class="small muted num">score ${l.score}</span>${l.rating ? `<span class="small muted">★ ${l.rating}${l.reviews ? ` (${fmtN(l.reviews)})` : ''}</span>` : ''}</div>
      ${l.contact_person ? `<div class="small" style="margin-top:3px">${ic('user', 'sm" style="width:14px;height:14px;vertical-align:-2px')} ${esc(l.contact_person)}${l.designation ? ', ' + esc(l.designation) : ''}</div>` : ''}</div>
      <button class="btn sm" id="ld-stage">Stage ▾</button></div>
    ${r._stale ? `<div class="notice warn small">Saved copy from ${ago(r._stale)}.</div>` : ''}
    <div class="actions">
      <button class="act" id="ld-call" ${l.phone ? '' : 'disabled style="opacity:.4"'}>${ic('phone')}Call</button>
      <button class="act wa" id="ld-wa" ${l.wa ? '' : 'disabled style="opacity:.4"'}>${ic('chat')}WhatsApp</button>
      <button class="act" id="ld-mail" ${l.email ? '' : 'disabled style="opacity:.4"'}>${ic('mail')}Email</button>
      <a class="act" href="https://www.google.com/maps/search/?api=1&query=${mapQ}" target="_blank" rel="noopener">${ic('pin')}Map</a>
      <button class="act ${l.starred ? 'on' : ''}" id="ld-star">${ic('star')}${l.starred ? 'Starred' : 'Star'}</button>
    </div>
    <div class="section-h"><h2>Next Steps</h2><button class="btn sm ghost" id="ld-task">${ic('plus', 'sm')} Follow-Up</button></div>
    <div class="list">${tasks.length ? tasks.map(t => `<div class="item" style="cursor:default"><div class="grow"><div class="t">${esc(t.title)}</div><div class="s" style="${dt(t.due_at) < new Date() ? 'color:var(--red)' : ''}">${fmtDay(t.due_at)}</div></div>
      <button class="btn sm" data-snz="${t.id}">+1 Day</button><button class="btn sm" data-done="${t.id}" aria-label="Done">${ic('check', 'sm')}</button></div>`).join('')
      : `<div class="item" style="cursor:default"><div class="grow s">No follow-up planned.</div></div>`}</div>
    <div class="section-h"><h2>Note</h2></div>
    <div class="withmic"><textarea id="ld-note" rows="2" placeholder="Add a note (or tap the mic and speak)"></textarea>${micButton('ld-note')}</div>
    <button class="btn block" id="ld-addnote" style="margin-top:8px" hidden>Save Note</button>
    <div class="section-h"><h2>Details</h2><button class="btn sm ghost" id="ld-edit">${ic('edit', 'sm')} Edit</button></div>
    <div class="card"><dl class="kv">
      ${l.phone ? `<dt>Phone</dt><dd><a href="${telHref(l.phone)}" class="num">${esc(l.phone_display)}</a>${l.phone_type ? ` <span class="faint small">${esc(l.phone_type)}</span>` : ''}</dd>` : ''}
      ${l.phone2 ? `<dt>Other phone</dt><dd><a href="${telHref(l.phone2)}" class="num">${esc(l.phone2_display)}</a></dd>` : ''}
      ${l.email ? `<dt>Email</dt><dd>${esc(l.email)}${l.email_status && l.email_status !== 'found' ? ` <span class="faint small">${esc(l.email_status)}</span>` : ''}</dd>` : ''}
      ${l.website ? `<dt>Website</dt><dd><a href="${esc(l.website)}" target="_blank" rel="noopener">${esc(l.domain || l.website)}</a></dd>` : ''}
      ${l.address ? `<dt>Address</dt><dd>${esc(l.address)}</dd>` : ''}
      ${l.category ? `<dt>Business</dt><dd>${esc(l.category)}</dd>` : ''}
      ${l.gstin ? `<dt>GST</dt><dd class="num">${esc(l.gstin)}</dd>` : ''}
      <dt>Hing need</dt><dd>${l.monthly_volume_kg ? fmtN(l.monthly_volume_kg) + ' kg/month' : '<span class="faint">not known yet</span>'}</dd>
      ${l.deal_value ? `<dt>Deal value</dt><dd>${fmtRs(l.deal_value)}</dd>` : ''}
      ${l.price_quoted ? `<dt>Price quoted</dt><dd>${esc(l.price_quoted)}</dd>` : ''}
      ${l.product_interest ? `<dt>Interested in</dt><dd>${esc(l.product_interest)}</dd>` : ''}
      ${l.tags ? `<dt>Tags</dt><dd>${esc(l.tags)}</dd>` : ''}
      <dt>Found on</dt><dd>${esc((l.sources || []).map(s => (S.meta && S.meta.source_labels && S.meta.source_labels[s]) || s).join(', '))}</dd>
    </dl>${l.notes ? `<div class="small" style="margin-top:10px;white-space:pre-wrap">${esc(l.notes)}</div>` : ''}</div>
    <div class="section-h"><h2>History</h2><span class="small faint">${acts.length}</span></div>
    <div class="card"><div class="tl">${acts.slice(0, 40).map(a => `<div class="ev ${esc(a.type)}"><b>${esc(actLabel(a))}</b> <span class="faint small">${ago(a.created_at)}</span>${a.subject ? `<div class="small">${esc(a.subject)}</div>` : ''}${a.body ? `<div class="small muted" style="white-space:pre-wrap">${esc(a.body.slice(0, 400))}</div>` : ''}</div>`).join('') || '<div class="small faint">Nothing yet — your calls and messages will show here.</div>'}</div></div>
    ${(() => { const f = (l.score_breakdown || []).find(x => x[2] === 'flag' && /hing buyer|Unclear|Probably/i.test(x[0])); return f ? `<div class="card" style="margin-top:12px"><div class="small">${esc(f[0])}</div>
      <div class="row" style="margin-top:8px;gap:8px"><span class="small muted grow">Hing buyer?</span>${[['', 'Auto'], ['1', 'Yes'], ['0', 'No']].map(([v, t]) => `<button class="btn sm ${String(l.relevant ?? '') === v ? 'pri' : ''}" data-rel="${v}">${t}</button>`).join('')}</div></div>` : ''; })()}
    <details class="fold card" style="margin-top:12px"><summary>Why score ${l.score}?</summary><div class="why" style="margin-top:8px"><ul>${(l.score_breakdown || []).map(x => `<li><span>${esc(x[0])}</span><b class="${x[1] < 0 ? 'neg' : 'pos'} num">${x[1] > 0 ? '+' : ''}${x[1]}</b></li>`).join('')}</ul></div></details>
    <div class="row" style="margin-top:12px">${!l.enriched_at && l.website ? `<button class="btn grow" id="ld-enrich">Find Emails on Website</button>` : ''}${(l.country || 'India') === 'India' ? `<button class="btn grow" id="ld-xc">Cross-Check on IndiaMART</button>` : ''}</div>`;
  if (l.phone) $('#ld-call').onclick = () => callLead(l);
  if (l.wa) $('#ld-wa').onclick = () => whatsappSheet(l);
  if (l.email) $('#ld-mail').onclick = () => emailSheet(l);
  $$('[data-rel]').forEach(bt => bt.onclick = async () => { const v = bt.dataset.rel; await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { relevant: v === '' ? null : +v } }); toast(v === '0' ? 'Marked not a buyer — grade D' : 'Saved'); routes.lead([l.id]); });
  $('#ld-star').onclick = async () => { await api('/api/leads/bulk', { body: { ids: [l.id], action: 'star', value: l.starred ? 0 : 1 } }); buzz(); route(); };
  $('#ld-stage').onclick = () => stageSheet(l);
  $('#ld-task').onclick = () => taskSheet(l);
  $('#ld-edit').onclick = () => editSheet(l);
  const note = $('#ld-note');
  note.oninput = () => { $('#ld-addnote').hidden = !note.value.trim(); };
  bindMics($('#main'));
  $('#ld-addnote').onclick = async () => { await api(`/api/leads/${l.id}/activity`, { body: { type: 'note', body: note.value.trim() }, queue: 'note on ' + l.name }); toast('Note saved'); route(); };
  $$('[data-done]').forEach(b => b.onclick = async () => { await api(`/api/tasks/${b.dataset.done}`, { method: 'PATCH', body: { done: true }, queue: 'follow-up done' }); buzz(); route(); });
  $$('[data-snz]').forEach(b => b.onclick = async () => { await api(`/api/tasks/${b.dataset.snz}`, { method: 'PATCH', body: { due_at: snoozeDate() }, queue: 'follow-up moved' }); toast('Moved to tomorrow'); route(); });
  if ($('#ld-enrich')) $('#ld-enrich').onclick = async () => { await api('/api/leads/bulk', { body: { ids: [l.id], action: 'enrich' } }); toast('Your laptop is visiting their website'); };
  if ($('#ld-xc')) $('#ld-xc').onclick = async () => { await api('/api/leads/bulk', { body: { ids: [l.id], action: 'crosscheck', value: true } }); toast('Cross-check started on the laptop'); };
};
function snoozeDate() { const d = new Date(); d.setDate(d.getDate() + 1); if (d.getDay() === 0) d.setDate(d.getDate() + 1); d.setHours(11, 0, 0, 0); return localISO(d); }
function actLabel(a) {
  const o = a.outcome ? ((S.meta && S.meta.outcomes || []).find(x => x.key === a.outcome)?.label || a.outcome.replace(/_/g, ' ')) : '';
  const t = { call: 'Call', whatsapp: 'WhatsApp', email: 'Email sent', reply: 'Email reply', note: 'Note', meeting: 'Visit', sample: 'Sample sent', stage: 'Stage', system: 'LeadDesk' }[a.type] || a.type;
  return o ? `${t}: ${o}` : t;
}
function stageSheet(l) {
  const stages = (S.meta && S.meta.stages) || [];
  sheet(`<h3>Move to Stage</h3><div class="lead-sub">${esc(l.name)}</div><div class="list">${stages.map(s => `<div class="item" data-s="${esc(s)}"><div class="grow t">${esc(s)}</div>${l.stage === s ? ic('check') : ''}</div>`).join('')}</div>`, sh => {
    $$('[data-s]', sh).forEach(it => it.onclick = async () => { closeSheet(); await api(`/api/leads/${l.id}`, { method: 'PATCH', body: { stage: it.dataset.s }, queue: 'stage of ' + l.name }); buzz(); route(); });
  });
}
function taskSheet(l) {
  sheet(`<h3>Plan a Follow-Up</h3><div class="lead-sub">${esc(l.name)}</div>
    <div class="field"><label class="f" for="tk-t">What</label><input id="tk-t" type="text" value="Call back"></div>
    <div class="chips" id="tk-q">${[['1', 'Tomorrow'], ['3', 'In 3 days'], ['7', 'Next week'], ['30', 'In a month']].map(([d, l2]) => `<span class="chip" data-d="${d}">${l2}</span>`).join('')}</div>
    <div class="field" style="margin-top:12px"><label class="f" for="tk-d">When</label><input id="tk-d" type="datetime-local" value="${snoozeDate()}"></div>
    <button class="btn pri big block" id="tk-save">Save Follow-Up</button>`, sh => {
    $$('#tk-q [data-d]', sh).forEach(c => c.onclick = () => { const d = new Date(); d.setDate(d.getDate() + +c.dataset.d); if (d.getDay() === 0) d.setDate(d.getDate() + 1); d.setHours(11, 0, 0, 0); $('#tk-d', sh).value = localISO(d); $$('#tk-q .chip', sh).forEach(x => x.classList.toggle('on', x === c)); });
    $('#tk-save', sh).onclick = async () => { await api('/api/tasks', { body: { lead_id: l.id, title: $('#tk-t', sh).value || 'Follow up', type: 'call', due_at: $('#tk-d', sh).value }, queue: 'follow-up for ' + l.name }); closeSheet(); toast('Follow-up saved'); route(); };
  });
}
function editSheet(l) {
  const f = (k, label, type = 'text', mode = '') => `<div class="field"><label class="f" for="ed-${k}">${label}</label><input id="ed-${k}" data-k="${k}" type="${type}" ${mode ? `inputmode="${mode}"` : ''} value="${esc(l[k] ?? '')}"></div>`;
  sheet(`<h3>Edit Lead</h3><div class="lead-sub">${esc(l.name)}</div>
    ${f('name', 'Business name')}${f('contact_person', 'Contact person')}${f('designation', 'Designation')}${f('phone', 'Phone', 'tel')}${f('phone2', 'Other phone', 'tel')}${f('whatsapp', 'WhatsApp number', 'tel')}${f('email', 'Email', 'email')}
    ${f('website', 'Website', 'text', 'url')}${f('address', 'Address')}${f('city', 'City')}
    <div class="row">${f('monthly_volume_kg', 'Hing kg/month', 'number', 'decimal')}${f('deal_value', 'Deal value ₹', 'number', 'numeric')}</div>
    ${f('price_quoted', 'Price quoted')}${f('product_interest', 'Interested in')}${f('tags', 'Tags (comma separated)')}
    <div class="field"><label class="f" for="ed-notes">Notes</label><textarea id="ed-notes" data-k="notes" rows="3">${esc(l.notes || '')}</textarea></div>
    <button class="btn pri big block" id="ed-save">Save</button>`, sh => {
    $('#ed-save', sh).onclick = async () => {
      const body = {}; $$('[data-k]', sh).forEach(i => { const v = i.value.trim(); if ((l[i.dataset.k] ?? '') + '' !== v) body[i.dataset.k] = v; });
      if (Object.keys(body).length) await api(`/api/leads/${l.id}`, { method: 'PATCH', body, queue: 'edit ' + l.name });
      closeSheet(); toast('Saved'); route();
    };
  });
}
async function whatsappSheet(l, after) {
  const all = (await api('/api/templates')).rows.filter(t => t.channel === 'whatsapp');
  const mk = (l.country || 'India') === 'India' ? 'india' : 'global';
  const first = all.find(t => t.market === mk) || all.find(t => !t.market) || all[0];
  sheet(`<h3>WhatsApp</h3><div class="lead-sub">${esc(l.name)}</div>
    <div class="field"><label class="f" for="wa-t">Template</label><select id="wa-t">${opt('', '— write my own —')}${all.map(t => opt(t.id, t.name, first && first.id)).join('')}</select></div>
    <div class="field withmic"><label class="f" for="wa-b">Message</label><textarea id="wa-b" rows="7"></textarea>${micButton('wa-b')}</div>
    <button class="btn big block" id="wa-go" style="background:#0F7B3F;color:#fff">${ic('chat')} Open WhatsApp</button>
    <p class="small muted">Opens WhatsApp with this message ready. Nothing is sent automatically.</p>`, sh => {
    bindMics(sh);
    const load = async () => { const id = $('#wa-t', sh).value; if (!id) return; const r = await api(`/api/leads/${l.id}/render?template_id=${id}`); $('#wa-b', sh).value = r.body; };
    $('#wa-t', sh).onchange = load; load();
    $('#wa-go', sh).onclick = async () => {
      const txt = $('#wa-b', sh).value;
      window.open(l.wa.split('?')[0] + '?text=' + encodeURIComponent(txt), '_blank');
      closeSheet();
      await api(`/api/leads/${l.id}/activity`, { body: { type: 'whatsapp', body: txt, auto_followup: false }, queue: 'WhatsApp to ' + l.name });
      if (after) after(); else if (location.hash.startsWith('#/lead/')) route();
    };
  });
}
async function emailSheet(l) {
  const all = (await api('/api/templates')).rows.filter(t => t.channel === 'email');
  sheet(`<h3>Email</h3><div class="lead-sub">Sent from your own mailbox, through the laptop</div>
    <div class="field"><label class="f" for="em-t">Template</label><select id="em-t">${opt('', '— write my own —')}${all.map(t => opt(t.id, t.name)).join('')}</select></div>
    <div class="field"><label class="f" for="em-to">To</label><input id="em-to" type="email" value="${esc(l.email)}" inputmode="email" autocomplete="email" enterkeyhint="next"></div>
    <div class="field"><label class="f" for="em-s">Subject</label><input id="em-s" type="text"></div>
    <div class="field"><label class="f" for="em-b">Message</label><textarea id="em-b" rows="9"></textarea></div>
    <button class="btn pri big block" id="em-go">${ic('mail')} Send Email</button>`, sh => {
    $('#em-t', sh).onchange = async () => { const id = $('#em-t', sh).value; if (!id) return; const r = await api(`/api/leads/${l.id}/render?template_id=${id}`); $('#em-s', sh).value = r.subject; $('#em-b', sh).value = r.body; };
    $('#em-go', sh).onclick = async () => {
      if (!$('#em-s', sh).value.trim() || !$('#em-b', sh).value.trim()) { toast('Write a subject and a message', true); return; }
      $('#em-go', sh).disabled = true;
      try { await api(`/api/leads/${l.id}/email`, { body: { to: $('#em-to', sh).value, subject: $('#em-s', sh).value, body: $('#em-b', sh).value } }); closeSheet(); toast('Email sent'); route(); }
      catch (e) { $('#em-go', sh).disabled = false; }
    };
  });
}

// ================================================================== CALL MODE
function startSession(ids, label) {
  if (!ids.length) { toast('No one to call with these settings', true); return; }
  LS.set('session', { ids, i: 0, label, calls: 0, interested: 0, started: Date.now() });
  go('#/call/go');
}
routes.call = async ([step]) => {
  const ses = LS.get('session');
  if (step === 'go' && ses) return callCard(ses);
  topbar('Call Mode', { back: '#/home' });
  const c = LS.get('callPrefs', { grades: ['A', 'B'], due: false, market: 'india' });
  $('#main').innerHTML = `
    ${ses && ses.i < ses.ids.length ? `<div class="notice info">${ic('phone')}<div class="grow">You stopped at ${ses.i + 1} of ${ses.ids.length} (${esc(ses.label)}).</div><a class="btn sm pri" href="#/call/go">Continue</a></div>` : ''}
    <p class="muted">LeadDesk lines up who to call: follow-ups that are due first, then the best leads you have never called. After each call, tap what happened — the next follow-up is booked for you.</p>
    <div class="section-h"><h2>Grades</h2></div>
    <div class="chips" id="cm-g">${['A', 'B', 'C', 'D'].map(g => `<span class="chip ${c.grades.includes(g) ? 'on' : ''}" data-g="${g}">Grade ${g}</span>`).join('')}</div>
    <div class="section-h"><h2>Who</h2></div>
    <div class="seg" id="cm-m"><button data-m="india">India</button><button data-m="global">Abroad</button><button data-m="">Both</button></div>
    <div class="list" style="margin-top:12px"><label class="switch"><div class="grow">Only follow-ups that are due</div><input type="checkbox" id="cm-due" ${c.due ? 'checked' : ''}></label></div>
    <button class="btn pri big block" style="margin-top:18px" id="cm-start">${ic('phone')} Build My Call List</button>`;
  $$('#cm-g .chip').forEach(ch => ch.onclick = () => { const g = ch.dataset.g; c.grades = c.grades.includes(g) ? c.grades.filter(x => x !== g) : [...c.grades, g]; ch.classList.toggle('on'); });
  const segm = () => $$('#cm-m button').forEach(b => b.classList.toggle('on', b.dataset.m === c.market));
  $$('#cm-m button').forEach(b => b.onclick = () => { c.market = b.dataset.m; segm(); }); segm();
  $('#cm-start').onclick = async () => {
    c.due = $('#cm-due').checked; LS.set('callPrefs', c);
    const p = new URLSearchParams({ dnc: '0' });
    if (c.grades.length && c.grades.length < 4) p.set('grade', c.grades.join(','));
    if (c.market) p.set('market', c.market);
    if (c.due) p.set('followup', 'due');
    const r = await api('/api/call_queue?' + p, { cache: false });
    startSession(r.ids, c.due ? 'due follow-ups' : `grade ${c.grades.join('+')} leads`);
  };
};
async function callCard(ses) {
  if (ses.i >= ses.ids.length) {
    topbar('Session Done', { back: '#/home' });
    const mins = Math.round((Date.now() - ses.started) / 60000);
    $('#main').innerHTML = `<div class="empty" style="padding-top:50px"><b style="font-size:24px">Well done</b>${ses.calls} call${ses.calls === 1 ? '' : 's'} logged in ${mins} min · ${ses.interested} interested</div>
      <div class="row"><a class="btn grow" href="#/agenda">Follow-Ups</a><a class="btn pri grow" href="#/call">New Session</a></div>`;
    LS.del('session'); return;
  }
  document.body.classList.add('calling', 'nonav');
  const id = ses.ids[ses.i];
  topbar(`${ses.i + 1} of ${ses.ids.length}`, { back: '#/call', sub: ses.label + ` · ${ses.calls} logged`, right: `<button class="iconbtn" id="cc-skip" aria-label="Skip">${ic('skip')}</button>` });
  const [lr, sr] = await Promise.all([api(`/api/leads/${id}`), api(`/api/call_script/${id}`, { quiet: true }).catch(() => ({}))]);
  const l = lr.lead;
  const last = (l.activities || []).filter(a => ['call', 'whatsapp', 'reply', 'note', 'email'].includes(a.type)).slice(0, 3);
  const next = () => { ses.i++; LS.set('session', ses); callCard(ses); window.scrollTo(0, 0); };
  const logged = outcome => { ses.calls++; if (['interested', 'sample_requested', 'price_asked'].includes(outcome)) ses.interested++; next(); };
  $('#main').innerHTML = `<div class="callpanel">
    <div class="row" style="gap:8px">${gradeBox(l)}${stageChip(l.stage)}<span class="small muted num">score ${l.score}</span></div>
    <div class="who">${esc(l.name)}</div>
    <div class="where">${esc([l.category, l.city].filter(Boolean).join(' · '))}${l.rating ? ` · ★ ${l.rating}${l.reviews ? ` (${fmtN(l.reviews)})` : ''}` : ''}</div>
    <a class="bignum" href="${telHref(l.phone)}" id="cc-num">${esc(l.phone_display || l.phone || 'No number')}</a>
    <div class="ask">${l.contact_person ? `Ask for <b>${esc(l.contact_person)}</b>${l.designation ? ' (' + esc(l.designation) + ')' : ''}` : '<span class="muted">Ask for the owner or purchase manager — and note their name.</span>'}</div>
    ${l.plan && l.plan.label ? `<div class="small" style="color:${{ stopped: '#E5484D', resting: '#B8A88E', trying: '#F6B23C', talking: '#3DD68C' }[l.plan.code] || 'inherit'};margin-top:6px">${esc(l.plan.label)}${l.plan.code === 'trying' ? ' — WhatsApp too?' : ''}</div>` : ''}
    <div class="callrow">
      <div><button class="round wa" id="cc-wa" ${l.wa ? '' : 'disabled style="opacity:.35"'} aria-label="WhatsApp">${ic('chat')}</button><div class="roundlab">WhatsApp</div></div>
      <div><button class="dial" id="cc-call" aria-label="Call">${ic('phone')}</button><div class="roundlab">Call</div></div>
      <div><button class="round" id="cc-log" aria-label="Log without calling">${ic('edit')}</button><div class="roundlab">Log</div></div>
    </div>
    ${last.length ? `<div class="card" style="margin-top:10px">${last.map(a => `<div class="small" style="margin-bottom:4px"><b>${esc(actLabel(a))}</b> <span class="faint">${ago(a.created_at)}</span> ${esc((a.body || '').slice(0, 140))}</div>`).join('')}</div>` : ''}
    <details class="fold card" style="margin-top:10px" ${LS.get('scriptOpen', true) ? 'open' : ''} id="cc-sd"><summary>Call script · ${esc(segLabel(l.segment))}</summary>${sr.tips ? `<div class="small muted" style="margin-top:8px">${esc(sr.tips)}</div>` : ''}<div class="script" style="margin-top:8px">${esc(sr.script || 'Add call scripts on the laptop: Email campaigns → Templates.')}</div></details>
  </div>`;
  $('#cc-sd').ontoggle = e => LS.set('scriptOpen', e.target.open);
  const call = e => { if (e) e.preventDefault(); callLead(l, logged, true); };
  $('#cc-call').onclick = call; $('#cc-num').onclick = call;
  $('#cc-log').onclick = () => outcomeSheet(l, { after: logged, saveLabel: 'Save & next' });
  if (l.wa) $('#cc-wa').onclick = () => whatsappSheet(l, () => { });
  $('#cc-skip').onclick = () => { buzz(); next(); };
}

// ================================================================== FOLLOW-UPS
routes.agenda = async () => {
  topbar('Follow-Ups', { right: `<a class="iconbtn" href="#/call" aria-label="Call mode">${ic('phone')}</a>` });
  const r = await api('/api/m/agenda');
  const due = [...r.overdue, ...r.today];
  const row = t => `<div class="item" data-lead="${t.lead_id || ''}">
    ${t.lead_id ? gradeBox(t) : `<span class="grade D">${ic('check', 'sm')}</span>`}
    <div class="grow"><div class="t ell">${esc(t.lead_name || t.title)}</div><div class="s ell" style="${dt(t.due_at) < new Date() ? 'color:var(--red)' : ''}">${fmtDay(t.due_at)} · ${esc(t.title)}</div></div>
    ${t.phone ? `<button class="iconbtn" data-call="${t.lead_id}" aria-label="Call" style="color:var(--brand)">${ic('phone')}</button>` : ''}
    <button class="iconbtn" data-more="${t.id}" aria-label="More">${ic('more')}</button></div>`;
  $('#main').innerHTML = `
    ${due.length ? `<button class="btn pri big block" id="ag-call">${ic('phone')} Call All ${due.filter(t => t.phone).length} due now</button>` : ''}
    ${r.done_today ? `<p class="small muted" style="margin:10px 2px 0">${r.done_today} done today.</p>` : ''}
    ${r.overdue.length ? `<div class="section-h"><h2 style="color:var(--red)">Late</h2><span class="small faint">${r.overdue.length}</span></div><div class="list">${r.overdue.map(row).join('')}</div>` : ''}
    <div class="section-h"><h2>Today</h2><span class="small faint">${r.today.length}</span></div>
    ${r.today.length ? `<div class="list">${r.today.map(row).join('')}</div>` : `<div class="card empty small">Nothing more planned for today.</div>`}
    <div class="section-h"><h2>Next 7 Days</h2><span class="small faint">${r.upcoming.length}</span></div>
    ${r.upcoming.length ? `<div class="list">${r.upcoming.map(row).join('')}</div>` : `<div class="card empty small">Nothing planned yet.</div>`}`;
  const all = [...r.overdue, ...r.today, ...r.upcoming];
  if ($('#ag-call')) $('#ag-call').onclick = () => startSession([...new Set(due.filter(t => t.phone).map(t => t.lead_id))], 'due follow-ups');
  $$('[data-lead]').forEach(it => it.onclick = e => { if (e.target.closest('button')) return; if (it.dataset.lead) go('#/lead/' + it.dataset.lead); });
  $$('[data-call]').forEach(b => b.onclick = () => { const t = all.find(x => String(x.lead_id) === b.dataset.call); callLead({ id: t.lead_id, name: t.lead_name, phone: t.phone }, () => routes.agenda()); });
  $$('[data-more]').forEach(b => b.onclick = () => {
    const t = all.find(x => String(x.id) === b.dataset.more);
    sheet(`<h3>${esc(t.title)}</h3><div class="lead-sub">${esc(t.lead_name || '')} · ${fmtDay(t.due_at)}</div><div class="list">
      <div class="item" id="tm-done">${ic('check')}<div class="grow t">Mark Done</div></div>
      <div class="item" id="tm-1">${ic('clock')}<div class="grow t">Move to Tomorrow, 11 AM</div></div>
      <div class="item" id="tm-4">${ic('clock')}<div class="grow t">Later Today (4 PM)</div></div>
      ${t.wa ? `<div class="item" id="tm-wa">${ic('chat')}<div class="grow t">WhatsApp</div></div>` : ''}
      ${t.lead_id ? `<div class="item" id="tm-open">${ic('user')}<div class="grow t">Open Lead</div></div>` : ''}</div>`, sh => {
      const done = async (body, label) => { closeSheet(); await api(`/api/tasks/${t.id}`, { method: 'PATCH', body, queue: label }); buzz(); routes.agenda(); };
      $('#tm-done', sh).onclick = () => done({ done: true }, 'follow-up done');
      $('#tm-1', sh).onclick = () => done({ due_at: snoozeDate() }, 'follow-up moved');
      $('#tm-4', sh).onclick = () => { const d = new Date(); d.setHours(16, 0, 0, 0); if (d < new Date()) d.setHours(new Date().getHours() + 1); done({ due_at: localISO(d) }, 'follow-up moved'); };
      if ($('#tm-wa', sh)) $('#tm-wa', sh).onclick = async () => { closeSheet(); const lr = await api(`/api/leads/${t.lead_id}`); whatsappSheet(lr.lead, () => routes.agenda()); };
      if ($('#tm-open', sh)) $('#tm-open', sh).onclick = () => { closeSheet(); go('#/lead/' + t.lead_id); };
    });
  });
  if ('setAppBadge' in navigator) { try { due.length ? navigator.setAppBadge(due.length) : navigator.clearAppBadge(); } catch (e) { } }
};

// ================================================================== ADD LEAD
routes.add = async (_, q) => {
  topbar('Add Leads', { back: '#/leads' });
  const shared = LS.get('shared'); LS.del('shared');
  const tab = shared ? 'paste' : (q.tab || 'form');
  $('#main').innerHTML = `<div class="seg" id="ad-tabs"><button data-t="form">Type it</button><button data-t="paste">Paste text</button>${'contacts' in navigator ? '<button data-t="contacts">Contacts</button>' : ''}</div><div id="ad-body" style="margin-top:14px"></div>`;
  const draw = t => {
    $$('#ad-tabs button').forEach(b => b.classList.toggle('on', b.dataset.t === t));
    const body = $('#ad-body');
    if (t === 'form' || t === 'contacts') {
      body.innerHTML = `${t === 'contacts' ? `<button class="btn block" id="ad-pick">${ic('contacts')} Pick from My Contacts</button><p class="small muted">Met someone at the mandi? Pick their contact, then add the business details.</p>` : ''}
        <div class="field"><label class="f" for="ad-name">Business name</label><input id="ad-name" type="text" placeholder="e.g. Shree Ganesh Masala"></div>
        <div class="field"><label class="f" for="ad-person">Contact person</label><input id="ad-person" type="text"></div>
        <div class="field"><label class="f" for="ad-phone">Phone</label><input id="ad-phone" type="tel" inputmode="tel" autocomplete="tel" enterkeyhint="next"></div>
        <div class="field"><label class="f" for="ad-email">Email</label><input id="ad-email" type="email" inputmode="email" autocomplete="email" enterkeyhint="next"></div>
        <div class="field"><label class="f" for="ad-city">City</label><input id="ad-city" type="text"></div>
        <div class="field"><label class="f" for="ad-seg">Type of business</label><select id="ad-seg">${opt('', '— let LeadDesk guess —')}${((S.meta && S.meta.segments) || []).map(s => opt(s.key, s.label)).join('')}</select></div>
        <div class="field withmic"><label class="f" for="ad-notes">Notes</label><textarea id="ad-notes" rows="3"></textarea>${micButton('ad-notes')}</div>
        <button class="btn pri big block" id="ad-save">Add Lead</button>`;
      bindMics(body);
      if ($('#ad-pick')) $('#ad-pick').onclick = async () => {
        try {
          const [c] = await navigator.contacts.select(['name', 'tel', 'email'], { multiple: false });
          if (!c) return;
          $('#ad-person').value = (c.name || [])[0] || ''; $('#ad-phone').value = (c.tel || [])[0] || ''; $('#ad-email').value = (c.email || [])[0] || '';
          if (!$('#ad-name').value) $('#ad-name').value = (c.name || [])[0] || '';
        } catch (e) { }
      };
      $('#ad-save').onclick = async () => {
        const body = { name: $('#ad-name').value.trim(), contact_person: $('#ad-person').value.trim(), phone: $('#ad-phone').value.trim(), email: $('#ad-email').value.trim(), city: $('#ad-city').value.trim(), notes: $('#ad-notes').value.trim() };
        if ($('#ad-seg').value) body.segment = $('#ad-seg').value;
        if (!body.name) { toast('Enter the business name', true); return; }
        const r = await api('/api/leads', { body });
        toast(r.result === 'merged' ? 'Already in your list — details added to it' : 'Lead added'); go('#/lead/' + r.id);
      };
    } else {
      body.innerHTML = `<p class="small muted">Paste a WhatsApp business card, an IndiaMART listing, a list from Excel… Each business with a phone number or email becomes a lead. Tip: in WhatsApp or IndiaMART use <b>Share → LeadDesk</b> to send text here directly.</p>
        <div class="field"><textarea id="ad-text" rows="9" placeholder="Shree Ganesh Masala&#10;Naya Bazar, Delhi&#10;98100 11223&#10;&#10;Kumar Hing Bhandar…">${esc(shared || '')}</textarea></div>
        <div class="field"><input id="ad-pcity" type="text" placeholder="City (if the text does not say)"></div>
        <div class="row"><button class="btn grow" id="ad-prev">Preview</button><button class="btn pri grow" id="ad-imp">Add All</button></div><div id="ad-res" style="margin-top:12px"></div>`;
      $('#ad-prev').onclick = async () => {
        const r = await api('/api/import/paste', { body: { text: $('#ad-text').value, preview: true } });
        $('#ad-res').innerHTML = r.rows.length ? `<div class="list">${r.rows.slice(0, 30).map(x => `<div class="item" style="cursor:default"><div class="grow"><div class="t ell">${esc(x.name)}</div><div class="s ell">${esc([(x.phones || [])[0], (x.emails || [])[0], x.city].filter(Boolean).join(' · '))}</div></div></div>`).join('')}</div>` : `<div class="empty small">No business found — each one needs a phone number or email.</div>`;
      };
      $('#ad-imp').onclick = async () => {
        const r = await api('/api/import/paste', { body: { text: $('#ad-text').value, city: $('#ad-pcity').value } });
        $('#ad-res').innerHTML = `<div class="notice good">${ic('check')}<div>${r.added} new, ${r.merged} added to existing leads (${r.found} found).</div></div>`;
      };
    }
  };
  $$('#ad-tabs button').forEach(b => b.onclick = () => draw(b.dataset.t));
  draw(tab);
};

// ================================================================== REPLIES
routes.replies = async () => {
  topbar('Email Replies', { back: '#/more' });
  const r = await api('/api/email/replies');
  $('#main').innerHTML = r.rows.length ? r.rows.map(a => `<div class="card" style="margin-bottom:10px" data-lead="${a.lead_id}"><div class="row"><b class="grow ell">${esc(a.name)}</b><span class="small faint">${ago(a.created_at)}</span></div>
    ${a.outcome === 'negative_reply' ? '<span class="badge" style="color:var(--red)">opted out</span>' : ''}<div class="small" style="font-weight:600;margin:4px 0">${esc(a.subject || '')}</div><div class="small muted" style="white-space:pre-wrap;max-height:140px;overflow:hidden">${esc(a.body || '')}</div></div>`).join('')
    : `<div class="empty"><b>No replies yet</b>The laptop checks your inbox every few minutes and tells you here.</div>`;
  bindLeadRows($('#main'));
};

// ================================================================== MORE / SETTINGS
routes.more = async () => {
  topbar('More');
  const [me, st] = await Promise.all([api('/api/m/me'), api('/api/m/status', { quiet: true }).catch(() => S.status)]);
  const d = me.device || {}, prefs = d.prefs || {};
  const pin = LS.get('pin');
  const pushOn = pushSupported() && Notification.permission === 'granted' && d.push;
  $('#main').innerHTML = `
    <div class="list">
      <a class="item" href="#/jobs">${ic('robot')}<div class="grow t">Searches</div></a>
      <a class="item" href="#/replies">${ic('inbox')}<div class="grow t">Email Replies</div></a>
      <a class="item" href="#/add">${ic('plus')}<div class="grow t">Add Leads</div></a>
      <a class="item" href="#/call">${ic('phone')}<div class="grow t">Call Mode</div></a>
    </div>
    <div class="section-h"><h2>Alerts</h2></div>
    <div class="list">
      <label class="switch"><div class="grow"><b>Notifications on this phone</b><div class="small muted">${pushSupported() ? (Notification.permission === 'denied' ? 'Blocked — allow them in the phone settings for this app' : 'Sent by your laptop, end-to-end encrypted') : (isIOS ? 'Add LeadDesk to the Home Screen first' : 'Not supported in this browser')}</div></div><input type="checkbox" id="mo-push" ${pushOn ? 'checked' : ''} ${pushSupported() && Notification.permission !== 'denied' ? '' : 'disabled'}></label>
      ${Object.entries(me.categories).map(([k, l]) => `<label class="switch" ${pushOn ? '' : 'hidden'} data-cat-row><div class="grow small">${esc(l)}</div><input type="checkbox" data-cat="${k}" ${prefs[k] !== false ? 'checked' : ''}></label>`).join('')}
      ${pushOn ? `<div class="item" id="mo-test">${ic('bell')}<div class="grow t">Send a Test Alert</div></div>` : ''}
    </div>
    <div class="section-h"><h2>This Phone</h2></div>
    <div class="list">
      <div class="item" id="mo-name">${ic('user')}<div class="grow"><div class="t">${esc(d.name || 'This phone')}</div><div class="s">Paired ${ago(d.created_at)}${me.access_email ? ' · signed in as ' + esc(me.access_email) : ''}</div></div>${ic('edit', 'sm')}</div>
      <div class="item" id="mo-pin">${ic('lock')}<div class="grow"><div class="t">App lock</div><div class="s">${pin ? `PIN on · locks after ${pin.after >= 60 ? pin.after / 60 + ' min' : 'leaving the app'}` : 'Off — anyone holding your unlocked phone can open LeadDesk'}</div></div></div>
      <div class="item" id="mo-voice">${ic('mic')}<div class="grow"><div class="t">Voice notes language</div><div class="s">${LS.get('voiceLang', 'en-IN') === 'hi-IN' ? 'Hindi' : 'English (India)'}</div></div></div>
      ${!standalone() ? `<div class="item" id="mo-install">${ic('download')}<div class="grow"><div class="t">Install the app</div><div class="s">Icon on your home screen, full screen, alerts</div></div></div>` : ''}
    </div>
    <details class="fold card" style="margin-top:18px"><summary>${ic('laptop', 'sm')} About the laptop &amp; your data</summary>
    ${st ? `<div class="small" style="margin-top:10px"><dl class="kv">
      <dt>Computer</dt><dd>${esc(st.laptop)}</dd><dt>LeadDesk</dt><dd>version ${esc(st.version)}</dd>
      <dt>Stays awake</dt><dd>${{ off: 'No — it may sleep', jobs: 'While a search runs', always: 'Always while LeadDesk is open' }[st.power.keep_awake]}</dd>
      ${st.power.battery ? `<dt>Battery</dt><dd>${st.power.battery.percent}% ${st.power.battery.plugged ? '(charging)' : '(on battery)'}</dd>` : ''}
      <dt>Starts with Windows</dt><dd>${st.power.supported ? (st.power.on ? 'Yes' : 'No') : '—'}</dd>
    </dl><p class="faint" style="margin:10px 0 0">Change these on the laptop: Settings → Phone app.</p></div>` : ''}
    <div class="small faint" style="margin:14px 2px 6px">How your data is protected</div>
    <ol class="layers">
      <li><span>Your leads stay on your laptop. This phone keeps only a small saved copy of the screens you opened.</span></li>
      ${st && st.remote_mode === 'cloudflare' && st.remote_login === 'key' ? '<li><span>The laptop opens the connection outwards through Cloudflare, so no port is open on your router. Cloudflare turns away any request without a paired phone\'s key before it reaches the laptop.</span></li>'
        : st && st.remote_mode === 'cloudflare' ? '<li><span>Cloudflare checks your login before anything reaches the laptop. The laptop opens the connection outwards, so no port is open on your router.</span></li><li><span>The laptop checks Cloudflare\'s signature on every request itself.</span></li>' : st && st.remote_mode === 'tailscale' ? '<li><span>Only devices in your private Tailscale network can reach the laptop.</span></li>' : ''}
      <li><span>This phone has its own key. Sign it out from the laptop at any time, and it can no longer connect.</span></li>
      <li><span>Backups, settings, deleting leads and the laptop screens can never be opened from a phone.</span></li>
    </ol></details>
    <button class="btn red block" style="margin-top:18px" id="mo-out">Sign Out This Phone</button>
    <p class="small faint" style="text-align:center;margin-top:14px">LeadDesk ${esc((st && st.version) || '')}</p>`;
  $('#mo-push').onchange = async e => { if (e.target.checked) { if (!(await enablePush())) e.target.checked = false; } else await disablePush(); routes.more(); };
  $$('[data-cat]').forEach(c => c.onchange = async () => { await api('/api/m/me', { method: 'PATCH', body: { prefs: { [c.dataset.cat]: c.checked } } }); });
  if ($('#mo-test')) $('#mo-test').onclick = async () => { await api('/api/m/push/test', { body: {} }); toast('Test alert sent — it should arrive in a few seconds'); };
  $('#mo-name').onclick = () => sheet(`<h3>Name This Phone</h3><div class="field"><input id="nm" type="text" value="${esc(d.name || '')}"></div><button class="btn pri big block" id="nm-s">Save</button>`, sh => {
    $('#nm-s', sh).onclick = async () => { await api('/api/m/me', { method: 'PATCH', body: { name: $('#nm', sh).value } }); closeSheet(); routes.more(); };
  });
  $('#mo-pin').onclick = () => pinSheet();
  $('#mo-voice').onclick = () => { LS.set('voiceLang', LS.get('voiceLang', 'en-IN') === 'hi-IN' ? 'en-IN' : 'hi-IN'); routes.more(); };
  if ($('#mo-install')) $('#mo-install').onclick = installHelp;
  $('#mo-out').onclick = async () => {
    if (!(await confirmSheet('Sign out this phone?', 'To use LeadDesk here again you will need to pair it from the laptop.', 'Sign Out', 'red'))) return;
    try { await disablePush(); await api('/api/m/logout', { body: {} }); } catch (e) { }
    signOutLocal();
  };
};
function pinSheet() {
  const cur = LS.get('pin');
  sheet(`<h3>App Lock</h3><div class="lead-sub">A PIN stops someone who picks up your unlocked phone from opening LeadDesk.</div>
    <div class="field"><label class="f" for="pin1">${cur ? 'New 4-digit PIN (leave empty to turn off)' : '4-digit PIN'}</label><input id="pin1" type="password" inputmode="numeric" maxlength="4" pattern="[0-9]*"></div>
    <div class="field"><label class="f" for="pin-after">Lock</label><select id="pin-after">${opt(30, 'As soon as I leave the app', cur && cur.after)}${opt(60, 'After 1 minute away', (cur && cur.after) || 60)}${opt(300, 'After 5 minutes away', cur && cur.after)}${opt(1800, 'After 30 minutes away', cur && cur.after)}</select></div>
    <button class="btn pri big block" id="pin-s">Save</button>`, sh => {
    $('#pin-s', sh).onclick = async () => {
      const p = $('#pin1', sh).value;
      if (!p && cur) { LS.del('pin'); closeSheet(); toast('App lock off'); routes.more(); return; }
      if (!/^\d{4}$/.test(p)) { toast('Use exactly 4 digits', true); return; }
      const salt = uid(); LS.set('pin', { salt, hash: await pinHash(p, salt), after: +$('#pin-after', sh).value });
      closeSheet(); toast('App lock on'); routes.more();
    };
  });
}
function installHelp() {
  if (S.installEvt) { S.installEvt.prompt(); S.installEvt.userChoice.finally(() => { S.installEvt = null; }); return; }
  sheet(`<h3>Install LeadDesk</h3><div class="lead-sub">So it opens like an app, full screen, with alerts.</div>
    ${isIOS ? '<ol><li>Open this page in <b>Safari</b>.</li><li>Tap the <b>Share</b> button.</li><li>Choose <b>Add to Home Screen</b>.</li><li>Open LeadDesk from the new icon and pair it there.</li></ol>'
      : '<ol><li>Open this page in <b>Chrome</b>.</li><li>Tap the <b>⋮</b> menu.</li><li>Choose <b>Install app</b> (or Add to Home screen).</li></ol>'}
    <button class="btn block" id="ih-ok">OK</button>`, sh => { $('#ih-ok', sh).onclick = closeSheet; });
}

// ================================================================== BOOT
window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); S.installEvt = e; });
window.addEventListener('online', () => flushOutbox());
window.addEventListener('hashchange', route);
async function boot(fresh) {
  // large title collapses into a small one (with a glass bar) once the page scrolls
  if (!window.__ldScroll) { window.__ldScroll = 1; let lastY = 0;
    addEventListener('scroll', () => { const y = scrollY; document.body.classList.toggle('scrolled', y > 8);
      if (Math.abs(y - lastY) > 6) { document.body.classList.toggle('navmin', y > lastY && y > 120); lastY = y; } }, { passive: true }); }
  document.body.innerHTML = `<header id="top"></header><div id="banner"></div><main id="main"></main><nav id="nav" aria-label="Main"></nav><div id="scrim"></div><section id="sheet" role="dialog" aria-modal="true"></section><div id="toast" aria-live="polite"></div>`;
  $('#scrim').onclick = closeSheet;
  // pairing link from the laptop's QR code: /m/#pair=ABCD2345
  const m = location.hash.match(/^#pair=([A-Za-z0-9]{8})/);
  if (m && !S.token) { renderPair(m[1].toUpperCase()); return; }
  if (m) history.replaceState(null, '', '/m/#/home');
  // text shared from another app (WhatsApp, IndiaMART…): /m/share?title=&text=&url=
  if (location.pathname.endsWith('/share')) {
    const p = new URLSearchParams(location.search);
    LS.set('shared', [p.get('title'), p.get('text'), p.get('url')].filter(Boolean).join('\n'));
    history.replaceState(null, '', '/m/#/add');
  }
  if (location.search.includes('signin=')) history.replaceState(null, '', '/m/' + location.hash);
  if (!S.token) { renderPair(); return; }
  if (LS.get('pin') && !fresh) S.locked = true;
  try { S.meta = await api('/api/meta', { quiet: true }); LS.set('meta', S.meta); } catch (e) { }
  await route();
  flushOutbox();
  afterCallCheck();
}
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/m/sw.js', { scope: '/m/' }).catch(() => { });
  // a new version of the app was installed: switch to it right away (once)
  if (navigator.serviceWorker.controller) navigator.serviceWorker.addEventListener('controllerchange', () => { if (!S.swReloaded) { S.swReloaded = true; location.reload(); } });
  navigator.serviceWorker.addEventListener('message', e => { if (e.data && e.data.go) location.href = e.data.go; });
}
boot();
