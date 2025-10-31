import os
import json
import pickle
from typing import Dict, List, Any
from pathlib import Path

import pandas as pd
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import lightgbm as lgb
import shap

from .services.feature_service import FeatureService
from .models.schemas import RiskRequest, RiskResponse, HazardScore, ExplanationItem

app = FastAPI(title="ClimaRisk API", version="1.0.0")

# CORS middleware for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for models and services
flood_model = None
heat_model = None
flood_explainer = None
heat_explainer = None
feature_service = None

@app.on_event("startup")
async def startup_event():
    """Load models and initialize services at startup"""
    global flood_model, heat_model, flood_explainer, heat_explainer, feature_service
    
    models_dir = Path("../models")
    
    # Load LightGBM models
    flood_model = lgb.Booster(model_file=str(models_dir / "flood_model.txt"))
    heat_model = lgb.Booster(model_file=str(models_dir / "heat_model.txt"))
    
    # Load SHAP explainers
    with open(models_dir / "flood_explainer.pkl", "rb") as f:
        flood_explainer = pickle.load(f)
    
    with open(models_dir / "heat_explainer.pkl", "rb") as f:
        heat_explainer = pickle.load(f)
    
    # Initialize feature service
    feature_service = FeatureService()
    
    print("Models and services loaded successfully!")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "ClimaRisk API"}

@app.post("/risk", response_model=RiskResponse)
async def predict_risk(request: RiskRequest):
    """
    Predict climate risk for a given location
    """
    try:
        # Extract features for the location
        features = await feature_service.get_features(request.lat, request.lon)
        
        # Convert to DataFrame for prediction
        feature_df = pd.DataFrame([features])
        
        # Predict flood risk
        flood_prob = flood_model.predict(feature_df)[0]
        
        # Predict heat risk  
        heat_prob = heat_model.predict(feature_df)[0]
        
        # Generate SHAP explanations
        flood_shap_values = flood_explainer.shap_values(feature_df)
        heat_shap_values = heat_explainer.shap_values(feature_df)
        
        # Create explanations
        feature_names = feature_df.columns.tolist()
        flood_explanations = [
            ExplanationItem(
                feature=name,
                importance=float(shap_val),
                value=float(feature_df.iloc[0][name])
            )
            for name, shap_val in zip(feature_names, flood_shap_values[0])
        ]
        
        heat_explanations = [
            ExplanationItem(
                feature=name,
                importance=float(shap_val),
                value=float(feature_df.iloc[0][name])
            )
            for name, shap_val in zip(feature_names, heat_shap_values[0])
        ]
        
        # Sort by importance (absolute value)
        flood_explanations.sort(key=lambda x: abs(x.importance), reverse=True)
        heat_explanations.sort(key=lambda x: abs(x.importance), reverse=True)
        
        # Calculate overall risk score (max of individual hazards)
        overall_score = max(flood_prob, heat_prob)
        
        return RiskResponse(
            score=overall_score,
            hazards=HazardScore(
                flood=flood_prob,
                heat=heat_prob
            ),
            explain={
                "flood": flood_explanations[:10],  # Top 10 features
                "heat": heat_explanations[:10]
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Risk prediction failed: {str(e)}")

@app.post("/risk/batch")
async def batch_risk_prediction(locations: List[RiskRequest]):
    """
    Batch risk prediction for multiple locations
    """
    try:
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000) 