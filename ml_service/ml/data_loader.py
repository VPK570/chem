"""
Data Loader for Pharmaceutical Syrup Sensor Data

Loads sensor readings from SQLite database for model training.
Direct database access for the ML service.
"""

import sqlite3
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import numpy as np

from .feature_extractor import SensorReading, ExtractedFeatures, FeatureExtractor


class DataLoader:
    """
    Load and preprocess sensor data from SQLite database.
    
    Database schema (from existing backend):
    - sessions: id, created_at, label, status, device_id
    - readings: id, session_id, timestamp, received_at, conductivity, temperature, humidity
    """
    
    def __init__(self, db_path: str):
        """
        Initialize data loader with database path.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.feature_extractor = FeatureExtractor(discard_first_n=10)
    
    def _get_connection(self) -> sqlite3.Connection:
        """Create a read-only connection to the database"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_session_count(self) -> int:
        """Get total number of sessions in the database"""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) as count FROM sessions")
            return cursor.fetchone()["count"]
    
    def get_reading_count(self) -> int:
        """Get total number of readings in the database"""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) as count FROM readings")
            return cursor.fetchone()["count"]
    
    def get_all_sessions(self) -> List[Dict[str, Any]]:
        """Get all sessions from the database"""
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT s.id, s.created_at, s.label, s.status, s.device_id,
                       COUNT(r.id) as reading_count
                FROM sessions s
                LEFT JOIN readings r ON s.id = r.session_id
                GROUP BY s.id
                ORDER BY s.created_at DESC
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    def get_session_readings(self, session_id: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get all readings for a specific session.
        
        Args:
            session_id: The session ID
            limit: Optional limit on number of readings
            
        Returns:
            List of reading dictionaries
        """
        with self._get_connection() as conn:
            query = """
                SELECT id, session_id, timestamp, conductivity, temperature, humidity
                FROM readings
                WHERE session_id = ?
                ORDER BY timestamp ASC
            """
            if limit:
                query += f" LIMIT {limit}"
            
            cursor = conn.execute(query, (session_id,))
            return [dict(row) for row in cursor.fetchall()]
    
    def get_recent_sessions(self, n: int = 10) -> List[str]:
        """
        Get the n most recent session IDs.
        
        Args:
            n: Number of sessions to retrieve
            
        Returns:
            List of session IDs
        """
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT DISTINCT session_id
                FROM readings
                ORDER BY timestamp DESC
                LIMIT ?
            """, (n,))
            return [row["session_id"] for row in cursor.fetchall()]
    
    def load_readings_for_training(self, min_readings_per_session: int = 50) -> Tuple[List[List[SensorReading]], List[float]]:
        """
        Load all readings organized by session for training.
        
        Args:
            min_readings_per_session: Minimum readings required per session
            
        Returns:
            Tuple of (list of reading lists, list of concentrations)
        """
        sessions = self.get_all_sessions()
        
        all_readings = []
        concentrations = []
        
        for session in sessions:
            session_id = session["id"]
            reading_count = session["reading_count"]
            
            if reading_count < min_readings_per_session:
                continue
            
            readings = self.get_session_readings(session_id)
            
            # Convert to SensorReading objects
            sensor_readings = [
                SensorReading(
                    conductivity=r["conductivity"],
                    temperature=r["temperature"],
                    humidity=r["humidity"],
                    timestamp=r["timestamp"]
                )
                for r in readings
            ]
            
            if len(sensor_readings) >= 50:  # Need at least 50 after discarding first 10
                all_readings.append(sensor_readings)
                
                # Extract concentration from session label if available
                # Format expected: "100%", "95%", "90%" or similar
                # If no label, use None to indicate unknown - trainer will handle it
                label = session.get("label", "")
                if label:
                    conc = self._parse_concentration(label)
                else:
                    # No label - use 100% as default for now
                    conc = 100.0
                concentrations.append(conc)
        
        return all_readings, concentrations
    
    def _parse_concentration(self, label: str) -> float:
        """
        Parse concentration from session label.
        
        Args:
            label: Session label (e.g., "100%", "95% syrup")
            
        Returns:
            Concentration as float (100.0, 95.0, etc.) or 100.0 default
        """
        if not label:
            return 100.0  # Default to 100% if no label
        
        # Try to extract percentage from label
        import re
        match = re.search(r'(\d+)%?', label)
        if match:
            return float(match.group(1))
        
        return 100.0
    
    def extract_features_from_sessions(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Extract features from all sessions for training.
        
        Returns:
            Tuple of (feature_matrix, concentration_array)
        """
        readings_list, concentrations = self.load_readings_for_training()
        
        if not readings_list:
            raise ValueError("No valid sessions found for training")
        
        features = self.feature_extractor.extract_batch(readings_list, concentrations)
        
        return features, np.array(concentrations)
    
    def load_readings_as_samples(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Load each reading as a separate training sample.
        
        Each row in readings table = 1 sample (already averaged by firmware).
        
        Returns:
            Tuple of (feature_matrix, concentration_array)
            feature_matrix shape: (n_readings, 7)
        """
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT r.conductivity, r.temperature, r.humidity, s.label
                FROM readings r
                LEFT JOIN sessions s ON r.session_id = s.id
                ORDER BY r.timestamp ASC
            """)
            
            features = []
            concentrations = []
            
            for row in cursor.fetchall():
                conductivity = row["conductivity"]
                temperature = row["temperature"]
                humidity = row["humidity"]
                label = row["label"] if row["label"] else ""
                
                # Calculate features for single reading
                # conductivity_mean = raw value (already averaged by firmware)
                # conductivity_std = 0 (only 1 reading)
                # temperature_mean = raw value
                # humidity_mean = raw value
                # conductivity_temp_ratio = conductivity / temperature
                
                if temperature > 0:
                    conductivity_temp_ratio = conductivity / temperature
                else:
                    conductivity_temp_ratio = conductivity
                
                # Parse concentration from session label
                if label:
                    import re
                    match = re.search(r'(\d+)%?', label)
                    if match:
                        concentration = float(match.group(1))
                    else:
                        concentration = 100.0
                else:
                    concentration = 100.0
                
                dilution = 100.0 - concentration
                
                features.append([
                    conductivity,           # conductivity_mean
                    0.0,                    # conductivity_std (single reading)
                    temperature,            # temperature_mean
                    humidity,               # humidity_mean
                    conductivity_temp_ratio,  # conductivity_temp_ratio
                    concentration,         # concentration_pct
                    dilution                # dilution_pct
                ])
                concentrations.append(concentration)
            
            if not features:
                raise ValueError("No readings found in database")
            
            return np.array(features), np.array(concentrations)
    
    def get_latest_readings(self, session_id: str, n: int = 60) -> List[SensorReading]:
        """
        Get the latest n readings from a session for prediction.
        
        Args:
            session_id: The session ID
            n: Number of readings to retrieve
            
        Returns:
            List of SensorReading objects
        """
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT timestamp, conductivity, temperature, humidity
                FROM readings
                WHERE session_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (session_id, n))
            
            # Reverse to get chronological order
            rows = list(cursor.fetchall())
            rows.reverse()
            
            return [
                SensorReading(
                    conductivity=r["conductivity"],
                    temperature=r["temperature"],
                    humidity=r["humidity"],
                    timestamp=r["timestamp"]
                )
                for r in rows
            ]
    
    def validate_database(self) -> Dict[str, Any]:
        """
        Validate the database and return statistics.
        
        Returns:
            Dictionary with validation results
        """
        result = {
            "valid": True,
            "sessions": 0,
            "readings": 0,
            "errors": []
        }
        
        try:
            result["sessions"] = self.get_session_count()
            result["readings"] = self.get_reading_count()
            
            if result["sessions"] == 0:
                result["valid"] = False
                result["errors"].append("No sessions found in database")
            
            if result["readings"] < 500:
                result["errors"].append(
                    f"Only {result['readings']} readings found. "
                    "Minimum 500 recommended for training."
                )
                
        except sqlite3.OperationalError as e:
            result["valid"] = False
            result["errors"].append(f"Database error: {e}")
        
        return result


def create_data_loader(db_path: Optional[str] = None) -> DataLoader:
    """
    Factory function to create a DataLoader.
    
    Args:
        db_path: Path to database. If None, uses default location.
        
    Returns:
        DataLoader instance
    """
    if db_path is None:
        # Default path - look in common locations
        default_paths = [
            "/app/data/sensors.db",
            "/app/backend/sensors.db",
            "./data/sensors.db",
            "../website/backend/sensors.db"
        ]
        
        for path in default_paths:
            if Path(path).exists():
                db_path = path
                break
        else:
            raise FileNotFoundError(f"Database not found in any of: {default_paths}")
    
    return DataLoader(db_path)
