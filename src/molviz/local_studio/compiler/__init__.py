"""Public interface for Local Studio recipes."""

from .adaptation import adapt_to_structure
from .presets import CATALOG, LAB_IDS, LUMINOUS_LAB, PROJECT_IDS, PROJECT_LIBRARIES, preset_groups, preset_path
from .recipe import Recipe, resolved
from .validation import SCHEMA, check

__all__ = [
    "CATALOG", "LAB_IDS", "LUMINOUS_LAB", "PROJECT_IDS", "PROJECT_LIBRARIES", "SCHEMA",
    "Recipe", "adapt_to_structure", "check", "preset_groups", "preset_path", "resolved",
]
