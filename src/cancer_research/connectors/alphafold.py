"""EBI AlphaFold Protein Structure Database connector (alphafold.ebi.ac.uk).

Free, no key, no registration. The prediction endpoint returns metadata (including the
CIF/PDB download URLs and a global confidence summary); per-residue pLDDT confidence
lives in the downloaded structure file itself (B-factor column), not the metadata JSON
-- that download and parse happens in features.structural, not here. This connector's
job is only to resolve the gene -> UniProt accession -> AlphaFold entry/entries and
fetch the metadata; it throttles itself since AFDB documents no formal rate limit but
politeness (and local caching, since entries are static per UniProt version) is
appropriate for a public free service.
"""

from __future__ import annotations

import time

from cancer_research.connectors.uniprot import UniProtConnector, resolve_uniprot_accession
from cancer_research.core.http_client import CachingHttpClient
from cancer_research.core.interfaces import DataConnector
from cancer_research.core.models import RawRecord
from cancer_research.core.registry import connector_registry

BASE_URL = "https://alphafold.ebi.ac.uk"
MIN_REQUEST_INTERVAL_SECONDS = 0.4  # ~2.5 req/s self-throttle


@connector_registry.register("alphafold")
class AlphaFoldConnector(DataConnector):
    name = "alphafold"

    def __init__(
        self,
        http: CachingHttpClient | None = None,
        uniprot_connector: UniProtConnector | None = None,
    ) -> None:
        self.http = http or CachingHttpClient(base_url=BASE_URL)
        self.uniprot_connector = uniprot_connector or UniProtConnector()
        self._last_request_at = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < MIN_REQUEST_INTERVAL_SECONDS:
            time.sleep(MIN_REQUEST_INTERVAL_SECONDS - elapsed)
        self._last_request_at = time.monotonic()

    def health_check(self) -> bool:
        try:
            self._throttle()
            self.http.get_json("/api/prediction/P04637")
            return True
        except Exception:  # noqa: BLE001
            return False

    def fetch(self, entity_id: str, **kwargs: object) -> list[RawRecord]:
        accession = resolve_uniprot_accession(entity_id, self.uniprot_connector)
        if not accession:
            return []

        self._throttle()
        try:
            entries = self.http.get_json(f"/api/prediction/{accession}")
        except Exception:  # noqa: BLE001
            return []

        if not entries:
            return []

        return [
            RawRecord(
                source=self.name,
                entity_id=entity_id,
                payload={"uniprot_accession": accession, "fragments": entries},
            )
        ]
