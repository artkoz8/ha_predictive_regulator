"""Comparison of Home Assistant versions against the minimum of the integration."""

import pytest

from custom_components.predictive_regulator import is_supported_ha_version


@pytest.mark.parametrize(
    ("current", "minimum", "expected"),
    [
        # Equal to the minimum.
        ("2026.12.0", "2026.12.0", True),
        # A beta precedes its release.
        ("2026.12.0b1", "2026.12.0", False),
        # Text comparison says "2026.9.5" > "2026.12.0"; as versions it is older.
        ("2026.9.5", "2026.12.0", False),
        # Text comparison says "2026.12.10" < "2026.12.2"; as versions it is newer.
        ("2026.12.10", "2026.12.2", True),
        ("2026.12.2", "2026.12.10", False),
        # Version of production at the time of writing.
        ("2026.10.4", "2026.12.0", False),
        ("2026.11.9", "2026.12.0", False),
        ("2026.12.2", "2026.12.0", True),
        ("2027.1.0", "2026.12.0", True),
    ],
)
def test_is_supported_ha_version(current: str, minimum: str, expected: bool) -> None:
    """Versions compare as calendar versions, not as text or by prefix."""
    assert is_supported_ha_version(current, minimum) is expected
