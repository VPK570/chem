"""
Prediction Routes for ML Service

API endpoints for:
- POST /predict - Run anomaly detection on sensor readings
- GET /models/info - Get model information
- POST /retrain - Trigger model retraining (on-demand)
"""

from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime

from ..models.loader import get_model_loader
from ml.feature_extractor import FeatureExtractor, SensorReading, validate_readings

# Create router
router = APIRouter()


# ============== Request/Response Models ==============

class SensorReadingInput(BaseModel):
    """Single sensor reading from ESP32"""
    conductivity: float = Field(..., ge=0, le=10000, description="Conductivity in μS/cm")
    temperature: float = Field(..., ge=0, le=50, description="Temperature in °C")
    humidity: float = Field(..., ge=0, le=100, description="Relative humidity in %")
    timestamp: Optional[int] = Field(None, description="Unix timestamp in milliseconds")
    
    @field_validator('conductivity', 'temperature', 'humidity')
    @classmethod
    def check_positive(cls, v):
        if v < 0:
            raise ValueError('Values must be non-negative')
        return v


class PredictRequest(BaseModel):
    """Request body for /predict endpoint"""
    readings: List[SensorReadingInput] = Field(
        ..., 
        min_length=50,
        max_length=100,
        description="List of sensor readings (need at least 50 for feature extraction)"
    )
    session_id: Optional[str] = Field(None, description="Optional session ID for logging")
    dilution_pct: Optional[float] = Field(None, ge=0, le=100, description="Dilution percentage (0, 5, 10, etc.) - optional, for model training/prediction context")
    concentration_pct: Optional[float] = Field(None, ge=0, le=100, description="Concentration percentage (100, 95, 90, etc.) - alternative to dilution")
    
    @field_validator('readings')
    @classmethod
    def validate_readings_list(cls, v):
        if len(v) < 50:
            raise ValueError('Need at least 50 readings for prediction')
        return v


class PredictResponse(BaseModel):
    """Response from /predict endpoint"""
    classification: str = Field(..., description="Overall classification: normal, abnormal, or unknown")
    lof_score: Optional[float] = Field(None, description="LOF anomaly score")
    lof_decision: Optional[str] = Field(None, description="LOF classification")
    ocsvm_score: Optional[float] = Field(None, description="OC-SVM anomaly score")
    ocsvm_decision: Optional[str] = Field(None, description="OC-SVM classification")
    threshold_lof: Optional[float] = Field(None, description="LOF decision threshold")
    threshold_ocsvm: Optional[float] = Field(None, description="OC-SVM decision threshold")
    features: Optional[Dict[str, float]] = Field(None, description="Extracted features")
    input_dilution_pct: Optional[float] = Field(None, description="Dilution percentage provided in request")
    input_concentration_pct: Optional[float] = Field(None, description="Concentration percentage provided in request")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ModelInfoResponse(BaseModel):
    """Response from /models/info endpoint"""
    status: str
    loaded: bool
    trained_date: Optional[str] = None
    n_features: Optional[int] = None
    feature_names: Optional[List[str]] = None
    models_available: Optional[Dict[str, bool]] = None
    thresholds: Optional[Dict[str, float]] = None


class RetrainResponse(BaseModel):
    """Response from /retrain endpoint"""
    status: str
    message: str
    models_trained: Optional[List[str]] = None
    training_time_seconds: Optional[float] = None


# ============== Routes ==============

@router.post("/predict", response_model=PredictResponse)
async def predict(request: PredictRequest):
    """
    Run anomaly detection on sensor readings.
    
    Takes a list of sensor readings (minimum 50), extracts features,
    and runs both LOF and OC-SVM models to classify as normal/abnormal.
    """
    model_loader = get_model_loader()
    
    # Check if models are loaded
    if not model_loader.is_loaded():
        raise HTTPException(
            status_code=503,
            detail="ML models not loaded. Please train models first using /retrain endpoint."
        )
    
    # Validate readings
    try:
        validate_readings([r.model_dump() for r in request.readings])
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    
    # Extract features
    extractor = FeatureExtractor(discard_first_n=10)
    
    try:
        features = extractor.extract_from_dicts(
            [r.model_dump() for r in request.readings],
            concentration_pct=request.concentration_pct,
            dilution_pct=request.dilution_pct
        )
    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=f"Feature extraction failed: {e}"
        )
    
    # Run prediction
    try:
        result = model_loader.predict(features.to_array())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {e}")
    
    # Build response
    features_list = result.get("features")
    features_dict = None
    if features_list:
        feature_names = ["conductivity_mean", "conductivity_std", "temperature_mean", "humidity_mean", "conductivity_temp_ratio", "concentration_pct", "dilution_pct"]
        features_dict = dict(zip(feature_names, features_list))
    
    response = PredictResponse(
        classification=result.get("classification", "unknown"),
        lof_score=result.get("lof_score"),
        lof_decision=result.get("lof_decision"),
        ocsvm_score=result.get("ocsvm_score"),
        ocsvm_decision=result.get("ocsvm_decision"),
        threshold_lof=result.get("threshold_lof"),
        threshold_ocsvm=result.get("threshold_ocsvm"),
        features=features_dict,
        input_dilution_pct=request.dilution_pct,
        input_concentration_pct=request.concentration_pct
    )
    
    return response


@router.get("/models/info", response_model=ModelInfoResponse)
async def models_info():
    """
    Get information about loaded models.
    """
    model_loader = get_model_loader()
    info = model_loader.get_info()
    
    return ModelInfoResponse(
        status=info.get("status", "unknown"),
        loaded=info.get("loaded", False),
        trained_date=info.get("trained_date"),
        n_features=info.get("n_features"),
        feature_names=info.get("feature_names"),
        models_available=info.get("models_available"),
        thresholds=info.get("thresholds")
    )


@router.post("/retrain", response_model=RetrainResponse)
async def retrain():
    """
    Trigger on-demand model retraining.
    
    Loads data from the database, retrains both LOF and OC-SVM models,
    and tunes thresholds for optimal FPR < 10%.
    """
    import time
    start_time = time.time()
    
    model_loader = get_model_loader()
    
    # Check for database path
    # Try common locations
    db_paths = [
        "/data/soil_sensors.db",
        "/app/data/sensors.db",
        "/app/backend/sensors.db",
        "/models/data/sensors.db",
        "./data/sensors.db"
    ]
    
    db_path = None
    import os
    for path in db_paths:
        if os.path.exists(path):
            db_path = path
            break
    
    if db_path is None:
        # Use synthetic data for training
        from ml.trainer import train_with_synthetic_data
        from ml.threshold_tuner import tune_with_synthetic_data
        
        try:
            train_with_synthetic_data(models_dir="/models")
            tune_with_synthetic_data(models_dir="/models")
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Training failed: {e}"
            )
    else:
        # Train with real data
        from ml.data_loader import DataLoader
        from ml.trainer import Trainer
        from ml.threshold_tuner import ThresholdTuner
        
        try:
            # Load data - each reading is a separate sample
            loader = DataLoader(db_path)
            features, concentrations = loader.load_readings_as_samples()
            
            if features.shape[0] < 50:
                raise ValueError(f"Insufficient training data: {features.shape[0]} samples (need at least 50)")
            
            # Train models
            trainer = Trainer(models_dir="/models")
            trainer.train(features, concentrations)
            
            # Tune thresholds only if we have enough data
            if features.shape[0] >= 2:
                tuner = ThresholdTuner(models_dir="/models")
                
                # For threshold tuning, use held-out data
                # Split into normal and create synthetic anomaly
                n_normal = features.shape[0]
                
                # Use last 20% as validation for threshold tuning
                split_idx = int(n_normal * 0.8)
                X_normal = features[split_idx:]
                
                # Create synthetic anomalies
                from ml.threshold_tuner import create_synthetic_anomaly_data
                X_anomaly = create_synthetic_anomaly_data(n_samples=30)
                
                tuner.tune(X_normal, X_anomaly)
            else:
                # For single sample, use default thresholds
                import json
                threshold_path = "/models/thresholds.json"
                default_thresholds = {
                    "tuned_date": "N/A",
                    "target_fpr": 0.10,
                    "models": {
                        "lof": {"threshold": 0.0},
                        "ocsvm": {"threshold": 0.0}
                    }
                }
                with open(threshold_path, "w") as f:
                    json.dump(default_thresholds, f)
            
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Training failed: {e}"
            )
    
    # Reload models
    model_loader.load()
    
    training_time = time.time() - start_time
    
    return RetrainResponse(
        status="success",
        message="Models retrained successfully",
        models_trained=["lof", "ocsvm"],
        training_time_seconds=training_time
    )


@router.get("/health")
async def health_check():
    """
    Health check endpoint for ML service.
    
    Returns:
        JSON with service status and model loading status
    """
    model_loader = get_model_loader()
    info = model_loader.get_info()
    
    return {
        "status": info.get("status", "unknown"),
        "models_loaded": info.get("loaded", False),
        "timestamp": datetime.now().isoformat()
    }
