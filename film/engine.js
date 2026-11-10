// Minimal WebGL2 engine for the film: math, camera, HDR particles, AA lines, glyph sprites, post chain.

export const TAU = Math.PI * 2;
export const clamp = (x, a = 0, b = 1) => (x < a ? a : x > b ? b : x);
export const lerp = (a, b, t) => a + (b - a) * t;
export const ramp = (a, b, x) => clamp((x - a) / (b - a));
export const smooth = (t) => { t = clamp(t); return t * t * (3 - 2 * t); };
export const sstep = (a, b, x) => smooth((x - a) / (b - a));
export const bump = (a, b, c, d, x) => sstep(a, b, x) * (1 - sstep(c, d, x));
export const easeOutExpo = (t) => (t >= 1 ? 1 : 1 - Math.pow(2, -10 * clamp(t)));
export const easeOutCubic = (t) => 1 - Math.pow(1 - clamp(t), 3);
export const easeOutQuint = (t) => 1 - Math.pow(1 - clamp(t), 5);
export const easeInCubic = (t) => { t = clamp(t); return t * t * t; };
export const easeInOutCubic = (t) => { t = clamp(t); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };

export function mulberry(a) {
  return () => {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export function gaussian(r) {
  let u = r(); if (u < 1e-9) u = 1e-9;
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(TAU * r());
}

export const v3 = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]],
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  scale: (a, s) => [a[0] * s, a[1] * s, a[2] * s],
  mad: (a, b, s) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: (a) => Math.hypot(a[0], a[1], a[2]),
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
};

// Hermite spline through timed keys (Catmull-Rom tangents) for numbers or arrays.
export function spline(keys, t, field) {
  const n = keys.length;
  if (t <= keys[0].t) return keys[0][field];
  if (t >= keys[n - 1].t) return keys[n - 1][field];
  let i = 0;
  while (i < n - 2 && t > keys[i + 1].t) i++;
  const k0 = keys[Math.max(i - 1, 0)], k1 = keys[i], k2 = keys[i + 1], k3 = keys[Math.min(i + 2, n - 1)];
  const dt = k2.t - k1.t, u = (t - k1.t) / dt, u2 = u * u, u3 = u2 * u;
  const h00 = 2 * u3 - 3 * u2 + 1, h10 = u3 - 2 * u2 + u, h01 = -2 * u3 + 3 * u2, h11 = u3 - u2;
  const d1 = (k2.t - k0.t) || 1, d2 = (k3.t - k1.t) || 1;
  const f = (p0, p1, p2, p3) => h00 * p1 + h10 * dt * ((p2 - p0) / d1) + h01 * p2 + h11 * dt * ((p3 - p1) / d2);
  const a = k1[field];
  if (typeof a === 'number') return f(k0[field], a, k2[field], k3[field]);
  return a.map((_, j) => f(k0[field][j], k1[field][j], k2[field][j], k3[field][j]));
}

export class Camera {
  constructor(w, h) {
    this.w = w; this.h = h; this.pos = [0, 0, 5]; this.target = [0, 0, 0]; this.fov = 40; this.roll = 0;
    this.near = 0.05; this.far = 600; this.vp = new Float32Array(16); this.update();
  }
  update() {
    const f = v3.norm(v3.sub(this.target, this.pos));
    let up = [0, 1, 0];
    let r = v3.norm(v3.cross(f, up));
    let u = v3.cross(r, f);
    if (this.roll) {
      const c = Math.cos(this.roll), s = Math.sin(this.roll);
      const r2 = v3.add(v3.scale(r, c), v3.scale(u, s));
      u = v3.add(v3.scale(u, c), v3.scale(r, -s)); r = r2;
    }
    this.fwd = f; this.right = r; this.upv = u;
    const p = this.pos;
    const view = [r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0,
      -v3.dot(r, p), -v3.dot(u, p), v3.dot(f, p), 1];
    this.tanH = Math.tan(this.fov * Math.PI / 360);
    this.projScale = (this.h / 2) / this.tanH;
    const fl = 1 / this.tanH, nf = 1 / (this.near - this.far), asp = this.w / this.h;
    const proj = [fl / asp, 0, 0, 0, 0, fl, 0, 0, 0, 0, (this.far + this.near) * nf, -1, 0, 0, 2 * this.far * this.near * nf, 0];
    const o = this.vp;
    for (let c = 0; c < 4; c++) for (let rr = 0; rr < 4; rr++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += proj[k * 4 + rr] * view[c * 4 + k];
      o[c * 4 + rr] = s;
    }
  }
  // world -> [pixel x, pixel y (down), clip w]
  project(p) {
    const m = this.vp, x = p[0], y = p[1], z = p[2];
    const cx = m[0] * x + m[4] * y + m[8] * z + m[12], cy = m[1] * x + m[5] * y + m[9] * z + m[13];
    const cw = m[3] * x + m[7] * y + m[11] * z + m[15];
    return [(cx / cw * 0.5 + 0.5) * this.w, (0.5 - cy / cw * 0.5) * this.h, cw];
  }
}

// ---------------------------------------------------------------- GL helpers
export function createGL(canvas) {
  const gl = canvas.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error('WebGL2 unavailable');
  for (const e of ['EXT_color_buffer_float', 'EXT_float_blend', 'OES_texture_float_linear']) gl.getExtension(e);
  return gl;
}
export function createProgram(gl, vs, fs, name) {
  const sh = (type, src) => {
    const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`shader ${name}: ${gl.getShaderInfoLog(s)}`);
    return s;
  };
  const p = gl.createProgram();
  gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`link ${name}: ${gl.getProgramInfoLog(p)}`);
  const u = {};
  const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < n; i++) {
    const info = gl.getActiveUniform(p, i);
    u[info.name.replace(/\[0\]$/, '')] = { loc: gl.getUniformLocation(p, info.name), type: info.type };
  }
  return { p, u, name };
}
export function setUniforms(gl, prog, vals) {
  for (const k in vals) {
    const d = prog.u[k]; if (!d) continue;
    const v = vals[k];
    switch (d.type) {
      case gl.FLOAT: gl.uniform1f(d.loc, v); break;
      case gl.FLOAT_VEC2: gl.uniform2fv(d.loc, v); break;
      case gl.FLOAT_VEC3: gl.uniform3fv(d.loc, v); break;
      case gl.FLOAT_VEC4: gl.uniform4fv(d.loc, v); break;
      case gl.FLOAT_MAT4: gl.uniformMatrix4fv(d.loc, false, v); break;
      default: gl.uniform1i(d.loc, v);
    }
  }
}
export function createRT(gl, w, h) {
  w = Math.max(1, Math.floor(w)); h = Math.max(1, Math.floor(h));
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, tex);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const fb = gl.createFramebuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('RGBA16F render target unsupported');
  gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
  return { tex, fb, w, h };
}

// ---------------------------------------------------------------- particles
const PAL = `
uniform vec3 uPal[4];
vec3 pal(float h){ h=clamp(h,0.,1.)*3.; return h<1.?mix(uPal[0],uPal[1],h):(h<2.?mix(uPal[1],uPal[2],h-1.):mix(uPal[2],uPal[3],h-2.)); }`;

const PART_VS = `#version 300 es
layout(location=0) in vec4 aPos;
layout(location=1) in vec2 aAttr;
layout(location=2) in vec4 aSeed;
uniform mat4 uVP; uniform float uTime,uProj,uFocus,uAperture,uSize,uTurb,uBright,uTwinkle,uMirror,uFloorY;
${PAL}
out vec3 vCol; out float vBlur;
void main(){
  vec3 p=aPos.xyz; float I=aPos.w;
  vec3 q=p*0.9+aSeed.xyz*6.2831;
  p+=uTurb*vec3(sin(q.y*1.3+uTime*0.7),sin(q.z*1.1+uTime*0.55+1.7),sin(q.x*1.2+uTime*0.63+3.1));
  if(uMirror>0.5) p.y=2.*uFloorY-p.y;
  vec4 cp=uVP*vec4(p,1.);
  float depth=cp.w;
  if(I<=0.0005||depth<0.06){ gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; vCol=vec3(0.); vBlur=0.; return; }
  float base=aAttr.y*uSize*(0.55+0.9*aSeed.x)*uProj/depth;
  float coc=uAperture*abs(depth-uFocus)/depth;
  float d=sqrt(base*base+coc*coc);
  float dd=clamp(d,1.7,110.);
  // energy conservation, softened so bokeh discs stay visible
  float e=pow(min(1.,(base*base)/(dd*dd)),0.7);
  float tw=1.+uTwinkle*sin(uTime*(1.5+5.*aSeed.z)+aSeed.w*6.2831);
  vCol=pal(aAttr.x)*I*uBright*e*tw;
  vBlur=clamp((coc-2.)/7.,0.,1.);
  gl_Position=cp; gl_PointSize=dd;
}`;
const PART_FS = `#version 300 es
precision highp float;
in vec3 vCol; in float vBlur; out vec4 o;
void main(){
  vec2 d=gl_PointCoord*2.-1.; float r2=dot(d,d); if(r2>1.) discard;
  float g=exp(-r2*3.6);
  float disc=smoothstep(1.,0.78,sqrt(r2))*(0.55+0.5*r2);
  o=vec4(vCol*mix(g,disc*0.5,vBlur),1.);
}`;

export class Particles {
  constructor(gl, N, seed) {
    this.gl = gl; this.N = N; this.data = new Float32Array(N * 6);
    this.vao = gl.createVertexArray(); gl.bindVertexArray(this.vao);
    this.buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 24, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 24, 16);
    const sb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, sb);
    gl.bufferData(gl.ARRAY_BUFFER, seed, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 4, gl.FLOAT, false, 0, 0);
    gl.bindVertexArray(null);
    this.prog = createProgram(gl, PART_VS, PART_FS, 'particles');
  }
  upload() { const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.data); }
  draw(u) {
    const gl = this.gl; gl.useProgram(this.prog.p); setUniforms(gl, this.prog, u);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.POINTS, 0, this.N);
  }
}

// ---------------------------------------------------------------- lines (instanced, screen-space expanded, AA)
const LINE_VS = `#version 300 es
layout(location=0) in vec3 aA;
layout(location=1) in vec3 aB;
layout(location=2) in vec4 aCol;
layout(location=3) in vec2 aEx;
uniform mat4 uVP; uniform vec2 uRes; uniform float uFocus,uAperture,uPersp,uMirror,uFloorY,uBright;
out vec3 vCol; out float vD; out float vHW; out float vSoft;
void main(){
  float end=float(gl_VertexID>>1), side=float(gl_VertexID&1)*2.-1.;
  vec3 A=aA,B=aB; if(uMirror>0.5){ A.y=2.*uFloorY-A.y; B.y=2.*uFloorY-B.y; }
  vec4 a=uVP*vec4(A,1.), b=uVP*vec4(B,1.);
  float nw=0.04;
  vCol=vec3(0.); vD=0.; vHW=0.; vSoft=0.;
  if(a.w<nw&&b.w<nw){ gl_Position=vec4(2.,2.,2.,1.); return; }
  if(a.w<nw) a=mix(a,b,(nw-a.w)/(b.w-a.w)); else if(b.w<nw) b=mix(b,a,(nw-b.w)/(a.w-b.w));
  vec2 sa=a.xy/a.w*uRes*.5, sb=b.xy/b.w*uRes*.5;
  vec2 dir=sb-sa; float len=length(dir); dir=len>1e-4?dir/len:vec2(1.,0.);
  vec2 nrm=vec2(-dir.y,dir.x);
  vec4 c=end<.5?a:b; vec2 s=end<.5?sa:sb;
  float depth=c.w;
  float w=aEx.y*mix(1.,uFocus/depth,uPersp);
  float coc=uAperture*abs(depth-uFocus)/depth*uPersp;
  float we=max(w,1.);
  float wb=min(sqrt(we*we+coc*coc),80.);
  float hw=wb*.5+1.;
  s+=nrm*side*hw;
  gl_Position=vec4(s/(uRes*.5)*c.w,c.z,c.w);
  vD=side*hw; vHW=wb*.5; vSoft=max(wb-we,0.)*.5;
  vCol=aCol.rgb*(end<.5?aCol.a:aEx.x)*uBright*min(w,1.)*(we/wb);
}`;
const LINE_FS = `#version 300 es
precision highp float;
in vec3 vCol; in float vD; in float vHW; in float vSoft; out vec4 o;
void main(){ float a=clamp((vHW+.5-abs(vD))/(1.+vSoft),0.,1.); o=vec4(vCol*a,1.); }`;

export class Lines {
  constructor(gl, cap) {
    this.gl = gl; this.cap = cap; this.d = new Float32Array(cap * 12); this.n = 0;
    this.vao = gl.createVertexArray(); gl.bindVertexArray(this.vao);
    this.buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER, this.d.byteLength, gl.DYNAMIC_DRAW);
    const at = [[0, 3, 0], [1, 3, 12], [2, 4, 24], [3, 2, 40]];
    for (const [loc, size, off] of at) {
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 48, off); gl.vertexAttribDivisor(loc, 1);
    }
    gl.bindVertexArray(null);
    this.prog = createProgram(gl, LINE_VS, LINE_FS, 'lines');
    this.dirty = false;
  }
  reset() { this.n = 0; this.dirty = true; }
  seg(ax, ay, az, bx, by, bz, r, g, b, ia, ib, w) {
    if (this.n >= this.cap || (ia <= 0.0005 && ib <= 0.0005)) return;
    const d = this.d, o = this.n * 12;
    d[o] = ax; d[o + 1] = ay; d[o + 2] = az; d[o + 3] = bx; d[o + 4] = by; d[o + 5] = bz;
    d[o + 6] = r; d[o + 7] = g; d[o + 8] = b; d[o + 9] = ia; d[o + 10] = ib; d[o + 11] = w;
    this.n++; this.dirty = true;
  }
  draw(u) {
    if (!this.n) return;
    const gl = this.gl;
    if (this.dirty) { gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.d.subarray(0, this.n * 12)); this.dirty = false; }
    gl.useProgram(this.prog.p); setUniforms(gl, this.prog, u);
    gl.bindVertexArray(this.vao); gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, this.n);
  }
}

// ---------------------------------------------------------------- glyph sprites
const SPR_VS = `#version 300 es
layout(location=0) in vec4 aP;
layout(location=1) in vec4 aQ;
uniform mat4 uVP; uniform float uProj,uFocus,uAperture,uBright;
${PAL}
out vec3 vCol; out vec2 vCell; out vec2 vRot; out float vScale; out float vBias;
void main(){
  vec4 cp=uVP*vec4(aP.xyz,1.); float depth=cp.w;
  vCol=vec3(0.); vCell=vec2(0.); vRot=vec2(1.,0.); vScale=1.; vBias=0.;
  if(aQ.z<=0.001||depth<0.15){ gl_Position=vec4(2.,2.,2.,1.); gl_PointSize=1.; return; }
  float s=max(aP.w*uProj/depth,2.);
  float coc=uAperture*abs(depth-uFocus)/depth;
  float d=min(s*1.42+coc,320.);
  gl_Position=cp; gl_PointSize=d;
  vCell=vec2(mod(aQ.x,8.),floor(aQ.x/8.)); vRot=vec2(cos(aQ.y),sin(aQ.y));
  vScale=d/s; vBias=log2(1.+coc*0.45);
  float k=s*1.42/d;
  vCol=pal(aQ.w)*aQ.z*uBright*pow(k,1.3);
}`;
const SPR_FS = `#version 300 es
precision highp float;
uniform sampler2D uAtlas;
in vec3 vCol; in vec2 vCell; in vec2 vRot; in float vScale; in float vBias; out vec4 o;
void main(){
  vec2 pc=(gl_PointCoord-.5)*vScale;
  pc=vec2(pc.x*vRot.x-pc.y*vRot.y,pc.x*vRot.y+pc.y*vRot.x)+.5;
  if(pc.x<0.02||pc.x>.98||pc.y<0.02||pc.y>.98) discard;
  float a=texture(uAtlas,(vCell+pc)/8.,vBias).a;
  o=vec4(vCol*a,1.);
}`;

export class Sprites {
  constructor(gl, cap, atlasCanvas) {
    this.gl = gl; this.cap = cap; this.data = new Float32Array(cap * 8); this.n = 0;
    this.vao = gl.createVertexArray(); gl.bindVertexArray(this.vao);
    this.buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf);
    gl.bufferData(gl.ARRAY_BUFFER, this.data.byteLength, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 32, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 32, 16);
    gl.bindVertexArray(null);
    this.tex = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, this.tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, atlasCanvas);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    this.prog = createProgram(gl, SPR_VS, SPR_FS, 'sprites');
  }
  upload() {
    if (!this.n) return;
    const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.data.subarray(0, this.n * 8));
  }
  draw(u) {
    if (!this.n) return;
    const gl = this.gl; gl.useProgram(this.prog.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.tex); gl.uniform1i(this.prog.u.uAtlas.loc, 0);
    setUniforms(gl, this.prog, u);
    gl.bindVertexArray(this.vao); gl.drawArrays(gl.POINTS, 0, this.n);
  }
}

// ---------------------------------------------------------------- post chain
const FS_VS = `#version 300 es
out vec2 vUv;
void main(){ vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2)); vUv=p; gl_Position=vec4(p*2.-1.,0.,1.); }`;
const HEAD = `#version 300 es
precision highp float; precision highp sampler2D;
in vec2 vUv; out vec4 o;
`;

const BG_FS = HEAD + `
uniform vec3 uCamR,uCamU,uCamF,uCamPos;
uniform float uTanH,uAspect,uTime,uNebAmt,uNebScale,uBand,uStars,uFloor,uFloorY,uPool,uHaze,uWarp,uGlowRad;
uniform vec3 uNebA,uNebB,uNebC,uBandN,uGlow,uGlowCol,uPoolCol,uHazeCol,uWarpC;
float h13(vec3 p){ p=fract(p*.1031); p+=dot(p,p.zyx+31.32); return fract((p.x+p.y)*p.z); }
float n3(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f);
  return mix(mix(mix(h13(i),h13(i+vec3(1,0,0)),f.x),mix(h13(i+vec3(0,1,0)),h13(i+vec3(1,1,0)),f.x),f.y),
             mix(mix(h13(i+vec3(0,0,1)),h13(i+vec3(1,0,1)),f.x),mix(h13(i+vec3(0,1,1)),h13(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fbm(vec3 p){ float a=.5,s=0.; for(int i=0;i<5;i++){ s+=a*n3(p); p=p*2.02+vec3(7.1,3.3,5.7); a*=.5; } return s; }
vec3 starLayer(vec3 rd,float sc,float thr){
  vec3 p=rd*sc; vec3 ip=floor(p),fp=fract(p)-.5; float h=h13(ip); if(h<thr) return vec3(0.);
  vec3 off=(vec3(h13(ip+1.7),h13(ip+4.1),h13(ip+9.3))-.5)*.6; float d=length(fp-off);
  float b=smoothstep(.17,0.,d)*(h-thr)/(1.-thr);
  float tw=.75+.25*sin(uTime*(1.+4.*h13(ip+2.3))+h*40.);
  return mix(vec3(1.,.82,.62),vec3(.7,.82,1.),h13(ip+5.5))*b*b*tw*3.;
}
vec3 sky(vec3 d){
  float band=uBand*exp(-pow(dot(d,uBandN)/.2,2.));
  vec3 q=d*uNebScale*2.2; float t=uTime*.012;
  float w=fbm(q+vec3(0.,t,0.));
  vec3 q2=q*1.5+vec3(w*2.4,-w*1.6,w*1.9)+vec3(3.1,1.7,-2.2);
  float n1=fbm(q2+vec3(t*1.3,0.,0.));
  float n2=fbm(q2*2.3+vec3(n1*1.7,5.2-t,1.3));
  float dn=smoothstep(.38,.82,n1), f=smoothstep(.42,.86,n2);
  vec3 c=uNebA*dn*dn*1.3+uNebB*f*(.35+.65*dn)+uNebC*pow(w,3.)*2.2;
  c*=.3+.7*smoothstep(.25,.7,n2*.55+w*.6);
  c*=(1.+band*1.0)*uNebAmt;
  if(uStars>0.001) c+=(starLayer(d,90.,.86)+starLayer(d,150.,.8)*.6)*uStars*(1.+band*2.);
  return c;
}
void main(){
  vec2 ndc=vUv*2.-1.;
  vec3 rd=normalize(uCamF+uCamR*ndc.x*uTanH*uAspect+uCamU*ndc.y*uTanH);
  vec3 col;
  if(uFloor>0.001&&rd.y<-0.002){
    float ft=(uFloorY-uCamPos.y)/rd.y; vec3 hp=uCamPos+rd*ft; float dist=length(hp.xz);
    float fres=.1+.9*pow(1.-abs(rd.y),4.);
    vec3 fc=sky(vec3(rd.x,-rd.y,rd.z))*fres*.6;
    fc+=uPoolCol*uPool*exp(-dist*dist/13.)*(.45+.55*fres);
    col=uFloor<.999?mix(sky(rd),fc,uFloor):fc;
  } else col=sky(rd);
  col+=uHazeCol*uHaze*exp(-abs(rd.y)*9.);
  vec2 gc=(vUv-uGlow.xy)*vec2(uAspect,1.);
  col+=uGlowCol*uGlow.z*exp(-pow(length(gc)/uGlowRad,1.4));
  if(uWarp>0.001){
    vec2 c=(vUv-.5)*vec2(uAspect,1.); float r=length(c),a=atan(c.y,c.x);
    float s=n3(vec3(cos(a)*34.,sin(a)*34.,r*1.1-uTime*5.));
    s=pow(s,6.)*smoothstep(0.02,.6,r)*2.5;
    col+=uWarpC*s*uWarp;
  }
  o=vec4(col,1.);
}`;

const TRAIL_FS = HEAD + `
uniform sampler2D uLayer,uPrev; uniform float uK;
void main(){ o=vec4(max(texture(uLayer,vUv).rgb,texture(uPrev,vUv).rgb*uK),1.); }`;

const COMPOSE_FS = HEAD + `
uniform sampler2D uBg,uLayer,uOv; uniform float uOvOn,uOvGain;
void main(){
  vec3 c=texture(uBg,vUv).rgb+texture(uLayer,vUv).rgb;
  if(uOvOn>.5){ vec4 ov=texture(uOv,vec2(vUv.x,1.-vUv.y));
    if(ov.a>.002){ vec3 s=pow(ov.rgb/ov.a,vec3(2.2)); c=c*(1.-ov.a*.92)+s*ov.a*uOvGain; } }
  o=vec4(min(c,vec3(80.)),1.);
}`;

const MB_FS = HEAD + `
uniform sampler2D uSrc; uniform vec3 uCamR,uCamU,uCamF,uPR,uPU,uPF; uniform float uTanH,uPTanH,uAspect,uAmt,uFrame;
float h12(vec2 p){ vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
void main(){
  vec2 ndc=vUv*2.-1.;
  vec3 rd=uCamF+uCamR*ndc.x*uTanH*uAspect+uCamU*ndc.y*uTanH;
  vec2 pn=vec2(dot(rd,uPR)/(uPTanH*uAspect),dot(rd,uPU)/uPTanH)/max(dot(rd,uPF),1e-3);
  vec2 vel=(ndc-pn)*.5*uAmt;
  float l=length(vel*vec2(uAspect,1.)); if(l>.07) vel*=.07/l;
  float j=h12(gl_FragCoord.xy+uFrame*5.3)-.5; vec3 acc=vec3(0.);
  for(int i=0;i<12;i++){ acc+=texture(uSrc,vUv+vel*((float(i)+.5+j)/12.-.5)).rgb; }
  o=vec4(acc/12.,1.);
}`;

const DOWN = `
vec3 down13(sampler2D t,vec2 uv,vec2 px){
  vec3 a=texture(t,uv+px*vec2(-2,2)).rgb,b=texture(t,uv+px*vec2(0,2)).rgb,c=texture(t,uv+px*vec2(2,2)).rgb;
  vec3 d=texture(t,uv+px*vec2(-2,0)).rgb,e=texture(t,uv).rgb,f=texture(t,uv+px*vec2(2,0)).rgb;
  vec3 g=texture(t,uv+px*vec2(-2,-2)).rgb,h=texture(t,uv+px*vec2(0,-2)).rgb,i=texture(t,uv+px*vec2(2,-2)).rgb;
  vec3 j=texture(t,uv+px*vec2(-1,1)).rgb,k=texture(t,uv+px*vec2(1,1)).rgb,l=texture(t,uv+px*vec2(-1,-1)).rgb,m=texture(t,uv+px*vec2(1,-1)).rgb;
  return e*.125+(a+c+g+i)*.03125+(b+d+f+h)*.0625+(j+k+l+m)*.125;
}`;
const PREF_FS = HEAD + DOWN + `
uniform sampler2D uSrc; uniform vec2 uPx; uniform float uThr;
void main(){
  vec3 c=down13(uSrc,vUv,uPx); float br=max(c.r,max(c.g,c.b)); float knee=uThr*.6;
  float soft=clamp(br-uThr+knee,0.,2.*knee); soft=soft*soft/(4.*knee+1e-4);
  o=vec4(c*max(soft,br-uThr)/max(br,1e-4),1.);
}`;
const DOWN_FS = HEAD + DOWN + `
uniform sampler2D uSrc; uniform vec2 uPx;
void main(){ o=vec4(down13(uSrc,vUv,uPx),1.); }`;
const UP_FS = HEAD + `
uniform sampler2D uSrc,uAdd; uniform vec2 uPx;
void main(){
  vec3 s=(texture(uSrc,vUv+uPx*vec2(-1,1)).rgb+texture(uSrc,vUv+uPx*vec2(1,1)).rgb+texture(uSrc,vUv+uPx*vec2(-1,-1)).rgb+texture(uSrc,vUv+uPx*vec2(1,-1)).rgb)*.0625
    +(texture(uSrc,vUv+uPx*vec2(0,1)).rgb+texture(uSrc,vUv+uPx*vec2(0,-1)).rgb+texture(uSrc,vUv+uPx*vec2(-1,0)).rgb+texture(uSrc,vUv+uPx*vec2(1,0)).rgb)*.125
    +texture(uSrc,vUv).rgb*.25;
  o=vec4(texture(uAdd,vUv).rgb+s,1.);
}`;
const RAYS_FS = HEAD + `
uniform sampler2D uSrc; uniform vec2 uLight; uniform float uFrame;
float h12(vec2 p){ vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
void main(){
  const int N=44;
  vec2 d=(uLight-vUv)/float(N)*.92; vec2 uv=vUv+d*h12(gl_FragCoord.xy+uFrame*3.7);
  vec3 acc=vec3(0.); float w=1.,ws=0.;
  for(int i=0;i<N;i++){ acc+=texture(uSrc,uv).rgb*w; ws+=w; w*=.965; uv+=d; }
  o=vec4(acc/ws,1.);
}`;
const STREAK_FS = HEAD + `
uniform sampler2D uSrc; uniform vec2 uStep;
void main(){
  vec3 acc=vec3(0.); float ws=0.;
  for(int i=-12;i<=12;i++){ float w=exp(-float(i*i)/52.); acc+=texture(uSrc,vUv+uStep*float(i)).rgb*w; ws+=w; }
  o=vec4(acc/ws,1.);
}`;
const FINAL_FS = HEAD + `
uniform sampler2D uScene,uBloomT,uRaysT,uStreakT;
uniform float uBloom,uRays,uStreak,uCA,uExposure,uFlash,uFade,uVig,uGrain,uFrame,uBars,uAspect;
uniform vec4 uShock; uniform vec3 uStreakTint,uLift;
float h12(vec2 p){ vec3 p3=fract(vec3(p.xyx)*.1031); p3+=dot(p3,p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
vec3 aces(vec3 x){ return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.); }
void main(){
  vec2 uv=vec2(vUv.x,1.-vUv.y);              // flip so readPixels rows come out top-down
  vec2 asp=vec2(uAspect,1.);
  vec2 sc=(uv-uShock.xy)*asp; float sd=length(sc);
  float ring=exp(-pow((sd-uShock.z)/.06,2.));
  uv-=sc/max(sd,1e-4)*ring*uShock.w/asp;
  vec2 c=(uv-.5)*asp; float r2=dot(c,c);
  vec2 uvd=.5+(uv-.5)*(1.+.035*r2)/1.036;
  vec2 dir=uvd-.5; float ca=uCA*(.25+r2*1.6);
  vec3 col=vec3(texture(uScene,uvd+dir*ca).r,texture(uScene,uvd).g,texture(uScene,uvd-dir*ca).b);
  vec3 bl=vec3(texture(uBloomT,uvd+dir*ca*1.5).r,texture(uBloomT,uvd).g,texture(uBloomT,uvd-dir*ca*1.5).b);
  col+=bl*uBloom;
  col+=texture(uRaysT,uvd).rgb*uRays;
  col+=texture(uStreakT,uvd).rgb*uStreak*uStreakTint;
  col*=uExposure;
  col+=uFlash*vec3(1.,.92,.8);
  float v=smoothstep(1.3,.28,length(c*vec2(.82,1.2)));
  col*=mix(1.,v,uVig);
  col=aces(col);
  col=pow(col,vec3(1./2.2));
  float l=dot(col,vec3(.2126,.7152,.0722));
  col=mix(vec3(l),col,1.1);
  col+=uLift*(1.-l)*(1.-l);
  col=mix(col,col*col*(3.-2.*col),.3);
  float g=h12(gl_FragCoord.xy+vec2(uFrame*37.,uFrame*17.))-.5;
  col+=g*uGrain*(1.-.6*l);
  col*=smoothstep(.5-uBars,.5-uBars-.0018,abs(vUv.y-.5));
  o=vec4(clamp(col*uFade,0.,1.),1.);
}`;

export class Post {
  constructor(gl, W, H) {
    this.gl = gl; this.W = W; this.H = H;
    this.bg = createRT(gl, W / 2, H / 2);
    this.layer = createRT(gl, W, H);
    this.trail = [createRT(gl, W, H), createRT(gl, W, H)]; this.ti = 0;
    this.scene = createRT(gl, W, H);
    this.sceneB = createRT(gl, W, H);
    this.down = []; this.up = [];
    let w = W / 2, h = H / 2;
    for (let i = 0; i < 6; i++) { this.down.push(createRT(gl, w, h)); this.up.push(createRT(gl, w, h)); w /= 2; h /= 2; }
    this.rays = createRT(gl, W / 4, H / 4);
    this.st = [createRT(gl, W / 8, H / 8), createRT(gl, W / 8, H / 8)];
    const mk = (fs, n) => createProgram(gl, FS_VS, fs, n);
    this.pBg = mk(BG_FS, 'bg'); this.pTrail = mk(TRAIL_FS, 'trail'); this.pCompose = mk(COMPOSE_FS, 'compose');
    this.pPref = mk(PREF_FS, 'prefilter'); this.pDown = mk(DOWN_FS, 'down'); this.pUp = mk(UP_FS, 'up');
    this.pRays = mk(RAYS_FS, 'rays'); this.pStreak = mk(STREAK_FS, 'streak'); this.pFinal = mk(FINAL_FS, 'final'); this.pMB = mk(MB_FS, 'motionblur');
    this.empty = gl.createVertexArray();
  }
  pass(prog, target, uniforms, textures) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, target ? target.fb : null);
    gl.viewport(0, 0, target ? target.w : this.W, target ? target.h : this.H);
    gl.useProgram(prog.p);
    let unit = 0;
    for (const k in textures) {
      gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, textures[k]);
      if (prog.u[k]) gl.uniform1i(prog.u[k].loc, unit);
      unit++;
    }
    setUniforms(gl, prog, uniforms);
    gl.bindVertexArray(this.empty); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  clearTrail() {
    const gl = this.gl;
    for (const t of this.trail) { gl.bindFramebuffer(gl.FRAMEBUFFER, t.fb); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT); }
  }
  background(u) { this.pass(this.pBg, this.bg, u, {}); }
  drawLayer(fn) {
    const gl = this.gl;
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.layer.fb); gl.viewport(0, 0, this.W, this.H);
    gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    fn();
    gl.disable(gl.BLEND);
  }
  trailPass(k) {
    const prev = this.trail[this.ti]; this.ti ^= 1;
    this.pass(this.pTrail, this.trail[this.ti], { uK: k }, { uLayer: this.layer.tex, uPrev: prev.tex });
  }
  finish(S, ovTex, frame) {
    const gl = this.gl;
    const mb = S.mb > 0.004;
    this.pass(this.pCompose, mb ? this.sceneB : this.scene, { uOvOn: S.ovOn ? 1 : 0, uOvGain: S.ovGain },
      { uBg: this.bg.tex, uLayer: this.trail[this.ti].tex, uOv: ovTex });
    if (mb) this.pass(this.pMB, this.scene, { ...S.mbU, uFrame: frame }, { uSrc: this.sceneB.tex });
    // bloom pyramid
    this.pass(this.pPref, this.down[0], { uPx: [1 / this.W, 1 / this.H], uThr: S.thr }, { uSrc: this.scene.tex });
    for (let i = 1; i < 6; i++) {
      const s = this.down[i - 1];
      this.pass(this.pDown, this.down[i], { uPx: [1 / s.w, 1 / s.h] }, { uSrc: s.tex });
    }
    let src = this.down[5];
    for (let i = 4; i >= 0; i--) {
      this.pass(this.pUp, this.up[i], { uPx: [1 / src.w, 1 / src.h] }, { uSrc: src.tex, uAdd: this.down[i].tex });
      src = this.up[i];
    }
    if (S.rays > 0.003) this.pass(this.pRays, this.rays, { uLight: S.light, uFrame: frame }, { uSrc: this.down[1].tex });
    if (S.streak > 0.003) {
      this.pass(this.pStreak, this.st[0], { uStep: [1.6 / this.st[0].w, 0] }, { uSrc: this.down[2].tex });
      this.pass(this.pStreak, this.st[1], { uStep: [5.5 / this.st[0].w, 0] }, { uSrc: this.st[0].tex });
    }
    this.pass(this.pFinal, null, {
      uBloom: S.bloom, uRays: S.rays > 0.003 ? S.rays : 0, uStreak: S.streak > 0.003 ? S.streak : 0, uCA: S.ca,
      uExposure: S.exposure, uFlash: S.flash, uFade: S.fade, uVig: S.vig, uGrain: S.grain, uFrame: frame,
      uBars: S.bars, uAspect: this.W / this.H, uShock: S.shock, uStreakTint: S.streakTint, uLift: [0.0, 0.006, 0.02],
    }, { uScene: this.scene.tex, uBloomT: this.up[0].tex, uRaysT: this.rays.tex, uStreakT: this.st[1].tex });
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }
}
