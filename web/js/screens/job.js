// The job kit. Header band with the ink canvas, the CV pipeline, the five factors,
// the ways-in ladder, the opener, the coaching card.
import { api } from '../api.js';
import { LOGOS } from '../assets/logos.js';
import { mountInk, unmountInk } from '../components/ink.js';
import {
  animateCounts, copyText, emptyHTML, errorHTML, esc, loadingHTML, nudge, ringSVG, toast,
} from '../components/ui.js';
import { go } from '../router.js';

let kit = null;
let jobId = null;

const CHECK = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6L9 17l-5-5"/></svg>';
const CROSS = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>';

function headerHTML(j, score) {
  const logo = j.logo && LOGOS[j.logo] ? `<img src="${LOGOS[j.logo]}" alt="${esc(j.company)}">` : `<b>${esc((j.company || '?')[0])}</b>`;
  return `<button class="back" data-back>
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M12 19l-7-7 7-7"/></svg>
      Today
    </button>
    <div class="kit-ink-band" id="kit-ink-band">
      <canvas class="ink" id="kit-ink-canvas"></canvas>
      <div class="kit-top">
        <div class="co">${logo}</div>
        <div>
          <h2 id="kit-title">${esc(j.title)}</h2>
          <div class="meta">${esc(j.company)} · ${esc(j.location)} · ${esc(j.pay)} ·
            <a href="${esc(j.source_url)}" target="_blank" rel="noopener">${esc(j.source)} ↗</a>
            ${j.apply_url ? ` · <a href="${esc(j.apply_url)}" target="_blank" rel="noopener">apply ↗</a>` : ''}
          </div>
        </div>
        <div class="score${score !== null && score >= 85 ? ' hot' : ''}" data-score="${score ?? 0}">
          ${score === null ? '<b style="font-size:14px">not scored</b>' : `<b style="font-size:20px" class="cnt" data-n="${score}">0</b>`}
          <small>fit score</small>
        </div>
      </div>
      <div class="kit-tags">
        ${j.tags.map((t) => `<span class="tag ${esc(t.kind)}">${esc(t.text)}</span>`).join('')}
      </div>
    </div>`;
}

function factorsHTML(factors) {
  const rows = (factors.factors || []).map((f) => {
    if (!f.available) {
      return `<tr><td>${esc(f.label)} <span style="opacity:.6">· unavailable</span>
        <div class="src" style="font-size:10.5px;opacity:.65">${esc(f.note)}</div></td><td>-</td></tr>`;
    }
    const pct = f.weight ? Math.round((f.points / f.weight) * 100) : 0;
    return `<tr><td>${esc(f.label)} <span style="opacity:.6">· ${f.weight}%</span>
      <div class="bar"><i style="width:${pct}%"></i></div></td><td>${f.points} / ${f.weight}</td></tr>`;
  }).join('');
  const note = factors.renormalised
    ? `<p class="why" style="margin-top:8px">One factor could not be computed, so its weight was spread across the rest rather than guessed. The five rows above add up to the score.</p>`
    : '';
  return `<table class="ftb" id="why-table" hidden>${rows}</table>${note}`;
}

function bulletHTML(b, fallbackIndex) {
  const i = typeof b.i === 'number' ? b.i : fallbackIndex;
  // A line kept from their own file is not a line we wrote, and it must not wear the
  // verified tick. It says where it came from instead.
  if (b.kind === 'yours') {
    return `<div class="bullet ok">${CHECK}
      <div>${esc(b.text)}
        <div class="src"><span class="dc confirmed">your own words, unchanged</span> · copied from your CV</div>
      </div></div>`;
  }
  return `<div class="bullet ok">${CHECK}
    <div>${esc(b.text)}
      <div class="src"><span class="dc confirmed">✓ verified</span> · traces to ${esc(b.traces_to || 'your knowledge base')}</div>
      <div class="steer"><button data-steer="${i}">Steer this line</button>
        <div class="steerbox" id="steer-${i}">
          <input type="text" placeholder="Say what to change. For example: lead with the number." aria-label="Steer this line">
          <button class="btn" style="min-height:26px;padding:3px 12px" data-rewrite="${i}">Rewrite</button>
        </div>
      </div>
    </div></div>`;
}

// The page as it will print: their sections in their order, their jobs with their dates,
// and the rewritten lines under the job they belong to.
function entryHTML(e) {
  const head = [e.role, e.org].filter(Boolean).join(', ');
  const when = [e.dates, e.location].filter(Boolean).join(' · ');
  return `<div class="cventry">
    ${head ? `<div class="cvhead"><b>${esc(head)}</b>${when ? `<small>${esc(when)}</small>` : ''}</div>` : ''}
    ${(e.bullets || []).map((b, i) => bulletHTML(b, i)).join('')
      || '<p class="why">Nothing in your knowledge base backs this job yet. Add a chunk for it and build again.</p>'}
  </div>`;
}

function docHTML(doc) {
  return (doc || []).map((s) => {
    const body = s.kind === 'experience'
      ? (s.entries || []).map(entryHTML).join('')
      : (s.lines || []).map((l) => `<div class="cvline">${esc(l)}</div>`).join('');
    if (!body) return '';
    return `<div class="cvsec"><span class="cvsec-h">${esc(s.name)}</span>${body}</div>`;
  }).join('');
}

function rejectHTML(r) {
  return `<div class="bullet no">${CROSS}
    <div><div>${esc(r.text)}</div>
      <div class="src"><span class="dc draft">✕ rejected</span> · ${esc(r.reason)}</div>
      <div class="steer"><button data-goto-profile>Add proof in your chunks</button></div>
    </div></div>`;
}

function cvPanel(k) {
  const r = k.resume;
  const tpl = k.template;
  const tmplLine = tpl
    ? `<div class="tmpl">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/></svg>
        <span>Template: <b>mirrors ${esc(tpl.filename)}</b></span>
        <small>your layout, not a house style</small>
      </div>`
    : `<div class="tmpl">
        <span>No CV uploaded, so generated ones use a plain single column.</span>
        <small><button data-goto-profile style="text-decoration:underline;text-decoration-style:dashed">Upload yours</button></small>
      </div>`;

  const body = !r
    ? emptyHTML(
        'No CV built for this role yet.',
        k.chunk_count
          ? 'It is written from your chunks and every line is traced back to one before the page is made.'
          : 'Your knowledge base is empty, so there is nothing a CV may claim. Add a chunk first.',
        k.chunk_count ? 'Build my CV for this role' : 'Add a chunk', 'build-cv')
    : `<div id="ats-box"></div>
       ${docHTML(r.document)}
       ${r.rejected.map(rejectHTML).join('')}
       ${r.bullets.length === 0 ? `<p class="why">Nothing the model wrote traced back to a fact you verified, so nothing was kept. Add proof in your chunks and build it again.</p>` : ''}
       <div style="display:flex;gap:8px;margin-top:12px;align-items:center;flex-wrap:wrap">
         <button class="btn btn-hero" id="gen-pdf" ${r.bullets.length ? '' : 'disabled style="opacity:.4"'}>Generate PDF</button>
         <button class="btn btn-ghost" id="rebuild-cv">Build it again</button>
         ${r.pdf_ready ? `<a class="btn btn-teal" href="/api/jobs/${jobId}/resume/${r.id}/file" target="_blank" rel="noopener">Open the PDF</a>` : ''}
         <small style="font-size:10px;opacity:.6">one page · verified by reading the PDF back</small>
       </div>
       ${r.readback_note ? `<p class="why" style="margin-top:10px">${r.readback_ok === false ? '⚠ ' : ''}${esc(r.readback_note)}</p>` : ''}
       ${r.model_used ? `<p class="why" style="font-size:10px;opacity:.55;margin-top:6px">written on ${esc(r.model_used)} · nothing carrying your name runs on a cheap model</p>` : ''}
       <div id="nudge-cv"></div>`;

  return `<div class="panel card">
    <span class="sec-h">Your CV for this role</span>
    <p class="cv-rule">Your own CV, with the lines under each job rewritten for this role. Your education, skills and dates come through from your file, unchanged. Any line that cannot be traced to your knowledge base, and any number the model invents, is thrown away before the page is made.</p>
    ${tmplLine}
    ${r && r.ats_rules ? `<details class="cv-ats"><summary>What it does to keep the file readable by a parser</summary>
      <ul>${r.ats_rules.map((x) => `<li>${esc(x)}</li>`).join('')}</ul></details>` : ''}
    ${body}
  </div>`;
}

function wayHTML(w) {
  const isDash = w.action === 'none';
  const label = w.action === 'copy' ? 'Copy email' : w.action === 'open' ? 'Open ↗' : '-';
  const badge = w.confidence === 'verified'
    ? '<span class="dc confirmed">✓ verified</span> · '
    : w.confidence === 'pattern' ? '<span class="dc draft">✎ pattern guess</span> · ' : '';
  return `<div class="wayin">
    <div class="who"><b>${esc(w.who)}</b><small>${badge}${esc(w.detail)}</small></div>
    <button ${isDash ? 'style="opacity:.4;cursor:default" aria-disabled="true"' : `data-way="${w.rung}" data-action="${w.action}" data-value="${esc(w.value)}"`}>${label}</button>
  </div>`;
}

// A rung with nothing to open earns one line, not a row of its own. Nothing is hidden:
// the count is stated and the reasons are one click away.
function waysHTML(ways) {
  const live = ways.filter((w) => w.action !== 'none');
  const dead = ways.filter((w) => w.action === 'none');
  const openable = live.map(wayHTML).join('');
  if (!dead.length) return openable;
  const none = live.length
    ? `${dead.length} more path${dead.length > 1 ? 's' : ''} had nothing to open`
    : `No path opened on this job. ${dead.length} were tried.`;
  return `${openable}
    <button class="expander" id="ways-dead-toggle" aria-expanded="false" aria-controls="ways-dead">${none}</button>
    <div id="ways-dead" class="drawer" hidden>${dead.map(wayHTML).join('')}</div>`;
}

function rightColumn(k) {
  return `<div class="panel card">
      <span class="sec-h sm">Why ${k.score ?? 'this is not scored'}</span>
      <p class="whysum">${esc(k.why_summary || 'This role has not been scored yet.')}</p>
      ${k.factors.factors && k.factors.factors.length
        ? `<button class="expander" id="why-toggle" aria-expanded="false" aria-controls="why-table">See all five factors</button>
           ${factorsHTML(k.factors)}`
        : ''}
    </div>
    <div class="panel card">
      <span class="sec-h sm">Ways in</span>
      <p style="font-size:10.5px;opacity:.6;margin:6px 0 10px">you run the search, it drafts the words</p>
      ${waysHTML(k.ways_in)}
      <div id="opener-box"></div>
      <div id="nudge-opener"></div>
    </div>
    <div class="panel card">
      <span class="sec-h sm">Track it</span>
      <p style="font-size:10.5px;opacity:.6;margin:6px 0 10px">the apply link opens the real form. You fill it, you press submit.</p>
      ${k.application
        ? `<p style="font-size:11.5px">Already on your board in <b>${esc(k.application.status)}</b>.
           <button data-goto-tracker style="text-decoration:underline;text-decoration-style:dashed">Open the tracker</button></p>`
        : `<div style="display:flex;gap:8px;flex-wrap:wrap">
             <button class="btn" data-log="portal">Log as applied</button>
             <button class="btn btn-ghost" data-log="referral">Log via referral</button>
             <button class="btn btn-ghost" data-log="email">Log via email</button>
           </div>`}
    </div>`;
}

function coachPanel(k) {
  if (!k.coaching_available) return '';
  return `<div class="panel card coach" id="coach-panel">
    <span class="sec-h sm">Coaching</span>
    <p style="font-size:10.5px;opacity:.6;margin:6px 0 10px">shows only on startup-type roles</p>
    <div id="coach-body"><button class="btn btn-ghost" id="coach-load">Read the coaching card</button></div>
  </div>`;
}

function screen(k) {
  const filteredBanner = k.job.filtered_out
    ? `<div class="nudge" style="margin-bottom:14px"><p><b>This one is filtered.</b> ${esc(k.job.filtered_reason || '')}</p>
        <span class="acts"><button data-unhide>Put it back in the queue</button></span></div>`
    : '';
  return headerHTML(k.job, k.score) + filteredBanner + `<div class="cols">
      <div>${cvPanel(k)}${coachPanel(k)}</div>
      <div>${rightColumn(k)}</div>
    </div>`;
}

// --------------------------------------------------------------------------- actions

async function buildCV() {
  const host = document.getElementById('scr-job');
  const panel = host.querySelector('.panel.card');
  panel.innerHTML = loadingHTML(
    'Writing your CV for this role',
    'Every line comes from your own words, and each one is checked back against them before it reaches the page.',
  );
  try {
    await api.post(`/api/jobs/${jobId}/resume`, { layout: 'mirror' });
  } catch (err) {
    toast(err.message);
  }
  // Re-render either way. Restoring a saved innerHTML string put the markup back
  // without its event handlers, so every control in the panel was dead until reload.
  await renderJob(jobId);
}

async function loadATS() {
  const box = document.getElementById('ats-box');
  if (!box) return;
  let ats;
  try {
    ats = await api.get(`/api/jobs/${jobId}/ats`);
  } catch {
    return;
  }
  if (!ats.has_template || !ats.problem) {
    box.innerHTML = ats.has_template
      ? `<div class="ats"><div class="head">${CHECK}<span><b>ATS check found nothing to fix.</b> ${esc(ats.safe)}</span></div></div>`
      : '';
    return;
  }
  box.innerHTML = `<div class="ats">
    <div class="head">
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 9v4"/><path d="M12 17h.01"/><circle cx="12" cy="12" r="9"/></svg>
      <span><b>ATS check found one problem.</b> ${esc(ats.problem)} ${esc(ats.safe)}</span>
    </div>
    <div class="picks" role="radiogroup" aria-label="Which layout to generate">
      <button class="pick" role="radio" aria-checked="true" data-ats="mirror"><span class="dotmark"></span>Keep my layout</button>
      <button class="pick" role="radio" aria-checked="false" data-ats="safe"><span class="dotmark"></span>Use a single-column copy</button>
    </div>
    <p class="why">Your call. It never changes your layout quietly, and never hands you a file parsers mangle.</p>
  </div>`;
  box.querySelectorAll('.pick').forEach((p) => {
    p.onclick = async () => {
      box.querySelectorAll('.pick').forEach((o) => o.setAttribute('aria-checked', 'false'));
      p.setAttribute('aria-checked', 'true');
      // Switching layout writes the whole CV again, which is a model call. It used to
      // do that behind a page that did not move.
      const panel = document.querySelector('#scr-job .panel.card');
      if (panel) {
        panel.innerHTML = loadingHTML(
          'Writing it again in the other layout',
          'Same facts, same checks. Only the shape of the page changes.',
        );
      }
      try {
        await api.post(`/api/jobs/${jobId}/resume`, { layout: p.dataset.ats });
      } catch (err) {
        toast(err.message);
      }
      await renderJob(jobId);
    };
  });
}

async function makePDF() {
  const btn = document.getElementById('gen-pdf');
  btn.disabled = true;
  btn.textContent = 'Making the page…';
  // Making the file, opening it again and reading every line back out takes real
  // seconds. The button alone was too quiet for it.
  const panel = document.querySelector('#scr-job .panel.card');
  if (panel) {
    panel.innerHTML = loadingHTML(
      'Making your PDF',
      'Then it opens the file again and checks every line survived the render.',
    );
  }
  try {
    const r = await api.post(`/api/jobs/${jobId}/resume/${kit.resume.id}/pdf`);
    toast(r.readback_ok === false ? 'Made, but the read-back found a problem.' : 'PDF made and read back.');
    await renderJob(jobId);
    nudge('nudge-cv', '<b>CV ready.</b> Want to pick a way in next?', 'Show ways in', () => {
      document.querySelector('#scr-job .cols > div:last-child').scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  } catch (err) {
    toast(err.message);
    // The panel is holding a loader, so the buttons come back by re-rendering it.
    // Putting the label back on a button that is no longer on the page left the CV
    // behind a spinner that never resolved.
    await renderJob(jobId);
  }
}

async function draftOpener(rung) {
  const box = document.getElementById('opener-box');
  box.innerHTML = loadingHTML('Drafting from your verified chunks only');
  try {
    const o = await api.post(`/api/jobs/${jobId}/opener`, { rung });
    box.innerHTML = `<div class="opener">${esc(o.text)}
      <footer><small>${esc(o.note)} · ${o.chars} characters</small>
        <button class="btn" id="copy-opener" style="min-height:24px;padding:2px 10px">Copy</button></footer>
    </div>`;
    document.getElementById('copy-opener').onclick = async () => {
      await copyText(o.text);
      toast('Copied. You send it, never us.');
      nudge('nudge-opener', '<b>Opener copied.</b> Log it in the tracker so the reply clock starts?',
        'Log it in Applied', async () => {
          await api.post('/api/applications', { job_id: Number(jobId), channel: 'email' });
          go('#/tracker');
        });
    };
  } catch (err) {
    box.innerHTML = errorHTML(err.message, 'opener-retry');
    const retry = document.getElementById('opener-retry');
    if (retry) retry.onclick = () => draftOpener(rung);
  }
}

// --------------------------------------------------------------------------- render

export async function renderJob(id) {
  jobId = id;
  const host = document.getElementById('scr-job');
  unmountInk('kit-ink-canvas');
  host.innerHTML = loadingHTML('Opening the kit');
  try {
    kit = await api.get('/api/jobs/' + id);
  } catch (err) {
    host.innerHTML = errorHTML(err.message, 'kit-retry') +
      '<p style="margin-top:12px"><button class="btn btn-ghost" data-back>Back to Today</button></p>';
    host.querySelectorAll('[data-back]').forEach((b) => (b.onclick = () => go('#/today')));
    const retry = document.getElementById('kit-retry');
    if (retry) retry.onclick = () => renderJob(id);
    return;
  }
  host.innerHTML = screen(kit);
  animateCounts(host);
  mountInk('kit-ink-canvas');

  host.querySelectorAll('[data-back]').forEach((b) => (b.onclick = () => go('#/today')));
  host.querySelectorAll('[data-goto-profile]').forEach((b) => (b.onclick = () => go('#/profile')));
  host.querySelectorAll('[data-goto-tracker]').forEach((b) => (b.onclick = () => go('#/tracker')));

  const unhide = host.querySelector('[data-unhide]');
  if (unhide) unhide.onclick = async () => { await api.post(`/api/jobs/${id}/unhide`); await renderJob(id); };

  const build = document.getElementById('build-cv');
  if (build) build.onclick = kit.chunk_count ? buildCV : () => go('#/profile');
  const rebuild = document.getElementById('rebuild-cv');
  if (rebuild) rebuild.onclick = buildCV;
  const pdfBtn = document.getElementById('gen-pdf');
  if (pdfBtn) pdfBtn.onclick = makePDF;

  const whyToggle = document.getElementById('why-toggle');
  if (whyToggle) whyToggle.onclick = () => {
    const tb = document.getElementById('why-table');
    const open = tb.hasAttribute('hidden');
    if (open) tb.removeAttribute('hidden'); else tb.setAttribute('hidden', '');
    whyToggle.setAttribute('aria-expanded', String(open));
    whyToggle.textContent = open ? 'Hide the five factors' : 'See all five factors';
  };

  const deadToggle = document.getElementById('ways-dead-toggle');
  if (deadToggle) deadToggle.onclick = () => {
    const box = document.getElementById('ways-dead');
    const open = box.hasAttribute('hidden');
    if (open) box.removeAttribute('hidden'); else box.setAttribute('hidden', '');
    deadToggle.setAttribute('aria-expanded', String(open));
  };

  host.querySelectorAll('[data-steer]').forEach((b) => {
    b.onclick = () => {
      const box = document.getElementById('steer-' + b.dataset.steer);
      const open = !box.classList.contains('open');
      box.classList.toggle('open', open);
      b.textContent = open ? 'Close' : 'Steer this line';
      if (open) box.querySelector('input').focus();
    };
  });
  host.querySelectorAll('[data-rewrite]').forEach((b) => {
    b.onclick = async () => {
      const i = Number(b.dataset.rewrite);
      const input = document.getElementById('steer-' + i).querySelector('input');
      const instruction = input.value.trim();
      if (!instruction) { toast('Say what to change.'); return; }
      b.disabled = true;
      try {
        const r = await api.post(`/api/jobs/${jobId}/resume/${kit.resume.id}/steer`, { index: i, instruction });
        if (!r.changed) { toast(r.reason); b.disabled = false; return; }
        await renderJob(jobId);
      } catch (err) { toast(err.message); b.disabled = false; }
    };
  });

  host.querySelectorAll('[data-way]').forEach((b) => {
    b.onclick = async () => {
      const rung = Number(b.dataset.way);
      if (b.dataset.action === 'open') {
        window.open(b.dataset.value, '_blank', 'noopener');
        // Draft the words too. On most jobs the only live rungs are searches, and
        // returning early meant the panel promised "it drafts the words" and then
        // never did.
        await draftOpener(rung);
        return;
      }
      await copyText(b.dataset.value);
      toast('Copied. Drafting the words.');
      await draftOpener(rung);
    };
  });

  host.querySelectorAll('[data-log]').forEach((b) => {
    b.onclick = async () => {
      const r = await api.post('/api/applications', { job_id: Number(id), channel: b.dataset.log });
      toast(r.created ? 'Logged. The reply clock starts now.' : 'Already on your board.');
      await renderJob(id);
    };
  });

  const wireCoach = () => {
    const coachBtn = document.getElementById('coach-load');
    if (!coachBtn) return;
    coachBtn.onclick = async () => {
      const body = document.getElementById('coach-body');
      body.innerHTML = loadingHTML('Reading the gap between this role and your chunks');
      try {
        const c = await api.post(`/api/jobs/${id}/coach`);
        body.innerHTML = `<p><b>${esc(c.question)}</b> ${esc(c.answer)}</p>
          <p><b>If you want this badly:</b> ${esc(c.optional_work)}</p>`;
      } catch (err) {
        // The error state replaces the only button that could retry, so it has to
        // carry one of its own.
        body.innerHTML = errorHTML(err.message)
          + '<button class="btn btn-ghost" id="coach-load" style="margin-top:10px">Try again</button>';
        wireCoach();
      }
    };
  };
  wireCoach();

  if (kit.resume) loadATS();
}
