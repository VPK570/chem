"""
Feature Extractor for Pharmaceutical Syrup Sensor Data

Extracts 7 features from raw sensor readings for anomaly detection:
- conductivity_mean: Mean conductivity over stable measurement window
- conductivity_std: Standard deviation of conductivity readings
- temperature_mean: Mean temperature during measurement
- humidity_mean: Mean humidity during measurement
- conductivity_temp_ratio: Conductivity normalised by temperature
- concentration_pct: Prepared concentration level (100, 95, 90, etc.)
- dilution_pct: Dilution level (0, 5, 10, etc.) - inverse of concentration

Based on the methodology from the research paper:
"Development of a Low-Cost Electrochemical Sensor System with Anomaly Detection
for Field Screening of Pharmaceutical Syrup Adulteration"
"""

import numpy as np
from typing import List, Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class SensorReading:
    """Single sensor reading from the ESP32"""
    conductivity: float
    temperature: float
    humidity: float
    timestamp: Optional[int] = None


@dataclass
class ExtractedFeatures:
    """Extracted features for a single sample"""
    conductivity_mean: float
    conductivity_std: float
    temperature_mean: float
    humidity_mean: float
    conductivity_temp_ratio: float
    concentration_pct: Optional[float] = None
    dilution_pct: Optional[float] = None
    
    def to_dict(self) -> Dict[str, float]:
        return {
            "conductivity_mean": self.conductivity_mean,
            "conductivity_std": self.conductivity_std,
            "temperature_mean": self.temperature_mean,
            "humidity_mean": self.humidity_mean,
            "conductivity_temp_ratio": self.conductivity_temp_ratio,
            "concentration_pct": self.concentration_pct if self.concentration_pct else 100.0,
            "dilution_pct": self.dilution_pct if self.dilution_pct else 0.0
        }
    
    def to_array(self) -> np.ndarray:
        """Convert to numpy array for model input"""
        return np.array([
            self.conductivity_mean,
            self.conductivity_std,
            self.temperature_mean,
            self.humidity_mean,
            self.conductivity_temp_ratio,
            self.concentration_pct if self.concentration_pct else 100.0,
            self.dilution_pct if self.dilution_pct else 0.0
        ]).reshape(1, -1)


class FeatureExtractor:
    """
    Extract features from raw sensor readings.
    
    According to the paper:
    - First 10 readings are discarded as transient settling
    - Remaining 50 readings are aggregated into per-sample features
    - Features capture both central tendency and variability
    """
    
    # Physical constants from the paper
    TEMP_COMPENSATION_COEFF = 0.019  # Typical 1.9%/°C for aqueous solutions
    
    def __init__(self, discard_first_n: int = 10):
        """
        Initialize feature extractor.
        
        Args:
            discard_first_n: Number of initial readings to discard (transient removal)
        """
        self.discard_first_n = discard_first_n
    
    def extract(self, readings: List[SensorReading], concentration_pct: Optional[float] = None, dilution_pct: Optional[float] = None) -> ExtractedFeatures:
        """
        Extract features from a list of sensor readings.
        
        Args:
            readings: List of sensor readings (must have at least discard_first_n + 1 readings)
            concentration_pct: Concentration level (100, 95, 90, etc.) - optional
            dilution_pct: Dilution level (0, 5, 10, etc.) - optional, calculated from concentration if not provided
            
        Returns:
            ExtractedFeatures object with the 7 computed features
            
        Raises:
            ValueError: If not enough readings provided
        """
        if len(readings) <= self.discard_first_n:
            raise ValueError(
                f"Need at least {self.discard_first_n + 1} readings, got {len(readings)}"
            )
        
        # Discard transient readings (first 10)
        stable_readings = readings[self.discard_first_n:]
        
        # Extract arrays for each sensor
        conductivities = np.array([r.conductivity for r in stable_readings])
        temperatures = np.array([r.temperature for r in stable_readings])
        humidities = np.array([r.humidity for r in stable_readings])
        
        # Compute features
        conductivity_mean = float(np.mean(conductivities))
        conductivity_std = float(np.std(conductivities))
        temperature_mean = float(np.mean(temperatures))
        humidity_mean = float(np.mean(humidities))
        
        # Temperature-compensated conductivity ratio
        # Avoid division by zero
        if temperature_mean > 0:
            conductivity_temp_ratio = conductivity_mean / temperature_mean
        else:
            conductivity_temp_ratio = conductivity_mean
        
        # Calculate dilution from concentration if not provided
        # dilution = 100 - concentration
        if dilution_pct is None and concentration_pct is not None:
            dilution_pct = 100.0 - concentration_pct
        elif dilution_pct is None:
            dilution_pct = 0.0
        
        # Default concentration if not provided
        if concentration_pct is None:
            concentration_pct = 100.0 - dilution_pct
        
        return ExtractedFeatures(
            conductivity_mean=conductivity_mean,
            conductivity_std=conductivity_std,
            temperature_mean=temperature_mean,
            humidity_mean=humidity_mean,
            conductivity_temp_ratio=conductivity_temp_ratio,
            concentration_pct=concentration_pct,
            dilution_pct=dilution_pct
        )
    
    def extract_from_dicts(self, readings: List[Dict[str, Any]], concentration_pct: Optional[float] = None, dilution_pct: Optional[float] = None) -> ExtractedFeatures:
        """
        Extract features from list of dictionaries (for API input).
        
        Args:
            readings: List of dicts with keys: conductivity, temperature, humidity
            concentration_pct: Concentration level
            dilution_pct: Dilution level
            
        Returns:
            ExtractedFeatures object
        """
        sensor_readings = [
            SensorReading(
                conductivity=r["conductivity"],
                temperature=r["temperature"],
                humidity=r["humidity"],
                timestamp=r.get("timestamp")
            )
            for r in readings
        ]
        return self.extract(sensor_readings, concentration_pct, dilution_pct)
    
    def extract_batch(self, readings_list: List[List[SensorReading]], concentrations: Optional[List[float]] = None, dilutions: Optional[List[float]] = None) -> np.ndarray:
        """
        Extract features from multiple samples.
        
        Args:
            readings_list: List of lists of SensorReading objects
            concentrations: Optional list of concentration values
            dilutions: Optional list of dilution values
            
        Returns:
            numpy array of shape (n_samples, 7)
        """
        features = []
        conc_list = concentrations if concentrations else [None] * len(readings_list)
        dil_list = dilutions if dilutions else [None] * len(readings_list)
        
        for readings, conc, dil in zip(readings_list, conc_list, dil_list):
            try:
                feat = self.extract(readings, conc, dil)
                features.append(feat.to_array())
            except ValueError as e:
                # Skip samples with insufficient readings
                print(f"Warning: {e}")
                continue
        
        if not features:
            return np.array([])
        
        return np.vstack(features)


def validate_readings(readings: List[Dict[str, Any]]) -> bool:
    """
    Validate that readings have required fields and are within physical ranges.
    
    Args:
        readings: List of reading dictionaries
        
    Returns:
        True if valid, raises ValueError otherwise
    """
    if not readings:
        raise ValueError("Readings list is empty")
    
    for i, r in enumerate(readings):
        required = {"conductivity", "temperature", "humidity"}
        missing = required - set(r.keys())
        if missing:
            raise ValueError(f"Reading {i} missing required fields: {missing}")
        
        # Check physical ranges (from paper)
        if not (0 <= r["conductivity"] <= 10000):
            raise ValueError(f"Reading {i}: conductivity {r['conductivity']} out of range [0, 10000]")
        if not (0 <= r["temperature"] <= 50):
            raise ValueError(f"Reading {i}: temperature {r['temperature']} out of range [0, 50]")
        if not (0 <= r["humidity"] <= 100):
            raise ValueError(f"Reading {i}: humidity {r['humidity']} out of range [0, 100]")
    
    return True


def create_synthetic_readings(
    n_samples: int = 100,
    concentrations: List[int] = None,
    dilutions: List[int] = None,
    base_conductivity: float = 1800.0,
    base_temperature: float = 27.0,
    base_humidity: float = 60.0,
    noise_std: float = 50.0
) -> tuple:
    """
    Create synthetic sensor readings for testing.
    
    Based on the paper's parameters:
    - 100% syrup (0% dilution): ~1800-2000 uS/cm
    - 95% syrup (5% dilution): ~1600-1800 uS/cm
    - 90% syrup (10% dilution): ~1400-1600 uS/cm
    
    Args:
        n_samples: Number of samples to generate
        concentrations: List of concentration percentages (alternative to dilutions)
        dilutions: List of dilution percentages (alternative to concentrations)
        base_conductivity: Base conductivity for 100%
        base_temperature: Base temperature
        base_humidity: Base humidity
        noise_std: Standard deviation of noise
        
    Returns:
        Tuple of: (list of sample lists, list of concentrations, list of dilutions)
    """
    if concentrations is None and dilutions is None:
        concentrations = [100, 95, 90]
    
    samples = []
    conc_values = []
    dil_values = []
    
    for _ in range(n_samples):
        # Randomly select concentration or dilution
        if dilutions is not None:
            dil = np.random.choice(dilutions)
            conc = 100 - dil
        elif concentrations is not None:
            conc = np.random.choice(concentrations)
            dil = 100 - conc
        else:
            conc = 100
            dil = 0
        
        # Adjust conductivity based on dilution effect
        # More dilution = lower conductivity
        conc_factor = conc / 100.0
        sample_conductivity = base_conductivity * conc_factor
        sample_conductivity += np.random.normal(0, noise_std)
        
        # Add some temperature variation
        sample_temperature = base_temperature + np.random.normal(0, 1.5)
        
        # Add some humidity variation  
        sample_humidity = base_humidity + np.random.normal(0, 3.0)
        
        # Generate 60 readings per sample with noise
        readings = []
        for _ in range(60):
            readings.append(SensorReading(
                conductivity=sample_conductivity + np.random.normal(0, noise_std/2),
                temperature=sample_temperature + np.random.normal(0, 0.3),
                humidity=sample_humidity + np.random.normal(0, 1.0),
                timestamp=None
            ))
        
        samples.append(readings)
        conc_values.append(float(conc))
        dil_values.append(float(dil))
    
    return samples, conc_values, dil_values
