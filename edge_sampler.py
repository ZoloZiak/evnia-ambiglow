"""Edge-local sampling that keeps localized colour from washing across zones."""

import numpy as np


def sample_edge_zone(patch_bgr: np.ndarray, weights_2d: np.ndarray) -> np.ndarray:
    """Return RGB for one perimeter patch, preserving saturated local detail."""
    if patch_bgr.size == 0:
        return np.zeros(3, dtype=np.float32)
    pixels = patch_bgr.reshape(-1, 3).astype(np.float32)
    weights = weights_2d.reshape(-1).astype(np.float32)
    mean = (pixels * weights[:, None]).sum(axis=0) / (weights.sum() + 1e-6)

    # White/grey edges have little chroma.  When chromatic pixels are present,
    # sample their connected colour locally instead of letting white dominate.
    chroma = pixels.max(axis=1) - pixels.min(axis=1)
    coloured = chroma >= 24.0
    if np.any(coloured):
        accent_weights = weights * coloured
        accent = (pixels * accent_weights[:, None]).sum(axis=0) / (accent_weights.sum() + 1e-6)
        # Keep neutral detail while giving an isolated coloured feature priority.
        mean = accent * 0.85 + mean * 0.15
    return mean[::-1]


def sample_edge_zones(frame_bgr: np.ndarray, depth: float = 0.22,
                      peak_weight: float = 0.35) -> np.ndarray:
    """Sample 3 right, 18 top, 3 left zones with corner ownership on top.

    This small deterministic geometry oracle is also used by regressions. The
    production sampler supplies the same per-zone patches and weights.
    """
    del peak_weight  # retained for parity with the production sampler API
    h, w = frame_bgr.shape[:2]
    band_y = max(1, int(h * depth))
    band_x = max(1, int(w * depth * 0.7))
    out = np.full((24, 3), 255.0, dtype=np.float32)

    def edge(patch, weights):
        return sample_edge_zone(patch, np.broadcast_to(weights, patch.shape[:2]))

    top_edges = np.linspace(0, w, 19, dtype=int)
    top_weights = np.linspace(1.0, 0.2, band_y, dtype=np.float32)[:, None]
    for i in range(18):
        patch = frame_bgr[:band_y, top_edges[i]:top_edges[i + 1]]
        out[3 + i] = edge(patch, top_weights)

    # Leave corner caps to the top edge so a corner cannot light two side zones.
    side_edges = np.linspace(band_y, h - band_y, 4, dtype=int)
    side_weights = np.linspace(1.0, 0.2, band_x, dtype=np.float32)[None, :]
    for i in range(3):
        patch = frame_bgr[side_edges[i]:side_edges[i + 1], :band_x]
        out[21 + i] = edge(patch, side_weights)
    return out
