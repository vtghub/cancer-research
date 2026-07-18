"""Minimal protein-level HGVS parsing: enough to pull a residue position out of a
p. notation string (e.g. "p.Arg175His" or "p.R175H") without a full HGVS grammar."""

from __future__ import annotations

import re

_PROTEIN_POSITION_RE = re.compile(r"p\.\(?[A-Za-z]{1,3}(\d+)")


def parse_protein_position(hgvs_p: str) -> int | None:
    match = _PROTEIN_POSITION_RE.search(hgvs_p)
    if not match:
        return None
    return int(match.group(1))
