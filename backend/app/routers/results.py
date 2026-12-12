from fastapi import APIRouter, Header
from fastapi.responses import PlainTextResponse

from ..config import get_settings
from ..schemas.market import PriceRequest, PriceResearch, ServicesRequest, ServicesResult
from ..schemas.recommendation import (
    AssessmentSnapshot,
    GradeRequest,
    GradeResponse,
    RecommendationResult,
    ReportRequest,
)
from ..services import assessment_log, local_services, price_research, recommendations, report_export

router = APIRouter(prefix="/api", tags=["results"])


@router.post("/grade", response_model=GradeResponse)
def device_grade(req: GradeRequest):
    """Device grade A–D from the rated issues (the most severe issue decides). Plain rules, no AI."""
    return recommendations.grade_for(req)


@router.post("/market/prices", response_model=PriceResearch)
def prices(
    req: PriceRequest,
    x_assessment_id: str = Header(..., min_length=8, max_length=64),
    x_mock_scenario: str | None = Header(None),
):
    return price_research.research(get_settings(), x_assessment_id, req, x_mock_scenario)


@router.post("/services/nearby", response_model=ServicesResult)
def nearby(
    req: ServicesRequest,
    x_assessment_id: str = Header(..., min_length=8, max_length=64),
    x_mock_scenario: str | None = Header(None),
):
    return local_services.find(get_settings(), x_assessment_id, req, x_mock_scenario)


@router.post("/recommendations", response_model=RecommendationResult)
def recommend(snapshot: AssessmentSnapshot):
    result = recommendations.recommend(snapshot)
    assessment_log.record(get_settings(), snapshot, result)
    return result


@router.post("/report", response_class=PlainTextResponse)
def report(req: ReportRequest):
    text = report_export.build_report(req.snapshot, req.recommendation)
    return PlainTextResponse(
        text,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ewaste-assessment-report.md"'},
    )
