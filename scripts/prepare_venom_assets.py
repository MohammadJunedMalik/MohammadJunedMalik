"""Prepare JUNED wordmark and Venom spider source textures + SDFs for WebGL2 rendering."""

from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = Path(__file__).resolve().parent / "assets_src"
OMARCHY_VENOM = Path("/home/xoter/.config/omarchy/venom-assets")
GENERATED_WORDMARK = Path(
    "/home/xoter/.gemini/antigravity-cli/brain/3aa847e2-519b-4e11-8143-06e0b5744c80/juned_wordmark_ref_1796207449266.jpg"
)
TARGET_SIZE = (1280, 720)


def edt_1d(f: np.ndarray) -> np.ndarray:
    """Exact 1D squared Euclidean distance transform along axis 0 (Felzenszwalb & Huttenlocher)."""
    n, m = f.shape
    d = np.empty_like(f, dtype=np.float32)
    v = np.zeros((n, m), dtype=np.int32)
    z = np.zeros((n + 1, m), dtype=np.float32)
    k = np.zeros(m, dtype=np.int32)
    z[0, :] = -1e12
    z[1, :] = 1e12

    for q in range(1, n):
        fq = f[q]
        for j in range(m):
            while True:
                r = v[k[j], j]
                s = ((fq[j] + q * q) - (f[r, j] + r * r)) / (2.0 * (q - r))
                if s <= z[k[j], j]:
                    k[j] -= 1
                else:
                    break
            k[j] += 1
            v[k[j], j] = q
            z[k[j], j] = s
            z[k[j] + 1, j] = 1e12

    idx = np.zeros(m, dtype=np.int32)
    for q in range(n):
        for j in range(m):
            while z[idx[j] + 1, j] < q:
                idx[j] += 1
            r = v[idx[j], j]
            diff = q - r
            d[q, j] = diff * diff + f[r, j]
    return d


def edt_2d(mask: np.ndarray) -> np.ndarray:
    """Compute exact 2D Euclidean distance to the nearest True pixel in `mask`."""
    inf = 1e9
    f = np.where(mask, 0.0, inf).astype(np.float32)
    d1 = edt_1d(f)
    d2 = edt_1d(d1.T).T
    return np.sqrt(np.maximum(d2, 0.0))


def build_wordmark_assets(input_path: Path, out_ref: Path, out_sdf: Path) -> None:
    raw = Image.open(input_path).convert("RGB").resize(TARGET_SIZE, Image.Resampling.LANCZOS)
    arr = np.asarray(raw, dtype=np.float32)

    # Crush dark JPEG background noise (< 8) smoothly to exact pitch black #000000
    peak = arr.max(axis=-1)
    clean_scale = np.clip((peak - 6.0) / 14.0, 0.0, 1.0)
    # Keep solid highlights crisp while removing background haze
    clean_scale = np.where(peak > 18.0, 1.0, clean_scale)
    clean_arr = np.clip(arr * clean_scale[..., None], 0, 255).astype(np.uint8)
    Image.fromarray(clean_arr, mode="RGB").save(out_ref, optimize=True)

    # Solid mask for SDF: threshold at peak > 14, then slightly close tiny interior pinholes
    mask_img = Image.fromarray(((peak > 14.0) * 255).astype(np.uint8), mode="L")
    closed = mask_img.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
    mask = np.asarray(closed) > 127

    # Signed distance: positive inside, negative outside
    dist_out = edt_2d(mask)
    dist_in = edt_2d(~mask)
    signed_dist = np.where(mask, dist_in, -dist_out)

    # Match venom_symbiote.frag scale: 0.5 at boundary, +/-0.5 over ~160px range
    scale_px = 160.0
    sdf_norm = np.clip(0.5 + (signed_dist / scale_px) * 0.5, 0.0, 1.0)

    # Rim highlight channel (G): edge luminance + local contrast boost
    lum = (0.2126 * clean_arr[..., 0] + 0.7152 * clean_arr[..., 1] + 0.0722 * clean_arr[..., 2]) / 255.0
    edge_band = np.exp(-(signed_dist ** 2) / 36.0)
    rim = np.clip(np.maximum(lum * 1.35, edge_band * 0.65), 0.0, 1.0)

    rgba = np.stack(
        [
            (sdf_norm * 255.0).astype(np.uint8),
            (rim * 255.0).astype(np.uint8),
            np.full(sdf_norm.shape, 255, dtype=np.uint8),
            np.where(mask, 255, 0).astype(np.uint8),
        ],
        axis=-1,
    )
    Image.fromarray(rgba, mode="RGBA").save(out_sdf, optimize=True)
    print(f"Saved wordmark ref: {out_ref} and SDF: {out_sdf}")


def copy_spider_assets(src_dir: Path, dst_dir: Path) -> None:
    for name in ("spider_ref.png", "spider_sdf.png"):
        im = Image.open(src_dir / name).resize(TARGET_SIZE, Image.Resampling.LANCZOS)
        im.save(dst_dir / name, optimize=True)
        print(f"Saved resized {name} to {dst_dir / name}")


def main() -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    build_wordmark_assets(
        GENERATED_WORDMARK,
        SRC_DIR / "juned_wordmark_ref.png",
        SRC_DIR / "juned_wordmark_sdf.png",
    )
    copy_spider_assets(OMARCHY_VENOM, SRC_DIR)


if __name__ == "__main__":
    main()
