"""Named Live Studio profiles; deliberately independent of foreground apps."""

PROFILE_DEFAULTS = {
    "office": {
        "profile": "office", "mode": "live", "sharp_edges": True,
        "smooth_alpha": 0.09, "attack_alpha": 0.12,
    },
    "film": {
        "profile": "film", "mode": "live", "sharp_edges": True,
        "smooth_alpha": 0.75, "attack_alpha": 0.97,
    },
    "static": {
        "profile": "static", "mode": "static", "sharp_edges": False,
        "smooth_alpha": 0.0, "attack_alpha": 0.0,
    },
}


def profile_config(name):
    """Return a copy of a named profile, falling back safely to Static."""
    key = str(name or "static").strip().lower()
    return dict(PROFILE_DEFAULTS.get(key, PROFILE_DEFAULTS["static"]))


def apply_profile(config, name):
    """Apply only profile-owned keys while retaining user tuning and unknown keys."""
    result = dict(config)
    result.update(profile_config(name))
    return result


def smoothing_steps(config, cap_fps, led_hz):
    """Return per-frame decay/attack interpolation factors."""
    if config.get("mode") != "live":
        return 0.0, 0.0
    decay = float(config.get("smooth_alpha", 0.65))
    attack = float(config.get("attack_alpha", max(decay, 0.92)))
    ratio = float(cap_fps) / max(float(led_hz), 1.0)
    step_decay = 1.0 if decay >= 0.99 else 1.0 - (1.0 - decay) ** ratio
    step_attack = 1.0 - (1.0 - attack) ** ratio
    return step_decay, step_attack
