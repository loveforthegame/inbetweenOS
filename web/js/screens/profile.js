// Profile, which absorbs the knowledge base. Identity band, uploaded CV, chunk
// library with a live count, search by meaning, add a chunk, drop zone.
import { api } from '../api.js';
import { buildSwatches, paintAvatars, setAvatar } from '../components/avatar.js';
import { emptyHTML, errorHTML, esc, loadingHTML, toast } from '../components/ui.js';
import { refreshIdentity } from '../app.js';

let profile = null;
let searchTimer = null;
let query = '';

function field(label, key, value, hint, placeholder) {
  return `<div class="field">
    <label>${esc(label)}<span class="saved" data-saved="${key}">saved</span></label>
    <input value="${esc(value || '')}" data-field="${key}" aria-label="${esc(label)}"
      ${placeholder ? `placeholder="${esc(placeholder)}"` : ''}>
    ${hint ? `<small>${esc(hint)}</small>` : ''}
  </div>`;
}

function cvCardHTML(r) {
  if (!r) {
    return `<div class="cv-card">
      <div class="doc">?</div>
      <div class="t"><b>No CV uploaded</b>
        <small>Upload one and generated CVs mirror its layout instead of a house style.</small></div>
      <button class="btn btn-hero" id="pick-cv">Upload</button>
    </div>`;
  }
  const layout = r.columns === 2 ? 'two columns' : 'one column';
  return `<div class="cv-card">
    <div class="doc">${esc((r.filename.split('.').pop() || 'doc').toUpperCase().slice(0, 4))}</div>
    <div class="t"><b>${esc(r.filename)}</b>
      <small>${r.chunks_from_file} of your chunks came from this file · ${esc(layout)}, ${esc(r.font_kind)}, dates as ${esc(r.date_format)} · generated CVs mirror it.</small></div>
    <button class="btn btn-ghost" id="pick-cv">Replace</button>
  </div>`;
}

function screen(p) {
  return `<h2 class="page-h">Profile</h2>
    <p class="page-sub">Who the resumes are for, and the only place they can draw facts from. No chunk here, no claim there.</p>

    <div class="prof-id">
      <div>
        <div class="av-stage" id="av-stage"></div>
        <div class="av-opts row5">
          <div class="opt"><small>Skin</small><div class="sw-row" data-part="skin"></div></div>
          <div class="opt"><small>Hair</small><div class="sw-row" data-part="hair"></div></div>
          <div class="opt"><small>Glasses</small><div class="sw-row" data-part="glasses"></div></div>
          <div class="opt"><small>Shirt</small><div class="sw-row" data-part="shirt"></div></div>
          <div class="opt"><small>Mood</small><div class="sw-row" data-part="mouth"></div></div>
        </div>
      </div>
      <div class="fields">
        ${field('Name', 'name', p.name)}
        ${field('Experience band', 'experience_band', p.experience_band, 'drives the seniority filter')}
        ${field('Email', 'email', p.email, 'goes on the resume header, nowhere else')}
        ${field('Role families', 'role_families', (p.role_families || []).join(' · '))}
        ${field('College', 'college', p.college, 'used to find alumni at target companies')}
        ${field('Worked in', 'domains', p.domains_text,
          (p.domains_read || []).length && !p.domains_text
            ? `read from your CV: ${(p.domains_read || []).join(' · ')}. Type to change it.`
            : 'the kinds of company you have worked in',
          (p.domains_read || []).join(' · '))}
        ${field('Rather not', 'domains_avoid', p.domains_avoid_text,
          'kinds of company you would rather skip. It lowers the score, it never hides a job.')}
        <div class="field" style="align-self:end"><small style="opacity:.55">Changes save as you type. Nothing here is sent anywhere.</small></div>
      </div>
    </div>

    ${cvCardHTML(p.resume)}
    <input type="file" id="cv-file" accept=".pdf,.docx,.txt,.md" style="display:none">
    <div id="parse-review"></div>

    <div class="lib-head">
      <span class="sec-h">Your chunks</span>
      <span class="count" id="chunk-count">${p.chunk_count}</span>
      <span class="grow"></span>
      <div class="kb-search" style="max-width:340px">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4-4"/></svg>
        <input type="text" id="chunk-search" value="${esc(query)}"
          placeholder="Search by meaning. Try: backend engineer building APIs" aria-label="Search chunks by meaning">
      </div>
      <button class="btn btn-hero" id="add-chunk">Add a chunk</button>
    </div>
    <p class="lib-sub" id="lib-sub">each one is a fact you verified, and the only thing a resume may claim</p>

    <div class="addbox" id="addbox">
      <input type="text" id="add-input" placeholder="Paste text, a link, a GitHub repo, or a case study" aria-label="New chunk">
      <button class="btn" id="add-save">Add</button>
      <button class="btn btn-ghost" id="add-cancel">Cancel</button>
      <small>Whatever you paste becomes a chunk you can review and remove. Links and repos are read, never posted to.</small>
    </div>

    <div id="chunk-list"></div>
    <div class="drop" id="drop-zone"><b>Drop a resume or project doc</b> · pdf, docx, txt, md: parsed into chunks you review before anything is saved</div>`;
}

function chunkRow(c, searching) {
  return `<div class="chunk">
    <span class="type">${esc(c.kind)}</span>
    <div class="t"><b>${esc(c.title)}</b>${c.body ? `<p>${esc(c.body)}</p>` : ''}${c.tech ? `<div class="tech">${esc(c.tech)}</div>` : ''}</div>
    ${searching && c.similarity !== undefined ? `<span class="sim">${c.similarity.toFixed(2)}</span>` : ''}
    <button class="del" data-del="${c.id}">Delete</button>
  </div>`;
}

async function loadChunks() {
  const list = document.getElementById('chunk-list');
  const sub = document.getElementById('lib-sub');
  const countEl = document.getElementById('chunk-count');
  if (!list) return;
  list.innerHTML = loadingHTML(query ? 'Searching by meaning' : 'Reading your chunks');
  let r;
  try {
    r = await api.get('/api/profile/chunks?q=' + encodeURIComponent(query));
  } catch (err) {
    list.innerHTML = errorHTML(err.message);
    return;
  }
  // The count badge is COMPUTED from the same payload the rows come from, so the
  // number and the rows can never disagree.
  countEl.textContent = r.total;

  if (r.searching && !r.available) {
    list.innerHTML = `<p class="lib-empty">${esc(r.note)}</p>`;
    sub.textContent = 'search by meaning is unavailable, and nothing is guessed in its place';
    return;
  }
  if (!r.chunks.length) {
    list.innerHTML = r.searching
      ? `<p class="lib-empty">Nothing matches that yet. Clear the search to see all ${r.total} chunks.</p>`
      : emptyHTML('Nothing in your knowledge base yet.',
          'Upload your CV above, or add a chunk. Until there is something here, a generated CV has nothing it may claim.',
          'Add a chunk', 'empty-add');
    const b = document.getElementById('empty-add');
    if (b) b.onclick = openAdd;
  } else {
    list.innerHTML = r.chunks.map((c) => chunkRow(c, r.searching)).join('');
  }
  sub.textContent = r.searching
    ? `${r.matched} of ${r.total} match by meaning, not by keyword`
    : 'each one is a fact you verified, and the only thing a resume may claim';

  list.querySelectorAll('[data-del]').forEach((b) => (b.onclick = async () => {
    await api.del('/api/profile/chunks/' + b.dataset.del);
    await loadChunks();
  }));
}

function openAdd() {
  const box = document.getElementById('addbox');
  box.classList.add('open');
  document.getElementById('add-input').focus();
}

async function uploadCV(file) {
  const review = document.getElementById('parse-review');
  review.innerHTML = loadingHTML(`Reading ${file.name} on this machine`);
  let r;
  try {
    r = await api.upload('/api/profile/resume', file);
  } catch (err) {
    review.innerHTML = errorHTML(err.message);
    return;
  }
  const rows = r.proposed.map((c, i) => `<div class="parse-row" data-row="${i}">
      <span class="type">${esc(c.kind)}</span>
      <div class="t"><b>${esc(c.title)}</b><span>${esc(c.body)}</span></div>
      <button data-drop="${i}">remove</button>
    </div>`).join('');
  const dropped = r.dropped.length
    ? `<p class="ob-note">${r.dropped.length} line(s) were thrown away before you saw them, because they carried a number your document does not: ${esc(r.dropped.map((d) => d.reason).join('; '))}</p>`
    : '';
  review.innerHTML = `<div class="card" style="margin:0 0 26px">
    <span class="sec-h sm">What it found in ${esc(file.name)}</span>
    ${r.note ? `<p class="ob-note">${esc(r.note)}</p>` : ''}
    ${r.proposed.length ? `<p style="font-size:10.5px;color:var(--teal);margin:8px 0 4px;font-weight:700">parsed ${r.proposed.length} chunks · only facts found in the document, nothing invented</p>` : ''}
    <div id="parse-rows">${rows}</div>
    ${r.capped ? `<p class="ob-note">An upload keeps the ${r.max_chunks} strongest facts. ${r.capped} more were left out. Add any of them by hand.</p>` : ''}
    ${dropped}
    <div style="display:flex;gap:8px;margin-top:14px">
      <button class="btn btn-hero" id="save-chunks" ${r.proposed.length ? '' : 'disabled style="opacity:.4"'}>Save these chunks</button>
      <button class="btn btn-ghost" id="cancel-parse">Keep the layout only</button>
    </div>
    <p class="why" style="margin-top:8px">Nothing is in your knowledge base until you press save. The layout is already learned either way.</p>
  </div>`;

  const keep = [...r.proposed];
  review.querySelectorAll('[data-drop]').forEach((b) => (b.onclick = () => {
    keep[Number(b.dataset.drop)] = null;
    b.closest('.parse-row').remove();
    const left = keep.filter(Boolean).length;
    const save = document.getElementById('save-chunks');
    save.disabled = left === 0;
    save.style.opacity = left === 0 ? '.4' : '1';
  }));
  document.getElementById('cancel-parse').onclick = async () => { await renderProfile(); };
  document.getElementById('save-chunks').onclick = async () => {
    await api.post(`/api/profile/resume/${r.template.id}/confirm`, { chunks: keep.filter(Boolean) });
    toast('Saved. Those are the only facts a CV may claim.');
    await renderProfile();
  };
}

export async function renderProfile() {
  // `query` outlives a render, so the box has to be rendered WITH it. Leaving the
  // input blank while the module still held a term made the list look filtered for no
  // visible reason.
  clearTimeout(searchTimer);
  const host = document.getElementById('scr-profile');
  host.innerHTML = loadingHTML('Reading your profile');
  try {
    profile = await api.get('/api/profile');
  } catch (err) {
    host.innerHTML = errorHTML(err.message, 'prof-retry');
    const b = document.getElementById('prof-retry');
    if (b) b.onclick = renderProfile;
    return;
  }
  setAvatar(profile.avatar);
  host.innerHTML = screen(profile);
  buildSwatches(host, async (avatar) => {
    await api.patch('/api/profile', { avatar });
    await refreshIdentity();
  });
  paintAvatars(host);
  await loadChunks();

  // Auto-save with a visible marker. No Save button, and none is invented.
  host.querySelectorAll('[data-field]').forEach((inp) => {
    let t = null;
    inp.addEventListener('input', () => {
      clearTimeout(t);
      t = setTimeout(async () => {
        const key = inp.dataset.field;
        const asList = ['role_families', 'domains', 'domains_avoid'].includes(key);
        const value = asList
          ? inp.value.split(/[·,]/).map((s) => s.trim()).filter(Boolean)
          : inp.value;
        try {
          await api.patch('/api/profile', { [key]: value });
          const mark = host.querySelector(`[data-saved="${key}"]`);
          if (mark) { mark.classList.add('on'); setTimeout(() => mark.classList.remove('on'), 1600); }
          await refreshIdentity();
        } catch (err) { toast(err.message); }
      }, 450);
    });
  });

  document.getElementById('add-chunk').onclick = openAdd;
  document.getElementById('add-cancel').onclick = () => document.getElementById('addbox').classList.remove('open');
  document.getElementById('add-save').onclick = async () => {
    const input = document.getElementById('add-input');
    const text = input.value.trim();
    if (!text) { toast('Paste something first.'); return; }
    try {
      await api.post('/api/profile/chunks', { text });
      input.value = '';
      document.getElementById('addbox').classList.remove('open');
      await loadChunks();
    } catch (err) { toast(err.message); }
  };
  document.getElementById('add-input').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') document.getElementById('add-save').click();
  });

  const search = document.getElementById('chunk-search');
  search.addEventListener('input', (e) => {
    query = e.target.value.trim();
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadChunks, 250);
  });

  const file = document.getElementById('cv-file');
  document.getElementById('pick-cv').onclick = () => file.click();
  file.onchange = () => { if (file.files[0]) uploadCV(file.files[0]); };

  const drop = document.getElementById('drop-zone');
  ['dragenter', 'dragover'].forEach((ev) => drop.addEventListener(ev, (e) => {
    e.preventDefault(); drop.style.borderStyle = 'solid'; drop.style.opacity = '1';
  }));
  ['dragleave', 'drop'].forEach((ev) => drop.addEventListener(ev, (e) => {
    e.preventDefault(); drop.style.borderStyle = 'dashed'; drop.style.opacity = '.7';
  }));
  drop.addEventListener('drop', (e) => {
    const f = e.dataTransfer.files[0];
    if (f) uploadCV(f);
  });
}
