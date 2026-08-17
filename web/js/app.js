// Boot. Decides between onboarding and the app, then hands over to the router.
import { api } from './api.js';
import { paintLogos } from './assets/logos.js';
import { paintAvatars, setAvatar } from './components/avatar.js';
import { unmountAllInk } from './components/ink.js';
import { errorHTML } from './components/ui.js';
import { route, startRouter } from './router.js';
import { renderJob } from './screens/job.js';
import { startOnboarding } from './screens/onboarding.js';
import { renderProfile } from './screens/profile.js';
import { renderSettings } from './screens/settings.js';
import { renderToday } from './screens/today.js';
import { renderTracker } from './screens/tracker.js';

export const state = { profile: null };

export async function refreshIdentity() {
  const p = await api.get('/api/profile');
  state.profile = p;
  setAvatar(p.avatar);
  const name = document.getElementById('me-name');
  const sub = document.getElementById('me-sub');
  if (name) name.textContent = p.name || 'Your profile';
  if (sub) {
    const bits = [p.experience_band, (p.role_families || []).join(' + ')].filter(Boolean);
    sub.textContent = bits.join(' · ') || 'not set up yet';
  }
  paintAvatars();
  return p;
}

// Shown when NOTHING was found: no claude command, no key. Deliberately not shown for
// "found but not called yet", because the result of a check lives in the process and a
// restart clears it, so an amber bar after every restart would be crying wolf.
// ponytail: the ceiling is that a backend which is present but broken says nothing here
// until you open Settings. The upgrade path is storing the last check result on disk.
export async function refreshBrainStrip() {
  const host = document.getElementById('brain-strip');
  if (!host) return;
  let brain;
  try {
    brain = (await api.get('/api/settings')).brain;
  } catch { return; }
  if (brain.active) { host.innerHTML = ''; return; }
  host.innerHTML = `<div class="brain-strip">
    <b>No brain connected.</b>
    <span>Writing is off. The hunt, the filters and the scores still run.</span>
    <span class="grow"></span>
    <button class="btn" id="brain-strip-go">Connect Claude</button></div>`;
  document.getElementById('brain-strip-go').onclick = () => {
    location.hash = '#/settings';
  };
}

export function enterApp() {
  document.getElementById('ob').classList.remove('on');
  document.getElementById('app').classList.add('on');
  unmountAllInk();
  paintLogos();
}

export function enterOnboarding(state) {
  document.getElementById('app').classList.remove('on');
  document.getElementById('ob').classList.add('on');
  startOnboarding(state);
}

route('#/today', async () => { enterApp(); await renderToday(); });
route('#/job/:id', async ({ id }) => { enterApp(); await renderJob(id); });
route('#/tracker', async () => { enterApp(); await renderTracker(); });
route('#/profile', async () => { enterApp(); await renderProfile(); });
route('#/settings', async () => { enterApp(); await renderSettings(); });

// The very first load once rendered a blank cream page: no error in the console, no
// screen switched on. A request that hangs rather than fails never reaches the catch
// below, so the page needs its own deadline.
function bootWatchdog() {
  return setTimeout(() => {
    const shown = document.getElementById('ob').classList.contains('on')
      || document.getElementById('app').classList.contains('on');
    if (shown) return;
    document.getElementById('app').classList.add('on');
    document.getElementById('scr-today').innerHTML = errorHTML(
      'The app did not answer. It may still be starting up.',
      'boot-retry',
    );
    const btn = document.getElementById('boot-retry');
    if (btn) btn.onclick = () => location.reload();
  }, 8000);
}

async function boot() {
  const watchdog = bootWatchdog();
  try {
    const ob = await api.get('/api/onboarding/state');
    await refreshIdentity();
    clearTimeout(watchdog);
    if (!ob.onboarded) {
      // Everything was done but the last click never happened, usually a reload on the
      // hunt screen. Setup is finished, so finish it rather than starting over.
      if (ob.has_profile && ob.has_chunks && ob.has_chips && ob.has_hunted) {
        await finishOnboarding();
        return;
      }
      enterOnboarding(ob);
      // Onboarding owns the screen until it completes, but the router still runs so a
      // reload mid-setup lands somewhere real rather than on a blank page.
      return;
    }
    await startRouter();
    refreshBrainStrip();
  } catch (err) {
    clearTimeout(watchdog);
    document.getElementById('app').classList.add('on');
    document.getElementById('scr-today').innerHTML = errorHTML(
      err.message || 'The app could not read its own database.',
      'boot-retry',
    );
    const btn = document.getElementById('boot-retry');
    if (btn) btn.onclick = () => location.reload();
  }
}

// Onboarding finishes by calling this rather than reloading, so the app appears
// without a white flash.
export async function finishOnboarding() {
  await api.post('/api/onboarding/complete');
  await refreshIdentity();
  enterApp();
  // Set the hash BEFORE the router starts, so setup ends on Today with exactly one
  // route resolution rather than three (which rendered the previous screen first and
  // flashed it at the user).
  history.replaceState(null, '', '#/today');
  await startRouter();
  refreshBrainStrip();
}

boot();
