// INKBLEED - shared WebGL renderer, ported from demo_scrapbook.html unchanged.
// Scoped to two pre-approved spots only: onboarding step headlines, job-kit header band.
// The coloured ramp is a DARK MODE ONLY effect, which is why both bands are dark
// surfaces. No blend mode ever sits on text over it; checks/build_guards.py fails the
// build if one appears.
import { rm } from './motion.js';

const INK_THEME = (() => {
  const hex = (h) => { const n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const bg = hex('#f5f1e8'), fg = hex('#1a1a1a');
  const clamp = (a) => a.map((v) => Math.max(0, Math.min(255, v)));
  const fillArr = clamp(bg.map((v, i) => v + fg[i]));
  const toHex = (a) => '#' + a.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
  return { bg, fg, fill: toHex(fillArr), core: '#06060f' };
})();
document.documentElement.style.setProperty('--bleed-fill', INK_THEME.fill);

function hexToRgb01(h) { const n = parseInt(h.slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; }

const INK_VERT = `attribute vec2 aPos;varying vec2 vUv;void main(){vUv=aPos*0.5+0.5;gl_Position=vec4(aPos,0.0,1.0);}`;
const INK_FRAG_PAINT = `precision highp float;varying vec2 vUv;uniform sampler2D uPrev;uniform vec2 uA,uB;
uniform float uAspect,uRadius,uStrength,uFade,uDrain,uActive;
float segDist(vec2 p,vec2 a,vec2 b){vec2 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/max(dot(ba,ba),1e-6),0.0,1.0);return length(pa-ba*h);}
void main(){float prev=texture2D(uPrev,vUv).r;vec2 p=vec2(vUv.x*uAspect,vUv.y);
float d=segDist(p,vec2(uA.x*uAspect,uA.y),vec2(uB.x*uAspect,uB.y));float f=1.0-clamp(d/uRadius,0.0,1.0);
float stamp=f*f*uStrength*uActive;gl_FragColor=vec4(clamp(prev*uFade-uDrain+stamp,0.0,1.0),0.0,0.0,1.0);}`;
const INK_FRAG_COMP = `precision highp float;varying vec2 vUv;uniform sampler2D uField;uniform vec2 uTexel,uVel,uHead;
uniform float uAspect,uDisp,uStreak;uniform vec3 uBloom,uCyan,uMag,uCore;
float fld(vec2 uv){return texture2D(uField,clamp(uv,0.0,1.0)).r;}
vec3 rampCol(float t){vec3 c=uBloom;c=mix(c,uCyan,smoothstep(0.085,0.130,t));c=mix(c,uMag,smoothstep(0.130,0.185,t));c=mix(c,uCore,smoothstep(0.185,0.265,t));return c;}
void main(){float t=fld(vUv);float a=smoothstep(0.060,0.095,t);if(a<=0.0){gl_FragColor=vec4(0.0);return;}
float gx=fld(vUv+vec2(uTexel.x,0.0))-fld(vUv-vec2(uTexel.x,0.0));float gy=fld(vUv+vec2(0.0,uTexel.y))-fld(vUv-vec2(0.0,uTexel.y));
vec2 dir=normalize(vec2(gx,gy)+vec2(1e-6));float edge=1.0-smoothstep(0.0,0.14,abs(t-0.185));
vec2 off=dir*uDisp*edge*vec2(1.0/uAspect,1.0);vec3 col=vec3(rampCol(fld(vUv+off)).r,rampCol(t).g,rampCol(fld(vUv-off)).b);
vec2 v=normalize(uVel+vec2(1e-6));vec2 rel=(vUv-uHead)*vec2(uAspect,1.0);float across=dot(rel,vec2(-v.y,v.x));float along=dot(rel,v);
float st=exp(-(across*across)/0.00012)*exp(-(along*along)/0.030)*smoothstep(0.70,0.95,t)*uStreak;
col=mix(col,vec3(0.78,1.0,1.0),clamp(st,0.0,0.34));gl_FragColor=vec4(col*a,a);}`;

export function initInk(canvas, cfg) {
  if (rm) return null;
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false })
    || canvas.getContext('experimental-webgl', { alpha: true, premultipliedAlpha: true });
  if (!gl) return null;
  const sh = (type, src) => {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.warn('[inkbleed] shader error', gl.getShaderInfoLog(s)); return null; }
    return s;
  };
  const prog = (vs, fs) => {
    const v = sh(gl.VERTEX_SHADER, vs), f = sh(gl.FRAGMENT_SHADER, fs); if (!v || !f) return null;
    const p = gl.createProgram(); gl.attachShader(p, v); gl.attachShader(p, f); gl.bindAttribLocation(p, 0, 'aPos'); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) { console.warn('[inkbleed] link error', gl.getProgramInfoLog(p)); return null; }
    const u = {}; const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) { const nm = gl.getActiveUniform(p, i).name; u[nm] = gl.getUniformLocation(p, nm); }
    return { p, u };
  };
  const paint = prog(INK_VERT, INK_FRAG_PAINT), comp = prog(INK_VERT, INK_FRAG_COMP);
  if (!paint || !comp) return null;
  const quad = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, quad);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  function makeTarget(w, h) {
    const tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return { tex, fb, w, h };
  }
  const ramp = { bloom: hexToRgb01(cfg.ramp.bloom), cyan: hexToRgb01(cfg.ramp.cyan), mag: hexToRgb01(cfg.ramp.magenta), core: hexToRgb01(cfg.ramp.core) };
  let A = null, B = null, W = 0, H = 0, aspect = 1;
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2); const r = canvas.getBoundingClientRect();
    W = Math.max(1, Math.round(r.width * dpr)); H = Math.max(1, Math.round(r.height * dpr));
    canvas.width = W; canvas.height = H; aspect = r.width / Math.max(r.height, 1);
    const fw = Math.max(2, W >> 1), fh = Math.max(2, H >> 1); A = makeTarget(fw, fh); B = makeTarget(fw, fh);
  }
  resize();
  const ro = new ResizeObserver(resize); ro.observe(canvas);
  const P = { tx: .5, ty: .5, x: .5, y: .5, px: .5, py: .5, vx: 0, vy: 1, lastMove: -1e9 };
  const host = canvas.parentElement;
  function setTarget(cx, cy) { const r = host.getBoundingClientRect(); P.tx = (cx - r.left) / r.width; P.ty = 1 - (cy - r.top) / r.height; P.lastMove = performance.now(); }
  const onMove = (e) => setTarget(e.clientX, e.clientY);
  host.addEventListener('pointermove', onMove, { passive: true });
  host.addEventListener('pointerdown', onMove, { passive: true });
  let last = performance.now(), idleT = 0, stopped = false;
  function render(dt) {
    const k = dt * 60; const now = performance.now();
    const still = (now - P.lastMove) / 1000; let active = still < 0.09 ? 1 : 0;
    if (still > cfg.idleAfter) { idleT += dt * cfg.idleSpeed; P.tx = 0.5 + 0.36 * Math.sin(idleT * 0.85); P.ty = 0.5 + 0.24 * Math.sin(idleT * 2.15); active = 1; }
    P.px = P.x; P.py = P.y; P.x += (P.tx - P.x) * Math.min(cfg.smooth * k, 1); P.y += (P.ty - P.y) * Math.min(cfg.smooth * k, 1);
    const dx = P.x - P.px, dy = P.y - P.py; if (dx * dx + dy * dy > 1e-8) { P.vx = dx; P.vy = dy; } if (dx * dx + dy * dy < 1e-9) active = 0;
    gl.bindFramebuffer(gl.FRAMEBUFFER, B.fb); gl.viewport(0, 0, B.w, B.h); gl.disable(gl.BLEND); gl.useProgram(paint.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, A.tex); gl.uniform1i(paint.u.uPrev, 0);
    gl.uniform2f(paint.u.uA, P.px, P.py); gl.uniform2f(paint.u.uB, P.x, P.y); gl.uniform1f(paint.u.uAspect, aspect);
    const spd = Math.sqrt(dx * dx + dy * dy) / Math.max(dt, 1e-4);
    gl.uniform1f(paint.u.uRadius, cfg.brush * (1 - cfg.thin * Math.min(spd / 1.4, 1)));
    gl.uniform1f(paint.u.uStrength, cfg.strength * k); gl.uniform1f(paint.u.uFade, Math.pow(cfg.fade, k));
    gl.uniform1f(paint.u.uDrain, cfg.drain * k); gl.uniform1f(paint.u.uActive, active); gl.drawArrays(gl.TRIANGLES, 0, 3);
    const t = A; A = B; B = t;
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(comp.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, A.tex); gl.uniform1i(comp.u.uField, 0);
    gl.uniform2f(comp.u.uTexel, 1 / A.w, 1 / A.h); gl.uniform2f(comp.u.uVel, P.vx, P.vy); gl.uniform2f(comp.u.uHead, P.x, P.y);
    gl.uniform1f(comp.u.uAspect, aspect); gl.uniform1f(comp.u.uDisp, cfg.disp); gl.uniform1f(comp.u.uStreak, cfg.streak);
    gl.uniform3fv(comp.u.uBloom, ramp.bloom); gl.uniform3fv(comp.u.uCyan, ramp.cyan); gl.uniform3fv(comp.u.uMag, ramp.mag); gl.uniform3fv(comp.u.uCore, ramp.core);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function frame(now) { if (stopped) return; const dt = Math.min((now - last) / 1000, 1 / 20); last = now; render(dt); requestAnimationFrame(frame); }
  requestAnimationFrame(frame);
  return {
    stop() {
      stopped = true;
      ro.disconnect();
      host.removeEventListener('pointermove', onMove);
      host.removeEventListener('pointerdown', onMove);
    },
  };
}

// White bloom -> cyan -> magenta -> near-black core. Only reads on a dark surface.
export const INK_CFG = {
  brush: 0.16, thin: 0.35, strength: 0.85, fade: 0.988, drain: 0.0022, smooth: 0.30,
  disp: 0.006, streak: 0.7, idleAfter: 2.2, idleSpeed: 1.3,
  ramp: { bloom: '#ffffff', cyan: '#7fd8d0', magenta: '#ff9fc4', core: INK_THEME.core },
};

// One handle per canvas id, so navigating away and back never stacks renderers.
const handles = new Map();

export function mountInk(canvasId) {
  if (handles.has(canvasId)) return;
  const c = document.getElementById(canvasId);
  if (!c) return;
  const h = initInk(c, INK_CFG);
  if (h) handles.set(canvasId, h);
}

export function unmountInk(canvasId) {
  const h = handles.get(canvasId);
  if (h) { h.stop(); handles.delete(canvasId); }
}

export function unmountAllInk() {
  handles.forEach((h) => h.stop());
  handles.clear();
}

export function inkHeading(text, id = 'ob-ink-canvas') {
  return `<div class="ink-band"><canvas class="ink" id="${id}"></canvas><h2>${text}</h2></div>`;
}
