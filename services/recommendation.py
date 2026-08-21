import os
import httpx
from typing import Optional
from models.schemas import RouteAnalysis, ROIAnalyzeRequest, SuccessLikelihood


class RecommendationService:
    def __init__(self):
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        self.openrouter_base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        self.model = os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")

    def _build_prompt(self, request: ROIAnalyzeRequest, routes: list[RouteAnalysis]) -> str:
        routes_summary = "\n".join([
            f"- {r.routeName}: Cost {r.estimatedCost} ({r.costSource.value}), Time {r.estimatedTimeMonths}, "
            f"Success: {r.successLikelihood.value}, Net Benefit: {r.netBenefit}"
            for r in routes
        ])

        return f"""You are a legal cost-benefit analyst for Indian law. Provide a clear, honest recommendation.

User Case:
- Claim Value: ₹{request.claimValue:,.0f}
- Dispute Type: {request.disputeType.value}
- Case Description: {request.caseDescription}
- Strong Evidence: {request.hasStrongEvidence}
- Urgency: {request.urgency.value}
- State: {request.state}
- Complexity: {request.caseComplexity.value}

Available Routes:
{routes_summary}

Rules:
1. Be decisive: recommend ONE specific route OR advise against formal legal action
2. If costs likely exceed recovery, say so clearly: "Not worth pursuing formal legal action"
3. Consider: claim size vs costs, evidence strength, time, success likelihood
4. Small claims (<₹5,000): rarely worth civil court; Lok Adalat preferred
5. Large claims (>₹5 lakh): formal litigation more proportionally viable
6. This is DECISION SUPPORT, not legal/financial advice
7. Keep recommendation to 2-3 sentences max

Format:
RECOMMENDATION: [your clear recommendation]
REASONING: [2-3 sentences explaining why]"""

    async def get_recommendation(self, request: ROIAnalyzeRequest, routes: list[RouteAnalysis]) -> tuple[str, str]:
        if not self.openrouter_api_key:
            return self._fallback_recommendation(request, routes)

        prompt = self._build_prompt(request, routes)

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    f"{self.openrouter_base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.openrouter_api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://nyaya360.com",
                        "X-Title": "Nyaya360 Legal ROI Calculator"
                    },
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": "You are a pragmatic legal cost-benefit analyst. Be honest, decisive, and concise. Never give definitive legal advice."},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.2,
                        "max_tokens": 300
                    }
                )
                response.raise_for_status()
                result = response.json()
                content = result["choices"][0]["message"]["content"].strip()

            if "RECOMMENDATION:" in content and "REASONING:" in content:
                rec_part = content.split("RECOMMENDATION:")[1].split("REASONING:")[0].strip()
                reason_part = content.split("REASONING:")[1].strip()
                return rec_part, reason_part
            else:
                return self._fallback_recommendation(request, routes)
        except Exception:
            return self._fallback_recommendation(request, routes)

    def _fallback_recommendation(self, request: ROIAnalyzeRequest, routes: list[RouteAnalysis]) -> tuple[str, str]:
        if not routes:
            return (
                "No applicable legal routes found for this dispute type.",
                "The dispute type may not match standard legal categories. Consult a lawyer."
            )

        viable_routes = [r for r in routes if not r.netBenefit.startswith("Negative")]
        if not viable_routes:
            best = min(routes, key=lambda r: self._parse_cost_min(r.estimatedCost))
            return (
                f"Not worth pursuing formal legal action — costs (₹{self._parse_cost_min(best.estimatedCost):,}+) likely exceed recovery of ₹{request.claimValue:,.0f}.",
                f"All available routes show negative or near-zero net benefit. Consider informal settlement or writing off the amount."
            )

        best = max(viable_routes, key=lambda r: self._parse_net_max(r.netBenefit))
        if request.claimValue < 5000 and best.routeName != "Lok Adalat / Small Claims":
            return (
                "Pursue Lok Adalat / Small Claims — near-zero cost, fast resolution for small amounts.",
                f"Claim of ₹{request.claimValue:,.0f} is too small for formal litigation; Lok Adalat costs nominal fees and resolves in weeks."
            )

        return (
            f"Pursue {best.routeName} — best cost-benefit balance for your claim of ₹{request.claimValue:,.0f}.",
            f"Estimated net benefit: {best.netBenefit}. Success likelihood: {best.successLikelihood.value}. Timeframe: {best.estimatedTimeMonths}."
        )

    def _parse_cost_min(self, cost_str: str) -> int:
        import re
        nums = re.findall(r'[\d,]+', cost_str)
        return int(nums[0].replace(',', '')) if nums else 0

    def _parse_net_max(self, net_str: str) -> int:
        import re
        if net_str.startswith("Negative"):
            return -1000000
        nums = re.findall(r'[\d,]+', net_str)
        return int(nums[-1].replace(',', '')) if nums else 0


DISCLAIMER = (
    "These are rough estimates based on general patterns and available state-level data. "
    "Exact costs vary by specific court, specific lawyer, case specifics, and current fee schedules. "
    "This is NOT financial or legal advice — it is decision-support information only. "
    "Users should verify current fees via the officialFeeCheckUrl where provided, "
    "or contact their local court registry / a qualified advocate for accurate quotes."
)