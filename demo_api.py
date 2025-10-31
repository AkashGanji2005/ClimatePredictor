#!/usr/bin/env python3
"""
ClimaRisk Demo API - Simplified version without ML dependencies
"""

import random
import json
from typing import Dict, List, Any
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import math

# Pydantic Models
class RiskRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)

class ExplanationItem(BaseModel):
    feature: str
    importance: float
    value: float

class HazardScore(BaseModel):
    flood: float = Field(..., ge=0, le=1)
    heat: float = Field(..., ge=0, le=1)

class RiskResponse(BaseModel):
    score: float = Field(..., ge=0, le=1)
    hazards: HazardScore
    explain: Dict[str, List[ExplanationItem]]

# Create FastAPI app
app = FastAPI(title="ClimaRisk Demo API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Demo data and functions
def get_mock_risk_data(lat: float, lon: float) -> RiskResponse:
    """Generate mock risk data based on location"""
    
    # Set random seed based on coordinates for consistent results
    seed = int((lat * 1000 + lon * 1000) % 1000)
    random.seed(seed)
    
    # Simulate regional patterns
    # Higher flood risk near coasts and low elevation areas
    coastal_distance = min(
        abs(lon + 74),   # East coast
        abs(lon + 120),  # West coast
        abs(lat - 29)    # Gulf coast
    )
    
    flood_base = max(0.1, 1.0 - coastal_distance / 50.0)
    flood_noise = random.uniform(-0.2, 0.2)
    flood_risk = max(0.0, min(1.0, flood_base + flood_noise))
    
    # Higher heat risk in southern regions and urban areas
    heat_base = max(0.1, (40 - lat) / 20.0)  # Higher in south
    
    # Urban heat island effect (simplified)
    major_cities = [
        (40.7128, -74.0060),  # NYC
        (34.0522, -118.2437), # LA
        (41.8781, -87.6298),  # Chicago
        (29.7604, -95.3698),  # Houston
    ]
    
    urban_boost = 0
    for city_lat, city_lon in major_cities:
        distance = math.sqrt((lat - city_lat)**2 + (lon - city_lon)**2)
        if distance < 2.0:  # Within ~200km
            urban_boost = max(urban_boost, 0.3 * (2.0 - distance) / 2.0)
    
    heat_noise = random.uniform(-0.2, 0.2)
    heat_risk = max(0.0, min(1.0, heat_base + urban_boost + heat_noise))
    
    # Overall risk is max of individual hazards
    overall_risk = max(flood_risk, heat_risk)
    
    # Generate mock explanations
    flood_explanations = [
        ExplanationItem(
            feature="precip_7day_max",
            importance=random.uniform(-0.2, 0.3),
            value=random.uniform(10, 100)
        ),
        ExplanationItem(
            feature="elevation",
            importance=random.uniform(-0.3, 0.1),
            value=random.uniform(0, 1000)
        ),
        ExplanationItem(
            feature="impervious_pct",
            importance=random.uniform(0.0, 0.25),
            value=random.uniform(0, 80)
        ),
        ExplanationItem(
            feature="distance_to_coast",
            importance=random.uniform(-0.2, 0.1),
            value=coastal_distance
        ),
        ExplanationItem(
            feature="slope",
            importance=random.uniform(-0.15, 0.05),
            value=random.uniform(0, 15)
        )
    ]
    
    heat_explanations = [
        ExplanationItem(
            feature="temp_max_7day",
            importance=random.uniform(0.1, 0.4),
            value=random.uniform(20, 45)
        ),
        ExplanationItem(
            feature="urban_density",
            importance=random.uniform(0.0, 0.3),
            value=random.uniform(0, 1)
        ),
        ExplanationItem(
            feature="temp_anomaly_3day",
            importance=random.uniform(-0.1, 0.2),
            value=random.uniform(-5, 8)
        ),
        ExplanationItem(
            feature="forest_pct",
            importance=random.uniform(-0.2, 0.0),
            value=random.uniform(0, 70)
        ),
        ExplanationItem(
            feature="latitude",
            importance=random.uniform(0.05, 0.25),
            value=lat
        )
    ]
    
    # Sort explanations by absolute importance
    flood_explanations.sort(key=lambda x: abs(x.importance), reverse=True)
    heat_explanations.sort(key=lambda x: abs(x.importance), reverse=True)
    
    return RiskResponse(
        score=overall_risk,
        hazards=HazardScore(
            flood=flood_risk,
            heat=heat_risk
        ),
        explain={
            "flood": flood_explanations[:5],
            "heat": heat_explanations[:5]
        }
    )

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "ClimaRisk Demo API"}

@app.post("/risk", response_model=RiskResponse)
async def predict_risk(request: RiskRequest):
    """Predict climate risk for a given location"""
    try:
        # Validate CONUS bounds
        if not (24 <= request.lat <= 49 and -125 <= request.lon <= -66):
            raise HTTPException(
                status_code=400, 
                detail="Location must be within Continental United States (CONUS)"
            )
        
        risk_data = get_mock_risk_data(request.lat, request.lon)
        return risk_data
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Risk prediction failed: {str(e)}")

@app.post("/risk/batch")
async def batch_risk_prediction(locations: List[RiskRequest]):
    """Batch risk prediction for multiple locations"""
    try:
        if len(locations) > 100:
            raise HTTPException(status_code=400, detail="Maximum 100 locations allowed")
        
        results = []
        for location in locations:
            risk_response = await predict_risk(location)
            results.append({
                "lat": location.lat,
                "lon": location.lon,
                "risk": risk_response.dict()
            })
        
        return {"results": results}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "ClimaRisk Demo API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "risk": "/risk (POST)",
            "batch": "/risk/batch (POST)",
            "docs": "/docs"
        }
    }

if __name__ == "__main__":
    import uvicorn
    print("🌍 Starting ClimaRisk Demo API...")
    print("📊 Using mock data for demonstration")
    print("🔗 API will be available at: http://localhost:8000")
    print("📖 Documentation at: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000) 