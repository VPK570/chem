"""
Trainer for Pharmaceutical Syrup Anomaly Detection Models

Trains Local Outlier Factor (LOF) and One-Class SVM models on sensor data.
Based on the methodology from the research paper.

Model training:
- LOF: Local Outlier Factor - density-based anomaly detection
- OC-SVM: One-Class SVM - kernel-based boundary detection

Both models are trained in "novelty detection" mode, learning the boundary
of the "normal" class from training data.
"""

import os
import json
import joblib
import numpy as np
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, asdict
from datetime import datetime

from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.model_selection import GridSearchCV


@dataclass
class TrainingConfig:
    """Configuration for model training"""
    # LOF hyperparameters
    lof_n_neighbors: List[int] = None
    lof_contamination: List[float] = None
    
    # OC-SVM hyperparameters
    ocsvm_nu: List[float] = None
    ocsvm_gamma: List[float] = None
    
    # General
    test_split_ratio: float = 0.2
    min_samples_for_training: int = 1
    random_seed: int = 42
    
    def __post_init__(self):
        if self.lof_n_neighbors is None:
            self.lof_n_neighbors = [10, 15, 20, 25, 30]
        if self.lof_contamination is None:
            self.lof_contamination = [0.01, 0.03, 0.05, 0.08, 0.10]
        if self.ocsvm_nu is None:
            self.ocsvm_nu = [0.01, 0.03, 0.05, 0.08, 0.10]
        if self.ocsvm_gamma is None:
            self.ocsvm_gamma = [0.1, 0.3, 0.5, 0.7, 1.0]


@dataclass
class TrainingResult:
    """Results from model training"""
    model_type: str
    best_params: Dict[str, Any]
    n_samples_train: int
    train_date: str
    training_time_seconds: float
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Trainer:
    """
    Train anomaly detection models (LOF and OC-SVM) on sensor data.
    """
    
    def __init__(self, models_dir: str = "/models"):
        """
        Initialize trainer.
        
        Args:
            models_dir: Directory to save trained models
        """
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        self.config = TrainingConfig()
        self.scaler: Optional[StandardScaler] = None
        self.lof_model: Optional[LocalOutlierFactor] = None
        self.ocsvm_model: Optional[OneClassSVM] = None
        self.thresholds: Dict[str, float] = {}
        
        # Feature names (from paper)
        self.feature_names = [
            "conductivity_mean",
            "conductivity_std", 
            "temperature_mean",
            "humidity_mean",
            "conductivity_temp_ratio",
            "concentration_pct",
            "dilution_pct"
        ]
    
    def train(self, X: np.ndarray, concentrations: Optional[np.ndarray] = None, dilutions: Optional[np.ndarray] = None) -> Dict[str, TrainingResult]:
        """
        Train both LOF and OC-SVM models.
        
        Args:
            X: Feature matrix of shape (n_samples, n_features)
            concentrations: Optional concentration values for each sample
            dilutions: Optional dilution values for each sample (alternative to concentrations)
            
        Returns:
            Dictionary with training results for each model
        """
        import time
        start_time = time.time()
        
        # Validate input
        if X.shape[0] < self.config.min_samples_for_training:
            raise ValueError(
                f"Need at least {self.config.min_samples_for_training} samples for training, "
                f"got {X.shape[0]}"
            )
        
        # Add concentration and dilution as features if provided
        # If only concentrations provided, calculate dilutions
        # But skip if already included in features (7 features means conc/dil already there)
        if concentrations is not None and dilutions is None:
            dilutions = 100.0 - concentrations
        elif dilutions is not None and concentrations is None:
            concentrations = 100.0 - dilutions
        elif concentrations is None and dilutions is None:
            concentrations = np.zeros(X.shape[0])
            dilutions = np.zeros(X.shape[0])
        
        # Add both features only if X has < 7 columns (not already added)
        if X.shape[1] < 7 and concentrations is not None and dilutions is not None:
            X = np.column_stack([X, concentrations, dilutions])
        
        # Scale features
        self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X)
        
        # Train models
        results = {}
        
        # Train LOF
        print("Training Local Outlier Factor...")
        lof_result = self._train_lof(X_scaled)
        results["lof"] = lof_result
        
        # Train OC-SVM
        print("Training One-Class SVM...")
        ocsvm_result = self._train_ocsvm(X_scaled)
        results["ocsvm"] = ocsvm_result
        
        # Save everything
        self._save_models()
        
        total_time = time.time() - start_time
        print(f"Training complete in {total_time:.2f} seconds")
        
        return results
    
    def _train_lof(self, X_scaled: np.ndarray) -> TrainingResult:
        """Train Local Outlier Factor model"""
        import time
        start_time = time.time()
        
        # Use GridSearchCV for hyperparameter selection
        # Note: LOF doesn't have predict method in scikit-learn > 1.0
        # We use novelty=True mode for prediction on new data
        param_grid = {
            "n_neighbors": self.config.lof_n_neighbors,
            "contamination": self.config.lof_contamination,
            "novelty": [True],
            "metric": ["euclidean"]
        }
        
        # Simple grid search - use first contamination that works
        best_score = -np.inf
        best_params = {}
        best_model = None
        
        for n_neighbors in self.config.lof_n_neighbors:
            for contamination in self.config.lof_contamination:
                try:
                    model = LocalOutlierFactor(
                        n_neighbors=n_neighbors,
                        contamination=contamination,
                        novelty=True,
                        metric="euclidean"
                    )
                    model.fit(X_scaled)
                    
                    # Use negative outlier factor as score (higher is more normal)
                    scores = model.decision_function(X_scaled)
                    # Score = fraction classified as normal
                    normal_fraction = np.mean(scores > 0)
                    
                    if normal_fraction > best_score:
                        best_score = normal_fraction
                        best_params = {
                            "n_neighbors": n_neighbors,
                            "contamination": contamination
                        }
                        best_model = model
                except Exception as e:
                    print(f"LOF config failed: n_neighbors={n_neighbors}, contamination={contamination}: {e}")
                    continue
        
        self.lof_model = best_model
        
        return TrainingResult(
            model_type="LocalOutlierFactor",
            best_params=best_params,
            n_samples_train=X_scaled.shape[0],
            train_date=datetime.now().isoformat(),
            training_time_seconds=time.time() - start_time
        )
    
    def _train_ocsvm(self, X_scaled: np.ndarray) -> TrainingResult:
        """Train One-Class SVM model"""
        import time
        start_time = time.time()
        
        best_score = -np.inf
        best_params = {}
        best_model = None
        
        for nu in self.config.ocsvm_nu:
            for gamma in self.config.ocsvm_gamma:
                try:
                    model = OneClassSVM(
                        kernel="rbf",
                        nu=nu,
                        gamma=gamma
                    )
                    model.fit(X_scaled)
                    
                    # Score = signed distance to hyperplane
                    scores = model.decision_function(X_scaled)
                    # Score = fraction classified as normal
                    normal_fraction = np.mean(scores > 0)
                    
                    if normal_fraction > best_score:
                        best_score = normal_fraction
                        best_params = {
                            "nu": nu,
                            "gamma": gamma
                        }
                        best_model = model
                except Exception as e:
                    print(f"OC-SVM config failed: nu={nu}, gamma={gamma}: {e}")
                    continue
        
        self.ocsvm_model = best_model
        
        return TrainingResult(
            model_type="OneClassSVM",
            best_params=best_params,
            n_samples_train=X_scaled.shape[0],
            train_date=datetime.now().isoformat(),
            training_time_seconds=time.time() - start_time
        )
    
    def _save_models(self):
        """Save all models and scaler to disk"""
        # Save scaler
        scaler_path = self.models_dir / "scaler.pkl"
        joblib.dump(self.scaler, scaler_path)
        print(f"Saved scaler to {scaler_path}")
        
        # Save LOF model
        if self.lof_model:
            lof_path = self.models_dir / "lof_model.pkl"
            joblib.dump(self.lof_model, lof_path)
            print(f"Saved LOF model to {lof_path}")
        
        # Save OC-SVM model
        if self.ocsvm_model:
            ocsvm_path = self.models_dir / "ocsvm_model.pkl"
            joblib.dump(self.ocsvm_model, ocsvm_path)
            print(f"Saved OC-SVM model to {ocsvm_path}")
        
        # Save feature names
        config_path = self.models_dir / "config.json"
        config_data = {
            "feature_names": self.feature_names,
            "n_features": len(self.feature_names),
            "trained_date": datetime.now().isoformat()
        }
        with open(config_path, "w") as f:
            json.dump(config_data, f, indent=2)
        print(f"Saved config to {config_path}")
    
    def load_models(self) -> bool:
        """
        Load pre-trained models from disk.
        
        Returns:
            True if models loaded successfully, False otherwise
        """
        try:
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
            
            # Load thresholds
            threshold_path = self.models_dir / "thresholds.json"
            if threshold_path.exists():
                with open(threshold_path, "r") as f:
                    self.thresholds = json.load(f)
            
            # Check if models loaded
            if self.scaler and (self.lof_model or self.ocsvm_model):
                print("Models loaded successfully")
                return True
            
            return False
            
        except Exception as e:
            print(f"Error loading models: {e}")
            return False
    
    def are_models_trained(self) -> bool:
        """Check if models exist on disk"""
        required_files = ["scaler.pkl", "lof_model.pkl", "ocsvm_model.pkl"]
        return all((self.models_dir / f).exists() for f in required_files)
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get information about trained models"""
        if not self.are_models_trained():
            return {
                "trained": False,
                "message": "No trained models found"
            }
        
        # Load config
        config_path = self.models_dir / "config.json"
        config = {}
        if config_path.exists():
            with open(config_path, "r") as f:
                config = json.load(f)
        
        # Load thresholds
        threshold_path = self.models_dir / "thresholds.json"
        thresholds = {}
        if threshold_path.exists():
            with open(threshold_path, "r") as f:
                thresholds = json.load(f)
        
        return {
            "trained": True,
            "trained_date": config.get("trained_date"),
            "n_features": config.get("n_features"),
            "feature_names": config.get("feature_names"),
            "thresholds": thresholds
        }


def train_with_synthetic_data(models_dir: str = "/models") -> Dict[str, TrainingResult]:
    """
    Train models using synthetic data for testing.
    
    Args:
        models_dir: Directory to save models
        
    Returns:
        Dictionary with training results
    """
    from .feature_extractor import create_synthetic_readings, FeatureExtractor
    
    print("Generating synthetic training data...")
    
    # Generate synthetic data (now returns tuple)
    result = create_synthetic_readings(
        n_samples=200,
        concentrations=[100, 95, 90],
        base_conductivity=1800.0,
        noise_std=50.0
    )
    
    # Handle both old and new return formats
    if isinstance(result, tuple):
        synthetic_samples, concentrations, dilutions = result
    else:
        synthetic_samples = result
        concentrations = None
        dilutions = None
    
    # Extract features
    extractor = FeatureExtractor(discard_first_n=10)
    X = extractor.extract_batch(synthetic_samples, concentrations, dilutions)
    
    # Create concentration and dilution labels
    n = X.shape[0]
    concentrations = np.array([100.0] * (n // 3) + [95.0] * (n // 3) + [90.0] * (n - 2 * (n // 3)))[:n]
    dilutions = 100.0 - concentrations
    
    print(f"Generated {X.shape[0]} samples with {X.shape[1]} features")
    
    # Train
    trainer = Trainer(models_dir=models_dir)
    results = trainer.train(X, concentrations, dilutions)
    
    return results


if __name__ == "__main__":
    # Train with synthetic data for testing
    results = train_with_synthetic_data()
    print("\nTraining Results:")
    for model_name, result in results.items():
        print(f"\n{model_name}:")
        print(f"  Best params: {result.best_params}")
        print(f"  Training time: {result.training_time_seconds:.2f}s")
        print(f"  Samples: {result.n_samples_train}")
