"""
Threshold Tuner for Anomaly Detection Models

Automatically tunes classification thresholds to achieve target performance.
Based on the methodology from the research paper:

Target: FPR < 10% (False Positive Rate)
- At least 90% of genuine samples should be correctly classified as normal

This module analyzes model scores on validation data and finds optimal
thresholds for both LOF and OC-SVM models.
"""

import os
import json
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, asdict
from datetime import datetime

from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM


@dataclass
class ThresholdResult:
    """Results from threshold tuning"""
    model_type: str
    threshold: float
    target_fpr: float
    achieved_fpr: float
    achieved_tpr: float
    n_normal_samples: int
    n_anomaly_samples: int
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ThresholdTuner:
    """
    Tune classification thresholds for anomaly detection models.
    
    Uses cross-validation approach:
    1. Split data into train/validation sets
    2. Train models on training set
    3. Find threshold that achieves target FPR on validation set
    
    Target metrics (from paper):
    - False Positive Rate (FPR) < 10%
    - Maximize True Positive Rate (TPR) while maintaining FPR < 10%
    """
    
    def __init__(self, models_dir: str = "/models", target_fpr: float = 0.10):
        """
        Initialize threshold tuner.
        
        Args:
            models_dir: Directory containing trained models
            target_fpr: Target false positive rate (default 10%)
        """
        self.models_dir = Path(models_dir)
        self.target_fpr = target_fpr
        
        self.scaler: Optional[StandardScaler] = None
        self.lof_model: Optional[LocalOutlierFactor] = None
        self.ocsvm_model: Optional[OneClassSVM] = None
    
    def load_models(self) -> bool:
        """Load pre-trained models"""
        try:
            import joblib
            
            # Load scaler
            scaler_path = self.models_dir / "scaler.pkl"
            if scaler_path.exists():
                self.scaler = joblib.load(scaler_path)
            
            # Load LOF model
            lof_path = self.models_dir / "lof_model.pkl"
            if lof_path.exists():
                self.lof_model = joblib.load(lof_path)
            
            # Load OC-SVM model
            ocsvm_path = self.models_dir / "ocsvm_model.pkl"
            if ocsvm_path.exists():
                self.ocsvm_model = joblib.load(ocsvm_path)
            
            return bool(self.scaler and (self.lof_model or self.ocsvm_model))
            
        except Exception as e:
            print(f"Error loading models: {e}")
            return False
    
    def tune(
        self, 
        X_normal: np.ndarray, 
        X_anomaly: np.ndarray
    ) -> Dict[str, ThresholdResult]:
        """
        Tune thresholds for both models.
        
        Args:
            X_normal: Feature matrix for normal samples (n_samples, n_features)
            X_anomaly: Feature matrix for anomaly samples (n_samples, n_features)
            
        Returns:
            Dictionary with threshold results for each model
        """
        if not self.load_models():
            raise ValueError("Models not loaded. Call load_models() first.")
        
        results = {}
        
        # Scale data
        X_normal_scaled = self.scaler.transform(X_normal)
        X_anomaly_scaled = self.scaler.transform(X_anomaly)
        
        # Tune LOF
        if self.lof_model:
            print("Tuning LOF threshold...")
            lof_result = self._tune_lof(X_normal_scaled, X_anomaly_scaled)
            results["lof"] = lof_result
        
        # Tune OC-SVM
        if self.ocsvm_model:
            print("Tuning OC-SVM threshold...")
            ocsvm_result = self._tune_ocsvm(X_normal_scaled, X_anomaly_scaled)
            results["ocsvm"] = ocsvm_result
        
        # Save thresholds
        self._save_thresholds(results)
        
        return results
    
    def _tune_lof(
        self, 
        X_normal_scaled: np.ndarray, 
        X_anomaly_scaled: np.ndarray
    ) -> ThresholdResult:
        """
        Tune LOF threshold.
        
        LOF decision function returns:
        - Positive scores for inliers (normal)
        - Negative scores for outliers (anomaly)
        
        We want to find threshold where FPR < 10%
        """
        # Get scores on normal samples
        normal_scores = self.lof_model.decision_function(X_normal_scaled)
        
        # Get scores on anomaly samples
        anomaly_scores = self.lof_model.decision_function(X_anomaly_scaled)
        
        # Find threshold
        # Lower threshold = more strict = fewer normal samples classified as normal
        # Higher threshold = more lenient = more normal samples classified as normal
        
        # For LOF: higher score = more normal
        # Threshold should be set such that only (1 - target_fpr) of normal samples exceed it
        
        sorted_normal_scores = np.sort(normal_scores)[::-1]  # Descending
        n_normal = len(sorted_normal_scores)
        
        # Find threshold that achieves target FPR
        # FPR = fraction of normal samples classified as anomaly
        # We want FPR < target_fpr, so TNR > (1 - target_fpr)
        target_normal_rate = 1 - self.target_fpr  # 0.90
        
        # Index at target rate
        idx = int(n_normal * target_normal_rate)
        idx = min(idx, n_normal - 1)
        
        if idx >= 0:
            threshold = sorted_normal_scores[idx]
        else:
            threshold = sorted_normal_scores[0]
        
        # Calculate actual metrics
        predicted_normal_normal = np.sum(normal_scores >= threshold)
        predicted_normal_anomaly = np.sum(anomaly_scores >= threshold)
        
        actual_fpr = 1 - (predicted_normal_normal / len(normal_scores))
        actual_tpr = predicted_normal_anomaly / len(anomaly_scores)
        
        return ThresholdResult(
            model_type="LocalOutlierFactor",
            threshold=float(threshold),
            target_fpr=self.target_fpr,
            achieved_fpr=float(actual_fpr),
            achieved_tpr=float(actual_tpr),
            n_normal_samples=len(normal_scores),
            n_anomaly_samples=len(anomaly_scores)
        )
    
    def _tune_ocsvm(
        self, 
        X_normal_scaled: np.ndarray, 
        X_anomaly_scaled: np.ndarray
    ) -> ThresholdResult:
        """
        Tune OC-SVM threshold.
        
        OC-SVM decision function returns:
        - Positive scores for inliers (normal)
        - Negative scores for outliers (anomaly)
        """
        # Get scores
        normal_scores = self.ocsvm_model.decision_function(X_normal_scaled)
        anomaly_scores = self.ocsvm_model.decision_function(X_anomaly_scaled)
        
        # Same logic as LOF
        sorted_normal_scores = np.sort(normal_scores)[::-1]
        n_normal = len(sorted_normal_scores)
        
        target_normal_rate = 1 - self.target_fpr
        idx = int(n_normal * target_normal_rate)
        idx = min(idx, n_normal - 1)
        
        if idx >= 0:
            threshold = sorted_normal_scores[idx]
        else:
            threshold = sorted_normal_scores[0]
        
        # Calculate actual metrics
        predicted_normal_normal = np.sum(normal_scores >= threshold)
        predicted_normal_anomaly = np.sum(anomaly_scores >= threshold)
        
        actual_fpr = 1 - (predicted_normal_normal / len(normal_scores))
        actual_tpr = predicted_normal_anomaly / len(anomaly_scores)
        
        return ThresholdResult(
            model_type="OneClassSVM",
            threshold=float(threshold),
            target_fpr=self.target_fpr,
            achieved_fpr=float(actual_fpr),
            achieved_tpr=float(actual_tpr),
            n_normal_samples=len(normal_scores),
            n_anomaly_samples=len(anomaly_scores)
        )
    
    def _save_thresholds(self, results: Dict[str, ThresholdResult]):
        """Save thresholds to disk"""
        threshold_data = {
            "tuned_date": datetime.now().isoformat(),
            "target_fpr": self.target_fpr,
            "models": {}
        }
        
        for model_name, result in results.items():
            threshold_data["models"][model_name] = result.to_dict()
        
        # Save to thresholds.json
        threshold_path = self.models_dir / "thresholds.json"
        with open(threshold_path, "w") as f:
            json.dump(threshold_data, f, indent=2)
        
        print(f"Saved thresholds to {threshold_path}")
    
    def load_thresholds(self) -> Dict[str, float]:
        """
        Load saved thresholds.
        
        Returns:
            Dictionary with threshold values for each model
        """
        threshold_path = self.models_dir / "thresholds.json"
        
        if not threshold_path.exists():
            return {}
        
        with open(threshold_path, "r") as f:
            data = json.load(f)
        
        thresholds = {}
        for model_name, model_data in data.get("models", {}).items():
            thresholds[model_name] = model_data["threshold"]
        
        return thresholds


def create_synthetic_anomaly_data(
    n_samples: int = 50,
    base_conductivity: float = 1800.0,
    base_temperature: float = 27.0
) -> np.ndarray:
    """
    Create synthetic anomaly data for threshold tuning.
    
    Based on the paper's synthetic anomaly types:
    - 80%, 70% concentration (extreme dilution)
    - Salt addition (ionic adulteration)
    - Evaporation exposure
    
    Args:
        n_samples: Number of anomaly samples
        base_conductivity: Base conductivity for normal samples
        
    Returns:
        Feature matrix for anomaly samples
    """
    from .feature_extractor import create_synthetic_readings, FeatureExtractor
    
    extractor = FeatureExtractor(discard_first_n=10)
    
    # Generate extreme dilutions (70%, 80%)
    result = create_synthetic_readings(
        n_samples=n_samples // 2,
        concentrations=[80, 70],
        base_conductivity=base_conductivity,
        base_temperature=base_temperature,
        noise_std=80.0  # Higher noise for anomalies
    )
    
    # Handle tuple return from create_synthetic_readings
    if isinstance(result, tuple):
        extreme_samples, _, _ = result
    else:
        extreme_samples = result
    
    # Generate samples with added salt (high conductivity)
    salt_samples = []
    for _ in range(n_samples // 2):
        # Conductivity + salt spike + noise
        conductivity = base_conductivity * 1.5 + np.random.normal(0, 100)
        temp = base_temperature + np.random.normal(0, 1.5)
        humidity = 60 + np.random.normal(0, 3)
        
        readings = []
        for _ in range(60):
            readings.append({
                "conductivity": conductivity + np.random.normal(0, 30),
                "temperature": temp + np.random.normal(0, 0.3),
                "humidity": humidity + np.random.normal(0, 1)
            })
        
        # Convert to proper format
        from .feature_extractor import SensorReading
        salt_samples.append([
            SensorReading(
                conductivity=r["conductivity"],
                temperature=r["temperature"],
                humidity=r["humidity"]
            )
            for r in readings
        ])
    
    all_samples = extreme_samples + salt_samples
    
    # Extract features
    X = extractor.extract_batch(all_samples)
    
    return X


def tune_with_synthetic_data(models_dir: str = "/models") -> Dict[str, ThresholdResult]:
    """
    Tune thresholds using synthetic data for testing.
    
    Args:
        models_dir: Directory with trained models
        
    Returns:
        Dictionary with threshold results
    """
    from .feature_extractor import create_synthetic_readings, FeatureExtractor
    
    print("Generating synthetic data for threshold tuning...")
    
    # Generate normal data
    normal_samples = create_synthetic_readings(
        n_samples=100,
        concentrations=[100, 95, 90],
        base_conductivity=1800.0,
        noise_std=50.0
    )
    
    extractor = FeatureExtractor(discard_first_n=10)
    X_normal = extractor.extract_batch(normal_samples)
    
    # Generate anomaly data
    X_anomaly = create_synthetic_anomaly_data(n_samples=50)
    
    print(f"Normal samples: {X_normal.shape[0]}, Anomaly samples: {X_anomaly.shape[0]}")
    
    # Tune
    tuner = ThresholdTuner(models_dir=models_dir, target_fpr=0.10)
    results = tuner.tune(X_normal, X_anomaly)
    
    return results


if __name__ == "__main__":
    # Tune thresholds (requires trained models)
    results = tune_with_synthetic_data()
    
    print("\nThreshold Tuning Results:")
    for model_name, result in results.items():
        print(f"\n{model_name}:")
        print(f"  Threshold: {result.threshold:.4f}")
        print(f"  Target FPR: {result.target_fpr:.2%}")
        print(f"  Achieved FPR: {result.achieved_fpr:.2%}")
        print(f"  Achieved TPR: {result.achieved_tpr:.2%}")
