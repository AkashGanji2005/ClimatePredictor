from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class RiskRequest(BaseModel):
    """Request model for risk prediction"""
    lat: float = Field(..., ge=-90, le=90, description="Latitude in decimal degrees")
    lon: float = Field(..., ge=-180, le=180, description="Longitude in decimal degrees")


class ExplanationItem(BaseModel):
    """Individual feature explanation"""
    feature: str = Field(..., description="Feature name")
    importance: float = Field(..., description="SHAP importance value")
    value: float = Field(..., description="Feature value")


class HazardScore(BaseModel):
    """Individual hazard scores"""
    flood: float = Field(..., ge=0, le=1, description="Flood risk probability (0-1)")
    heat: float = Field(..., ge=0, le=1, description="Heat risk probability (0-1)")


class RiskResponse(BaseModel):
    """Response model for risk prediction"""
    score: float = Field(..., ge=0, le=1, description="Overall risk score (0-1)")
    hazards: HazardScore = Field(..., description="Individual hazard scores")
    explain: Dict[str, List[ExplanationItem]] = Field(
        ..., 
        description="Feature explanations for each hazard type"
    )


class BatchRiskRequest(BaseModel):
    """Request model for batch risk prediction"""
    locations: List[RiskRequest] = Field(..., description="List of locations to analyze")


class BatchRiskResponse(BaseModel):
    """Response model for batch risk prediction"""
    results: List[Dict] = Field(..., description="Risk predictions for each location") 