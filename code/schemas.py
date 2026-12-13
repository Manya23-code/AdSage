"""Pydantic v2 output schemas and strict CSV serializer matching dataset/output_json.md."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

OUTPUT_COLUMNS: list[str] = [
    "case_id",
    "allocations_json",
    "unallocated_budget_usd",
    "decision_metrics_json",
    "creative_recommendations_json",
    "comparisons_json",
    "evidence_refs_json",
    "rationale",
]

MetricStatus = Literal["confirmed", "pending", "unavailable", "partial_window", "projected"]
OperatorType = Literal["<=", ">="]


def _clean_number(value: float | int | None) -> float | int | None:
    """Convert whole-valued floats (e.g. 55.0) to int while preserving 0 and decimals."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


class ScopeRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope_id: str


class AllocationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ad_variant_id: str
    scope: ScopeRef
    allocation_usd: float | int


class PrimaryMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    value: float | int | None = None
    unit: str
    status: MetricStatus

    def to_output_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "value": _clean_number(self.value),
            "unit": self.unit,
            "status": self.status,
        }


class SecondaryMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    value: float | int | None = None
    unit: str
    status: MetricStatus
    operator: OperatorType
    limit: float | int
    meets_limit: bool | None = None
    numerator: int | None = None
    denominator: int | None = None

    def to_output_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "name": self.name,
            "value": _clean_number(self.value),
            "unit": self.unit,
            "status": self.status,
            "operator": self.operator,
            "limit": _clean_number(self.limit),
            "meets_limit": self.meets_limit,
        }
        if "numerator" in self.model_fields_set and self.numerator is not None:
            data["numerator"] = self.numerator
        if "denominator" in self.model_fields_set and self.denominator is not None:
            data["denominator"] = self.denominator
        return data


class DecisionMetricItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ad_variant_id: str
    scope: ScopeRef
    primary: PrimaryMetric
    secondary: SecondaryMetric
    spend_usd: float | int | None = None
    qualifying_outcomes: int | None = None

    def to_output_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "ad_variant_id": self.ad_variant_id,
            "scope": self.scope.model_dump(),
        }
        if "spend_usd" in self.model_fields_set and self.spend_usd is not None:
            data["spend_usd"] = _clean_number(self.spend_usd)
        if "qualifying_outcomes" in self.model_fields_set and self.qualifying_outcomes is not None:
            data["qualifying_outcomes"] = self.qualifying_outcomes
        data["primary"] = self.primary.to_output_dict()
        data["secondary"] = self.secondary.to_output_dict()
        return data


class CreativeRecommendationItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ad_variant_id: str | None = None
    element: str
    proposed_change: str
    reference: str | None = None
    reason: str | None = None
    source_id: str | None = None

    def to_output_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "ad_variant_id": self.ad_variant_id,
            "element": self.element,
            "proposed_change": self.proposed_change,
        }
        if self.reference is not None:
            data["reference"] = self.reference
        if self.reason is not None:
            data["reason"] = self.reason
        if self.source_id is not None:
            data["source_id"] = self.source_id
        return data


class ComparisonItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["analyzed", "proposed"]
    comparison_id: str | None = None
    arms: list[str]
    varied: list[str]
    held_fixed: list[str]
    finding: str | None = None
    decision_rule: str | None = None
    estimated_cost_usd: float | int | None = None
    available_for_test_usd: float | int | None = None
    fits_budget: bool | None = None
    fits_deadline: bool | None = None

    @model_validator(mode="after")
    def _validate_status_fields(self) -> "ComparisonItem":
        if self.status == "analyzed" and not self.comparison_id:
            raise ValueError("analyzed comparison must include comparison_id")
        if self.status == "analyzed" and not self.finding:
            raise ValueError("analyzed comparison must include finding")
        if self.status == "proposed" and self.comparison_id is not None:
            raise ValueError("proposed comparison must have comparison_id=None")
        if self.status == "proposed" and not self.decision_rule:
            raise ValueError("proposed comparison must include decision_rule")
        return self

    def to_output_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "status": self.status,
            "comparison_id": self.comparison_id,
            "arms": self.arms,
            "varied": self.varied,
            "held_fixed": self.held_fixed,
        }
        if self.status == "analyzed" and self.finding is not None:
            data["finding"] = self.finding
        if self.status == "proposed" and self.decision_rule is not None:
            data["decision_rule"] = self.decision_rule
        if self.estimated_cost_usd is not None:
            data["estimated_cost_usd"] = _clean_number(self.estimated_cost_usd)
        if self.available_for_test_usd is not None:
            data["available_for_test_usd"] = _clean_number(self.available_for_test_usd)
        if self.fits_budget is not None:
            data["fits_budget"] = self.fits_budget
        if self.fits_deadline is not None:
            data["fits_deadline"] = self.fits_deadline
        return data


class EvidenceRefItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: str
    detail: str


class CaseOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_id: str
    allocations_json: list[AllocationItem] = Field(default_factory=list)
    unallocated_budget_usd: float | int
    decision_metrics_json: list[DecisionMetricItem] = Field(default_factory=list)
    creative_recommendations_json: list[CreativeRecommendationItem] = Field(default_factory=list)
    comparisons_json: list[ComparisonItem] = Field(default_factory=list)
    evidence_refs_json: list[EvidenceRefItem] = Field(default_factory=list)
    rationale: str

    def to_csv_row(self) -> dict[str, Any]:
        """Serialize to compact single-line JSON strings matching dataset/output.csv."""
        allocs = [
            {
                "ad_variant_id": a.ad_variant_id,
                "scope": a.scope.model_dump(),
                "allocation_usd": _clean_number(a.allocation_usd),
            }
            for a in self.allocations_json
        ]
        metrics = [m.to_output_dict() for m in self.decision_metrics_json]
        creatives = [c.to_output_dict() for c in self.creative_recommendations_json]
        comps = [c.to_output_dict() for c in self.comparisons_json]
        refs = [r.model_dump() for r in self.evidence_refs_json]

        return {
            "case_id": self.case_id,
            "allocations_json": compact_json(allocs),
            "unallocated_budget_usd": _clean_number(self.unallocated_budget_usd),
            "decision_metrics_json": compact_json(metrics),
            "creative_recommendations_json": compact_json(creatives),
            "comparisons_json": compact_json(comps),
            "evidence_refs_json": compact_json(refs),
            "rationale": " ".join(self.rationale.splitlines()).strip(),
        }


def compact_json(data: list[dict[str, Any]]) -> str:
    """Serialize a list of dicts as compact single-line UTF-8 JSON."""
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def write_output_csv(cases: list[CaseOutput], output_path: Path) -> None:
    """Write validated CaseOutput records to CSV with UTF-8 encoding and LF line endings."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for case in cases:
            writer.writerow(case.to_csv_row())
