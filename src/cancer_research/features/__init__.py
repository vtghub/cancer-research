"""Importing this package registers all built-in FeatureExtractors.

features.imaging is intentionally NOT imported here for registration -- its
HistopathologyFeatureExtractor is an unimplemented Phase 4 stub (see that module's
docstring) and must not be selectable via config until a real implementation exists.
"""

from cancer_research.features import association, clinical, structural  # noqa: F401
