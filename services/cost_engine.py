import yaml
import os
from typing import Optional
from dataclasses import dataclass
from models.schemas import (
    DisputeType, CaseComplexity, CostSource, SuccessLikelihood,
    RouteAnalysis, ROIAnalyzeRequest
)


@dataclass
class RouteConfig:
    route_id: str
    route_name: str
    description: str
    applicable_dispute_types: list[str]
    base_cost_min: int
    base_cost_max: int
    base_time_min: int
    base_time_max: int
    success_likelihood: str
    official_fee_check_url: Optional[str]
    cost_notes: str


@dataclass
class StateOverride:
    civil_court: dict
    consumer_forum: dict
    high_court_writ: dict
    lok_adalat: dict


class CostBenefitEngine:
    def __init__(self):
        kb_dir = os.path.join(os.path.dirname(__file__), "..", "legal_cost_kb")
        routes_path = os.path.join(kb_dir, "routes.yaml")
        state_path = os.path.join(kb_dir, "state_overrides.yaml")

        with open(routes_path, "r") as f:
            routes_data = yaml.safe_load(f)
        with open(state_path, "r") as f:
            state_data = yaml.safe_load(f)

        self.routes = self._load_routes(routes_data["routes"])
        self.complexity_multipliers = routes_data["complexity_multipliers"]
        self.small_claim_threshold = routes_data["small_claim_threshold_inr"]
        self.large_claim_threshold = routes_data["large_claim_threshold_inr"]
        self.state_overrides = state_data["state_overrides"]
        self.generic_fallback = state_data["generic_fallback"]

    def _load_routes(self, routes_data: list) -> dict[str, RouteConfig]:
        routes = {}
        for r in routes_data:
            routes[r["route_id"]] = RouteConfig(
                route_id=r["route_id"],
                route_name=r["route_name"],
                description=r["description"],
                applicable_dispute_types=r["applicable_dispute_types"],
                base_cost_min=r["base_cost_inr"]["min"],
                base_cost_max=r["base_cost_inr"]["max"],
                base_time_min=r["base_time_months"]["min"],
                base_time_max=r["base_time_months"]["max"],
                success_likelihood=r["success_likelihood"],
                official_fee_check_url=r.get("official_fee_check_url"),
                cost_notes=r.get("cost_notes", "")
            )
        return routes

    def _get_state_override(self, state: str) -> dict:
        state_lower = state.lower().replace(" ", "_")
        return self.state_overrides.get(state_lower, self.generic_fallback)

    def _is_route_applicable(self, route: RouteConfig, dispute_type: DisputeType) -> bool:
        return dispute_type.value in route.applicable_dispute_types

    def _calculate_civil_court_cost(self, claim_value: float, state_override: dict, complexity: CaseComplexity) -> tuple[int, int]:
        cc = state_override["civil_court"]
        fee_pct_min = cc["court_fee_percentage_min"] / 100
        fee_pct_max = cc["court_fee_percentage_max"] / 100
        court_fee_min = int(claim_value * fee_pct_min)
        court_fee_max = int(claim_value * fee_pct_max)

        advocate_min = cc["advocate_fee_per_hearing_min"]
        advocate_max = cc["advocate_fee_per_hearing_max"]

        hearings_key = f"typical_hearings_{complexity.value}"
        hearings = cc.get(hearings_key, cc["typical_hearings_moderate"])

        advocate_cost_min = advocate_min * hearings
        advocate_cost_max = advocate_max * hearings

        total_min = court_fee_min + advocate_cost_min
        total_max = court_fee_max + advocate_cost_max

        return total_min, total_max

    def _calculate_consumer_forum_cost(self, claim_value: float, state_override: dict, complexity: CaseComplexity) -> tuple[int, int]:
        cf = state_override["consumer_forum"]
        if claim_value <= 500000:
            court_fee = cf["court_fee_fixed_up_to_5lakh"]
        else:
            pct = cf["court_fee_percentage_above_5lakh"] / 100
            court_fee = int(claim_value * pct)

        multiplier = self.complexity_multipliers[complexity.value]
        return int(court_fee * multiplier), int(court_fee * multiplier * 1.5)

    def _calculate_lok_adalat_cost(self, state_override: dict, complexity: CaseComplexity) -> tuple[int, int]:
        base = state_override["lok_adalat"]["court_fee_fixed"]
        multiplier = self.complexity_multipliers[complexity.value]
        return int(base * multiplier), int(base * multiplier * 2)

    def _calculate_high_court_writ_cost(self, state_override: dict, complexity: CaseComplexity) -> tuple[int, int]:
        hc = state_override["high_court_writ"]
        court_fee = hc["court_fee_fixed"]
        advocate_min = 15000
        advocate_max = 30000

        hearings = {"simple": 4, "moderate": 8, "complex": 12}[complexity.value]
        advocate_cost_min = advocate_min * hearings
        advocate_cost_max = advocate_max * hearings

        total_min = court_fee + advocate_cost_min
        total_max = court_fee + advocate_cost_max
        return total_min, total_max

    def _calculate_route_cost(self, route: RouteConfig, claim_value: float, state_override: dict, complexity: CaseComplexity) -> tuple[int, int]:
        if route.route_id == "civil_court":
            return self._calculate_civil_court_cost(claim_value, state_override, complexity)
        elif route.route_id == "consumer_forum":
            return self._calculate_consumer_forum_cost(claim_value, state_override, complexity)
        elif route.route_id == "lok_adalat":
            return self._calculate_lok_adalat_cost(state_override, complexity)
        elif route.route_id == "high_court_writ":
            return self._calculate_high_court_writ_cost(state_override, complexity)
        else:
            multiplier = self.complexity_multipliers[complexity.value]
            return (
                int(route.base_cost_min * multiplier),
                int(route.base_cost_max * multiplier)
            )

    def _calculate_route_time(self, route: RouteConfig, complexity: CaseComplexity) -> tuple[int, int]:
        multiplier = self.complexity_multipliers[complexity.value]
        return (
            max(1, int(route.base_time_min * multiplier)),
            max(1, int(route.base_time_max * multiplier))
        )

    def _format_range(self, min_val: int, max_val: int, unit: str = "INR") -> str:
        if unit == "INR":
            return f"₹{min_val:,} - ₹{max_val:,}"
        elif unit == "months":
            if min_val == max_val:
                return f"{min_val} month{'s' if min_val != 1 else ''}"
            return f"{min_val}-{max_val} months"

    def _calculate_net_benefit(self, claim_value: float, cost_min: int, cost_max: int) -> str:
        net_min = int(claim_value - cost_max)
        net_max = int(claim_value - cost_min)
        if net_max < 0:
            return f"Negative (likely loss of ₹{abs(net_min):,} - ₹{abs(net_max):,})"
        elif net_min < 0:
            return f"₹{0:,} - ₹{net_max:,} (could be negative)"
        else:
            return f"₹{net_min:,} - ₹{net_max:,}"

    def _should_suppress_civil_court(self, claim_value: float) -> bool:
        return claim_value < self.small_claim_threshold

    def _should_suppress_lok_adalat(self, claim_value: float) -> bool:
        return claim_value > self.large_claim_threshold

    def _get_suppression_note(self, route: RouteConfig, claim_value: float) -> str:
        if route.route_id == "civil_court" and self._should_suppress_civil_court(claim_value):
            return f" [NOT RECOMMENDED for claims under ₹{self.small_claim_threshold:,}: court fees and advocate costs typically exceed recovery amount. Consider Lok Adalat instead.]"
        if route.route_id == "lok_adalat" and self._should_suppress_lok_adalat(claim_value):
            return f" [NOT RECOMMENDED for claims above ₹{self.large_claim_threshold:,}: Lok Adalat is designed for small, straightforward claims. Consider Civil Court or Consumer Forum instead.]"
        return ""

    def analyze(self, request: ROIAnalyzeRequest, document_fees: Optional[dict] = None) -> list[RouteAnalysis]:
        state_override = self._get_state_override(request.state)
        results = []

        for route in self.routes.values():
            if not self._is_route_applicable(route, request.disputeType):
                continue

            # Suppress Lok Adalat for claims above large_claim_threshold
            if route.route_id == "lok_adalat" and self._should_suppress_lok_adalat(request.claimValue):
                continue

            cost_source = CostSource.ESTIMATED
            cost_min, cost_max = self._calculate_route_cost(route, request.claimValue, state_override, request.caseComplexity)
            time_min, time_max = self._calculate_route_time(route, request.caseComplexity)

            if document_fees and route.route_id in document_fees:
                doc_cost = document_fees[route.route_id]
                cost_min = int(doc_cost * 0.9)
                cost_max = int(doc_cost * 1.1)
                cost_source = CostSource.DOCUMENT

            net_benefit = self._calculate_net_benefit(request.claimValue, cost_min, cost_max)
            suppression_note = self._get_suppression_note(route, request.claimValue)
            description = route.description + suppression_note

            results.append(RouteAnalysis(
                routeName=route.route_name,
                estimatedCost=self._format_range(cost_min, cost_max, "INR"),
                costSource=cost_source,
                estimatedTimeMonths=self._format_range(time_min, time_max, "months"),
                successLikelihood=SuccessLikelihood(route.success_likelihood),
                netBenefit=net_benefit,
                description=description,
                officialFeeCheckUrl=route.official_fee_check_url
            ))

        return results