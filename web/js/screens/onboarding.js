// Onboarding, five steps, every one wired to the same services the app uses.
// A fresh install walks from nothing to a populated Today with no dead ends and no
// invented history.
import { api } from '../api.js';
import { LOGOS } from '../assets/logos.js';
import { buildSwatches, paintAvatars } from '../components/avatar.js';
import { clock, stageHTML, startHuntLive } from '../components/hunt_live.js';
import { inkHeading, mountInk, unmountAllInk } from '../components/ink.js';
import { rm } from '../components/motion.js';
import { copyText, errorHTML, esc, loadingHTML, switchHTML, toast, wireSwitches } from '../components/ui.js';
import { finishOnboarding, refreshBrainStrip, refreshIdentity } from '../app.js';

const OB = () => document.getElementById('ob-stage');
const CHK = '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>';

let reelTimer = null;
let draft = { chips: [], sentence: '' };

function nav(hasBack, nextLabel, disabled) {
  return `<div class="ob-nav">
    ${hasBack ? `<button class="btn btn-ghost" id="ob-back">Back</button>` : ''}
    <span class="spacer"></span>
    <button class="btn btn-hero" id="ob-next" ${disabled ? 'disabled style="opacity:.4"' : ''}>${esc(nextLabel)}</button>
  </div>`;
}

// Every step begins with a fetch. Without this, one failed call left the step button
// dead, with no message and no way back.
async function step(fn, retry) {
  try {
    await fn();
  } catch (err) {
    OB().classList.remove('wide');
    OB().innerHTML = `<div class="ob-frame">${errorHTML(err.message, 'ob-retry')}
      <div class="ob-nav"><span class="spacer"></span>
        <button class="btn btn-ghost" id="ob-restart">Back to the start</button></div></div>`;
    const r = document.getElementById('ob-retry');
    if (r) r.onclick = () => step(retry || fn, retry || fn);
    document.getElementById('ob-restart').onclick = obWelcome;
  }
}

function wireNav(backFn, nextFn) {
  const back = document.getElementById('ob-back');
  if (back && backFn) back.onclick = backFn;
  const next = document.getElementById('ob-next');
  if (next && nextFn) next.onclick = nextFn;
}

// --------------------------------------------------------------------------- welcome

function reelHTML() {
  return `<div class="heroframe"><span class="tape tl"></span><span class="tape tr"></span>
  <div class="appwin" id="appwin" aria-label="What inbetween_ does, in three beats">
    <div class="bar"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span class="url">inbetween_: the morning hunt, live</span></div>
    <div class="stage">
    <div class="reel-scenes" id="reel-scenes">
    <div class="scene" data-s="0">
      <div class="r-line">"product roles in Bangalore, 25L+,<br>no service companies"</div>
      <div class="r-chips">
        <span class="chip">role: <b>product</b></span><span class="chip">where: <b>Bangalore</b></span>
        <span class="chip">pay: <b>₹25L+</b></span><span class="chip">exclude: <b>service cos</b></span>
      </div>
      <div class="r-verdict">you speak, it compiles - nothing runs unseen</div>
    </div>
    <div class="scene" data-s="1">
      <div class="r-scan"><img src="${LOGOS.naukri}" alt="">Naukri · Indeed · Glassdoor<em>live</em></div>
      <div class="r-scan"><img src="${LOGOS.greenhouse}" alt="">public company boards<em>live</em></div>
      <div class="r-scan"><img src="${LOGOS.gmail}" alt="">your Gmail alerts<em>optional</em></div>
      <div class="r-verdict">every board, every hunt, filtered with reasons</div>
    </div>
    <div class="scene" data-s="2">
      <div class="r-hit">
        <div class="co"><img src="${LOGOS.razorpay}" alt=""></div>
        <div><b>PM - Payments</b><small>resume + referral paths + coaching, ready</small></div>
        <div class="n">87</div>
      </div>
      <div class="r-verdict">it prepares everything · you press every send</div>
    </div>
    </div>
    <video class="promo-vid" id="promo-vid" muted loop playsinline preload="auto" src="/static/promo/inbetween-promo.mp4"></video>
    <span class="cap" id="reel-cap">the pitch, in 12 seconds</span>
    <div class="step-dots"><i class="on"></i><i></i><i></i></div>
    </div>
  </div></div>`;
}

function startReel() {
  clearInterval(reelTimer);
  const scenes = [...document.querySelectorAll('.reel-scenes .scene')];
  const dots = [...document.querySelectorAll('.appwin .step-dots i')];
  if (!scenes.length) return;
  let k = 0;
  const show = () => {
    scenes.forEach((s, i) => s.classList.toggle('act', i === k));
    dots.forEach((d, i) => d.classList.toggle('on', i === k));
  };
  show();
  if (!rm) reelTimer = setInterval(() => { k = (k + 1) % scenes.length; show(); }, 4000);
  const pv = document.getElementById('promo-vid');
  if (!pv) return;
  if (rm) { pv.remove(); return; }
  // The takeover only happens when the file can actually play. A missing promo is not
  // an error state, it is simply the coded reel continuing.
  pv.addEventListener('canplaythrough', () => {
    document.getElementById('appwin').classList.add('live');
    pv.play();
    clearInterval(reelTimer);
    const cap = document.getElementById('reel-cap'); if (cap) cap.style.display = 'none';
    const box = document.querySelector('.appwin .step-dots'); if (box) box.style.display = 'none';
  }, { once: true });
  pv.addEventListener('error', () => pv.remove(), { once: true });
}

export function obWelcome() {
  OB().classList.add('wide');
  OB().innerHTML = `<div class="welcome-grid">
    <div class="ob-copy ob-frame">
      <div class="js-av" data-size="64" data-blink="1" style="width:64px;height:64px;border-radius:50%;overflow:hidden;margin-bottom:20px;border:2px solid var(--ink)"></div>
      <h2>Your job hunt, run like an operating system.</h2>
      <p>It hunts when you ask, explains every score, and preps every application. You press every send.</p>
      <div class="ob-trust">
        <div>${CHK} Your job search lives on your laptop. Only the words we write for you go to Claude.</div>
        <div>${CHK} never sends anything for you</div>
        <div>${CHK} never hides a job without a reason you can read</div>
      </div>
      ${nav(null, 'Set up · about 6 minutes')}
    </div>
    ${reelHTML()}
  </div>`;
  paintAvatars(OB());
  startReel();
  wireNav(null, () => step(obProfile));
}

// The band drives the seniority filter, so it is chosen, not typed. A typed "3 years"
// parsed as nothing and switched that filter off without saying so.
const BANDS = ['0-2 years · junior', '2-5 years · mid', '5-9 years · senior', '8-14 years · staff', '10+ years · director'];
// Must stay in step with TARGET_FAMILIES in app/ingestion/role_family.py. A family you
// can classify but cannot pick is a family nobody can hunt for, and a test asserts these
// two lists agree.
const FAMILIES = ['product', 'software', 'ai-ml', 'data', 'devops', 'design', 'content'];

// --------------------------------------------------------------------------- 1 profile

async function obProfile() {
  clearInterval(reelTimer);
  OB().classList.remove('wide');
  const p = await api.get('/api/profile');
  OB().innerHTML = `<div class="ob-frame"><div class="ob-step">1 of 5 · Profile</div>
    ${inkHeading('Who are the resumes for?')}
    <p>Name and email go on the resume header. College powers the alumni way in. Your band and role families set the seniority filter, so nothing wildly senior or junior reaches the queue. The avatar fronts your morning brief.</p>
    <div class="ob-av">
      <div class="av-stage" id="av-stage" style="width:84px;height:84px"></div>
      <div class="av-opts" style="width:auto;flex:1">
        <div class="opt"><small>Skin</small><div class="sw-row" data-part="skin"></div></div>
        <div class="opt"><small>Hair</small><div class="sw-row" data-part="hair"></div></div>
        <div class="opt"><small>Glasses</small><div class="sw-row" data-part="glasses"></div></div>
        <div class="opt"><small>Shirt</small><div class="sw-row" data-part="shirt"></div></div>
      </div>
    </div>
    <div style="margin-top:22px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 26px">
      <div class="field"><label>Name</label><input id="f-name" value="${esc(p.name)}" placeholder="Your name"></div>
      <div class="field"><label>Experience band</label>
        <select id="f-band">${BANDS.map((b) => `<option value="${esc(b)}"${p.experience_band === b ? ' selected' : ''}>${esc(b)}</option>`).join('')}</select>
        <small>drives the seniority filter</small></div>
      <div class="field"><label>Email</label><input id="f-email" value="${esc(p.email)}" placeholder="you@example.com"><small>goes on the resume header, nowhere else</small></div>
      <div class="field"><label>Role families</label>
        <div class="pickrow" id="f-fams">${FAMILIES.map((f) => `<button type="button" class="pick${(p.role_families || []).includes(f) ? ' on' : ''}" data-fam="${esc(f)}">${esc(f)}</button>`).join('')}</div>
        <small>pick one or more</small></div>
      <div class="field"><label>College</label><input id="f-college" value="${esc(p.college)}" placeholder="where you studied"><small>used to find alumni at target companies</small></div>
    </div>
    <p class="ob-note" id="prof-err"></p>
    ${nav(true, 'Next, your connections')}</div>`;
  buildSwatches(OB());
  paintAvatars(OB());
  mountInk('ob-ink-canvas');
  OB().querySelectorAll('#f-fams .pick').forEach((b) => {
    b.onclick = () => b.classList.toggle('on');
  });
  wireNav(() => step(obWelcome), async () => {
    const name = document.getElementById('f-name').value.trim();
    const email = document.getElementById('f-email').value.trim();
    if (!name) { document.getElementById('prof-err').textContent = 'A name goes on the resume header, so it is the one thing needed here.'; return; }
    const { getAvatar } = await import('../components/avatar.js');
    await api.patch('/api/profile', {
      name,
      email,
      college: document.getElementById('f-college').value.trim(),
      experience_band: document.getElementById('f-band').value,
      role_families: [...document.querySelectorAll('#f-fams .pick.on')].map((b) => b.dataset.fam),
      avatar: getAvatar(),
    });
    await refreshIdentity();
    await step(obConnections);
  });
}

// A count is not a list. Showing "3 chunks saved" and nothing else meant you could not
// see, check or remove what the app had just stored.
function savedChunksHTML(chunks) {
  if (!chunks || !chunks.length) return '';
  return chunks.map((c) => `<div class="parse-row" data-saved="${c.id}">
    <span class="type">${esc(c.kind)}</span>
    <div class="t"><b>${esc(c.title)}</b>${c.body ? `<span>${esc(c.body)}</span>` : ''}</div>
    <button data-forget="${c.id}">remove</button></div>`).join('');
}

// --------------------------------------------------------------------------- 3 kb
//
// Third, not second. Reading a CV is a Claude call, and this step used to run before the
// screen that introduces Claude, so a first run with no brain uploaded a CV, got an
// apology, and only then learned a brain existed.

async function obKB() {
  unmountAllInk();
  const p = await api.get('/api/profile');
  const saved = p.chunk_count ? await api.get('/api/profile/chunks') : { chunks: [] };
  OB().innerHTML = `<div class="ob-frame"><div class="ob-step">3 of 5 · Knowledge base</div>
    ${inkHeading('Drop your CV. Review what it found.')}
    <p>It parses your documents into fact-chunks. You edit or remove each one before anything is saved. Resumes can only ever use what survives your review. This file also becomes the template your generated CVs mirror, so they come out looking like yours.</p>
    <div id="parse-zone">
      <div class="drop" id="ob-drop" style="margin:0 0 8px;cursor:pointer"><b>Drop your CV here, or click to pick one</b> · pdf, docx, txt, md</div>
      <input type="file" id="ob-file" accept=".pdf,.docx,.txt,.md" style="display:none">
    </div>
    <div class="addbox open" style="margin-top:18px">
      <input type="text" id="ob-chunk" placeholder="Paste text, a link, a GitHub repo, or a case study" aria-label="Add a chunk">
      <button class="btn" id="ob-add">Add a chunk</button>
      <small>Anything you add here is a chunk too. There is no other vocabulary to learn.</small>
    </div>
    <p class="ob-note" id="kb-count">${p.chunk_count} chunk${p.chunk_count === 1 ? '' : 's'} saved so far.</p>
    <div id="kb-saved">${savedChunksHTML(saved.chunks)}</div>
    ${nav(true, p.chunk_count ? 'Next, your goal' : 'Skip for now, add later')}</div>`;
  mountInk('ob-ink-canvas');

  const file = document.getElementById('ob-file');
  const drop = document.getElementById('ob-drop');
  drop.onclick = () => file.click();
  file.onchange = () => { if (file.files[0]) obParse(file.files[0]); };
  ['dragenter', 'dragover'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.style.borderStyle = 'solid'; }));
  drop.addEventListener('dragleave', () => { drop.style.borderStyle = 'dashed'; });
  drop.addEventListener('drop', (e) => {
    e.preventDefault(); drop.style.borderStyle = 'dashed';
    if (e.dataTransfer.files[0]) obParse(e.dataTransfer.files[0]);
  });

  OB().querySelectorAll('[data-forget]').forEach((b) => {
    b.onclick = async () => {
      await api.del(`/api/profile/chunks/${b.dataset.forget}`);
      await step(obKB);
    };
  });

  document.getElementById('ob-add').onclick = async () => {
    const input = document.getElementById('ob-chunk');
    const text = input.value.trim();
    if (!text) { toast('Paste something first.'); return; }
    try {
      await api.post('/api/profile/chunks', { text });
      input.value = '';
      obKB();
    } catch (err) { toast(err.message); }
  };
  wireNav(() => step(obConnections), () => step(obGoal));
}

async function obParse(f) {
  const zone = document.getElementById('parse-zone');
  zone.innerHTML = loadingHTML(`Reading ${f.name} on this machine`);
  let r;
  try {
    r = await api.upload('/api/profile/resume', f);
  } catch (err) {
    zone.innerHTML = errorHTML(err.message);
    return;
  }
  const keep = [...r.proposed];
  zone.innerHTML = `
    ${r.note ? `<p class="ob-note">${esc(r.note)}</p>` : ''}
    ${r.proposed.length ? `<p style="font-size:10.5px;color:var(--teal);margin-bottom:4px;display:flex;gap:6px;align-items:center;font-weight:700">${CHK} parsed ${r.proposed.length} chunks · only facts found in the document, nothing invented</p>` : ''}
    ${r.proposed.map((c, i) => `<div class="parse-row" data-row="${i}">
      <span class="type">${esc(c.kind)}</span>
      <div class="t"><b>${esc(c.title)}</b><span>${esc(c.body)}</span></div>
      <button data-drop="${i}">remove</button></div>`).join('')}
    ${r.capped ? `<p class="ob-note">An upload keeps the ${r.max_chunks} strongest facts. ${r.capped} more were left out. You can type any of them in below.</p>` : ''}
    ${r.dropped.length ? `<p class="ob-note">${r.dropped.length} line(s) were thrown away before you saw them: ${esc(r.dropped.map((d) => d.reason).join('; '))}</p>` : ''}
    ${r.proposed.length ? `<button class="btn btn-hero" id="ob-save-chunks" style="margin-top:12px">Save these chunks</button>` : ''}`;
  zone.querySelectorAll('[data-drop]').forEach((b) => (b.onclick = () => {
    keep[Number(b.dataset.drop)] = null;
    b.closest('.parse-row').remove();
  }));
  const save = document.getElementById('ob-save-chunks');
  if (save) save.onclick = async () => {
    await api.post(`/api/profile/resume/${r.template.id}/confirm`, { chunks: keep.filter(Boolean) });
    obKB();
  };
}

// "Connected" used to mean the claude command exists on this machine, and it stayed
// green while every call failed. Found and working are different claims, so they get
// different words.
export function brainWord(b) {
  if (!b.active) return 'needed for writing';
  if (b.verified === true) return 'working';
  if (b.verified === false) return 'last call failed';
  return 'found, not used yet';
}

export function brainTone(b) {
  if (!b.active || b.verified === false) return 'warn';
  return b.verified === true ? 'good' : 'info';
}

// The two ways to get a brain. Written for someone who has never opened a terminal, and
// each step is ticked off when it is already done, so nobody is told to install Node
// twice.
function cmdRow(text) {
  return `<div class="cmd"><code>${esc(text)}</code>
    <button class="btn btn-ghost" data-copy="${esc(text)}">copy</button></div>`;
}

function installCardsHTML(b) {
  return `<div class="brain-cards">
    <div class="brain-card">
      <b>Use the Claude you already pay for</b>
      <small>Free with Claude Pro or Max. No key, and no second bill.</small>
      <ol>
        <li class="${b.node_found ? 'done' : ''}">${b.node_found ? CHK : '1.'} Install Node.js
          ${b.node_found ? '<span class="tag good">already here</span>'
            : '<a class="btn btn-ghost" href="https://nodejs.org/en/download" target="_blank" rel="noopener">Open the page</a>'}</li>
        <li class="${b.cli_found ? 'done' : ''}">${b.cli_found ? CHK : '2.'} Install Claude Code
          ${b.cli_found ? '<span class="tag good">already here</span>' : cmdRow('npm install -g @anthropic-ai/claude-code')}</li>
        <li>3. Open a terminal, run this, and sign in${cmdRow('claude')}</li>
      </ol>
    </div>
    <div class="brain-card">
      <b>Use an API key</b>
      <small>Pay for what you use. Nothing to install.</small>
      <p><a class="btn btn-ghost" href="https://console.anthropic.com/settings/keys" target="_blank" rel="noopener">Get a key</a></p>
      <div class="addbox open">
        <input type="password" id="brain-key" placeholder="Paste the key here" aria-label="Anthropic API key">
        <button class="btn" id="brain-save-key">Save and test</button>
        <small>It is tested before it is kept, and it is stored on this machine only.</small>
      </div>
    </div>
  </div>`;
}

export function brainPanelHTML(b, check, inOnboarding) {
  const ok = check ? check.ok : b.verified === true;
  const last = check || b.last_check || null;

  let line;
  if (ok && last && last.ms !== undefined) {
    line = `Working. Claude answered in ${(last.ms / 1000).toFixed(1)}s. Writing runs on ${esc(b.artifact_model)}.`;
  } else if (ok) {
    line = `Working. Writing runs on ${esc(b.artifact_model)}.`;
  } else if (last && last.error) {
    line = esc(last.error);
  } else {
    line = esc(b.help);
  }

  const showCards = !ok && (!b.active || (last && ['not_installed', 'key_refused'].includes(last.kind)));

  return `<div class="conn-row">
    <span class="icons"><span class="tag ${ok ? 'good' : 'warn'}">brain</span></span>
    <div class="t"><b>Claude · ${esc(b.label)}</b><small>${line}</small></div>
    <span class="tag ${ok ? 'good' : brainTone(b)}">${ok ? 'working' : brainWord(b)}</span>
  </div>
  <div style="display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap">
    <button class="btn" id="brain-check">${ok ? 'Check again' : 'Check it now'}</button>
    ${b.key_saved ? `<span class="tag plain">key ${esc(b.key_masked)}</span>
      <button class="btn btn-ghost" id="brain-drop-key">Remove key</button>` : ''}
  </div>
  ${showCards ? installCardsHTML(b) : ''}
  ${!ok && inOnboarding ? `<p class="ob-note">Without a brain: reading your CV, writing your CV, the openers and the coaching all wait. The hunt, the filters, the scores and the search still run.</p>` : ''}`;
}

export function wireBrainPanel(b, inOnboarding) {
  const check = document.getElementById('brain-check');
  if (check) check.onclick = () => runBrainCheck(inOnboarding);

  document.querySelectorAll('[data-copy]').forEach((el) => {
    el.onclick = async () => {
      const done = await copyText(el.dataset.copy);
      toast(done ? 'Copied. Paste it into a terminal.' : 'Could not copy. Select it and copy by hand.');
    };
  });

  const save = document.getElementById('brain-save-key');
  if (save) save.onclick = async () => {
    const input = document.getElementById('brain-key');
    const key = input.value.trim();
    if (!key) { toast('Paste the key first.'); return; }
    save.disabled = true;
    try {
      const out = await api.put('/api/settings/brain/key', { key });
      const panel = document.getElementById('brain-panel');
      panel.innerHTML = brainPanelHTML(out.brain, out.check, inOnboarding);
      wireBrainPanel(out.brain, inOnboarding);
      if (inOnboarding) allowNext();
      else refreshBrainStrip();
      toast('Saved and working.');
    } catch (err) {
      save.disabled = false;
      toast(err.message);
    }
  };

  const drop = document.getElementById('brain-drop-key');
  if (drop) drop.onclick = async () => {
    const out = await api.del('/api/settings/brain/key');
    const panel = document.getElementById('brain-panel');
    panel.innerHTML = brainPanelHTML(out.brain, null, inOnboarding);
    wireBrainPanel(out.brain, inOnboarding);
  };

  const skipHost = document.getElementById('brain-skip');
  if (skipHost && inOnboarding && b.verified !== true) {
    skipHost.innerHTML = `<button class="btn btn-ghost" id="brain-skip-btn">Continue without it</button>`;
    document.getElementById('brain-skip-btn').onclick = () => {
      brainSkipped = true;
      allowNext();
      toast('Fine. The writing waits until Claude is connected.');
    };
  }
}

// ------------------------------------------------------------------- gmail alerts
//
// Two steps in one card, in this order on purpose. Connecting first and finding an empty
// inbox reads as a broken app, when the truth is that there was nothing to read. So the
// card asks for the alerts first, and the confirmation counts what it found rather than
// turning a light green.

const SENDER_NAMES = {
  'linkedin.com': 'LinkedIn', 'naukri.com': 'Naukri', 'indeed.com': 'Indeed',
  'glassdoor.com': 'Glassdoor', 'instahyre.com': 'Instahyre',
};

const SENDER_ALERT_URL = {
  'naukri.com': 'https://www.naukri.com/jobalerts',
  'glassdoor.com': 'https://www.glassdoor.co.in/Job/index.htm',
  'linkedin.com': 'https://www.linkedin.com/jobs/',
  'indeed.com': 'https://in.indeed.com/',
  'instahyre.com': 'https://www.instahyre.com/',
};

const senderName = (s) => SENDER_NAMES[s] || s;

function andList(items) {
  if (items.length < 2) return items.join('');
  return `${items.slice(0, -1).join(', ')} and ${items[items.length - 1]}`;
}

export function gmailWord(g, last) {
  if (!g.connected) return 'not connected';
  if (!last || last.ok === undefined) return 'saved, not tested yet';
  if (!last.ok) return 'sign in failed';
  return last.total ? 'working' : 'no alerts yet';
}

function gmailTone(g, last) {
  if (!g.connected) return 'plain';
  if (!last || last.ok === undefined) return 'info';
  if (!last.ok) return 'warn';
  return last.total ? 'good' : 'warn';
}

function gmailLine(g, last) {
  if (last && last.ok && last.total) {
    const names = last.senders.map(senderName);
    return `Working. ${last.total} alert${last.total === 1 ? '' : 's'} from ${andList(names)} in the last ${last.days} days.`;
  }
  if (last && last.ok) {
    return `Signed in, and your inbox has no alert emails yet. Set one up and hunt tomorrow.`;
  }
  if (last && last.error) return last.error;
  if (g.connected) return `Saved for ${g.address}. Test it to see what it can read.`;
  return 'Reads the job alerts already in your inbox. Read only. It can never send from your account.';
}

// Step one. Which alerts are worth setting up is not the same question as which boards
// exist: LinkedIn and Indeed are searched directly, so their alerts mostly repeat the
// hunt. Naukri and Glassdoor refuse a home machine, so their alert email is the only way
// in, and that is what this says instead of listing all five evenly.
function alertsCardHTML(g, last) {
  const missing = (last && last.ok ? last.missing_best : g.best_senders) || [];
  const worth = (missing.length ? missing : g.best_senders).map((s) => ({ key: s, name: senderName(s) }));
  const rest = g.senders.filter((s) => !g.best_senders.includes(s)).map(senderName);
  return `<div class="brain-card">
    <b>First, set up job alerts</b>
    <small>This reads alerts you already get. No alerts, nothing to read.</small>
    <ol>
      <li>1. Start with ${andList(worth.map((w) => w.name))}. Those two block us from your
        machine, so their alert email is the only way in.
        ${worth.map((w) => `<a class="btn btn-ghost" href="${SENDER_ALERT_URL[w.key]}" target="_blank" rel="noopener">${esc(w.name)}</a>`).join(' ')}</li>
      <li>2. Search the job you want, then save it as an alert with email turned on.</li>
      <li>3. ${andList(rest)} work too, but they are already searched directly, so their
        alerts mostly repeat what you have.</li>
    </ol>
    <small>Alerts older than ${g.window_days} days are not read.</small>
  </div>`;
}

function connectCardHTML(g) {
  return `<div class="brain-card">
    <b>Then connect your inbox</b>
    <small>Google needs a one time password just for this app. Your normal one will not work.</small>
    <ol>
      <li>1. Open the page below and sign in if it asks
        <a class="btn btn-ghost" href="${g.password_url}" target="_blank" rel="noopener">Get your app password</a></li>
      <li>2. Name it inbetween, then create it.</li>
      <li>3. Copy the 16 letters. Spaces are fine, we take them out.</li>
    </ol>
    <div class="addbox open">
      <input type="email" id="gmail-user" placeholder="you@gmail.com" aria-label="Your Gmail address"
        value="${esc(g.address || '')}">
      <input type="password" id="gmail-pass" placeholder="The 16 letters" aria-label="Gmail app password">
      <button class="btn" id="gmail-save">Connect and test</button>
      <small>Tested before it is saved, and kept on this machine only. It is never in an export.</small>
    </div>
    <small>Nothing on that page? Turn on 2-Step Verification first and it appears.
      <a href="https://myaccount.google.com/signinoptions/two-step-verification" target="_blank" rel="noopener">Turn it on</a></small>
  </div>`;
}

export function gmailPanelHTML(g, check, inOnboarding) {
  const last = check || (g.last_check && g.last_check.ok !== undefined ? g.last_check : null);
  const done = !!(last && last.ok && last.total);
  return `<div class="conn-row">
    <span class="icons">${LOGOS.gmail ? `<img class="lg" src="${LOGOS.gmail}" alt="">` : ''}</span>
    <div class="t"><b>Gmail alerts</b><small>${esc(gmailLine(g, last))}</small></div>
    <span class="tag ${gmailTone(g, last)}">${gmailWord(g, last)}</span>
  </div>
  <div style="display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap">
    ${g.connected ? `<button class="btn" id="gmail-check">Test it now</button>
      <span class="tag plain">${esc(g.address)}</span>
      <button class="btn btn-ghost" id="gmail-drop">Disconnect</button>` : ''}
  </div>
  ${done ? '' : `<div class="brain-cards">${alertsCardHTML(g, last)}${connectCardHTML(g)}</div>`}
  ${!done && inOnboarding ? `<p class="ob-note">Skipping is fine. Everything else hunts without it, and you can connect this later in Settings.</p>` : ''}`;
}

export function wireGmailPanel(g, inOnboarding, onDone) {
  const redraw = (out, check) => {
    const panel = document.getElementById('gmail-panel');
    if (!panel) return;
    panel.innerHTML = gmailPanelHTML(out.gmail, check, inOnboarding);
    wireGmailPanel(out.gmail, inOnboarding, onDone);
    if (onDone) onDone();
  };

  const check = document.getElementById('gmail-check');
  if (check) check.onclick = async () => {
    check.disabled = true; check.textContent = 'Reading your inbox…';
    try {
      const out = await api.post('/api/settings/gmail/check');
      redraw(out, out.check);
    } catch (err) {
      check.disabled = false; check.textContent = 'Test it now';
      toast(err.message);
    }
  };

  const save = document.getElementById('gmail-save');
  if (save) save.onclick = async () => {
    const user = document.getElementById('gmail-user').value.trim();
    const password = document.getElementById('gmail-pass').value;
    if (!user || !password) { toast('Type your address and the 16 letters.'); return; }
    save.disabled = true; save.textContent = 'Signing in…';
    try {
      const out = await api.put('/api/settings/gmail/key', { user, password });
      redraw(out, out.check);
      toast(out.check.total
        ? `Connected. ${out.check.total} alert${out.check.total === 1 ? '' : 's'} to read.`
        : 'Connected. No alert emails in there yet.');
    } catch (err) {
      save.disabled = false; save.textContent = 'Connect and test';
      toast(err.message);
    }
  };

  const drop = document.getElementById('gmail-drop');
  if (drop) drop.onclick = async () => {
    try { redraw(await api.del('/api/settings/gmail/key'), null); }
    catch (err) { toast(err.message); }
  };
}

// --------------------------------------------------------------------------- 2 connections
//
// Second, so the brain is connected before the CV read on step 3 needs it.

let brainSkipped = false;

async function obConnections() {
  unmountAllInk();
  const s = await api.get('/api/onboarding/state');
  const b = s.brain;
  OB().innerHTML = `<div class="ob-frame"><div class="ob-step">2 of 5 · Connections</div>
    ${inkHeading('Connect the brain.')}
    <p>Claude writes every word this app puts your name on. Then the boards it reads and your inbox, all read only. Switch any of them off now or later.</p>
    <div id="brain-panel">${brainPanelHTML(b, null, true)}</div>
    <div class="sec" style="margin-top:22px"><span class="sec-h sm">Your inbox</span></div>
    <div id="gmail-panel">${gmailPanelHTML(s.gmail, null, true)}</div>
    <div class="sec" style="margin-top:22px"><span class="sec-h sm">Where it looks for jobs</span></div>
    ${s.sources.map((src) => `<div class="conn-row">
      <span class="icons">${src.logos.map((l) => (LOGOS[l] ? `<img class="lg" src="${LOGOS[l]}" alt="">` : '')).join('')}</span>
      <div class="t"><b>${esc(src.name)}</b><small>${esc(src.sub)}</small></div>
      ${switchHTML(src.enabled, src.name).replace('<button', `<button data-source="${src.key}"`)}
    </div>`).join('')}
    <div class="conn-note">${CHK}<span>No account here can be written to. It reads, it drafts, you send. That does not change later.</span></div>
    ${nav(true, 'Next, your CV', !brainSkipped)}
    <div id="brain-skip" style="text-align:right;margin-top:8px"></div></div>`;
  mountInk('ob-ink-canvas');
  wireSwitches(OB(), async (el, on) => {
    if (!el.dataset.source) return;
    try { await api.patch('/api/settings/sources', { source: el.dataset.source, enabled: on }); }
    catch (err) { el.classList.toggle('on', !on); toast(err.message); }
  });
  wireNav(() => step(obProfile), () => step(obKB));
  wireBrainPanel(b, true);
  wireGmailPanel(s.gmail, true);
  // A backend was found, so ask it to say hello without making anyone press a button.
  // Most people who already have Claude Code never read the rest of this panel.
  if (b.active && b.verified !== true) runBrainCheck(true);
  else if (b.verified === true) allowNext();
}

function allowNext() {
  const next = document.getElementById('ob-next');
  if (next) { next.disabled = false; next.style.opacity = '1'; }
  // Once Claude has answered there is nothing to continue without, and leaving the offer
  // on screen invites someone to opt out of something that already works.
  const skip = document.getElementById('brain-skip');
  if (skip && !brainSkipped) skip.innerHTML = '';
}

async function runBrainCheck(inOnboarding) {
  const panel = document.getElementById('brain-panel');
  if (!panel) return;
  panel.innerHTML = loadingHTML('Asking Claude to say hello');
  let out;
  try {
    out = await api.post('/api/settings/brain/check', {});
  } catch (err) {
    panel.innerHTML = errorHTML(err.message, 'brain-retry');
    const r = document.getElementById('brain-retry');
    if (r) r.onclick = () => runBrainCheck(inOnboarding);
    return;
  }
  panel.innerHTML = brainPanelHTML(out.brain, out.check, inOnboarding);
  wireBrainPanel(out.brain, inOnboarding);
  if (out.check.ok && inOnboarding) allowNext();
  // The strip says "no brain connected". If one just answered, it must go away without a
  // reload, or the app contradicts the panel the user is looking at.
  if (!inOnboarding) refreshBrainStrip();
}

// --------------------------------------------------------------------------- 4 goal

async function obGoal() {
  unmountAllInk();
  const sample = 'product roles in Pune or Bangalore, 25L+, up to 4 years, posted in the last 5 days';
  // Coming back from step 5 must not lose what was already typed. Chips already saved
  // (a re-entered setup) are the fallback.
  if (!draft.chips.length) {
    const saved = await api.get('/api/chips');
    if (saved.chips.length) {
      draft = { chips: saved.chips, sentence: '' };
    }
  }
  OB().innerHTML = `<div class="ob-frame"><div class="ob-step">4 of 5 · The goal</div>
    ${inkHeading('What are you hunting?')}
    <p>Say it like you would tell a friend. It becomes filters you can see and edit. No search runs that you have not seen.</p>
    <div class="goal-line"><input id="goal-input" style="border:none;width:100%;font-size:13px" placeholder="${esc(sample)}" aria-label="What are you hunting"></div>
    <div style="display:flex;gap:8px;margin-top:12px">
      <button class="btn" id="goal-compile">Compile it</button>
      <button class="btn btn-ghost" id="goal-sample">Use the example</button>
    </div>
    <div id="chip-stage"></div>
    <p class="ob-note" id="goal-note" style="visibility:hidden">That is how it read you. Tap ✕ on any chip to fix it.</p>
    <div class="rhythm">
      <div class="lbl" style="margin-bottom:4px">When it runs</div>
      <div class="conn-row">
        <div class="t"><b>Hunt now, whenever you ask</b><small>one press runs the whole scan. This is always available.</small></div>
        <span class="tag good">on</span>
      </div>
      <div class="conn-row">
        <div class="t"><b>Also hunt daily at 07:00</b><small>off for now, so nothing runs until you ask. Switch it on here or in settings.</small></div>
        ${switchHTML(false, 'Daily hunt', 'ob-daily')}
      </div>
    </div>
    ${nav(true, 'Looks right, next', true)}</div>`;
  mountInk('ob-ink-canvas');

  wireSwitches(OB(), async (el, on) => {
    if (el.id !== 'ob-daily') return;
    try { await api.patch('/api/settings/daily', { enabled: on }); }
    catch (err) { el.classList.toggle('on', !on); toast(err.message); }
  });

  const input = document.getElementById('goal-input');
  const stage = document.getElementById('chip-stage');
  const next = document.getElementById('ob-next');

  async function compile() {
    const sentence = input.value.trim() || sample;
    input.value = sentence;
    const { chips } = await api.post('/api/chips/compile', { sentence });
    draft = { chips, sentence };
    if (!chips.length) {
      stage.innerHTML = '';
      document.getElementById('goal-note').style.visibility = 'visible';
      document.getElementById('goal-note').textContent =
        'Nothing in that sentence read as a filter. Name a role, a city, a pay floor, or something to exclude.';
      return;
    }
    stage.innerHTML = chips.map((c, i) => `<span class="chip" data-i="${i}">${esc(c.kind)}: <b>${esc(c.label)}</b><button class="x" data-x="${i}" aria-label="remove">✕</button></span>`).join('');
    stage.querySelectorAll('.chip').forEach((ch, k) => setTimeout(() => ch.classList.add('pop'), rm ? 0 : 90 * k + 100));
    stage.querySelectorAll('[data-x]').forEach((b) => (b.onclick = () => {
      draft.chips.splice(Number(b.dataset.x), 1);
      compileRender();
    }));
    const note = document.getElementById('goal-note');
    note.style.visibility = 'visible';
    note.textContent = 'That is how it read you. Tap ✕ on any chip to fix it.';
    next.disabled = false;
    next.style.opacity = '1';
  }

  function compileRender() {
    stage.innerHTML = draft.chips.map((c, i) => `<span class="chip pop" data-i="${i}">${esc(c.kind)}: <b>${esc(c.label)}</b><button class="x" data-x="${i}" aria-label="remove">✕</button></span>`).join('');
    stage.querySelectorAll('[data-x]').forEach((b) => (b.onclick = () => {
      draft.chips.splice(Number(b.dataset.x), 1);
      compileRender();
    }));
    next.disabled = draft.chips.length === 0;
    next.style.opacity = draft.chips.length === 0 ? '.4' : '1';
  }

  document.getElementById('goal-compile').onclick = () => compile().catch((err) => toast(err.message));
  document.getElementById('goal-sample').onclick = () => {
    input.value = sample;
    compile().catch((err) => toast(err.message));
  };
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') compile().catch((err) => toast(err.message));
  });

  if (draft.chips.length) {
    input.value = draft.sentence;
    compileRender();
    const note = document.getElementById('goal-note');
    note.style.visibility = 'visible';
    note.textContent = 'That is how it read you. Tap the cross on any chip to fix it.';
  }

  wireNav(() => step(obKB), async () => {
    await api.put('/api/chips', { sentence: draft.sentence, chips: draft.chips });
    await step(obScan);
  });
}

// --------------------------------------------------------------------------- 5 first hunt

async function obScan() {
  unmountAllInk();
  const s = await api.get('/api/onboarding/state');
  const live = s.sources.filter((x) => x.enabled);
  OB().innerHTML = `<div class="ob-frame"><div class="ob-step">5 of 5 · First hunt</div>
    ${inkHeading('Hunting…')}
    <p>One action: fetch everything, filter at the door, score what survives. Every exclusion is logged with a reason.</p>
    ${live.length ? stageHTML() : ''}
    <div id="scan-rows">
      ${live.map((b, i) => `<div class="scan-row" data-source="${esc(b.key)}">
        <span class="icons">${b.logos.map((l) => (LOGOS[l] ? `<img class="lg" src="${LOGOS[l]}" alt="">` : '')).join('')}</span>
        <div class="t">${esc(b.name)}<small>${esc(b.sub)}</small></div>
        <span class="st" id="st-${i}">queued</span>
      </div>`).join('')}
      ${live.length ? '' : '<p class="ob-note">Every source is switched off, so there is nothing to hunt. Go back and switch one on.</p>'}
    </div>
    <p class="ob-note" id="scan-note">Each board is ticked off above as it answers.</p>
    <div class="ob-nav"><button class="btn btn-ghost" id="ob-back">Back</button><span class="spacer"></span>
      <button class="btn btn-hero" id="ob-done" style="visibility:hidden">See the queue</button></div></div>`;
  mountInk('ob-ink-canvas');
  document.getElementById('ob-back').onclick = () => step(obGoal);
  // The rows are painted by the hunt's own progress, so "reading now" means that board
  // is being read now. It used to be a timer that turned every row on after 220ms.
  const stage = live.length ? startHuntLive() : null;
  const stopLive = () => { if (stage) stage.stop(); };
  // The clip loads before the hunt's own request goes out. While that request is in
  // flight the browser will not finish loading it, and the frame stays empty.
  if (stage) await stage.ready;

  let result;
  try {
    await api.post('/api/onboarding/seed-companies');
    result = await api.post('/api/hunt');
  } catch (err) {
    stopLive();
    const frame = document.getElementById('coffee');
    if (frame) frame.remove();
    document.getElementById('scan-rows').innerHTML = errorHTML(err.message, 'scan-retry');
    const retry = document.getElementById('scan-retry');
    if (retry) retry.onclick = () => step(obScan);
    // Setup must never be a dead end. Even when the first hunt fails, the way into
    // the app stays open, and Today explains that nothing has been hunted yet.
    const done = document.getElementById('ob-done');
    done.style.visibility = 'visible';
    done.textContent = 'Skip the first hunt';
    done.onclick = () => finishOnboarding();
    document.getElementById('scan-note').textContent =
      'The first hunt did not run. You can start it again from Today whenever you want.';
    return;
  }
  stopLive();
  const frame = document.getElementById('coffee');
  if (frame) frame.remove();

  // Real per-source outcomes. A source that failed says so with what it said.
  const byKey = Object.fromEntries(result.sources.map((x) => [x.key, x]));
  live.forEach((b, i) => {
    const el = document.getElementById('st-' + i);
    if (!el) return;
    const r = byKey[b.key] || {};
    if (r.status === 'failed') {
      el.innerHTML = 'unavailable';
      el.style.color = 'var(--pink)';
      el.title = r.error || '';
    } else if (r.status === 'empty' || !r.fetched) {
      el.innerHTML = 'nothing found';
      el.style.opacity = '.6';
    } else if (r.status === 'partial') {
      // Some of the boards in this group refused, or the search was cut short. A green
      // tick here said every board answered on a run where two of four did not, which is
      // the same badge that lied about the brain in round 1.
      el.innerHTML = r.fetched + ' found, some boards did not answer';
      el.style.color = 'var(--pink)';
      el.title = r.error || '';
    } else {
      el.innerHTML = CHK + ' ' + r.fetched + ' found';
      el.classList.add('done');
    }
  });
  const stoppedNote = result.stopped
    ? ` It stopped early, ${result.stopped}, and kept everything it had by then.`
    : '';
  document.getElementById('scan-note').textContent =
    `${result.fetched} seen · ${result.duplicates} duplicates collapsed · ${result.kept} worth your time · `
    + `${result.filtered} filtered, every one with a reason. Took ${clock(result.seconds)}.${stoppedNote}`;
  const done = document.getElementById('ob-done');
  done.style.visibility = 'visible';
  done.onclick = () => finishOnboarding();
}

export function startOnboarding(state) {
  // Resume where the person actually got to. A reload after finishing every step used
  // to land back on the welcome video, with the profile, the chunks, the chips and a
  // completed hunt all already saved on disk.
  if (!state || !state.has_profile) { obWelcome(); return; }
  // Connections comes before the knowledge base now, so someone who stopped after the
  // profile lands on the brain, which is what the next step needs.
  if (!state.has_chunks) { step(obConnections); return; }
  if (!state.has_chips) { step(obGoal); return; }
  step(obScan);
}
