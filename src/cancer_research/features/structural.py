"""Structural features derived from AlphaFold DB models, cross-referenced against
known variant residue positions (from ClinVar).

Key interpretation nuance (documented here because it is easy to get backwards): a
mutation landing in an already-disordered, low-pLDDT region is *less* informative
than one landing in a high-confidence, well-structured region -- AlphaFold's pLDDT is
a prediction-confidence score, not a stability score, and disordered regions are often
genuinely flexible/tolerant of substitution. A pathogenic variant sitting at a
high-pLDDT (well-resolved, likely functionally constrained) site is the stronger
structural-disruption signal. Downstream scoring must not naively treat "low pLDDT" as
"more disrupted" -- see structural_confidence_at_site below, which is deliberately a
*confidence* value, combined with clinical significance in scoring.composite to form
the actual disruption signal.
"""

from __future__ import annotations

import statistics
from io import StringIO

from Bio.PDB.MMCIFParser import MMCIFParser

from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import FeatureExtractor
from cancer_research.core.models import FeatureRecord, RawRecord
from cancer_research.core.registry import feature_registry

DISORDER_THRESHOLD = 50.0  # AlphaFold's own "very low confidence" pLDDT band
WINDOW_RADIUS = 5


def _parse_plddt_per_residue(cif_text: str) -> dict[int, float]:
    parser = MMCIFParser(QUIET=True)
    structure = parser.get_structure("AF", StringIO(cif_text))
    plddt: dict[int, float] = {}
    model = next(iter(structure), None)
    if model is None:
        return plddt
    for chain in model:
        for residue in chain:
            if "CA" in residue:
                plddt[residue.id[1]] = residue["CA"].get_bfactor()
    return plddt


@feature_registry.register("alphafold_structural")
class StructuralFeatureExtractor(FeatureExtractor):
    name = "alphafold_structural"
    requires = ["alphafold", "clinvar"]

    def __init__(self, http: CachingHttpClient | None = None) -> None:
        self.http = http or CachingHttpClient()

    def _residue_confidence_map(
        self, alphafold_payload: dict
    ) -> tuple[dict[int, float], list[str]]:
        fragments = sorted(
            alphafold_payload.get("fragments", []),
            key=lambda f: f.get("uniprotStart", 0),
        )
        plddt: dict[int, float] = {}
        notes: list[str] = []
        for fragment in fragments:
            cif_url = fragment.get("cifUrl")
            if not cif_url:
                continue
            try:
                cif_bytes = self.http.get_bytes(cif_url)
            except Exception as exc:  # noqa: BLE001
                notes.append(f"failed to download {cif_url}: {exc}")
                continue
            fragment_plddt = _parse_plddt_per_residue(cif_bytes.decode("utf-8", errors="replace"))
            overlap = set(fragment_plddt) & set(plddt)
            if overlap:
                notes.append(f"overlapping residues across fragments: {sorted(overlap)[:5]}...")
            plddt.update(fragment_plddt)

        if len(fragments) > 1:
            notes.append(
                f"multi-fragment entry ({len(fragments)} fragments) stitched by "
                "uniprotStart order; coverage not independently verified against "
                "full UniProt length"
            )
        return plddt, notes

    def extract(self, records: list[RawRecord]) -> list[FeatureRecord]:
        alphafold_records = [r for r in records if r.source == "alphafold"]
        clinvar_records = [r for r in records if r.source == "clinvar"]
        if not alphafold_records:
            return []

        features: list[FeatureRecord] = []
        for af_record in alphafold_records:
            plddt, notes = self._residue_confidence_map(af_record.payload)
            if not plddt:
                continue
            median_plddt = statistics.median(plddt.values())
            provenance = [
                f"alphafold:{af_record.payload.get('uniprot_accession', af_record.entity_id)}"
            ]

            residues_of_interest = self._extract_residue_positions(
                clinvar_records, af_record.entity_id
            )
            if not residues_of_interest:
                # No known variant positions to cross-reference; still emit a
                # protein-level summary so the structural extractor has *some*
                # signal available even without ClinVar hits for this gene.
                features.append(
                    FeatureRecord(
                        entity_id=af_record.entity_id,
                        feature_name="structural_median_confidence",
                        value=median_plddt,
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
                continue

            for residue in residues_of_interest:
                local = plddt.get(residue)
                if local is None:
                    continue
                window = [
                    plddt[i]
                    for i in range(residue - WINDOW_RADIUS, residue + WINDOW_RADIUS + 1)
                    if i in plddt
                ]
                window_min = min(window) if window else local
                features.append(
                    FeatureRecord(
                        entity_id=af_record.entity_id,
                        feature_name="structural_confidence_at_site",
                        value=local,
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
                features.append(
                    FeatureRecord(
                        entity_id=af_record.entity_id,
                        feature_name="structural_plddt_dip",
                        value=median_plddt - window_min,
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
                features.append(
                    FeatureRecord(
                        entity_id=af_record.entity_id,
                        feature_name="structural_disorder_overlap",
                        value=local < DISORDER_THRESHOLD,
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
            if notes:
                features.append(
                    FeatureRecord(
                        entity_id=af_record.entity_id,
                        feature_name="structural_coverage_notes",
                        value={"notes": notes},
                        extractor=self.name,
                        provenance=provenance,
                    )
                )
        return features

    @staticmethod
    def _extract_residue_positions(clinvar_records: list[RawRecord], entity_id: str) -> list[int]:
        from cancer_research.core.hgvs import parse_protein_position

        positions: list[int] = []
        for record in clinvar_records:
            if record.entity_id != entity_id:
                continue
            for variant in record.payload.get("variation_set", []):
                for key in ("variation_name", "cdna_change", "aa_change"):
                    value = variant.get(key)
                    if value:
                        position = parse_protein_position(value)
                        if position is not None:
                            positions.append(position)
                        break
        return sorted(set(positions))
