# Roadmap

Phases beyond this pass, in rough priority order. None of these are built yet; each
should plug into the existing plugin architecture rather than requiring a redesign.

## Phase 2: Deepen into specific cancer types

Cancer-type-specific scoring weight profiles (e.g. a `configs/scoring_weights.nsclc.yaml`
alongside the general-purpose default), possibly cancer-type-specific gene panels
beyond the seed set. Good candidates: NSCLC (EGFR/KRAS-centric) and breast cancer
(BRCA1/2-centric), since the seed gene set already covers their core drivers.
Also a natural point to add the `PubTator3` connector/`literature_signal` feature
(see `docs/DATA_SOURCES.md`).

## Phase 3: Train real ML classifiers on bulk data

New bulk `DataConnector`s against TCGA (GDC API, `api.gdc.cancer.gov`, free, no key)
and GEO (NCBI, free). A separate training pipeline (distinct from the live-scoring
`Pipeline`) produces a model artifact; a `TrainedClassifierScorer` (see
`scoring/ml.py` placeholder) loads it and implements the existing `SignalScorer`
interface, so it plugs into `configs/pipeline.default.yaml` like any other scorer --
alongside or instead of `CompositeSignalScorer`.

## Phase 4: Imaging / histopathology

Implement `features/imaging.py`'s `HistopathologyFeatureExtractor` (currently an
unimplemented stub) against free datasets -- TCGA diagnostic slide images or
PatchCamelyon -- most likely via a lightweight free `torchvision` CNN rather than a
paid vision API. Requires a new `DataConnector` for whichever imaging source is
chosen (the stub's `requires = ["imaging_slides"]` names the expected source).

## Phase 5: On-demand structure prediction (ColabFold)

For mutant sequences not covered by AlphaFold DB, a `ColabFoldConnector` (free,
MMseqs2 + AlphaFold2 weights, via a Colab GPU runtime) would implement the same
`DataConnector`/`FeatureExtractor` contracts as the current AlphaFold DB path,
letting `StructuralFeatureExtractor` (or a variant of it) consume either source
interchangeably. Out of scope for this pass because it needs a GPU/Colab runtime
rather than a stateless API call.
