#!/usr/bin/env python3
"""
ClimaRisk Model Training Script
Trains LightGBM binary classifiers for flood and heat risk prediction
"""

import os
import sys
import logging
import pickle
from pathlib import Path
from datetime import datetime, timedelta
from typing import Tuple, Dict, Any

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, TimeSeriesSplit, cross_val_score
from sklearn.metrics import roc_auc_score, precision_recall_curve, confusion_matrix, classification_report
from sklearn.preprocessing import LabelEncoder
import lightgbm as lgb
import shap
import matplotlib.pyplot as plt
import seaborn as sns

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ModelTrainer:
    """Train and evaluate climate risk prediction models"""
    
    def __init__(self, models_dir: str = "models"):
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(exist_ok=True)
        
        self.feature_encoders = {}
        self.model_params = {
            'objective': 'binary',
            'metric': 'binary_logloss',
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.8,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'random_state': 42
        }
    
    def load_training_data(self) -> pd.DataFrame:
        """Load and prepare training data"""
        logger.info("Loading training data...")
        
        # In production, this would load from S3 or database
        # For MVP, we'll create synthetic training data
        np.random.seed(42)
        
        # Generate synthetic training data
        n_samples = 10000
        n_locations = 100
        
        # Generate locations across CONUS
        lats = np.random.uniform(24, 49, n_locations)
        lons = np.random.uniform(-125, -66, n_locations)
        
        # Generate time series (2 years of data)
        start_date = datetime.now() - timedelta(days=730)
        dates = pd.date_range(start_date, periods=n_samples//n_locations, freq='D')
        
        data = []
        for i in range(n_samples):
            lat = lats[i % n_locations]
            lon = lons[i % n_locations]
            date = dates[i // n_locations]
            
            # Generate weather features with seasonal patterns
            month = date.month
            
            # Temperature with seasonal variation
            base_temp = 15 + 15 * np.sin(2 * np.pi * (month - 3) / 12)  # Seasonal cycle
            temp_anomaly = np.random.normal(0, 3)
            temperature = base_temp + temp_anomaly
            
            # Precipitation with regional variation
            if -100 > lon > -125 and 30 < lat < 50:  # West coast - less summer rain
                precip_base = 2 if month in [6, 7, 8] else 5
            else:  # East - more summer rain
                precip_base = 8 if month in [6, 7, 8] else 3
            
            precipitation = np.random.exponential(precip_base)
            
            # Derived features
            precip_7day_max = precipitation * np.random.uniform(1.5, 3.0)
            temp_max_7day = temperature + np.random.uniform(3, 8)
            
            # Land cover features
            if self._is_urban_area(lat, lon):
                impervious_pct = np.random.uniform(30, 80)
                elevation = np.random.uniform(0, 200)
            else:
                impervious_pct = np.random.uniform(0, 15)
                elevation = np.random.uniform(0, 1000)
            
            # Create target variables
            # Flood risk increases with precipitation and impervious surfaces
            flood_risk = (
                0.3 * min(precip_7day_max / 50, 1) +
                0.2 * min(impervious_pct / 100, 1) +
                0.1 * (1 - elevation / 1000) +
                np.random.normal(0, 0.1)
            )
            flood_event = 1 if flood_risk > 0.6 else 0
            
            # Heat risk increases with temperature and urban heat island
            heat_risk = (
                0.4 * max(0, (temp_max_7day - 30) / 15) +
                0.3 * min(impervious_pct / 100, 1) +
                0.1 * (1 if lat < 35 else 0) +  # Southern regions
                np.random.normal(0, 0.1)
            )
            heat_event = 1 if heat_risk > 0.5 else 0
            
            row = {
                'time': date,
                'lat': lat,
                'lon': lon,
                'temperature': temperature,
                'precipitation': precipitation,
                'precip_7day_max': precip_7day_max,
                'precip_7day_mean': precipitation * 0.8,
                'precip_30day_mean': precipitation * 0.9,
                'temp_anomaly_3day': temp_anomaly,
                'temp_max_7day': temp_max_7day,
                'temp_min_7day': temperature - np.random.uniform(5, 10),
                'forecast_precip_max': precipitation * np.random.uniform(0.8, 1.2),
                'forecast_temp_max': temp_max_7day * np.random.uniform(0.9, 1.1),
                'elevation': elevation,
                'slope': np.random.uniform(0, 10),
                'impervious_pct': impervious_pct,
                'forest_pct': 100 - impervious_pct - np.random.uniform(0, 20),
                'water_pct': np.random.uniform(0, 10),
                'urban_density': impervious_pct / 100,
                'month': month,
                'season': self._get_season(month),
                'flood_event': flood_event,
                'heat_event': heat_event
            }
            
            data.append(row)
        
        df = pd.DataFrame(data)
        logger.info(f"Generated {len(df)} training samples")
        logger.info(f"Flood events: {df['flood_event'].sum()} ({df['flood_event'].mean():.1%})")
        logger.info(f"Heat events: {df['heat_event'].sum()} ({df['heat_event'].mean():.1%})")
        
        return df
    
    def _is_urban_area(self, lat: float, lon: float) -> bool:
        """Simple urban area detection"""
        major_cities = [
            (40.7128, -74.0060),  # NYC
            (34.0522, -118.2437), # LA
            (41.8781, -87.6298),  # Chicago
            (29.7604, -95.3698),  # Houston
        ]
        
        for city_lat, city_lon in major_cities:
            distance = np.sqrt((lat - city_lat)**2 + (lon - city_lon)**2)
            if distance < 2.0:  # Within ~200km
                return True
        return False
    
    def _get_season(self, month: int) -> str:
        """Get season from month"""
        if month in [12, 1, 2]:
            return 'winter'
        elif month in [3, 4, 5]:
            return 'spring'
        elif month in [6, 7, 8]:
            return 'summer'
        else:
            return 'fall'
    
    def prepare_features(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """Prepare features for training"""
        logger.info("Preparing features for training...")
        
        # Select feature columns (exclude targets and metadata)
        feature_cols = [col for col in df.columns 
                       if col not in ['time', 'lat', 'lon', 'flood_event', 'heat_event']]
        
        X = df[feature_cols].copy()
        
        # Encode categorical features
        categorical_features = ['season']
        for col in categorical_features:
            if col in X.columns:
                le = LabelEncoder()
                X[col] = le.fit_transform(X[col].astype(str))
                self.feature_encoders[col] = le
        
        # Handle missing values
        X = X.fillna(X.median())
        
        feature_info = {
            'feature_names': list(X.columns),
            'categorical_features': categorical_features,
            'n_features': len(X.columns)
        }
        
        logger.info(f"Prepared {len(X.columns)} features for training")
        return X, feature_info
    
    def train_model(self, X: pd.DataFrame, y: pd.Series, model_name: str) -> Tuple[lgb.LGBMClassifier, Dict]:
        """Train a LightGBM model"""
        logger.info(f"Training {model_name} model...")
        
        # Split data chronologically for time series
        split_idx = int(len(X) * 0.8)
        X_train, X_val = X.iloc[:split_idx], X.iloc[split_idx:]
        y_train, y_val = y.iloc[:split_idx], y.iloc[split_idx:]
        
        logger.info(f"Training set: {len(X_train)} samples")
        logger.info(f"Validation set: {len(X_val)} samples")
        logger.info(f"Training set positive rate: {y_train.mean():.1%}")
        logger.info(f"Validation set positive rate: {y_val.mean():.1%}")
        
        # Create LightGBM model
        model = lgb.LGBMClassifier(**self.model_params)
        
        # Train model
        model.fit(
            X_train, y_train,
            eval_set=[(X_val, y_val)],
            callbacks=[lgb.early_stopping(50), lgb.log_evaluation(100)]
        )
        
        # Make predictions
        y_pred_proba = model.predict_proba(X_val)[:, 1]
        y_pred = model.predict(X_val)
        
        # Calculate metrics
        auc_score = roc_auc_score(y_val, y_pred_proba)
        
        metrics = {
            'auc': auc_score,
            'confusion_matrix': confusion_matrix(y_val, y_pred).tolist(),
            'classification_report': classification_report(y_val, y_pred, output_dict=True)
        }
        
        logger.info(f"{model_name} AUC: {auc_score:.3f}")
        
        return model, metrics
    
    def create_shap_explainer(self, model: lgb.LGBMClassifier, X_sample: pd.DataFrame) -> shap.TreeExplainer:
        """Create SHAP explainer for model interpretability"""
        logger.info("Creating SHAP explainer...")
        
        # Use a sample of data for faster computation
        sample_size = min(1000, len(X_sample))
        X_shap = X_sample.sample(n=sample_size, random_state=42)
        
        explainer = shap.TreeExplainer(model, X_shap)
        return explainer
    
    def save_model_artifacts(self, model: lgb.LGBMClassifier, explainer: shap.TreeExplainer, 
                           metrics: Dict, feature_info: Dict, model_name: str):
        """Save model and related artifacts"""
        logger.info(f"Saving {model_name} model artifacts...")
        
        # Save LightGBM model
        model_path = self.models_dir / f"{model_name}_model.txt"
        model.booster_.save_model(str(model_path))
        
        # Save SHAP explainer
        explainer_path = self.models_dir / f"{model_name}_explainer.pkl"
        with open(explainer_path, 'wb') as f:
            pickle.dump(explainer, f)
        
        # Save feature encoders
        encoders_path = self.models_dir / f"{model_name}_encoders.pkl"
        with open(encoders_path, 'wb') as f:
            pickle.dump(self.feature_encoders, f)
        
        # Save metrics and feature info
        metadata = {
            'metrics': metrics,
            'feature_info': feature_info,
            'training_date': datetime.now().isoformat(),
            'model_params': self.model_params
        }
        
        metadata_path = self.models_dir / f"{model_name}_metadata.pkl"
        with open(metadata_path, 'wb') as f:
            pickle.dump(metadata, f)
        
        logger.info(f"Saved {model_name} model to {self.models_dir}")
    
    def train_all_models(self):
        """Train both flood and heat risk models"""
        logger.info("Starting model training pipeline...")
        
        # Load training data
        df = self.load_training_data()
        
        # Prepare features
        X, feature_info = self.prepare_features(df)
        
        # Train flood model
        logger.info("=" * 50)
        logger.info("TRAINING FLOOD RISK MODEL")
        logger.info("=" * 50)
        
        flood_model, flood_metrics = self.train_model(X, df['flood_event'], 'flood')
        flood_explainer = self.create_shap_explainer(flood_model, X)
        self.save_model_artifacts(flood_model, flood_explainer, flood_metrics, feature_info, 'flood')
        
        # Train heat model
        logger.info("=" * 50)
        logger.info("TRAINING HEAT RISK MODEL")
        logger.info("=" * 50)
        
        heat_model, heat_metrics = self.train_model(X, df['heat_event'], 'heat')
        heat_explainer = self.create_shap_explainer(heat_model, X)
        self.save_model_artifacts(heat_model, heat_explainer, heat_metrics, feature_info, 'heat')
        
        logger.info("=" * 50)
        logger.info("MODEL TRAINING COMPLETED")
        logger.info("=" * 50)
        logger.info(f"Models saved to: {self.models_dir}")
        logger.info(f"Flood model AUC: {flood_metrics['auc']:.3f}")
        logger.info(f"Heat model AUC: {heat_metrics['auc']:.3f}")


def main():
    """Main training entry point"""
    trainer = ModelTrainer()
    trainer.train_all_models()


if __name__ == "__main__":
    main() 