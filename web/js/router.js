// Real routing: the URL is the state. Back button works, a job kit is linkable,
// and a reload lands where you were. The demo swapped classes on click and had no
// history at all.

const routes = [];
let current = null;

export function route(pattern, handler) {
  // '#/job/:id' -> /^#\/job\/([^/]+)$/
  const rx = new RegExp('^' + pattern.replace(/:[a-zA-Z]+/g, '([^/]+)').replace(/\//g, '\\/') + '$');
  const names = (pattern.match(/:[a-zA-Z]+/g) || []).map((s) => s.slice(1));
  routes.push({ rx, names, handler, pattern });
}

export function go(hash, replace = false) {
  const target = hash.startsWith('#') ? hash : '#' + hash;
  if (location.hash === target) return resolve();
  if (replace) history.replaceState(null, '', target);
  else location.hash = target;
}

export function screenOf(hash) {
  const m = (hash || location.hash).match(/^#\/([a-z]+)/);
  return m ? m[1] : 'today';
}

export async function resolve() {
  const hash = location.hash || '#/today';
  for (const r of routes) {
    const m = hash.match(r.rx);
    if (!m) continue;
    const params = {};
    r.names.forEach((n, i) => (params[n] = decodeURIComponent(m[i + 1])));
    current = r.pattern;
    showScreen(screenOf(hash));
    await r.handler(params);
    return;
  }
  // No route matched: an old bookmark, a typo, or a job id with no job. replaceState
  // does not fire hashchange, so falling back has to resolve again by hand. Without
  // that, the page stayed blank with the URL silently rewritten, which is the worst
  // possible version of "not found".
  history.replaceState(null, '', '#/today');
  await resolve();
}

function showScreen(name) {
  document.querySelectorAll('.screen').forEach((s) => s.classList.remove('on'));
  const el = document.getElementById('scr-' + name);
  if (el) el.classList.add('on');
  // The job kit is reached from Today, so Today stays lit in the nav while you are in it.
  const navFor = name === 'job' ? 'today' : name;
  document.querySelectorAll('.nav-btn').forEach((b) => b.classList.toggle('active', b.dataset.screen === navFor));
  window.scrollTo({ top: 0 });
}

export function startRouter() {
  window.addEventListener('hashchange', resolve);
  document.querySelectorAll('[data-screen]').forEach((b) => {
    b.addEventListener('click', () => go('#/' + b.dataset.screen));
    // A native <button> already fires click on Enter, so adding this to one would
    // navigate twice. Only the role="button" div in the sidebar needs it.
    if (b.tagName !== 'BUTTON') {
      b.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          go('#/' + b.dataset.screen);
        }
      });
    }
  });
  return resolve();
}

export function currentRoute() {
  return current;
}
