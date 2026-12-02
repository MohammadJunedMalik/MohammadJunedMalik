"""Render the Venom Flow hero GIF (tendrils -> JUNED wordmark -> spider emblem) via WebGL2."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parent / "assets_src"
OUT_GIF = ROOT / "assets" / "venom-hero.gif"

CARD_W = 680
CARD_H = 360
PAD_X = 17
PAD_Y = 16
PANEL_W = CARD_W - PAD_X * 2  # 646
PANEL_H = CARD_H - PAD_Y * 2  # 328
RENDER_SCALE = 2
SHADER_W = PANEL_W * RENDER_SCALE
SHADER_H = PANEL_H * RENDER_SCALE

BG_OUTER = (5, 7, 10)
BORDER_COL = (43, 52, 66)

DURATION_SEC = 10.4
FPS = 11
NUM_FRAMES = int(round(DURATION_SEC * FPS))

VERTEX_SHADER = """#version 300 es
in vec2 aPos;
out vec2 vUv;
void main() {
    vUv = vec2(aPos.x * 0.5 + 0.5, 0.5 - aPos.y * 0.5);
    gl_Position = vec4(aPos, 0.0, 1.0);
}
"""

FRAGMENT_SHADER = """#version 300 es
precision highp float;

in vec2 vUv;
out vec4 fragColor;

uniform vec2 uResolution;
uniform float uTime;
uniform float uAnimTime;
uniform float uSheen;
uniform float uEndFade;

uniform sampler2D uWordmarkSdf;
uniform sampler2D uWordmarkRef;
uniform sampler2D uSpiderSdf;
uniform sampler2D uSpiderRef;

float revStep(float hi, float lo, float x) {
    return 1.0 - smoothstep(lo, hi, x);
}

float hash21(vec2 p) {
    p = fract(p * vec2(127.1, 311.7));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm3(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 m = mat2(0.80, 0.60, -0.60, 0.80);
    for (int i = 0; i < 3; i++) {
        v += a * noise(p);
        p = m * p * 2.04 + vec2(13.7, 29.3);
        a *= 0.5;
    }
    return v;
}

float ridgedFbm(vec2 p) {
    float v = 0.0;
    float a = 0.55;
    mat2 m = mat2(0.82, -0.57, 0.57, 0.82);
    for (int i = 0; i < 3; i++) {
        float n = 1.0 - abs(noise(p) * 2.0 - 1.0);
        v += a * (n * n);
        p = m * p * 2.13 + vec2(7.1, 19.4);
        a *= 0.48;
    }
    return v;
}

vec2 getFit16x9UV(vec2 px, float fillFrac) {
    float targetAspect = 16.0 / 9.0;
    float viewAspect = uResolution.x / max(uResolution.y, 1.0);
    vec2 box;
    if (viewAspect >= targetAspect) {
        box.y = uResolution.y * fillFrac;
        box.x = box.y * targetAspect;
    } else {
        box.x = uResolution.x * fillFrac;
        box.y = box.x / targetAspect;
    }
    vec2 center = uResolution * 0.5;
    return (px - center) / max(box, vec2(1.0)) + 0.5;
}

float inUnitBox(vec2 u) {
    vec2 s = step(vec2(0.0), u) * step(u, vec2(1.0));
    return s.x * s.y;
}

vec4 sampleWordmarkData(vec2 uvW) {
    if (inUnitBox(uvW) < 0.5) return vec4(0.0, 0.0, 1.0, 0.0);
    return texture(uWordmarkSdf, uvW);
}

vec4 sampleSpiderData(vec2 uvS) {
    if (inUnitBox(uvS) < 0.5) return vec4(0.0, 0.0, 1.0, 0.0);
    return texture(uSpiderSdf, uvS);
}

vec4 evalSymbiote(vec2 uv, float t, float liveT) {
    vec2 px = uv * uResolution;
    vec2 p = (px - 0.5 * uResolution) / max(min(uResolution.x, uResolution.y), 1.0);

    vec2 uvW = getFit16x9UV(px, 0.96);
    vec2 uvS = getFit16x9UV(px, 0.97);
    vec4 wData = sampleWordmarkData(uvW);
    vec4 sData = sampleSpiderData(uvS);

    float sdfW = (wData.r - 0.5) * 2.0;
    float sdfS = (sData.r - 0.5) * 2.0;
    float wRim = wData.g;
    float sWeb = sData.g;
    float sGeo = sData.b;

    vec2 warp = vec2(
        fbm3(p * 2.5 + vec2(liveT * 0.26, -liveT * 0.20)),
        fbm3(p * 2.5 + vec2(-liveT * 0.22, liveT * 0.28) + 4.7)
    );
    float veinMain = pow(ridgedFbm(p * 3.8 + warp * 1.65 + vec2(0.0, liveT * 0.16)), 4.2);
    float veinBranch = pow(ridgedFbm(p * 8.2 - warp * 1.35 + vec2(liveT * 0.28, -liveT * 0.22)), 4.6);
    float veinFine = pow(ridgedFbm(p * 14.5 + warp * 0.90 - vec2(liveT * 0.35, liveT * 0.18)), 5.0);
    float blobFlow = fbm3(p * 2.2 + warp * 0.85 - vec2(liveT * 0.10, liveT * 0.14));

    // Edge creep inward (0.18s .. 3.10s)
    float edgeDist = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y)) * 2.0;
    float ang = atan(p.y, p.x);
    float retractOsc = 0.065 * sin(t * 2.6 + blobFlow * 7.5) + 0.038 * cos(t * 4.1 + ang * 7.0);
    float creepIn = smoothstep(0.18, 2.00, t) * 1.12 + retractOsc;
    float edgePull = smoothstep(1.90, 3.10, t);
    float edgeFade = 1.0 - edgePull;

    float reachMask = smoothstep(edgeDist - 0.12, edgeDist + 0.26, creepIn) * edgeFade;
    float thickEdge = revStep(edgeDist + 0.12, edgeDist - 0.14, creepIn * 0.52 + (blobFlow - 0.5) * 0.22) * edgeFade;
    float tendrilBody = (veinMain * 1.25 + veinBranch * 0.95 + veinFine * 0.65) * reachMask;
    float scoutReach = smoothstep(edgeDist - 0.28, edgeDist + 0.18, creepIn * 1.22) * edgeFade;
    float scoutTendrils = smoothstep(0.24, 0.52, (veinBranch * 0.85 + veinFine * 0.95) * scoutReach);
    float edgeSymbiote = clamp(max(max(thickEdge * (0.45 + 0.75 * veinMain), smoothstep(0.22, 0.55, tendrilBody)), scoutTendrils), 0.0, 1.0);

    // JUNED Wordmark reveal (1.15s .. 3.15s) -> hold -> dissolve (4.80s .. 6.20s)
    float wStart = 1.15;
    float wOutlineP = smoothstep(wStart, wStart + 0.90, t);
    float wFillP    = smoothstep(wStart + 0.50, wStart + 1.45, t);
    float wSharpP   = smoothstep(wStart + 1.00, wStart + 1.75, t);
    float wDissolve = smoothstep(4.80, 6.25, t);

    float outlineZone = exp(-(sdfW * sdfW) / 0.0022) * (0.45 + 0.85 * wRim);
    float outlineTendril = outlineZone * smoothstep(0.14, 0.55, veinMain * 0.95 + veinBranch * 0.75 + wOutlineP * 0.55) * wOutlineP;

    float letterWarp = (blobFlow - 0.5) * 0.18 * (1.0 - wSharpP) + (veinMain - 0.25) * 0.09 * (1.0 - wSharpP);
    float dissolveNoise = (blobFlow * 0.52 + veinMain * 0.58);
    float edgeSprout = sin(wDissolve * 3.1415926) * (0.14 * veinMain + 0.08 * veinBranch);
    float dissolveErode = smoothstep(0.14, 1.0, wDissolve) * (0.52 + 0.58 * dissolveNoise) - edgeSprout;
    float wThreshold = mix(0.24, -0.005, wFillP) - letterWarp + dissolveErode;
    float wordFill = smoothstep(wThreshold - 0.028, wThreshold + 0.014, sdfW) * smoothstep(0.02, 0.30, wFillP);
    float wordForm = max(outlineTendril * (1.0 - wDissolve), wordFill);

    // Tendril web burst during morph (4.80s .. 7.70s)
    float burstEnv = smoothstep(4.75, 5.65, t) * (1.0 - smoothstep(7.10, 8.20, t));
    float axisBias = exp(-abs(p.y) * 2.5) * 0.55 + exp(-abs(p.x) * 3.2) * 0.35;
    float burstRadius = smoothstep(4.75, 6.10, t) * 1.20;
    float distC = length(p * vec2(0.80, 1.05));
    float burstFront = revStep(burstRadius + 0.15, burstRadius - 0.35, distC);
    float burstField = (veinMain * 0.95 + veinBranch * 0.72 + axisBias * 0.32) * burstFront;
    float burstMask = smoothstep(0.20, 0.50, burstField) * burstEnv;

    // Spider emblem construction (5.55s .. 8.15s) -> hold -> organic retract (9.45s .. 10.45s)
    float sBodyP = smoothstep(5.55, 6.55, t);
    float geoFront = smoothstep(5.50, 7.75, t) * 1.08;
    float geoMask = revStep(geoFront + 0.06, geoFront - 0.12, sGeo + (veinMain - 0.25) * 0.08);
    float sSharpP = smoothstep(6.90, 8.05, t);
    float sWarp = (blobFlow - 0.5) * 0.16 * (1.0 - sSharpP) + (veinMain - 0.25) * 0.08 * (1.0 - sSharpP);

    float legOutline = exp(-(sdfS * sdfS) / 0.0026) * revStep(geoFront + 0.18, geoFront - 0.04, sGeo)
                     * smoothstep(0.18, 0.56, veinMain + veinBranch * 0.65) * sBodyP * (1.0 - sSharpP);
    float spiderSolid = smoothstep(-0.015 - sWarp, 0.012 - sWarp, sdfS) * geoMask * sBodyP;
    float webReveal = smoothstep(7.15, 8.25, t) * smoothstep(0.020, 0.14, sWeb);
    float spiderForm = clamp(max(max(spiderSolid, legOutline), webReveal), 0.0, 1.0);

    // Smooth organic dissolve back to black at end of loop
    float dissolveMask = 1.0 - smoothstep(0.10, 0.95, uEndFade * (0.65 + 0.70 * dissolveNoise));
    spiderForm *= dissolveMask;
    float endWebTendrils = sin(uEndFade * 3.1415926) * smoothstep(0.26, 0.55, veinMain * 1.05 + veinBranch * 0.75) * (1.0 - uEndFade);

    float combined = clamp(max(max(edgeSymbiote, wordForm), max(max(burstMask, spiderForm), endWebTendrils)), 0.0, 1.0);
    float doming = combined * (0.28 + 0.36 * blobFlow + 0.48 * veinMain + 0.22 * veinBranch);
    float sdfHeight = max(
        clamp(sdfW * 4.0, 0.0, 1.0) * wordFill * (1.0 - wDissolve),
        clamp(sdfS * 4.2, 0.0, 1.0) * spiderForm
    );

    float totalHeight = mix(doming, max(doming * 0.60, sdfHeight), 0.68);
    float tendrilAct = clamp(veinMain * 0.8 + veinBranch * 0.6, 0.0, 1.0);
    return vec4(combined, totalHeight, tendrilAct, 0.0);
}

void main() {
    vec2 uv = vUv;
    float t = uAnimTime;

    if (t < 0.15 || uEndFade >= 0.995) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    vec2 px = uv * uResolution;
    vec2 uvW = getFit16x9UV(px, 0.96);
    vec2 uvS = getFit16x9UV(px, 0.97);

    vec2 eps = vec2(1.8) / max(uResolution, vec2(1.0));
    vec4 c0 = evalSymbiote(uv, t, uTime);
    float alpha = c0.x;

    if (alpha < 0.008) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    vec4 cX = evalSymbiote(uv + vec2(eps.x, 0.0), t, uTime);
    vec4 cY = evalSymbiote(uv + vec2(0.0, eps.y), t, uTime);

    float dHx = (c0.y - cX.y) * 5.2;
    float dHy = (c0.y - cY.y) * 5.2;

    vec3 refW = (inUnitBox(uvW) > 0.5) ? texture(uWordmarkRef, uvW).rgb : vec3(0.0);
    vec3 refS = (inUnitBox(uvS) > 0.5) ? texture(uSpiderRef, uvS).rgb : vec3(0.0);

    float wRefWeight = smoothstep(2.55, 3.30, t) * (1.0 - smoothstep(4.80, 5.65, t));
    float sRefWeight = smoothstep(7.20, 8.20, t) * (1.0 - smoothstep(0.05, 0.70, uEndFade));

    vec2 p = (px - 0.5 * uResolution) / max(min(uResolution.x, uResolution.y), 1.0);
    float microRipple = fbm3(p * 11.0 + vec2(uTime * 0.22, -uTime * 0.17)) - 0.5;
    vec3 N = normalize(vec3(dHx + microRipple * 0.18, dHy + microRipple * 0.18, 0.36));

    vec3 V = vec3(0.0, 0.0, 1.0);
    vec3 R = reflect(-V, N);
    float fresnel = pow(1.0 - clamp(N.z, 0.0, 1.0), 3.6);

    vec3 L1 = normalize(vec3(-0.48 + 0.12 * sin(uTime * 0.35), -0.62, 0.62));
    vec3 L2 = normalize(vec3(0.58, 0.42 + 0.10 * cos(uTime * 0.28), 0.68));
    vec3 H1 = normalize(L1 + V);
    vec3 H2 = normalize(L2 + V);

    float spec1 = pow(max(dot(N, H1), 0.0), 64.0);
    float spec2 = pow(max(dot(N, H2), 0.0), 34.0);
    float envBand = smoothstep(0.55, 0.98, sin(R.x * 4.8 + R.y * 2.9 + microRipple * 3.5 + uTime * 0.35) * 0.5 + 0.5);

    vec3 obsidian = vec3(0.004, 0.005, 0.007);
    vec3 darkMetal = vec3(0.055, 0.068, 0.088);
    vec3 silver = vec3(0.62, 0.69, 0.78);
    vec3 icyWhite = vec3(0.94, 0.98, 1.00);

    vec3 symCol = mix(obsidian, darkMetal, envBand * fresnel * 0.65);
    symCol += silver * spec2 * 0.36;
    symCol += icyWhite * spec1 * 0.78;
    symCol += silver * fresnel * (0.20 + 0.24 * c0.z);

    vec3 activeRef = refW * wRefWeight + refS * sRefWeight;
    float refLum = dot(activeRef, vec3(0.2126, 0.7152, 0.0722));
    float totalRefW = clamp(wRefWeight + sRefWeight, 0.0, 1.0);

    float sweepPos = uv.x * 1.15 - uv.y * 0.24 - uSheen;
    float sweepBand = exp(-sweepPos * sweepPos * 42.0);
    float sweepHighlight = sweepBand * (0.26 * refLum + 0.34 * fresnel + 0.16 * spec1);

    float livingPulse = 0.96 + 0.08 * sin(uTime * 1.25 + microRipple * 7.5);
    vec3 settledCol = activeRef * livingPulse + icyWhite * (sweepHighlight * 0.92 + spec1 * 0.22 * refLum);

    vec3 col = mix(symCol, max(settledCol, symCol * 0.22), totalRefW);
    col *= alpha * (1.0 - smoothstep(0.75, 1.0, uEndFade));
    col = clamp(col, 0.0, 1.0);

    fragColor = vec4(col, 1.0);
}
"""


def build_html(tex_urls: dict[str, str]) -> str:
    return f"""<!doctype html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0;background:#000;overflow:hidden;">
<canvas id="c" width="{SHADER_W}" height="{SHADER_H}"></canvas>
<script>
const VS = {json.dumps(VERTEX_SHADER)};
const FS = {json.dumps(FRAGMENT_SHADER)};
const TEX_URLS = {json.dumps(tex_urls)};

const canvas = document.getElementById('c');
const gl = canvas.getContext('webgl2', {{ preserveDrawingBuffer: true, antialias: true }});
if (!gl) throw new Error('WebGL2 unavailable');

function compile(type, src) {{
  const s = gl.createShader(type);
  gl.shaderSource(s, src);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {{
    throw new Error(gl.getShaderInfoLog(s));
  }}
  return s;
}}

const prog = gl.createProgram();
gl.attachShader(prog, compile(gl.VERTEX_SHADER, VS));
gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FS));
gl.linkProgram(prog);
if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {{
  throw new Error(gl.getProgramInfoLog(prog));
}}
gl.useProgram(prog);

const buf = gl.createBuffer();
gl.bindBuffer(gl.ARRAY_BUFFER, buf);
gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, 1,1]), gl.STATIC_DRAW);
const locPos = gl.getAttribLocation(prog, 'aPos');
gl.enableVertexAttribArray(locPos);
gl.vertexAttribPointer(locPos, 2, gl.FLOAT, false, 0, 0);

function loadTex(url, unit) {{
  return new Promise((resolve, reject) => {{
    const img = new Image();
    img.onload = () => {{
      const tex = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      resolve(tex);
    }};
    img.onerror = reject;
    img.src = url;
  }});
}}

window.initReady = Promise.all([
  loadTex(TEX_URLS.wSdf, 0),
  loadTex(TEX_URLS.wRef, 1),
  loadTex(TEX_URLS.sSdf, 2),
  loadTex(TEX_URLS.sRef, 3),
]).then(() => {{
  gl.uniform1i(gl.getUniformLocation(prog, 'uWordmarkSdf'), 0);
  gl.uniform1i(gl.getUniformLocation(prog, 'uWordmarkRef'), 1);
  gl.uniform1i(gl.getUniformLocation(prog, 'uSpiderSdf'), 2);
  gl.uniform1i(gl.getUniformLocation(prog, 'uSpiderRef'), 3);
  gl.uniform2f(gl.getUniformLocation(prog, 'uResolution'), {SHADER_W}.0, {SHADER_H}.0);
  return true;
}});

window.renderFrame = function(t, liveT, sheen, endFade) {{
  gl.viewport(0, 0, {SHADER_W}, {SHADER_H});
  gl.uniform1f(gl.getUniformLocation(prog, 'uTime'), liveT);
  gl.uniform1f(gl.getUniformLocation(prog, 'uAnimTime'), t);
  gl.uniform1f(gl.getUniformLocation(prog, 'uSheen'), sheen);
  gl.uniform1f(gl.getUniformLocation(prog, 'uEndFade'), endFade);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  gl.finish();
  return canvas.toDataURL('image/png').split(',')[1];
}};
</script>
</body>
</html>
"""


def encode_data_url(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def sheen_pos(t: float) -> float:
    # First sweep across JUNED wordmark (3.30s .. 4.65s)
    if 3.30 <= t <= 4.65:
        p = (t - 3.30) / 1.35
        p = p * p * (3.0 - 2.0 * p)
        return -0.45 + p * 1.90
    # Second sweep across Spider emblem (8.15s .. 9.35s)
    if 8.15 <= t <= 9.35:
        p = (t - 8.15) / 1.20
        p = p * p * (3.0 - 2.0 * p)
        return -0.45 + p * 1.90
    return -0.45


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    u = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return u * u * (3.0 - 2.0 * u)


def make_card_overlay() -> Image.Image:
    """Create a transparent rounded frame mask + 1px chrome border matching GitHub profile cards."""
    overlay = Image.new("RGBA", (CARD_W, CARD_H), (*BG_OUTER, 255))
    mask = Image.new("L", (CARD_W, CARD_H), 255)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle((PAD_X, PAD_Y, CARD_W - PAD_X, CARD_H - PAD_Y), radius=9, fill=0)
    overlay.putalpha(mask)

    border_layer = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(border_layer)
    bdraw.rounded_rectangle(
        (PAD_X, PAD_Y, CARD_W - PAD_X, CARD_H - PAD_Y),
        radius=9,
        outline=(*BORDER_COL, 255),
        width=1,
    )
    return Image.alpha_composite(overlay, border_layer)


def main() -> None:
    tex_urls = {
        "wSdf": encode_data_url(SRC_DIR / "juned_wordmark_sdf.png"),
        "wRef": encode_data_url(SRC_DIR / "juned_wordmark_ref.png"),
        "sSdf": encode_data_url(SRC_DIR / "spider_sdf.png"),
        "sRef": encode_data_url(SRC_DIR / "spider_ref.png"),
    }
    html = build_html(tex_urls)
    overlay = make_card_overlay()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        html_path = tmp_dir / "render.html"
        html_path.write_text(html)
        frames_dir = tmp_dir / "frames"
        frames_dir.mkdir()

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path="/usr/bin/chromium",
                headless=True,
                args=["--use-gl=angle", "--use-angle=swiftshader"],
            )
            page = browser.new_page(viewport={"width": SHADER_W, "height": SHADER_H})
            page.goto(html_path.as_uri())
            page.evaluate("() => window.initReady")

            for i in range(NUM_FRAMES):
                t = (i / NUM_FRAMES) * DURATION_SEC
                live_t = t
                sheen = sheen_pos(t)
                end_fade = smoothstep(9.45, 10.45, t)
                b64_png = page.evaluate(f"() => window.renderFrame({t:.5f}, {live_t:.5f}, {sheen:.5f}, {end_fade:.5f})")

                raw_path = tmp_dir / "raw.png"
                raw_path.write_bytes(base64.b64decode(b64_png))
                panel = Image.open(raw_path).convert("RGBA").resize((PANEL_W, PANEL_H), Image.Resampling.LANCZOS)

                card = Image.new("RGBA", (CARD_W, CARD_H), (*BG_OUTER, 255))
                card.paste(panel, (PAD_X, PAD_Y))
                card = Image.alpha_composite(card, overlay).convert("RGB")
                card.save(frames_dir / f"frame_{i:04d}.png")

            browser.close()

        OUT_GIF.parent.mkdir(parents=True, exist_ok=True)
        palette = tmp_dir / "palette.png"
        raw_gif = tmp_dir / "raw.gif"
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(FPS),
                "-i", str(frames_dir / "frame_%04d.png"),
                "-vf", "palettegen=max_colors=48:stats_mode=diff",
                str(palette),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(FPS),
                "-i", str(frames_dir / "frame_%04d.png"),
                "-i", str(palette),
                "-lavfi", "paletteuse=dither=bayer:bayer_scale=2:diff_mode=rectangle",
                "-loop", "0",
                str(raw_gif),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ["magick", str(raw_gif), "-layers", "Optimize", str(OUT_GIF)],
            check=True,
            capture_output=True,
        )

    size_kb = OUT_GIF.stat().st_size / 1024
    print(f"Rendered {NUM_FRAMES} frames -> {OUT_GIF} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
