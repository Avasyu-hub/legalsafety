import pytest
from httpx import AsyncClient, ASGITransport
from main import app
from models.schemas import (
    DisputeType, Urgency, CaseComplexity, CostSource, SuccessLikelihood
)
from services.cost_engine import CostBenefitEngine
from services.recommendation import RecommendationService


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
def cost_engine():
    return CostBenefitEngine()


@pytest.fixture
def recommendation_service():
    return RecommendationService()


class TestROIAnalyzeEndpoint:
    @pytest.mark.asyncio
    async def test_clearly_worth_pursuing(self, client):
        """Large claim with strong evidence - should recommend pursuing"""
        response = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 500000,
            "disputeType": "money_recovery",
            "caseDescription": "Loan agreement signed, borrower defaulted after 6 months. Have signed agreement and bank transfer records.",
            "hasStrongEvidence": True,
            "urgency": "medium",
            "state": "delhi",
            "caseComplexity": "moderate"
        })
        assert response.status_code == 200
        data = response.json()
        assert "routes" in data
        assert len(data["routes"]) > 0
        assert "recommendation" in data
        assert "recommendationReasoning" in data
        assert "disclaimer" in data
        assert "Pursue" in data["recommendation"] or "Lok Adalat" in data["recommendation"]

    @pytest.mark.asyncio
    async def test_clearly_not_worth_pursuing(self, client):
        """Small claim with high costs - should recommend against formal action"""
        response = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 3000,
            "disputeType": "money_recovery",
            "caseDescription": "Small personal loan to friend, no written agreement, only WhatsApp messages.",
            "hasStrongEvidence": False,
            "urgency": "low",
            "state": "maharashtra",
            "caseComplexity": "simple"
        })
        assert response.status_code == 200
        data = response.json()
        assert "routes" in data
        assert "recommendation" in data
        assert "Not worth pursuing" in data["recommendation"] or "Lok Adalat" in data["recommendation"]

    @pytest.mark.asyncio
    async def test_state_specific_vs_generic_fallback(self, client):
        """Test that state-specific overrides work vs generic fallback"""
        response_delhi = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 200000,
            "disputeType": "money_recovery",
            "caseDescription": "Business loan default with signed contract and payment records.",
            "hasStrongEvidence": True,
            "urgency": "high",
            "state": "delhi",
            "caseComplexity": "moderate"
        })
        response_unknown = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 200000,
            "disputeType": "money_recovery",
            "caseDescription": "Business loan default with signed contract and payment records.",
            "hasStrongEvidence": True,
            "urgency": "high",
            "state": "unknown_state_xyz",
            "caseComplexity": "moderate"
        })
        assert response_delhi.status_code == 200
        assert response_unknown.status_code == 200
        delhi_data = response_delhi.json()
        unknown_data = response_unknown.json()
        delhi_civil = next((r for r in delhi_data["routes"] if r["routeName"] == "Civil Court (District / Subordinate)"), None)
        unknown_civil = next((r for r in unknown_data["routes"] if r["routeName"] == "Civil Court (District / Subordinate)"), None)
        assert delhi_civil is not None
        assert unknown_civil is not None
        assert delhi_civil["estimatedCost"] != unknown_civil["estimatedCost"]

    @pytest.mark.asyncio
    async def test_cheque_bounce_dispute(self, client):
        """Cheque bounce should have applicable routes"""
        response = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 100000,
            "disputeType": "cheque_bounce",
            "caseDescription": "Cheque returned for insufficient funds. Have original cheque and bank memo.",
            "hasStrongEvidence": True,
            "urgency": "high",
            "state": "karnataka",
            "caseComplexity": "simple"
        })
        assert response.status_code == 200
        data = response.json()
        route_names = [r["routeName"] for r in data["routes"]]
        assert "Lok Adalat / Small Claims" in route_names

    @pytest.mark.asyncio
    async def test_consumer_complaint_dispute(self, client):
        """Consumer dispute should include consumer forum"""
        response = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 75000,
            "disputeType": "defective_product",
            "caseDescription": "Purchased laptop with manufacturing defect. Company refused warranty claim.",
            "hasStrongEvidence": True,
            "urgency": "medium",
            "state": "tamil_nadu",
            "caseComplexity": "moderate"
        })
        assert response.status_code == 200
        data = response.json()
        route_names = [r["routeName"] for r in data["routes"]]
        assert "Consumer Forum (District Commission)" in route_names

    @pytest.mark.asyncio
    async def test_high_court_writ_dispute(self, client):
        """Writ petitions should only show high court writ route"""
        response = await client.post("/api/roi-calculator/analyze", json={
            "claimValue": 1,
            "disputeType": "writ_mandamus",
            "caseDescription": "Government authority failed to perform statutory duty despite repeated requests.",
            "hasStrongEvidence": True,
            "urgency": "high",
            "state": "gujarat",
            "caseComplexity": "complex"
        })
        assert response.status_code == 200
        data = response.json()
        route_names = [r["routeName"] for r in data["routes"]]
        assert "High Court Writ Petition" in route_names
        assert "Civil Court (District / Subordinate)" not in route_names
        assert "Consumer Forum (District Commission)" not in route_names


class TestROIAnalyzeWithDocumentEndpoint:
    @pytest.mark.asyncio
    async def test_document_upload_invalid_file_type(self, client):
        """Reject non-PDF/image files"""
        response = await client.post("/api/roi-calculator/analyze-with-document",
            files={"file": ("test.txt", b"plain text", "text/plain")},
            data={
                "claimValue": "100000",
                "disputeType": "money_recovery",
                "caseDescription": "Test case description for document upload",
                "hasStrongEvidence": "true",
                "urgency": "medium",
                "state": "delhi",
                "caseComplexity": "moderate"
            }
        )
        assert response.status_code == 400
        assert "Unsupported file type" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_document_upload_empty_file(self, client):
        """Reject empty files"""
        response = await client.post("/api/roi-calculator/analyze-with-document",
            files={"file": ("test.pdf", b"", "application/pdf")},
            data={
                "claimValue": "100000",
                "disputeType": "money_recovery",
                "caseDescription": "Test case description for document upload",
                "hasStrongEvidence": "true",
                "urgency": "medium",
                "state": "delhi",
                "caseComplexity": "moderate"
            }
        )
        assert response.status_code == 400
        assert "Empty file" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_document_upload_no_filename(self, client):
        """Reject upload without filename"""
        response = await client.post("/api/roi-calculator/analyze-with-document",
            files={"file": (None, b"%PDF-1.4 test", "application/pdf")},
            data={
                "claimValue": "100000",
                "disputeType": "money_recovery",
                "caseDescription": "Test case description for document upload",
                "hasStrongEvidence": "true",
                "urgency": "medium",
                "state": "delhi",
                "caseComplexity": "moderate"
            }
        )
        assert response.status_code in (400, 422)
        detail = response.json().get("detail", "")
        if isinstance(detail, list):
            detail = str(detail)
        assert "file" in detail.lower() or "uploadfile" in detail.lower()


class TestCostEngine:
    def test_civil_court_included_with_warning_for_small_claims(self, cost_engine):
        """Civil court should be included for claims < 5000 but with warning note"""
        from models.schemas import ROIAnalyzeRequest
        request = ROIAnalyzeRequest(
            claimValue=3000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Small loan default case",
            hasStrongEvidence=True,
            urgency=Urgency.LOW,
            state="delhi",
            caseComplexity=CaseComplexity.SIMPLE
        )
        routes = cost_engine.analyze(request)
        route_names = [r.routeName for r in routes]
        assert "Civil Court (District / Subordinate)" in route_names
        civil_court = next(r for r in routes if r.routeName == "Civil Court (District / Subordinate)")
        assert "NOT RECOMMENDED" in civil_court.description
        assert civil_court.netBenefit.startswith("Negative")

    def test_civil_court_included_for_larger_claims(self, cost_engine):
        """Civil court should be included for claims >= 5000"""
        from models.schemas import ROIAnalyzeRequest
        request = ROIAnalyzeRequest(
            claimValue=10000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Loan default with agreement",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.MODERATE
        )
        routes = cost_engine.analyze(request)
        route_names = [r.routeName for r in routes]
        assert "Civil Court (District / Subordinate)" in route_names

    def test_state_override_applied(self, cost_engine):
        """State-specific fees should differ from generic"""
        from models.schemas import ROIAnalyzeRequest
        request_delhi = ROIAnalyzeRequest(
            claimValue=100000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Test case for state override",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.MODERATE
        )
        request_generic = ROIAnalyzeRequest(
            claimValue=100000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Test case for state override",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="unknown_state",
            caseComplexity=CaseComplexity.MODERATE
        )
        delhi_routes = cost_engine.analyze(request_delhi)
        generic_routes = cost_engine.analyze(request_generic)
        delhi_civil = next(r for r in delhi_routes if r.routeName == "Civil Court (District / Subordinate)")
        generic_civil = next(r for r in generic_routes if r.routeName == "Civil Court (District / Subordinate)")
        assert delhi_civil.estimatedCost != generic_civil.estimatedCost

    def test_complexity_multiplier_applied(self, cost_engine):
        """Complex cases should cost more than simple"""
        from models.schemas import ROIAnalyzeRequest
        request_simple = ROIAnalyzeRequest(
            claimValue=100000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Test case for complexity",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.SIMPLE
        )
        request_complex = ROIAnalyzeRequest(
            claimValue=100000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Test case for complexity",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.COMPLEX
        )
        simple_routes = cost_engine.analyze(request_simple)
        complex_routes = cost_engine.analyze(request_complex)
        simple_civil = next(r for r in simple_routes if r.routeName == "Civil Court (District / Subordinate)")
        complex_civil = next(r for r in complex_routes if r.routeName == "Civil Court (District / Subordinate)")
        simple_min = int(simple_civil.estimatedCost.split(" - ")[0].replace("₹", "").replace(",", ""))
        complex_min = int(complex_civil.estimatedCost.split(" - ")[0].replace("₹", "").replace(",", ""))
        assert complex_min > simple_min

    def test_document_fees_override_estimates(self, cost_engine):
        """Document-extracted fees should override estimated costs"""
        from models.schemas import ROIAnalyzeRequest
        request = ROIAnalyzeRequest(
            claimValue=100000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Test case for document fees",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.MODERATE
        )
        doc_fees = {"civil_court": 50000}
        routes_with_doc = cost_engine.analyze(request, document_fees=doc_fees)
        routes_without_doc = cost_engine.analyze(request)
        with_doc = next(r for r in routes_with_doc if r.routeName == "Civil Court (District / Subordinate)")
        without_doc = next(r for r in routes_without_doc if r.routeName == "Civil Court (District / Subordinate)")
        assert with_doc.costSource == CostSource.DOCUMENT
        assert without_doc.costSource == CostSource.ESTIMATED


class TestRecommendationService:
    @pytest.mark.asyncio
    async def test_not_worth_pursuing_fallback(self, recommendation_service):
        """Fallback should recommend against when all routes negative"""
        from models.schemas import ROIAnalyzeRequest, RouteAnalysis, CostSource, SuccessLikelihood
        request = ROIAnalyzeRequest(
            claimValue=2000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Tiny claim",
            hasStrongEvidence=False,
            urgency=Urgency.LOW,
            state="delhi",
            caseComplexity=CaseComplexity.SIMPLE
        )
        routes = [
            RouteAnalysis(
                routeName="Civil Court (District / Subordinate)",
                estimatedCost="₹50,000 - ₹100,000",
                costSource=CostSource.ESTIMATED,
                estimatedTimeMonths="12-24 months",
                successLikelihood=SuccessLikelihood.MEDIUM,
                netBenefit="Negative (likely loss of ₹48,000 - ₹98,000)",
                description="Test",
                officialFeeCheckUrl=None
            )
        ]
        rec, reasoning = await recommendation_service.get_recommendation(request, routes)
        assert "Not worth pursuing" in rec or "Lok Adalat" in rec

    @pytest.mark.asyncio
    async def test_small_claim_recommends_lok_adalat(self, recommendation_service):
        """Small claims should recommend Lok Adalat"""
        from models.schemas import ROIAnalyzeRequest, RouteAnalysis, CostSource, SuccessLikelihood
        request = ROIAnalyzeRequest(
            claimValue=3000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Small loan",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.SIMPLE
        )
        routes = [
            RouteAnalysis(
                routeName="Lok Adalat / Small Claims",
                estimatedCost="₹100 - ₹500",
                costSource=CostSource.ESTIMATED,
                estimatedTimeMonths="1-3 months",
                successLikelihood=SuccessLikelihood.HIGH,
                netBenefit="₹2,500 - ₹2,900",
                description="Test",
                officialFeeCheckUrl=None
            )
        ]
        rec, reasoning = await recommendation_service.get_recommendation(request, routes)
        assert "Lok Adalat" in rec

    @pytest.mark.asyncio
    async def test_large_claim_recommends_best_route(self, recommendation_service):
        """Large viable claims should recommend best route"""
        from models.schemas import ROIAnalyzeRequest, RouteAnalysis, CostSource, SuccessLikelihood
        request = ROIAnalyzeRequest(
            claimValue=500000,
            disputeType=DisputeType.MONEY_RECOVERY,
            caseDescription="Business loan",
            hasStrongEvidence=True,
            urgency=Urgency.MEDIUM,
            state="delhi",
            caseComplexity=CaseComplexity.MODERATE
        )
        routes = [
            RouteAnalysis(
                routeName="Civil Court (District / Subordinate)",
                estimatedCost="₹50,000 - ₹100,000",
                costSource=CostSource.ESTIMATED,
                estimatedTimeMonths="12-24 months",
                successLikelihood=SuccessLikelihood.MEDIUM,
                netBenefit="₹400,000 - ₹450,000",
                description="Test",
                officialFeeCheckUrl=None
            ),
            RouteAnalysis(
                routeName="Lok Adalat / Small Claims",
                estimatedCost="₹100 - ₹500",
                costSource=CostSource.ESTIMATED,
                estimatedTimeMonths="1-3 months",
                successLikelihood=SuccessLikelihood.HIGH,
                netBenefit="₹499,500 - ₹499,900",
                description="Test",
                officialFeeCheckUrl=None
            )
        ]
        rec, reasoning = await recommendation_service.get_recommendation(request, routes)
        assert "Pursue" in rec


class TestCombinedScenarios:
    @pytest.mark.asyncio
    async def test_document_upload_not_worth_pursuing(self, client):
        """Document upload + not worth pursuing scenario"""
        pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n193\n%%EOF"
        response = await client.post("/api/roi-calculator/analyze-with-document",
            files={"file": ("fee_estimate.pdf", pdf_content, "application/pdf")},
            data={
                "claimValue": "2000",
                "disputeType": "money_recovery",
                "caseDescription": "Very small claim with fee document",
                "hasStrongEvidence": "false",
                "urgency": "low",
                "state": "maharashtra",
                "caseComplexity": "simple"
            }
        )
        assert response.status_code == 200
        data = response.json()
        assert "routes" in data
        assert "recommendation" in data
        assert "Not worth pursuing" in data["recommendation"] or "Lok Adalat" in data["recommendation"]