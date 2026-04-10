"""
ML Service - Main FastAPI Application

Pharmaceutical Syrup Anomaly Detection Service

Runs on port 8001 (separate from main backend on 8000)
Provides endpoints for:
- /health - Health check
- /predict - Anomaly detection
- /models/info - Model information
- /retrain - On-demand model retraining
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# ============== Startup/Shutdown ==============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info("ML Service starting up...")
    
    # Get models directory
    models_dir = os.environ.get("MODELS_DIR", "/models")
    logger.info(f"Models directory: {models_dir}")
    
    # Try to load models
    from app.models.loader import load_models
    loaded = load_models(models_dir)
    
    if loaded:
        logger.info("ML models loaded successfully")
    else:
        logger.warning("ML models not loaded - service not ready for predictions")
        logger.warning("Call POST /retrain to train models")
    
    yield
    
    # Shutdown
    logger.info("ML Service shutting down...")


# ============== Create FastAPI App ==============

app = FastAPI(
    title="Pharmaceutical Syrup Anomaly Detection API",
    description="ML service for detecting anomalous pharmaceutical syrup samples using LOF and One-Class SVM",
    version="1.0.0",
    lifespan=lifespan
)


# ============== Middleware ==============

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== Include Routes ==============

from app.routes import predict
app.include_router(predict.router, prefix="/api", tags=["ml"])


# ============== Root Endpoint ==============

@app.get("/")
async def root():
    """Root endpoint with service info"""
    return {
        "service": "Pharmaceutical Syrup Anomaly Detection",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "health": "GET /health",
            "predict": "POST /api/predict",
            "models_info": "GET /api/models/info",
            "retrain": "POST /api/retrain"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint at root level"""
    from app.models.loader import get_model_loader
    model_loader = get_model_loader()
    info = model_loader.get_info()
    
    return {
        "status": info.get("status", "unknown"),
        "models_loaded": info.get("loaded", False),
        "timestamp": datetime.now().isoformat()
    }


# ============== Run locally ==============

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run(app, host="0.0.0.0", port=port)
