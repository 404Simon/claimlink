"""Deterministic keys shared by claim export and artifact storage."""

import re
import unicodedata

from .errors import ClaimExportError


def claim_key(name: str) -> str:
    """Return the deterministic key used inside ``\\csname`` lookups."""
    # ß has no NFKD decomposition and would be dropped; expand it like a casefold.
    ascii_name = (
        unicodedata.normalize("NFKD", name.replace("ß", "ss").replace("ẞ", "SS"))
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    key = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")
    if not key:
        raise ClaimExportError(
            f"claim name {name!r} contains no characters usable for a key"
        )
    return key
