"""Single source of truth for the Kiro CLI versions the app accepts."""

import re

MIN_KIRO_VERSION = "2.20.1"
KIRO_ENGINE = "v2"


def parse_version(text) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(text or "").strip())
    return tuple(int(part) for part in match.groups()) if match else None


def is_supported(version, engine=KIRO_ENGINE) -> bool:
    """True for Kiro CLI >= MIN_KIRO_VERSION using the explicit v2 engine."""
    parsed = parse_version(version)
    return engine == KIRO_ENGINE and parsed is not None and parsed >= parse_version(MIN_KIRO_VERSION)
