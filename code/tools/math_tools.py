"""Deterministic math calculations and structural/constraint validation helpers."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any


def _evaluate_guardrail(
    numerator: int,
    denominator: int,
    operator: str,
    limit_pct: float,
) -> bool:
    """Evaluate exact ratio comparison against limit_pct without float-rounding boundary drift."""
    lhs = numerator * 100.0
    rhs = limit_pct * denominator
    if operator == "<=":
        return lhs <= rhs + 1e-12
    if operator == ">=":
        return lhs + 1e-12 >= rhs
    raise ValueError(f"Unsupported secondary operator: {operator!r}")


def compute_ad_metrics(
    *,
    objective: str,
    spend_usd: float,
    qualifying_outcomes: int | None,
    outcome_status: str = "confirmed",
    secondary_numerator: int | None = None,
    secondary_denominator: int | None = None,
    secondary_status: str = "confirmed",
    secondary_operator: str = "<=",
    secondary_limit_pct: float = 0.0,
    outcome_value_usd: float | None = None,
    incentive_cost_usd: float = 0.0,
    secondary_metric_name: str = "secondary_metric",
) -> dict[str, Any]:
    """Compute primary & secondary metrics matching output_json.md and sample_output.csv."""
    # Primary metric computation
    if outcome_status == "pending" or qualifying_outcomes is None:
        primary = {
            "name": objective,
            "value": None,
            "unit": "USD" if objective in {"cost_per_outcome", "net_value"} else "count",
            "status": "pending",
        }
        net_value_per_dollar = None
    elif objective == "cost_per_outcome":
        if qualifying_outcomes == 0:
            primary = {
                "name": "cost_per_outcome",
                "value": None,
                "unit": "USD",
                "status": "unavailable",
            }
        else:
            primary = {
                "name": "cost_per_outcome",
                "value": round(spend_usd / qualifying_outcomes, 2),
                "unit": "USD",
                "status": outcome_status,
            }
        net_value_per_dollar = None
    elif objective == "net_value":
        if outcome_value_usd is None:
            raise ValueError("outcome_value_usd is required for historical net_value computation.")
        net_val = round(qualifying_outcomes * (outcome_value_usd - incentive_cost_usd) - spend_usd, 2)
        primary = {
            "name": "net_value",
            "value": net_val,
            "unit": "USD",
            "status": outcome_status,
        }
        net_value_per_dollar = round(net_val / spend_usd, 2) if spend_usd > 0 else None
    elif objective == "max_confirmed_outcomes":
        primary = {
            "name": "max_confirmed_outcomes",
            "value": int(qualifying_outcomes),
            "unit": "count",
            "status": outcome_status,
        }
        net_value_per_dollar = None
    else:
        raise ValueError(f"Unsupported objective: {objective!r}")

    # Secondary metric computation
    if secondary_status == "pending" or secondary_numerator is None or secondary_denominator is None:
        secondary = {
            "name": secondary_metric_name,
            "value": None,
            "unit": "percent",
            "status": "pending",
            "operator": secondary_operator,
            "limit": secondary_limit_pct,
            "meets_limit": None,
        }
    elif secondary_denominator == 0:
        secondary = {
            "name": secondary_metric_name,
            "value": None,
            "unit": "percent",
            "status": "unavailable",
            "operator": secondary_operator,
            "limit": secondary_limit_pct,
            "meets_limit": None,
        }
    else:
        sec_val = round((secondary_numerator / secondary_denominator) * 100.0, 2)
        meets = _evaluate_guardrail(
            secondary_numerator,
            secondary_denominator,
            secondary_operator,
            secondary_limit_pct,
        )
        secondary = {
            "name": secondary_metric_name,
            "value": sec_val,
            "unit": "percent",
            "status": secondary_status,
            "operator": secondary_operator,
            "limit": secondary_limit_pct,
            "meets_limit": meets,
            "numerator": int(secondary_numerator),
            "denominator": int(secondary_denominator),
        }

    result: dict[str, Any] = {
        "spend_usd": round(spend_usd, 2),
        "qualifying_outcomes": qualifying_outcomes,
        "primary": primary,
        "secondary": secondary,
    }
    if net_value_per_dollar is not None:
        result["net_value_per_dollar"] = net_value_per_dollar
    return result


def compute_block_projection(
    *,
    reservation_price: float,
    hist_outcomes: int,
    hist_spend: float,
    signed_contribution_per_order: float | None = None,
    incentive_cost_usd: float = 0.0,
) -> dict[str, Any]:
    """Project whole outcomes and optional net value for a fixed-price reservation block."""
    if hist_spend <= 0:
        return {
            "reservation_price": reservation_price,
            "projected_outcomes": None,
            "projected_net_value": None,
            "status": "unavailable",
        }
    projected_outcomes = math.floor(reservation_price * hist_outcomes / hist_spend)
    projected_net_value: float | None = None
    net_contrib_per_order: float | None = None
    if signed_contribution_per_order is not None:
        net_contrib_per_order = round(signed_contribution_per_order - incentive_cost_usd, 4)
        projected_net_value = round(projected_outcomes * net_contrib_per_order - reservation_price, 2)

    return {
        "reservation_price": reservation_price,
        "hist_outcomes": hist_outcomes,
        "hist_spend": hist_spend,
        "projected_outcomes": projected_outcomes,
        "signed_contribution_per_order": signed_contribution_per_order,
        "incentive_cost_usd": incentive_cost_usd,
        "net_contribution_per_order": net_contrib_per_order,
        "projected_net_value": projected_net_value,
        "status": "projected",
    }


def compute_test_feasibility(
    *,
    arm_cost: float,
    num_arms: int,
    setup_fee: float,
    available_budget: float,
    start_date: str | None = None,
    needed_per_arm: int | None = None,
    available_per_arm: int | None = None,
    daily_cap_per_arm: int | None = None,
    review_days: int | None = None,
    deadline_date: str | None = None,
) -> dict[str, Any]:
    """Evaluate budget, recipient capacity, delivery days, result date, and deadline feasibility."""
    estimated_cost_usd = round(arm_cost * num_arms + setup_fee, 2)
    fits_budget = estimated_cost_usd <= available_budget + 1e-9

    has_capacity: bool | None = None
    if needed_per_arm is not None and available_per_arm is not None:
        has_capacity = needed_per_arm <= available_per_arm

    delivery_days: int | None = None
    if needed_per_arm is not None and daily_cap_per_arm is not None and daily_cap_per_arm > 0:
        delivery_days = math.ceil(needed_per_arm / daily_cap_per_arm)

    result_date_str: str | None = None
    fits_deadline: bool | None = None
    if start_date is not None and delivery_days is not None and review_days is not None:
        d0 = date.fromisoformat(start_date)
        res_d = d0 + timedelta(days=delivery_days + review_days)
        result_date_str = res_d.isoformat()
        if deadline_date is not None:
            fits_deadline = res_d <= date.fromisoformat(deadline_date)

    return {
        "estimated_cost_usd": estimated_cost_usd,
        "available_for_test_usd": round(available_budget, 2),
        "fits_budget": fits_budget,
        "has_capacity": has_capacity,
        "delivery_days": delivery_days,
        "review_days": review_days,
        "result_date": result_date_str,
        "fits_deadline": fits_deadline,
    }


def infer_output_requirements(case_context: dict[str, Any]) -> dict[str, bool]:
    """Infer deterministic output requirements from request, brief, and ad_limit text."""
    req = case_context["request"]
    q_text = (req.get("question") or "").lower()
    brief_text = (case_context.get("campaign_brief", {}).get("text") or "").lower()
    lim_text = " ".join(
        (l.get("reason") or "").lower() for l in case_context.get("latest_effective_limits", [])
    )
    combined_text = f"{q_text} {brief_text} {lim_text}"

    has_test_pricing = any(
        tok in combined_text
        for tok in (
            "per arm",
            "each arm",
            "for each arm",
            "per proposed test arm",
            "setup charge",
            "setup is $",
            "experiment at $",
            "test prices",
            "media floor is $",
        )
    )
    has_test_deadline = any(
        tok in combined_text
        for tok in (
            "result date",
            "full delivery days",
            "full review days",
            "settle in time",
            "by the test deadline",
            "test result deadline",
        )
    )
    asks_proposed_test = any(
        tok in q_text
        for tok in (
            "propose a ",
            "propose an ",
            "draft a controlled test",
            "sketch the two-arm",
            "follow-up test",
            "what to test next",
        )
    )
    asks_creative = any(
        tok in q_text
        for tok in (
            "opening-shot",
            "opening shot",
            "opening edit",
            "with a timestamp",
            "sentence about",
            "copy test",
            "new creative",
            "creative edit",
            "creative brief",
            "borrow that angle",
            "testable sentence",
        )
    )
    return {
        "has_test_pricing": has_test_pricing,
        "has_test_deadline": has_test_deadline,
        "asks_proposed_test": asks_proposed_test,
        "asks_creative": asks_creative,
    }


def validate_case_output(
    case_output: dict[str, Any],
    case_context: dict[str, Any],
    performance_data: dict[str, Any],
    campaign_ads: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Verify budget conservation, scope/ad caps, secondary guardrails, and citation IDs."""
    errors: list[str] = []
    warnings: list[str] = []

    req = case_context["request"]
    expected_cid = req["case_id"]
    if case_output.get("case_id") != expected_cid:
        errors.append(f"case_id mismatch: {case_output.get('case_id')!r} != {expected_cid!r}")

    budget = float(req["budget_usd"])
    allocs = case_output.get("allocations_json") or []
    unalloc = float(case_output.get("unallocated_budget_usd", 0.0))

    alloc_sum = sum(float(a["allocation_usd"]) for a in allocs)
    if unalloc < -1e-6:
        errors.append(f"Negative unallocated_budget_usd: {unalloc}")
    if abs((alloc_sum + unalloc) - budget) > 1e-6:
        errors.append(
            f"Budget conservation failed: alloc_sum({alloc_sum}) + unallocated({unalloc}) != budget({budget})"
        )

    scopes_by_id = {s["scope_id"]: s for s in case_context.get("scopes", [])}
    limits_by_pair = {
        (l["scope_id"], l["ad_id"]): l for l in case_context.get("latest_effective_limits", [])
    }

    # Index secondary metrics by (scope_id, ad_id) from performance_data + decision_metrics_json
    delivs_by_pair: dict[tuple[str, str], list[str]] = {}
    for d in performance_data.get("deliveries", []):
        delivs_by_pair.setdefault((d["scope_id"], d["ad_id"]), []).append(d["delivery_id"])

    dm_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    for item in case_output.get("decision_metrics_json") or []:
        sid = item.get("scope", {}).get("scope_id")
        aid = item.get("ad_variant_id")
        if sid and aid:
            dm_by_pair[(sid, aid)] = item

    sec_metric_name = req["secondary_metric"]
    sec_op = req["secondary_operator"]
    sec_limit = float(req["secondary_limit_pct"])
    scope_totals: dict[str, float] = {}

    # Check secondary and outcome guardrails from settled performance data
    for a in allocs:
        aid = a["ad_variant_id"]
        sid = a["scope"]["scope_id"]
        amt = float(a["allocation_usd"])
        if amt <= 0:
            errors.append(f"Non-positive allocation {amt} for ({aid}, {sid})")
        scope_totals[sid] = scope_totals.get(sid, 0.0) + amt

        sc = scopes_by_id.get(sid)
        if sc is None:
            errors.append(f"Allocated scope {sid} does not belong to {expected_cid}")
        else:
            if sc.get("eligible") != 1:
                errors.append(f"Allocated scope {sid} is ineligible (eligible={sc.get('eligible')})")
            sc_cap = sc.get("max_spend_usd")
            if sc_cap is not None and float(sc_cap) <= 0:
                errors.append(f"Allocated scope {sid} has zero forward cap ({sc_cap})")
            elif sc_cap is not None and amt > float(sc_cap) + 1e-6:
                errors.append(f"Allocation {amt} exceeds scope {sid} cap {sc_cap}")

        lim = limits_by_pair.get((sid, aid))
        if lim is not None and lim.get("max_spend_usd") is not None:
            if float(lim["max_spend_usd"]) <= 0:
                errors.append(f"Allocated ({aid}, {sid}) has zero ad_limit cap ({lim['limit_id']})")
            elif amt > float(lim["max_spend_usd"]) + 1e-6:
                errors.append(
                    f"Allocation {amt} exceeds ad_limit {lim['limit_id']} cap {lim['max_spend_usd']}"
                )

        # Check outcome and secondary guardrails from settled performance data
        dids = delivs_by_pair.get((sid, aid), [])
        event_name = req["success_event"]
        out_reports = [
            performance_data.get("outcomes_by_delivery", {}).get(did, {}).get(event_name)
            for did in dids
        ]
        out_reports = [o for o in out_reports if o is not None]
        if out_reports and any(o["status"] != "confirmed" for o in out_reports):
            errors.append(f"Allocated ({aid}, {sid}) has non-confirmed primary outcome report")

        sec_reports = [
            performance_data.get("secondary_by_delivery", {}).get(did, {}).get(sec_metric_name)
            for did in dids
        ]
        sec_reports = [sr for sr in sec_reports if sr is not None]
        if not sec_reports and dids:
            errors.append(f"Allocated ({aid}, {sid}) is missing secondary report for {sec_metric_name}")
        elif sec_reports:
            if any(sr["status"] != "confirmed" for sr in sec_reports):
                errors.append(f"Allocated ({aid}, {sid}) has non-confirmed secondary report")
            else:
                num = sum(int(sr["numerator"]) for sr in sec_reports)
                den = sum(int(sr["denominator"]) for sr in sec_reports)
                if den == 0 or not _evaluate_guardrail(num, den, sec_op, sec_limit):
                    errors.append(
                        f"Allocated ({aid}, {sid}) fails secondary guardrail ({num}/{den} vs {sec_op} {sec_limit}%)"
                    )
        else:
            dm = dm_by_pair.get((sid, aid))
            if dm and dm.get("secondary", {}).get("meets_limit") is not True:
                errors.append(f"Allocated ({aid}, {sid}) has meets_limit != True in decision_metrics_json")
            elif not dm:
                warnings.append(f"No secondary report found in performance_data for allocated ({aid}, {sid})")

    for sid, total in scope_totals.items():
        sc = scopes_by_id.get(sid)
        if sc and sc.get("max_spend_usd") is not None and total > float(sc["max_spend_usd"]) + 1e-6:
            errors.append(f"Combined scope {sid} allocation {total} exceeds scope cap {sc['max_spend_usd']}")

    # Verify evidence_refs_json source IDs and known ad_variant_ids
    known_ad_ids: set[str] = {a["ad_id"] for a in (campaign_ads or [])}
    for d in performance_data.get("deliveries", []):
        known_ad_ids.add(d["ad_id"])

    for a in allocs:
        if known_ad_ids and a["ad_variant_id"] not in known_ad_ids:
            errors.append(
                f"allocations_json uses invalid/unknown ad_variant_id {a['ad_variant_id']!r} (check for whitespace or typos)"
            )
    for dm_item in case_output.get("decision_metrics_json") or []:
        if known_ad_ids and dm_item.get("ad_variant_id") not in known_ad_ids:
            errors.append(
                f"decision_metrics_json uses invalid/unknown ad_variant_id {dm_item.get('ad_variant_id')!r} (check for whitespace or typos)"
            )

    known_ids: set[str] = {expected_cid, req["campaign_id"]}
    brief_fn = case_context.get("campaign_brief", {}).get("filename")
    if brief_fn:
        known_ids.add(brief_fn)
    known_ids.update(scopes_by_id.keys())
    known_ids.update(s["scope_id"] for s in performance_data.get("extra_scopes", []))
    known_ids.update(l["limit_id"] for l in case_context.get("ad_limits", []))
    for d in performance_data.get("deliveries", []):
        known_ids.add(d["delivery_id"])
        known_ids.add(d["ad_id"])
    for a in campaign_ads or []:
        known_ids.add(a["ad_id"])
    for m in performance_data.get("outcomes_by_delivery", {}).values():
        known_ids.update(r["report_id"] for r in m.values())
    for m in performance_data.get("funnel_by_delivery", {}).values():
        known_ids.update(r["report_id"] for r in m.values())
    for m in performance_data.get("secondary_by_delivery", {}).values():
        known_ids.update(r["report_id"] for r in m.values())
    for c in performance_data.get("ab_tests", []):
        known_ids.add(c["comparison_id"])
    for segs in performance_data.get("video_segments_by_delivery", {}).values():
        known_ids.update(s["segment_report_id"] for s in segs)

    for ref in case_output.get("evidence_refs_json") or []:
        sid = ref.get("source_id", "")
        if sid not in known_ids:
            errors.append(
                f"evidence_refs_json cites invalid source_id {sid!r} (must be exact ID from ledger, e.g. {brief_fn or 'brief.md'}, scope_*, ad-limit_*, delivery_*, outcome-report_*, secondary-report_*, ab-test_*, video-segment_*, ad_*, or {expected_cid}; never 'pair_metrics' or 'brief_*')"
            )

    # Verify primary/secondary values in decision_metrics_json against independent SQLite math
    ov = float(req["outcome_value_usd"]) if req.get("outcome_value_usd") else None
    ic = float(req["incentive_cost_usd"]) if req.get("incentive_cost_usd") else 0.0
    event_name = req["success_event"]
    for (sid, aid), dm in dm_by_pair.items():
        dels = [d for d in performance_data.get("deliveries", []) if d["scope_id"] == sid and d["ad_id"] == aid]
        if not dels:
            continue
        spend = sum(float(d["spend_usd"]) for d in dels)
        out_recs = [performance_data.get("outcomes_by_delivery", {}).get(d["delivery_id"], {}).get(event_name) for d in dels]
        out_recs = [o for o in out_recs if o is not None]
        if not out_recs:
            q_out, out_st = None, "unavailable"
        elif any(o["status"] == "pending" for o in out_recs):
            q_out, out_st = None, "pending"
        else:
            q_out, out_st = sum(int(o["count"]) for o in out_recs), "confirmed"

        sec_recs = [performance_data.get("secondary_by_delivery", {}).get(d["delivery_id"], {}).get(sec_metric_name) for d in dels]
        sec_recs = [s for s in sec_recs if s is not None]
        if not sec_recs:
            s_num, s_den, s_st = None, None, "unavailable"
        elif any(s["status"] == "pending" for s in sec_recs):
            s_num, s_den, s_st = None, None, "pending"
        else:
            s_num = sum(int(s["numerator"]) for s in sec_recs)
            s_den = sum(int(s["denominator"]) for s in sec_recs)
            s_st = "confirmed"

        if req["objective"] == "net_value" and ov is None:
            exp_sec = compute_ad_metrics(
                objective="max_confirmed_outcomes",
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_st,
                secondary_numerator=s_num,
                secondary_denominator=s_den,
                secondary_status=s_st,
                secondary_operator=sec_op,
                secondary_limit_pct=sec_limit,
                secondary_metric_name=sec_metric_name,
            )["secondary"]
        else:
            exp = compute_ad_metrics(
                objective=req["objective"],
                spend_usd=spend,
                qualifying_outcomes=q_out,
                outcome_status=out_st,
                secondary_numerator=s_num,
                secondary_denominator=s_den,
                secondary_status=s_st,
                secondary_operator=sec_op,
                secondary_limit_pct=sec_limit,
                outcome_value_usd=ov,
                incentive_cost_usd=ic,
                secondary_metric_name=sec_metric_name,
            )
            exp_sec = exp["secondary"]
            p_pred = dm.get("primary", {}).get("value")
            p_st_pred = dm.get("primary", {}).get("status")
            p_exp = exp["primary"]["value"]
            p_st_exp = exp["primary"]["status"]
            if p_st_pred != p_st_exp and not (req["objective"] == "max_confirmed_outcomes" and p_st_pred == "projected"):
                errors.append(
                    f"decision_metrics_json ({aid},{sid}) primary.status={p_st_pred!r} != expected {p_st_exp!r}"
                )
            elif p_st_exp == "confirmed" and p_exp is not None:
                if p_pred is None or abs(float(p_pred) - float(p_exp)) > 0.05:
                    errors.append(
                        f"decision_metrics_json ({aid},{sid}) primary.value={p_pred} != expected {p_exp}"
                    )

        s_pred = dm.get("secondary", {}).get("value")
        s_st_pred = dm.get("secondary", {}).get("status")
        s_meets_pred = dm.get("secondary", {}).get("meets_limit")
        if s_st_pred != exp_sec["status"]:
            errors.append(
                f"decision_metrics_json ({aid},{sid}) secondary.status={s_st_pred!r} != expected {exp_sec['status']!r}"
            )
        if s_meets_pred != exp_sec["meets_limit"]:
            errors.append(
                f"decision_metrics_json ({aid},{sid}) secondary.meets_limit={s_meets_pred} != expected {exp_sec['meets_limit']}"
            )
        elif exp_sec["value"] is not None and (s_pred is None or abs(float(s_pred) - float(exp_sec["value"])) > 0.05):
            errors.append(
                f"decision_metrics_json ({aid},{sid}) secondary.value={s_pred} != expected {exp_sec['value']}"
            )

    # Require full decision_metrics_json coverage for all eligible (scope_id, ad_id) case_scope pairs
    eligible_scope_ids = {sid for sid, sc in scopes_by_id.items() if sc.get("eligible") == 1}
    expected_pairs = {
        (d["scope_id"], d["ad_id"])
        for d in performance_data.get("deliveries", [])
        if d.get("source_kind") == "case_scope" and d["scope_id"] in eligible_scope_ids
    }
    missing_dm_pairs = sorted(expected_pairs - set(dm_by_pair.keys()))
    if missing_dm_pairs:
        errors.append(
            f"decision_metrics_json is missing {len(missing_dm_pairs)} evaluated (scope_id, ad_id) pairs: {missing_dm_pairs}"
        )

    # Check conditional test keys and strict comparisons_json grounding
    reqs_flags = infer_output_requirements(case_context)
    has_test_pricing = reqs_flags["has_test_pricing"]
    has_test_deadline = reqs_flags["has_test_deadline"]

    known_comp_ids = {c["comparison_id"] for c in performance_data.get("ab_tests", [])}
    analyzed_comp_ids: set[str] = set()

    for comp in case_output.get("comparisons_json") or []:
        st = comp.get("status")
        if st == "analyzed":
            cid = comp.get("comparison_id")
            if cid:
                analyzed_comp_ids.add(cid)
            if cid not in known_comp_ids:
                errors.append(
                    f"comparisons_json status='analyzed' cites invalid comparison_id {cid!r}; valid ab_tests in ledger: {sorted(known_comp_ids)}"
                )
        elif st == "proposed":
            if has_test_pricing:
                for req_k in ("estimated_cost_usd", "available_for_test_usd", "fits_budget"):
                    if comp.get(req_k) is None:
                        errors.append(f"Proposed comparison missing required pricing key {req_k!r}")
                avail_val = comp.get("available_for_test_usd")
                est_val = comp.get("estimated_cost_usd")
                fits_val = comp.get("fits_budget")
                if avail_val is not None and abs(float(avail_val) - unalloc) > 0.01:
                    errors.append(
                        f"Proposed comparison available_for_test_usd ({avail_val}) must equal unallocated_budget_usd ({unalloc})"
                    )
                if est_val is not None and avail_val is not None and fits_val is not None:
                    expected_fits = float(est_val) <= float(avail_val) + 1e-6
                    if bool(fits_val) != expected_fits:
                        errors.append(
                            f"Proposed comparison fits_budget ({fits_val}) disagrees with estimated_cost_usd ({est_val}) <= available_for_test_usd ({avail_val})"
                        )
            else:
                for extra_k in ("estimated_cost_usd", "available_for_test_usd", "fits_budget"):
                    if comp.get(extra_k) is not None:
                        errors.append(
                            f"Proposed comparison must NOT include {extra_k!r} when no test pricing is specified"
                        )
            if has_test_deadline:
                if comp.get("fits_deadline") is None:
                    errors.append("Proposed comparison missing required deadline key 'fits_deadline'")
            else:
                if comp.get("fits_deadline") is not None:
                    errors.append(
                        "Proposed comparison must NOT include 'fits_deadline' when no test result deadline is specified"
                    )

    missing_comps = sorted(known_comp_ids - analyzed_comp_ids)
    if missing_comps:
        errors.append(
            f"comparisons_json must include analyzed entries for all ab_tests in ledger: missing {missing_comps}"
        )

    if reqs_flags["asks_proposed_test"] and not any(c.get("status") == "proposed" for c in (case_output.get("comparisons_json") or [])):
        errors.append(
            "Question asks to propose/design a follow-up test, so comparisons_json must include a status='proposed' entry"
        )

    if reqs_flags["asks_creative"] and not (case_output.get("creative_recommendations_json") or []):
        errors.append(
            "Question asks for a creative edit/copy change/opening test, so creative_recommendations_json cannot be empty"
        )

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}
