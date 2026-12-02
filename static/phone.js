/* LeadDesk desktop — Settings → Phone app: remote access setup, pairing, phones, alerts, keeping the laptop reachable. */
'use strict';
async function phoneTab(box) {
  const a = await api('/api/m/admin');
  const r = a.remote, n = a.notify;
  const on = r.mode !== 'off';
  const port = a.port;
  const step = (num, title, body) => `<div class="pa-step"><div class="pa-num">${num}</div><div style="flex:1"><b>${title}</b><div class="small" style="margin-top:4px;line-height:1.6">${body}</div></div></div>`;
  const copy = t => `<span class="mono pa-copy" data-copy="${esc(t)}" title="Click to copy">${esc(t)}</span>`;
  box.innerHTML = `
  <style>
    .pa-step{display:flex;gap:12px;padding:12px 0;border-top:1px solid var(--line)} .pa-step:first-child{border-top:0}
    .pa-num{width:26px;height:26px;border-radius:50%;background:var(--accent,#c2410c);color:#fff;display:grid;place-items:center;font-weight:700;font-size:13px;flex:none}
    .pa-copy{background:#f6f1ea;border:1px solid var(--line);border-radius:5px;padding:1px 6px;cursor:copy;white-space:nowrap}
    .pa-layer{display:flex;gap:10px;align-items:flex-start;padding:6px 0;font-size:13px} .pa-layer i{font-style:normal;width:20px;flex:none}
    .pa-code{font:700 34px/1 var(--mono);letter-spacing:6px;padding:14px 0 6px}
    .pa-mode{display:flex;gap:8px;flex-wrap:wrap} .pa-mode label{border:1px solid var(--line2);border-radius:10px;padding:10px 14px;cursor:pointer;flex:1;min-width:180px;background:#fff}
    .pa-mode label.on{border-color:var(--accent,#c2410c);box-shadow:0 0 0 2px #fbd5bf}
    .pa-check{display:flex;gap:8px;padding:4px 0;font-size:13px}
  </style>
  <div class="card"><div class="row"><div style="flex:1"><h3 style="margin:0">Use LeadDesk from your phone</h3>
    <p class="small muted" style="margin:6px 0 0">Your phone sends instructions; this laptop does the searching and keeps the data. Results and alerts come back to the phone.</p></div>
    <span class="badge" style="font-size:13px;padding:5px 10px;${on ? 'background:var(--greenbg);color:var(--green)' : ''}">${on ? `● Remote access ON (${r.mode === 'cloudflare' ? 'Cloudflare' : 'Tailscale'})` : 'Remote access OFF'}</span></div>
    ${!a.jwt_ok ? `<div class="notice warn" style="margin:12px 0 0">One update needs installing for the Cloudflare login check. Close LeadDesk and double-click <b>start.bat</b> again — it installs it automatically.</div>` : ''}
    ${a.blocked_24h ? `<div class="notice warn" style="margin:12px 0 0">${a.blocked_24h} request(s) from outside were refused in the last 24 hours. See the access log at the bottom.</div>` : ''}
  </div>

  <div class="grid g-side" style="margin-top:12px;grid-template-columns:1.15fr .85fr">
  <div>
    <div class="card"><h3>1 · Connect this laptop to your phone — free, no domain needed</h3>
      <div id="pa-cfbox"></div>
      <details style="margin-top:14px" ${r.mode !== 'off' && r.via !== 'workers' ? 'open' : ''}><summary class="small muted" style="cursor:pointer">Other ways to connect (advanced): your own domain, or Tailscale</summary>
      <div class="pa-mode" id="pa-mode" style="margin-top:10px">
        <label class="${r.mode === 'cloudflare' && r.via !== 'workers' ? 'on' : ''}"><input type="radio" name="pam" value="cloudflare" ${r.mode === 'cloudflare' && r.via !== 'workers' ? 'checked' : ''}> <b>Cloudflare with my own domain</b><div class="small muted">e.g. leads.yourbusiness.in</div></label>
        <label class="${r.mode === 'tailscale' ? 'on' : ''}"><input type="radio" name="pam" value="tailscale" ${r.mode === 'tailscale' ? 'checked' : ''}> <b>Tailscale</b><div class="small muted">Its free plan is for personal, non-business use.</div></label>
        <label class="${r.mode === 'off' ? 'on' : ''}"><input type="radio" name="pam" value="off" ${r.mode === 'off' ? 'checked' : ''}> <b>Off</b><div class="small muted">Nothing from outside can reach LeadDesk.</div></label>
      </div>
      <div id="pa-cf" style="margin-top:10px">
        ${step(1, 'Domain on Cloudflare', `Add your domain in <a href="https://dash.cloudflare.com" target="_blank">dash.cloudflare.com</a>.`)}
        ${step(2, 'Tunnel', `<b>Zero Trust → Networks → Tunnels → Create a tunnel</b> → Cloudflared → Windows; install with the command shown. <b>Add route → Published application</b>: subdomain ${copy('leads')}, your domain, Service URL ${copy('http://localhost:' + a.remote_port)}.`)}
        ${step(3, 'Login (Access)', `<b>Zero Trust → Access → Applications → Add → Self-hosted</b>, same address, policy Allow · Emails · your email, session 1 month. Copy the <b>AUD tag</b>.`)}
        ${step(4, 'Tell LeadDesk', `<div class="form-grid" style="margin-top:6px">
          <div class="field full"><label class="f">Public address</label><input type="text" id="pa-url" placeholder="https://leads.yourbusiness.in" value="${esc(r.via === 'workers' ? '' : r.public_url)}"></div>
          <div class="field"><label class="f">Team name</label><input type="text" id="pa-team" value="${esc(r.cf_team)}"></div>
          <div class="field"><label class="f">AUD tag</label><input type="text" id="pa-aud" value="${esc(r.via === 'workers' ? '' : r.cf_aud)}"></div></div>`)}
      </div>
      <div id="pa-ts" style="margin-top:10px">
        ${step(1, 'Install Tailscale', `On this laptop and your phone (<a href="https://tailscale.com/download" target="_blank">tailscale.com/download</a>), same account.`)}
        ${step(2, 'Share LeadDesk', `Enable MagicDNS + HTTPS Certificates in the admin console, then run ${copy('tailscale serve --bg ' + a.remote_port)}.`)}
        ${step(3, 'Tell LeadDesk', `<div class="form-grid" style="margin-top:6px"><div class="field full"><label class="f">Tailscale address</label><input type="text" id="pa-tsurl" placeholder="https://your-laptop.tailxxxx.ts.net" value="${esc(r.mode === 'tailscale' ? r.public_url : '')}"></div>
          <div class="field full"><label class="f">Only allow this Tailscale login (optional)</label><input type="text" id="pa-tsuser" value="${esc(r.ts_user)}"></div></div>`)}
      </div>
      <div class="row" style="margin-top:8px"><button class="btn" id="pa-save">Save</button></div>
      </details>
      <div class="row" style="margin-top:12px"><button class="btn" id="pa-check" ${on ? '' : 'disabled'}>Run security check</button></div>
      <div id="pa-checkres" style="margin-top:10px"></div>
    </div>

    <div class="card" style="margin-top:12px"><h3>Alerts on your phone</h3>
      <p class="small muted">Each phone chooses which alerts it wants (in the app: More → Alerts). These settings apply to all phones.</p>
      <div class="form-grid">
        <div class="field"><label class="check"><input type="checkbox" style="width:auto;min-height:0" id="pa-quiet" ${n.quiet_on ? 'checked' : ''}> Quiet hours (no alerts except security)</label>
          <div class="row" style="margin-top:6px"><input type="time" id="pa-qs" value="${esc(n.quiet_start)}" style="width:120px"> to <input type="time" id="pa-qe" value="${esc(n.quiet_end)}" style="width:120px"></div></div>
        <div class="field"><label class="check"><input type="checkbox" style="width:auto;min-height:0" id="pa-dig" ${n.digest_on ? 'checked' : ''}> Morning summary</label>
          <div class="row" style="margin-top:6px">at <input type="time" id="pa-dt" value="${esc(n.digest_time)}" style="width:120px"></div></div>
        <div class="field full"><label class="check"><input type="checkbox" style="width:auto;min-height:0" id="pa-ntfy" ${n.ntfy_on ? 'checked' : ''}> Also send short alerts through the free <b>ntfy</b> app (backup channel)</label>
          <div class="small muted" style="margin-left:22px">For phones where app alerts don't work. Only short text without names or numbers is sent through ntfy's public server.${n.ntfy_topic ? `<br>In the ntfy app, subscribe to: ${copy(n.ntfy_topic)}` : ''}</div></div>
      </div>
      <div class="row"><button class="btn pri" id="pa-nsave">Save</button><button class="btn" id="pa-test">Send a test alert to all phones</button><span id="pa-testres" class="small"></span></div>
    </div>

    <div class="card" style="margin-top:12px"><h3>Keep the laptop reachable</h3>
      <div class="form-grid">
        <div class="field"><label class="f">Stop Windows from sleeping</label><select id="pa-awake">${opt('off', 'Never (normal)', a.power.keep_awake)}${opt('jobs', 'While a search is running', a.power.keep_awake)}${opt('always', 'Always while LeadDesk is open', a.power.keep_awake)}</select>
          <div class="small muted">“Always” lets you start searches from the phone any time — keep the laptop plugged in.</div></div>
        <div class="field"><label class="f">Start LeadDesk when I log in</label><label class="check" style="margin-top:8px"><input type="checkbox" style="width:auto;min-height:0" id="pa-auto" ${a.autostart.on ? 'checked' : ''} ${a.autostart.supported ? '' : 'disabled'}> ${a.autostart.supported ? 'Yes, start it in the background' : 'Windows only'}</label></div>
      </div>
      ${a.battery ? `<div class="small muted">Battery now: ${a.battery.percent}% ${a.battery.plugged ? '(plugged in)' : '(on battery)'}</div>` : ''}
      <div class="notice info" style="margin:10px 0 0">Tip: in Windows <b>Settings → System → Power → Lid close action</b>, set <b>“When plugged in: Do nothing”</b> so closing the lid doesn't put the laptop to sleep.</div>
      <button class="btn pri" id="pa-psave" style="margin-top:10px">Save</button>
    </div>
  </div>

  <div>
    <div class="card"><h3>2 · Pair a phone</h3>
      <div id="pa-pair"><p class="small muted">Shows a QR code for 10 minutes. Scan it with your phone's camera, open the link, and the phone gets its own key.</p>
      <button class="btn pri" id="pa-pairgo" ${on ? '' : 'disabled'}>📱 Pair a phone</button>
      ${on ? '' : '<div class="small muted" style="margin-top:6px">Set up remote access first (step 1).</div>'}
      <div class="small muted" style="margin-top:10px">Trying it on this laptop first? Open <a href="/m/" target="_blank">localhost:${port}/m</a> in a narrow window, then pair it with a code.</div>
      <button class="btn sm" id="pa-pairlocal" style="margin-top:6px">Show a code only</button></div>
    </div>

    <div class="card" style="margin-top:12px"><h3>Paired phones</h3>
      ${a.devices.filter(d => !d.revoked_at).length ? a.devices.filter(d => !d.revoked_at).map(d => `<div class="row" style="padding:8px 0;border-top:1px solid var(--line)"><div style="flex:1"><b>${esc(d.name)}</b> ${d.push ? '<span class="badge">alerts on</span>' : ''}<div class="small muted">Last used ${ago(d.last_seen_at) || 'never'}${d.last_country ? ' · ' + esc(d.last_country) : ''}${d.last_ip ? ' · ' + esc(d.last_ip) : ''} · paired ${ago(d.created_at)}</div></div>
        <button class="btn sm ghost" data-ren="${d.id}" data-name="${esc(d.name)}">Rename</button><button class="btn sm red" data-rev="${d.id}">Sign out</button></div>`).join('')
        + `<button class="btn sm red" id="pa-revall" style="margin-top:8px">Sign out all phones</button>` : '<div class="small muted">No phones yet.</div>'}
      ${a.devices.some(d => d.revoked_at) ? `<details style="margin-top:8px"><summary class="small muted">Signed-out phones</summary>${a.devices.filter(d => d.revoked_at).map(d => `<div class="small muted">${esc(d.name)} — signed out ${ago(d.revoked_at)}</div>`).join('')}</details>` : ''}
    </div>

    <div class="card" style="margin-top:12px"><h3>How it is kept safe</h3>
      <div class="pa-layer"><i>🔌</i><span>LeadDesk only listens on this laptop. The tunnel connects <b>outwards</b>, so no port is opened on your router and your home IP stays hidden.</span></div>
      ${r.login === 'key' ? `<div class="pa-layer"><i>🔐</i><span>Cloudflare turns away any request without a paired phone's key <b>before</b> it reaches the laptop — and LeadDesk checks the key again itself.</span></div>`
        : `<div class="pa-layer"><i>🔐</i><span>Cloudflare asks for your login <b>before</b> anything reaches the laptop — and LeadDesk checks Cloudflare's signature again on every request.</span></div>`}
      <div class="pa-layer"><i>📱</i><span>Each phone has its own 256-bit key (only a hash is stored here). Sign out a lost phone with one click.</span></div>
      <div class="pa-layer"><i>🚫</i><span>Phones can never open backups, restore, settings, delete leads, import files or these desktop screens.</span></div>
      <div class="pa-layer"><i>⏱️</i><span>Repeated wrong attempts block that network for 30 minutes and send you an alert. Every phone request is logged below.</span></div>
      <div class="pa-layer"><i>🛡️</i><span>Also on this laptop: other websites can no longer send changes to LeadDesk through your browser.</span></div>
    </div>
  </div></div>

  <div class="card" style="margin-top:12px"><h3>Access log <small>last ${a.log.length} requests from outside this laptop</small></h3>
    ${a.log.length ? `<div class="tbl-wrap" style="max-height:340px"><table class="tbl"><thead><tr><th>When</th><th>Phone</th><th>From</th><th>Request</th><th>Result</th></tr></thead><tbody>${a.log.map(x => `<tr>
      <td class="small">${fmtDate(x.at)}</td><td class="small">${esc(x.device || (x.who ? x.who : '—'))}</td><td class="small">${esc(x.ip || '')} ${esc(x.country || '')}</td>
      <td class="small mono">${esc(x.method)} ${esc(x.path)}</td><td>${x.status < 400 ? `<span class="badge" style="background:var(--greenbg);color:var(--green)">${x.status}</span>` : `<span class="badge" style="background:var(--redbg);color:var(--red)">${x.status} refused</span> <span class="small muted">${esc(x.note || '')}</span>`}</td></tr>`).join('')}</tbody></table></div>` : '<div class="small muted">Nothing yet.</div>'}
  </div>`;

  // ---- behaviour
  // Cloudflare "token template" link: pre-fills the permissions it knows by short name
  let login = r.login || 'key';  // 'key' = no Zero Trust, no card · 'cloudflare' = plus Cloudflare's email login
  const tokenUrl = () => 'https://dash.cloudflare.com/profile/api-tokens?permissionGroupKeys=' + encodeURIComponent(JSON.stringify(
    [{ key: 'account_settings', type: 'read' }, { key: 'workers_scripts', type: 'edit' }].concat(login === 'key' ? [] : [{ key: 'access', type: 'edit' }, { key: 'access_acct', type: 'read' }])))
    + '&accountId=*&zoneId=all&name=' + encodeURIComponent('LeadDesk setup');
  const cfBox = $('#pa-cfbox', box);
  const drawCf = (st, pr) => {
    const live = r.mode === 'cloudflare' && r.via === 'workers' && st.configured;
    if (pr && (pr.running || pr.error || (pr.done && !live))) {
      cfBox.innerHTML = `<div class="small muted" style="margin-bottom:6px">${pr.running ? 'Setting up… this takes 1–3 minutes. You can keep using LeadDesk.' : pr.error ? 'Setup stopped:' : 'Done.'}</div>
        ${pr.steps.map(x => `<div class="pa-check"><span>${{ todo: '⚪', doing: '⏳', ok: '✅', warn: '⚠️', error: '❌' }[x.state]}</span><span><b style="font-weight:${x.state === 'doing' ? 700 : 500}">${esc(x.label)}</b>${x.note ? ` <span class="muted">— ${esc(x.note)}</span>` : ''}</span></div>`).join('')}
        ${pr.error ? `<div class="notice warn" style="margin:10px 0 0">${esc(pr.error)}</div><button class="btn" id="cf-again" style="margin-top:8px">Try again</button>` : ''}
        ${pr.done ? `<button class="btn pri" id="cf-fin" style="margin-top:8px">Continue → pair your phone</button>` : ''}`;
      if ($('#cf-again', box)) $('#cf-again', box).onclick = () => drawCf(st, null);
      if ($('#cf-fin', box)) $('#cf-fin', box).onclick = () => phoneTab(box);
      return;
    }
    if (live) {
      const c = st.connector;
      cfBox.innerHTML = `<div class="notice ${c.connected ? 'ok' : 'warn'}" style="margin:0">
        <div><b>${c.connected ? '✅ Connected' : c.running ? '⏳ Connecting to Cloudflare…' : '⚠️ Connector is not running'}</b><br>
        Phone address: ${copy(st.url)}<br><span class="small">${r.login === 'key' ? 'Only phones you pair from this laptop can get in (no card, no Zero Trust).' : `Only <b>${esc(st.email)}</b> can sign in (Cloudflare emails you a code).`}</span>
        ${c.error ? `<div class="small" style="margin-top:4px">${esc(c.error)}</div>` : ''}</div></div>
        <div class="row" style="margin-top:8px"><button class="btn sm" id="cf-restart">Restart connector</button><button class="btn sm" id="cf-redo">Set up again</button><span class="spacer"></span><button class="btn sm red" id="cf-off">Switch off phone access</button></div>`;
      $('#cf-restart', box).onclick = async () => { toast('Restarting…'); const x = await api('/api/m/admin/cf/restart', { body: {} }); toast(x.connected ? 'Connected' : 'Still connecting — check again in a minute'); phoneTab(box); };
      $('#cf-redo', box).onclick = () => { r.via = ''; drawCf({ ...st, configured: false }, null); };
      $('#cf-off', box).onclick = async () => { if (await confirmBox('Switch off phone access? Phones can no longer reach this laptop until you switch it on again.', 'Switch off', 'red')) { await api('/api/m/admin/cf/disconnect', { body: {} }); phoneTab(box); } };
      bindCopy();
      return;
    }
    const K = login === 'key';
    cfBox.innerHTML = `
      <div class="pa-mode" id="cf-login" style="margin-bottom:6px">
        <label class="${K ? 'on' : ''}"><input type="radio" name="cfl" value="key" ${K ? 'checked' : ''}> <b>No card needed</b> <span class="badge">simplest</span><div class="small muted">Only phones you pair here can get in. Cloudflare turns away everyone else before they reach the laptop.</div></label>
        <label class="${K ? '' : 'on'}"><input type="radio" name="cfl" value="cloudflare" ${K ? '' : 'checked'}> <b>Plus Cloudflare email login</b><div class="small muted">An extra login page in front (code to your email). Needs Zero Trust: Cloudflare asks for card details, charges ₹0.</div></label>
      </div>
      ${step(1, 'Make a free Cloudflare account', `Sign up at <a href="https://dash.cloudflare.com/sign-up" target="_blank">dash.cloudflare.com/sign-up</a> (skip if you have one).
        ${K ? 'No card and no Zero Trust needed — just confirm your email address.'
          : `Then click <b>Zero Trust</b> in the left menu once, choose any team name (e.g. ${copy('shriramhing')}) and pick the <b>Free</b> plan (₹0 for up to 50 people).
        <div class="small muted" style="margin-top:4px">Cloudflare may ask for card details while choosing the Free plan — it is not charged.</div>`}`)}
      ${step(2, 'Create a setup key (API token)', `<a class="btn sm pri" href="${tokenUrl()}" target="_blank" rel="noopener" style="margin:2px 0 6px">Open Cloudflare with the key pre-filled ↗</a>
        <div class="small muted">That page already ticks ${K ? 'two' : 'four'} of the permissions. <b>Add the two marked ➕ yourself</b> (“Add more” → Account → pick it), then <b>Continue to summary → Create Token</b>.</div>
        Or by hand: <b>My Profile → API Tokens → Create Token → Create Custom Token</b>, name ${copy('LeadDesk setup')}, all under <b>Account</b>:
        <ul style="margin:6px 0 0 -10px;line-height:1.7">
          <li>➕ Cloudflare Tunnel — <b>Edit</b></li><li>Workers Scripts — <b>Edit</b></li><li>➕ Connectivity Directory — <b>Admin</b> (Workers VPC)</li>
          ${K ? '' : '<li>Access: Apps and Policies — <b>Edit</b></li><li>Access: Organizations, Identity Providers, and Groups — <b>Read</b></li>'}<li>Account Settings — <b>Read</b></li></ul>
        Then <b>Continue → Create Token</b> and copy it. LeadDesk uses it once for setup and does not keep it — you can delete it afterwards.`)}
      ${step(3, 'Paste it here and connect', `<div class="form-grid" style="margin-top:6px">
          <div class="field full"><label class="f">API token</label><input type="password" id="cf-token" autocomplete="off" placeholder="paste the token"></div>
          <div class="field full" ${K ? 'hidden' : ''}><label class="f">Email you will sign in with on your phone</label><input type="email" id="cf-email" value="${esc(st.email || (a.remote && a.remote.ts_user) || '')}" placeholder="you@gmail.com"></div>
          <div class="field full" id="cf-acctbox" ${pr && pr.error && /Account ID/.test(pr.error) ? '' : 'hidden'}><label class="f">Account ID (only if asked)</label><input type="text" id="cf-acct"></div></div>
          <button class="btn pri" id="cf-go">🔐 Connect my phone access</button>`)}
      <div class="small muted" style="margin-top:6px">What this creates in your Cloudflare account: a private tunnel to this laptop and a free address <b>leaddesk-phone.&lt;yours&gt;.workers.dev</b>${K ? ' that lets only your paired phones through' : ', and a login rule so only your email can open it'}. Uses Cloudflare's free plan.</div>`;
    bindCopy();
    $$('#cf-login input', box).forEach(i => i.onchange = () => { login = i.value; drawCf(st, null); });
    $('#cf-go', box).onclick = async () => {
      await api('/api/m/admin/cf/setup', { body: { token: $('#cf-token', box).value, email: $('#cf-email', box).value, account_id: $('#cf-acct', box).value, login } });
      $('#cf-token', box).value = '';
      poll();
    };
  };
  const bindCopy = () => $$('.pa-copy', box).forEach(c => c.onclick = () => { navigator.clipboard && navigator.clipboard.writeText(c.dataset.copy); toast('Copied'); });
  let pollT;
  const poll = async () => {
    clearTimeout(pollT);
    if (!document.body.contains(cfBox)) return;
    const x = await api('/api/m/admin/cf', { quiet: true });
    drawCf(x.status, x.progress);
    if (x.progress.running) pollT = setTimeout(poll, 1500);
    else if (x.progress.done) { r.mode = 'cloudflare'; r.via = 'workers'; }
  };
  drawCf(a.cf, a.cf_progress.running || a.cf_progress.error ? a.cf_progress : null);
  if (a.cf_progress.running) poll();
  $$('.pa-copy', box).forEach(c => c.onclick = () => { navigator.clipboard && navigator.clipboard.writeText(c.dataset.copy); toast('Copied'); });
  let mode = r.mode === 'cloudflare' && r.via === 'workers' ? '' : r.mode;
  const showMode = () => {
    $$('#pa-mode label', box).forEach(l => l.classList.toggle('on', $('input', l).value === mode));
    $('#pa-cf', box).style.display = mode === 'cloudflare' ? '' : 'none';
    $('#pa-ts', box).style.display = mode === 'tailscale' ? '' : 'none';
  };
  $$('#pa-mode input', box).forEach(i => i.onchange = () => { mode = i.value; showMode(); });
  showMode();
  $('#pa-save', box).onclick = async () => {
    if (!mode) { toast('Pick one of the options first', true); return; }
    const body = { mode };
    if (mode === 'cloudflare') Object.assign(body, { via: 'domain', public_url: $('#pa-url').value, cf_team: $('#pa-team').value, cf_aud: $('#pa-aud').value });
    if (mode === 'tailscale') Object.assign(body, { public_url: $('#pa-tsurl').value, ts_user: $('#pa-tsuser').value });
    await api('/api/m/admin/remote', { body });
    toast(mode === 'off' ? 'Remote access switched off' : 'Saved — remote access is on');
    await phoneTab(box);
    if (mode !== 'off') $('#pa-check', box).click();
  };
  $('#pa-check', box).onclick = async () => {
    $('#pa-checkres', box).innerHTML = '<div class="small muted">Opening your address from the internet, the way a stranger would…</div>';
    const c = await api('/api/m/admin/selfcheck', { body: {} });
    const allOk = c.checks.length && c.checks.every(x => x.ok !== false);
    $('#pa-checkres', box).innerHTML = `<div class="notice ${allOk ? 'ok' : 'warn'}">${c.checks.map(x => `<div class="pa-check"><span>${x.ok === true ? '✅' : x.ok === false ? '❌' : 'ℹ️'}</span><span>${esc(x.text)}</span></div>`).join('')}</div>`;
  };
  // pairing
  const showPair = async () => {
    const p = await api('/api/m/admin/pair', { body: {} });
    const before = new Set((await api('/api/m/admin')).devices.map(d => d.id));
    const code = p.code.slice(0, 4) + ' ' + p.code.slice(4);
    let left = p.expires_in;
    $('#pa-pair', box).innerHTML = `${p.qr ? `<div style="text-align:center"><div style="display:inline-block;border:1px solid var(--line);border-radius:12px;padding:8px;background:#fff">${p.qr}</div></div>
      <ol class="small" style="line-height:1.7;padding-left:18px"><li>Open your phone's camera and point it at the code.</li><li>Tap the link. If Cloudflare asks, enter your email and the code it sends you.</li><li>Tap <b>Connect</b>. Then install the app: Chrome menu → <b>Install app</b> (iPhone: Share → <b>Add to Home Screen</b>, then pair inside the app with the code below).</li></ol>` : ''}
      <div style="text-align:center"><div class="small muted">Or type this code in the app</div><div class="pa-code">${code}</div><div class="small muted" id="pa-left"></div></div>
      <div class="row" style="justify-content:center;margin-top:8px"><button class="btn sm" id="pa-pairstop">Cancel</button></div>`;
    const tick = setInterval(async () => {
      if (!document.body.contains($('#pa-left'))) { clearInterval(tick); return; }
      left -= 2;
      $('#pa-left').textContent = left > 0 ? `Code expires in ${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}` : 'Code expired';
      if (left % 4 === 0 || left <= 0) {
        const now = await api('/api/m/admin', { quiet: true });
        const added = now.devices.find(d => !before.has(d.id) && !d.revoked_at);
        if (added) { clearInterval(tick); toast(`✓ Paired: ${added.name}`); phoneTab(box); }
        else if (left <= 0 || !now.pairing) { clearInterval(tick); }
      }
    }, 2000);
    $('#pa-pairstop').onclick = async () => { clearInterval(tick); await api('/api/m/admin/pair/cancel', { body: {} }); phoneTab(box); };
  };
  if ($('#pa-pairgo', box)) $('#pa-pairgo', box).onclick = showPair;
  $('#pa-pairlocal', box).onclick = showPair;
  $$('[data-rev]', box).forEach(b => b.onclick = async () => { if (await confirmBox('Sign out this phone? It will need to be paired again.', 'Sign out', 'red')) { await api(`/api/m/admin/devices/${b.dataset.rev}/revoke`, { body: {} }); toast('Phone signed out'); phoneTab(box); } });
  $$('[data-ren]', box).forEach(b => b.onclick = async () => { const nm = prompt('Name for this phone', b.dataset.name); if (nm) { await api(`/api/m/admin/devices/${b.dataset.ren}`, { method: 'PATCH', body: { name: nm } }); phoneTab(box); } });
  if ($('#pa-revall', box)) $('#pa-revall', box).onclick = async () => { if (await confirmBox('Sign out <b>all</b> phones now?', 'Sign out all', 'red')) { await api('/api/m/admin/devices/revoke_all', { body: {} }); toast('All phones signed out'); phoneTab(box); } };
  // alerts & power
  $('#pa-nsave', box).onclick = async () => {
    await api('/api/m/admin/notify', { body: { quiet_on: $('#pa-quiet').checked, quiet_start: $('#pa-qs').value, quiet_end: $('#pa-qe').value, digest_on: $('#pa-dig').checked, digest_time: $('#pa-dt').value, ntfy_on: $('#pa-ntfy').checked } });
    toast('Saved'); phoneTab(box);
  };
  $('#pa-test', box).onclick = async () => { const t = await api('/api/m/admin/test_push', { body: {} }); $('#pa-testres').textContent = t.sent ? `Sent to ${t.sent} phone(s).` : 'No phone has alerts switched on yet (in the app: More → Alerts).'; };
  $('#pa-psave', box).onclick = async () => { await api('/api/m/admin/power', { body: { keep_awake: $('#pa-awake').value, autostart: $('#pa-auto').checked } }); toast('Saved'); };
}
