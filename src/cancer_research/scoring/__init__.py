"""Importing this package registers all built-in SignalScorers.

scoring.ml is intentionally NOT imported here -- TrainedClassifierScorer is an
unimplemented Phase 3 placeholder (see that module's docstring).
"""

from cancer_research.scoring import composite  # noqa: F401
