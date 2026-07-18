"""Renders pipeline results as a human-readable Markdown report."""

from __future__ import annotations

from cancer_research.core.interfaces import Reporter
from cancer_research.core.models import FeatureRecord, SignalScore
from cancer_research.core.registry import reporter_registry


@reporter_registry.register("markdown")
class MarkdownReporter(Reporter):
    name = "markdown"

    def render(self, scores: list[SignalScore], features: list[FeatureRecord]) -> str:
        lines = ["# Cancer Research Engine -- Signal Report", ""]
        by_entity: dict[str, list[SignalScore]] = {}
        for score in scores:
            by_entity.setdefault(score.entity_id, []).append(score)

        for entity_id in sorted(by_entity):
            lines.append(f"## {entity_id}")
            for score in by_entity[entity_id]:
                lines.append(f"- **{score.scorer}**: {score.score:.3f} ({score.label})")
                sub_signals = score.explanation.get("sub_signals", {})
                for name, value in sub_signals.items():
                    rendered = f"{value:.3f}" if isinstance(value, float) else str(value)
                    lines.append(f"  - {name}: {rendered}")
                gene_role = score.explanation.get("gene_role")
                if gene_role:
                    lines.append(
                        f"  - gene role: {gene_role.get('role')} -- {gene_role.get('mechanism')}"
                    )
            lines.append("")

        return "\n".join(lines)
