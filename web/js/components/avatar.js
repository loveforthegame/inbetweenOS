// Hand-drawn layered SVG avatar. Ported from demo_scrapbook.html unchanged, except
// that the chosen parts now come from the profile in the database instead of a
// module-level literal.
import { rm } from './motion.js';

export const SKINS = ['#F2C9A4', '#DDA772', '#B07A4E', '#7E5233'];
export const HAIRS = ['crop', 'curly', 'long', 'bun'];
export const GLASSES = ['none', 'round', 'rect'];
export const SHIRTS = ['#5B8DEF', '#58B368', '#E4A03D', '#C95D8F'];
export const MOUTHS = ['smile', 'grin', 'flat'];

export const DEFAULT_AVATAR = { skin: 1, hair: 1, glasses: 1, shirt: 0, mouth: 0 };

let AV = { ...DEFAULT_AVATAR };

export function getAvatar() { return { ...AV }; }
export function setAvatar(a) { AV = { ...DEFAULT_AVATAR, ...(a || {}) }; }

export function avatarSVG(a, size, blink) {
  const skin = SKINS[a.skin], shirt = SHIRTS[a.shirt];
  const S = 'stroke="#1a1a1a" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"';
  let hair = '', glasses = '', mouth = '';
  const h = HAIRS[a.hair];
  if (h === 'crop') hair = `<path d="M31 38c1-12 9-19 19-19s18 7 19 19c-3-6-9-9-19-9s-16 3-19 9z" fill="#2A2118" ${S}/>`;
  if (h === 'curly') hair = `<g fill="#2A2118" ${S}><circle cx="35" cy="30" r="8"/><circle cx="48" cy="25" r="9"/><circle cx="62" cy="30" r="8"/><circle cx="30" cy="41" r="6"/><circle cx="67" cy="41" r="6"/></g>`;
  if (h === 'long') hair = `<path d="M30 65V42c0-13 8-22 20-22s20 9 20 22v23c0 3-4 3-5 0V47c-4 4-9 5-15 5s-11-1-15-5v18c-1 3-5 3-5 0z" fill="#2A2118" ${S}/>`;
  if (h === 'bun') hair = `<g fill="#2A2118" ${S}><circle cx="50" cy="17" r="7"/><path d="M31 40c1-11 9-18 19-18s18 7 19 18c-4-5-10-8-19-8s-15 3-19 8z"/></g>`;
  const g = GLASSES[a.glasses];
  if (g === 'round') glasses = `<g fill="none" ${S}><circle cx="41" cy="48" r="6.5"/><circle cx="59" cy="48" r="6.5"/><path d="M47.5 48h5"/></g>`;
  if (g === 'rect') glasses = `<g fill="rgba(255,255,255,.5)" ${S}><rect x="34" y="43" width="13" height="10" rx="3"/><rect x="53" y="43" width="13" height="10" rx="3"/><path d="M47 48h6" fill="none"/></g>`;
  const m = MOUTHS[a.mouth];
  if (m === 'smile') mouth = `<path d="M44 62c2 3 10 3 12 0" fill="none" ${S}/>`;
  if (m === 'grin') mouth = `<path d="M43 61c2 5 12 5 14 0z" fill="#fff" ${S}/>`;
  if (m === 'flat') mouth = `<path d="M44 63h12" fill="none" ${S}/>`;
  const eyeStyle = blink && !rm ? 'style="animation:avblink 4.2s infinite;transform-box:fill-box;transform-origin:center"' : '';
  return `<svg viewBox="0 0 100 100" width="${size}" height="${size}" role="img" aria-label="Your avatar">
    <style>@keyframes avblink{0%,94%,100%{transform:scaleY(1)}96%{transform:scaleY(.12)}}</style>
    <circle cx="50" cy="50" r="48" fill="#fefcf7" stroke="#1a1a1a" stroke-width="2"/>
    <path d="M24 96c3-16 13-24 26-24s23 8 26 24z" fill="${shirt}" ${S}/>
    <ellipse cx="50" cy="48" rx="21" ry="23" fill="${skin}" ${S}/>
    <ellipse cx="29" cy="49" rx="4" ry="5" fill="${skin}" ${S}/>
    <ellipse cx="71" cy="49" rx="4" ry="5" fill="${skin}" ${S}/>
    ${hair}
    <g ${S} fill="none"><path d="M37 41c2-2 6-2 8 0"/><path d="M55 41c2-2 6-2 8 0"/></g>
    <g fill="#1a1a1a"><circle cx="41" cy="48" r="2.2" ${eyeStyle}/><circle cx="59" cy="48" r="2.2" ${eyeStyle}/></g>
    ${glasses}${mouth}
  </svg>`;
}

export function paintAvatars(scope) {
  const root = scope || document;
  const t = root.querySelector('#av-stage'); if (t) t.innerHTML = avatarSVG(AV, 106, false);
  const s = document.getElementById('av-side'); if (s) s.innerHTML = avatarSVG(AV, 26, false);
  root.querySelectorAll('.js-av').forEach((el) => (el.innerHTML = avatarSVG(AV, el.dataset.size || 38, el.dataset.blink === '1')));
}

export const PARTS = {
  skin: SKINS.map((c) => ({ bg: c })),
  hair: [{ label: 'C' }, { label: 'U' }, { label: 'L' }, { label: 'B' }],
  glasses: [{ label: '-' }, { label: '○' }, { label: '▭' }],
  shirt: SHIRTS.map((c) => ({ bg: c })),
  mouth: [{ label: ')' }, { label: 'D' }, { label: '-' }],
};

export function buildSwatches(scope, onChange) {
  const root = scope || document;
  root.querySelectorAll('.sw-row').forEach((row) => {
    const part = row.dataset.part;
    row.innerHTML = '';
    PARTS[part].forEach((o, i) => {
      const b = document.createElement('button');
      b.className = 'sw' + (AV[part] === i ? ' sel' : '');
      b.setAttribute('aria-label', part + ' option ' + (i + 1));
      if (o.bg) b.style.background = o.bg; else b.textContent = o.label;
      b.onclick = () => {
        AV[part] = i;
        buildSwatches(root, onChange);
        paintAvatars(root);
        if (onChange) onChange(getAvatar());
      };
      row.appendChild(b);
    });
  });
}
