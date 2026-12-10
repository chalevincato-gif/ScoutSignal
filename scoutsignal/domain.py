from collections import Counter
from dataclasses import dataclass
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Decision = Literal["approved", "rejected"]
Operation = Literal["register", "sync", "analyze", "propose"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Evidence(StrictModel):
    id: str
    snapshot_id: str
    kind: Literal["added", "removed", "context"]
    quote: str


class Experiment(StrictModel):
    title: ShortText
    hypothesis: ShortText
    target_audience: ShortText
    proposed_action: ShortText
    success_metric: ShortText


class Interpretation(StrictModel):
    category: Literal["pricing", "positioning", "product", "promotion", "other"]
    summary: ShortText
    evidence_references: Annotated[list[str], Field(max_length=24)]
    inferred_implications: Annotated[list[ShortText], Field(min_length=1, max_length=8)]
    confidence: Annotated[float, Field(ge=0, le=1)]
    suggested_marketing_experiment: Experiment


class ResearchInterpretation(Interpretation):
    change_assessment: Literal["meaningful", "irrelevant", "unchanged", "ambiguous"]
    competitor_positioning: ShortText | None
    pricing_and_promotions: ShortText | None
    products_and_offerings: ShortText | None
    audience_observations: ShortText | None
    strategic_opportunities: Annotated[list[ShortText], Field(max_length=8)]
    uncertainty: ShortText


class VerifiedQuotation(Evidence):
    source_url: str
    start: int
    end: int
    classification: Literal["snapshot_observation"] = "snapshot_observation"
    verification: Literal["exact_match"] = "exact_match"


class FactualClaim(StrictModel):
    text: str
    evidence_references: Annotated[list[str], Field(min_length=1)]


class AnalysisResult(Interpretation):
    observed_facts: list[Evidence]
    research: ResearchInterpretation | None = None
    verified_quotes: list[VerifiedQuotation] = Field(default_factory=list)
    factual_claims: list[FactualClaim] = Field(default_factory=list)
    decision_reason: str | None = None


@dataclass(frozen=True)
class Snapshot:
    timestamp: int
    text: str


class Monitor(Protocol):
    source: str

    def register(self, page_id: str, url: str) -> str: ...
    def snapshots(self, watch_id: str, after: int) -> list[Snapshot]: ...


class Analyst(Protocol):
    def interpret(self, evidence: list[Evidence]) -> Interpretation: ...


class WorkflowError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def extract_evidence(before_id: str, before: str, after_id: str, after: str) -> list[Evidence]:
    def quotes(source: str, comparison: str) -> list[str]:
        lines = [line.strip() for line in source.splitlines() if line.strip()]
        remaining = Counter(lines) - Counter(line.strip() for line in comparison.splitlines())
        return [line[:500] for line in list(remaining.elements())[:12]]

    removed = quotes(before, after)
    added = quotes(after, before)
    return [
        Evidence(id=f"{kind}-{index}", snapshot_id=snapshot_id, kind=kind, quote=quote)
        for kind, snapshot_id, lines in (
            ("removed", before_id, removed),
            ("added", after_id, added),
        )
        for index, quote in enumerate(lines, start=1)
    ]


def ground_analysis(
    interpretation: Interpretation,
    evidence: list[Evidence],
    quotes: list[VerifiedQuotation] | None = None,
    *,
    claim_evidence: bool = False,
    decision_reason: str | None = None,
) -> AnalysisResult:
    by_id = {item.id: item for item in evidence}
    references = interpretation.evidence_references
    if (
        (
            not references
            and (
                not isinstance(interpretation, ResearchInterpretation)
                or interpretation.change_assessment == "meaningful"
            )
        )
        or len(set(references)) != len(references)
        or any(ref not in by_id for ref in references)
    ):
        raise WorkflowError("Analysis returned invalid evidence references. Retry analysis.", 502)
    selected = [quote for quote in (quotes or []) if quote.id in references]
    if claim_evidence and {quote.id for quote in selected} != set(references):
        raise WorkflowError("Factual claims require verified evidence.", 502)
    return AnalysisResult(
        **{key: getattr(interpretation, key) for key in Interpretation.model_fields},
        research=interpretation if isinstance(interpretation, ResearchInterpretation) else None,
        verified_quotes=selected,
        observed_facts=[by_id[ref] for ref in references],
        factual_claims=[
            FactualClaim(text=quote.quote, evidence_references=[quote.id]) for quote in selected
        ]
        if claim_evidence
        else [],
        decision_reason=decision_reason,
    )


def verify_quotes(
    evidence: list[Evidence], snapshots: dict[str, str], before_id: str, after_id: str, url: str
) -> list[VerifiedQuotation]:
    verified = []
    ids = set()
    for item in evidence:
        expected = before_id if item.kind == "removed" else after_id
        text = snapshots.get(expected)
        offset = text.find(item.quote) if text is not None and item.quote.strip() else -1
        if item.snapshot_id != expected or offset < 0 or item.id in ids:
            raise WorkflowError("Stored evidence could not be verified against its snapshot.", 502)
        ids.add(item.id)
        verified.append(
            VerifiedQuotation(
                **item.model_dump(),
                source_url=url,
                start=offset,
                end=offset + len(item.quote),
            )
        )
    return verified
