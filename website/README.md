# Soil Sensor Monitoring System

Real-time soil sensor monitoring web application that receives data from ESP32 microcontrollers, stores readings in SQLite, and displays live updates via WebSocket on a React dashboard.

## Architecture

- **Backend**: FastAPI + SQLAlchemy (async) + SQLite + WebSocket
- **Frontend**: React 18 + Vite + Chart.js
- **Real-time**: WebSocket for live sensor data streaming
- **Database**: SQLite with async aiosqlite driver

## Quick Start

### Local Development

**Backend:**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Backend runs on `http://localhost:8000`, frontend on `http://localhost:3000`.

### Docker

```bash
docker-compose up --build
```

Frontend: `http://localhost:3000`, Backend API: `http://localhost:8000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/sessions` | Create new measurement session |
| POST | `/api/readings` | Submit sensor reading (1 Hz) |
| GET | `/api/sessions` | List all sessions |
| GET | `/api/sessions/{id}/readings` | Get readings for session |
| GET | `/api/logs` | Get system logs |
| GET | `/api/status` | ESP32 connection status |
| WS | `/ws/sensor-data` | WebSocket for real-time updates |

## ESP32 Integration

**Create session:**
```cpp
HTTPClient http;
http.begin("http://YOUR_SERVER:8000/api/sessions");
http.addHeader("Content-Type", "application/json");
String payload = "{\"device_id\":\"esp32-001\"}";
int code = http.POST(payload);
// Parse response to get session_id
```

**Send readings (1 Hz):**
```cpp
http.begin("http://YOUR_SERVER:8000/api/readings");
String reading = String("{\"session_id\":\"") + sessionId + 
  "\",\"timestamp\":" + String(millis()) +
  ",\"conductivity\":" + String(cond) +
  ",\"temperature\":" + String(temp) +
  ",\"humidity\":" + String(hum) + "}";
http.POST(reading);
```

## Project Structure

```
├── backend/
│   ├── main.py               # FastAPI app, routes, lifespan
│   ├── database.py           # SQLAlchemy async engine
│   ├── models.py             # ORM models
│   ├── schemas.py            # Pydantic schemas
│   ├── crud.py               # Database operations
│   ├── websocket_manager.py  # WebSocket connection manager
│   ├── logger.py             # Dual logging (console + DB)
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── components/
│   │   │   ├── StatusBar.jsx
│   │   │   ├── SensorCards.jsx
│   │   │   ├── SensorCharts.jsx
│   │   │   ├── LogsPanel.jsx
│   │   │   ├── SessionSelector.jsx
│   │   │   └── AnomalyPlaceholder.jsx
│   │   ├── hooks/
│   │   │   └── useWebSocket.js
│   │   ├── context/
│   │   │   └── SensorContext.jsx
│   │   └── api.js
│   ├── Dockerfile
│   └── nginx.conf
└── docker-compose.yml
```

## Features

- Real-time sensor data visualization with Chart.js
- ESP32 connection status monitoring (connected/idle/disconnected)
- Historical session browsing and analysis
- System log panel with color-coded severity levels
- WebSocket with automatic reconnection and exponential backoff
- Circular buffer for chart data (last 60 readings, no memory leaks)
- Docker support for easy deployment
