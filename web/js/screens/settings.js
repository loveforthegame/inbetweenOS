// Settings: sources, when it runs, the brain, your companies, and your data.
// Everything set in onboarding is editable here, and nothing exists in one place and
// not the other.
import { api } from '../api.js';
import { LOGOS } from '../assets/logos.js';
import { errorHTML, esc, loadingHTML, switchHTML, toast, wireSwitches } from '../components/ui.js';
import { brainPanelHTML, gmailPanelHTML, wireBrainPanel, wireGmailPanel } from './onboarding.js';

let data = null;

const logoImg = (k) => (k && LOGOS[k] ? `<img class="lg" src="${LOGOS[k]}" alt="">` : '');

function sourceRow(s) {
  const detail = s.status === 'failed'
    ? `last run failed: ${s.error || 'it did not answer'}`
    : s.status === 'partial' ? `kept ${s.found} of ${s.fetched}, ${s.error || 'one board did not answer'}`
    : s.status === 'never' ? 'not run yet'
    : `last run kept ${s.found} of ${s.fetched}`;
  return `<div class="srow">
    <div class="icons">${s.logos.map(logoImg).join('')}</div>
    <div class="t"><b>${esc(s.name)}</b><small>${esc(s.sub)} · ${esc(detail)}</small></div>
    ${switchHTML(s.enabled, s.name).replace('<button', `<button data-source="${s.key}"`)}
  </div>`;
}

function bytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

function screen(d) {
  const sch = d.schedule;
  const b = d.brain;
  return `<h2 class="page-h">Settings</h2>
    <p class="page-sub">Sources, filters, and the brain. Filters run at ingestion. The wrong jobs never even get stored.</p>

    <div class="sec"><span class="sec-h">Sources</span><span>${esc(d.companies.note)}</span></div>
    ${d.sources.map(sourceRow).join('')}

    <div class="sec" style="margin-top:36px"><span class="sec-h">Your inbox</span></div>
    <div id="gmail-panel">${gmailPanelHTML(d.gmail, null, false)}</div>

    <div class="sec" style="margin-top:36px"><span class="sec-h">Your companies</span></div>
    <div class="srow">
      <div class="t"><b>Add a company by name</b><small>its public board is discovered, or you are told plainly that it has none</small></div>
      <div style="display:flex;gap:8px">
        <input id="company-name" placeholder="Zerodha" aria-label="Company name"
          style="border:1.5px dashed var(--ink);border-radius:var(--r-row);padding:6px 10px;font-size:11.5px;background:var(--card)">
        <button class="btn" id="add-company">Add</button>
      </div>
    </div>
    <div id="company-result"></div>
    <details class="drawer" style="margin-top:14px"><summary><span class="caretmark">›</span> See all ${d.companies.total} companies</summary>
      <div class="drawer-body" id="company-list">${loadingHTML('Reading your list')}</div>
    </details>

    <div class="sec" style="margin-top:36px"><span class="sec-h">When it runs</span></div>
    <div class="srow">
      <div class="t"><b>Hunt now</b><small>runs the whole scan on demand, whenever you ask</small></div>
      <button class="btn" id="hunt-now-settings">Hunt now</button>
    </div>
    <div class="srow">
      <div class="t"><b>Daily hunt</b><small>${sch.daily_enabled
        ? `armed for ${String(sch.hour).padStart(2, '0')}:${String(sch.minute).padStart(2, '0')}${sch.next_run ? ` · next ${esc(new Date(sch.next_run).toLocaleString())}` : ''}`
        : 'off, so nothing runs until you ask'}</small></div>
      ${switchHTML(sch.daily_enabled, 'Daily hunt', 'set-daily')}
    </div>

    <div class="sec" style="margin-top:36px"><span class="sec-h">The brain</span></div>
    <div id="brain-panel">${brainPanelHTML(b, null, false)}</div>
    <div class="srow">
      <div class="t"><b>Models</b><small>everything carrying your name runs on ${esc(b.artifact_model)}, the rest on ${esc(b.base_model)}</small></div>
      <span class="tag plain">hard rule 8</span>
    </div>
    <div class="srow">
      <div class="t"><b>Quality flags</b><small>agency reposts, ghost jobs, dead links: flagged with reasons, never hidden</small></div>
      <span class="tag plain">always on</span>
    </div>

    <div class="sec" style="margin-top:36px"><span class="sec-h">Your data</span></div>
    <div class="srow">
      <div class="t"><b>Everything lives in one folder</b><small>${esc(d.storage.home)} · ${bytes(d.storage.db_bytes)} database, ${d.storage.file_count} files. ${esc(d.storage.note)}</small></div>
      <a class="btn btn-ghost" href="/api/settings/export" download>Export</a>
    </div>
    <div class="srow">
      <div class="t"><b>Delete</b><small>${d.storage.jobs} jobs · ${d.storage.chunks} chunks · ${d.storage.applications} applications. Gone from your machine, with nowhere else it was kept.</small></div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <button class="btn btn-ghost" data-purge="filtered">Filtered jobs</button>
        <button class="btn btn-ghost" data-purge="jobs">All jobs</button>
        <button class="btn btn-pink" data-purge="everything">Everything</button>
      </div>
    </div>
    <div id="purge-box"></div>`;
}

async function confirmPurge(scope) {
  const box = document.getElementById('purge-box');
  const what = { filtered: 'every filtered job and its reason', jobs: 'every job, score and hunt record', everything: 'everything, including your profile, chunks and tracker' }[scope];
  box.innerHTML = `<div class="nudge" role="status">
    <p><b>Delete ${esc(what)}?</b> This cannot be undone, and there is no copy anywhere else.</p>
    <span class="acts"><button data-act="yes">Delete it</button><button data-act="no">Not now</button></span>
  </div>`;
  box.querySelector('[data-act="no"]').onclick = () => { box.innerHTML = ''; };
  box.querySelector('[data-act="yes"]').onclick = async () => {
    const r = await api.post('/api/settings/purge?scope=' + scope);
    box.innerHTML = '';
    toast(Object.entries(r.removed).map(([k, v]) => `${v} ${k}`).join(' · ') || 'Nothing was there to remove.');
    if (r.first_run) { location.reload(); return; }
    await renderSettings();
  };
}

export async function renderSettings() {
  const host = document.getElementById('scr-settings');
  host.innerHTML = loadingHTML('Reading your settings');
  try {
    data = await api.get('/api/settings');
  } catch (err) {
    host.innerHTML = errorHTML(err.message, 'set-retry');
    const b = document.getElementById('set-retry');
    if (b) b.onclick = renderSettings;
    return;
  }
  host.innerHTML = screen(data);
  // No call is spent opening this screen. The panel prints the last check and its button
  // is the only thing that asks Claude anything.
  wireBrainPanel(data.brain, false);
  // Opening this screen spends no sign in either. The panel prints the last check and the
  // button is the only thing that touches the inbox.
  wireGmailPanel(data.gmail, false);

  wireSwitches(host, async (el, on) => {
    try {
      if (el.id === 'set-daily') {
        await api.patch('/api/settings/daily', { enabled: on });
        await renderSettings();
      } else if (el.dataset.source) {
        await api.patch('/api/settings/sources', { source: el.dataset.source, enabled: on });
        await renderSettings();
      }
    } catch (err) {
      el.classList.toggle('on', !on);
      el.setAttribute('aria-checked', String(!on));
      toast(err.message);
    }
  });

  document.getElementById('hunt-now-settings').onclick = async () => {
    const btn = document.getElementById('hunt-now-settings');
    btn.disabled = true; btn.textContent = 'Hunting…';
    try {
      const r = await api.post('/api/hunt');
      toast(`${r.fetched} seen · ${r.kept} kept · ${r.filtered} filtered with reasons`);
      await renderSettings();
    } catch (err) { toast(err.message); btn.disabled = false; btn.textContent = 'Hunt now'; }
  };

  document.getElementById('add-company').onclick = async () => {
    const input = document.getElementById('company-name');
    const name = input.value.trim();
    if (!name) { toast('Type a company name.'); return; }
    const out = document.getElementById('company-result');
    out.innerHTML = loadingHTML(`Looking for ${name}'s public board`);
    try {
      const r = await api.post('/api/settings/companies', { name });
      input.value = '';
      // The counts at the top of this screen came from a payload fetched before the
      // company existed, so they have to be re-read rather than left stale.
      await renderSettings();
      const again = document.getElementById('company-result');
      if (again) again.innerHTML = `<p class="ob-note">${esc(r.name)}: ${esc(r.note)}</p>`;
    } catch (err) { out.innerHTML = errorHTML(err.message); }
  };

  host.querySelectorAll('[data-purge]').forEach((b) => (b.onclick = () => confirmPurge(b.dataset.purge)));

  const drawer = host.querySelector('details.drawer');
  // Not { once: true }: the list changes when a company is added or removed, and a
  // listener that fires once left a stale list behind with no way to refresh it.
  drawer.addEventListener('toggle', async () => {
    if (!drawer.open) return;
    const list = document.getElementById('company-list');
    try {
      const { companies } = await api.get('/api/settings/companies');
      list.innerHTML = companies.map((c) => `<div class="rail-row">
        <b>${esc(c.name)}</b>
        <span>${c.has_board ? `${esc(c.ats_kind)} board · ${c.jobs} jobs seen` : 'no public board found'}${c.is_startup ? ' · startup' : ''}</span>
        <button data-del-co="${c.id}">remove</button>
      </div>`).join('');
      list.querySelectorAll('[data-del-co]').forEach((b) => (b.onclick = async () => {
        try {
          await api.del('/api/settings/companies/' + b.dataset.delCo);
        } catch (err) { toast(err.message); return; }
        b.closest('.rail-row').remove();
        await renderSettings();
      }));
    } catch (err) {
      list.innerHTML = errorHTML(err.message, 'co-retry');
      const retry = document.getElementById('co-retry');
      if (retry) retry.onclick = () => drawer.dispatchEvent(new Event('toggle'));
    }
  });
}
