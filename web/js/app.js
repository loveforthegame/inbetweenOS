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

export function enterApp() {
  document.getElementById('ob').classList.remove('on');
  document.getElementById('app').classList.add('on');
  unmountAllInk();
  paintLogos();
}

export function enterOnboarding() {
  document.getElementById('app').classList.remove('on');
  document.getElementById('ob').classList.add('on');
  startOnboarding();
}

route('#/today', async () => { enterApp(); await renderToday(); });
route('#/job/:id', async ({ id }) => { enterApp(); await renderJob(id); });
route('#/tracker', async () => { enterApp(); await renderTracker(); });
route('#/profile', async () => { enterApp(); await renderProfile(); });
route('#/settings', async () => { enterApp(); await renderSettings(); });

async function boot() {
  try {
    const ob = await api.get('/api/onboarding/state');
    await refreshIdentity();
    if (!ob.onboarded) {
      enterOnboarding();
      // Onboarding owns the screen until it completes, but the router still runs so a
      // reload mid-setup lands somewhere real rather than on a blank page.
      return;
    }
    await startRouter();
  } catch (err) {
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
}

boot();
