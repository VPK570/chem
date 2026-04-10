"""
Model Loader for ML Service

Loads and manages trained models at startup.
Provides model instance for prediction.
"""

import os
import json
import joblib
from pathlib import Path
from typing import Optional, Dict, Any

import numpy as np

from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM


class ModelLoader:
    """
    Loads and manages ML models.
    
    Loads models at startup and provides inference interface.
    """
    
    def __init__(self, models_dir: str = "/models"):
        """
        Initialize model loader.
        
        Args:
            models_dir: Directory containing trained models
        """
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        self.scaler: Optional[StandardScaler] = None
        self.lof_model: Optional[LocalOutlierFactor] = None
        self.ocsvm_model: Optional[OneClassSVM] = None
        self.thresholds: Dict[str, float] = {}
        self.config: Dict[str, Any] = {}
        
        self._loaded = False
    
    def load(self) -> bool:
        """
        Load all models from disk.
        
        Returns:
            True if all required models loaded successfully
        """
        try:
            # Load scaler
            scaler_path = self.models_dir / "scaler.pkl"
            if scaler_path.exists():
                self.scaler = joblib.load(scaler_path)
                print(f"Loaded scaler from {scaler_path}")
            else:
                print(f"Scaler not found at {scaler_path}")
                # Create a default scaler for retrain to work
                self.scaler = StandardScaler()
                self.scaler.fit([[0, 0, 0, 0, 0, 0]])
                print("Created default scaler - retrain will regenerate it")
                # Don't return False - allow service to start for retraining
            
            # Load LOF model
            lof_path = self.models_dir / "lof_model.pkl"
            if lof_path.exists():
                self.lof_model = joblib.load(lof_path)
                print(f"Loaded LOF model from {lof_path}")
            
            # Load OC-SVM model
            ocsvm_path = self.models_dir / "ocsvm_model.pkl"
            if ocsvm_path.exists():
                self.ocsvm_model = joblib.load(ocsvm_path)
                print(f"Loaded OC-SVM model from {ocsvm_path}")
            
            # Load thresholds
            threshold_path = self.models_dir / "thresholds.json"
            if threshold_path.exists():
                with open(threshold_path, "r") as f:
                    threshold_data = json.load(f)
                    self.thresholds = {
                        k: v["threshold"] 
                        for k, v in threshold_data.get("models", {}).items()
                    }
                print(f"Loaded thresholds: {self.thresholds}")
            
            # Load config
            config_path = self.models_dir / "config.json"
            if config_path.exists():
                with open(config_path, "r") as f:
                    self.config = json.load(f)
                print(f"Loaded config: {self.config}")
            
            # Check if we have at least one model
            if self.lof_model or self.ocsvm_model:
                self._loaded = True
                return True
            
            # No models yet - will be loaded after retrain
            return True
            
        except Exception as e:
            print(f"Error loading models: {e}")
            self._loaded = False
            return False
    
    def is_loaded(self) -> bool:
        """Check if models are loaded"""
        return self._loaded
    
    def predict(self, X: np.ndarray) -> Dict[str, Any]:
        """
        Run inference on features.
        
        Args:
            X: Feature matrix of shape (1, 6) or (6,)
            
        Returns:
            Dictionary with predictions and scores
        """
        if not self._loaded:
            raise RuntimeError("Models not loaded")
        
        # Ensure 2D array
        if X.ndim == 1:
            X = X.reshape(1, -1)
        
        # Scale features using scaler (always available)
        if self.scaler is not None:
            X_scaled = self.scaler.transform(X)
        else:
            X_scaled = X  # Fallback if scaler somehow missing
        
        results = {
            "features": X[0].tolist() if X.ndim > 1 else X.tolist()
        }
        
        # LOF prediction
        if self.lof_model:
            lof_score = self.lof_model.decision_function(X_scaled)[0]
            lof_threshold = self.thresholds.get("lof", 0.0)
            lof_decision = "normal" if lof_score >= lof_threshold else "abnormal"
            
            results["lof_score"] = float(lof_score)
            results["lof_decision"] = lof_decision
            results["threshold_lof"] = float(lof_threshold)
        
        # OC-SVM prediction
        if self.ocsvm_model:
            ocsvm_score = self.ocsvm_model.decision_function(X_scaled)[0]
            ocsvm_threshold = self.thresholds.get("ocsvm", 0.0)
            ocsvm_decision = "normal" if ocsvm_score >= ocsvm_threshold else "abnormal"
            
            results["ocsvm_score"] = float(ocsvm_score)
            results["ocsvm_decision"] = ocsvm_decision
            results["threshold_ocsvm"] = float(ocsvm_threshold)
        
        # Combined classification (majority vote)
        decisions = []
        if self.lof_model:
            decisions.append(lof_decision)
        if self.ocsvm_model:
            decisions.append(ocsvm_decision)
        
        if decisions:
            # If both agree, use that. Otherwise default to "normal" (safer)
            if len(set(decisions)) == 1:
                results["classification"] = decisions[0]
            else:
                # In case of disagreement, be conservative
                results["classification"] = "abnormal"
        else:
            results["classification"] = "unknown"
        
        return results
    
    def get_info(self) -> Dict[str, Any]:
        """Get model information"""
        if not self._loaded:
            return {
                "loaded": False,
                "status": "not_ready",
                "message": "No models loaded"
            }
        
        return {
            "loaded": True,
            "status": "ready",
            "trained_date": self.config.get("trained_date"),
            "n_features": self.config.get("n_features"),
            "feature_names": self.config.get("feature_names"),
            "models_available": {
                "lof": self.lof_model is not None,
                "ocsvm": self.ocsvm_model is not None
            },
            "thresholds": self.thresholds
        }


# Global model loader instance
_model_loader: Optional[ModelLoader] = None


def get_model_loader() -> ModelLoader:
    """Get the global model loader instance"""
    global _model_loader
    if _model_loader is None:
        _model_loader = ModelLoader()
    return _model_loader


def load_models(models_dir: str = "/models") -> bool:
    """Load models using the global loader"""
    global _model_loader
    _model_loader = ModelLoader(models_dir)
    return _model_loader.load()
