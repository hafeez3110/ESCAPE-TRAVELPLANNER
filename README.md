# Escape — Agentic Travel Planning & Execution System

An AI-driven travel planner that takes a destination and budget, then autonomously builds a complete trip — resolving transport, accommodation, and a day-wise itinerary, evaluating it against your budget, and re-optimizing when prices change. It is backed by three distinct deep-learning components: an LSTM price-trend classifier, an LSTM multi-step price forecaster, and a Transformer-based natural-language trip parser.

## Features

- **Autonomous trip planning** — enter origin, destination, dates, budget, and travel style; the system plans transport, a hotel, and a daily itinerary.
- **Natural-language input (NLP)** — type a sentence like *"luxury trip from Delhi to Goa under 40k for 5 days"* and a Transformer model fills the form automatically.
- **LSTM price-trend prediction** — for the selected transport, a recurrent neural network predicts whether the price is likely to rise or fall, with a confidence score and a book-now/wait recommendation.
- **7-day price forecast** — a second LSTM (regression) predicts the actual price for each of the next 7 days and plots it as a chart, highlighting the cheapest day to book.
- **Optimization agent** — checks the generated plan against your budget and flags overruns with specific feedback.
- **Dynamic re-optimization** — simulate a price surge and watch the planner recalculate.
- **Maps, weather, trending destinations, and a manual search mode** for flights, hotels, trains, and buses.

## Deep-Learning Components

| Component | Type | Framework | What it does |
|-----------|------|-----------|--------------|
| Price-trend predictor | LSTM classifier (2-layer, sigmoid output) | TensorFlow / Keras | Predicts UP/DOWN price movement |
| Price forecaster | LSTM regressor (2-layer, Dense(7) output) | TensorFlow / Keras | Forecasts the next 7 days of prices |
| Trip parser | Zero-shot Transformer + regex | Hugging Face Transformers | Extracts travel style, budget, cities, and dates from free text |

> **Note on data:** The LSTM models train on synthetically generated price sequences so the app runs out of the box without external datasets. A training script (`backend/train_lstm_real.py`) is included to retrain on a real Kaggle flight-fare dataset. Inference normalizes inputs with a fixed min-max scaler; when training on real data, update the scaler values in `lstm_price_predictor.py` to match.

## Tech Stack

**Backend:** Python, FastAPI, TensorFlow/Keras, Hugging Face Transformers, PyTorch, pandas, NumPy, Uvicorn

**Frontend:** React, TypeScript, Vite, Framer Motion, Lucide icons, Leaflet (maps)

## Prerequisites

- **Python 3.10–3.13** (64-bit). TensorFlow does **not** support Python 3.14, so a 3.14 install will fail at `pip install`. Python 3.12 is recommended.
- **Node.js** (LTS) for the frontend.
- A **Microsoft Visual C++ Redistributable (2015–2022)** on Windows if TensorFlow reports a missing DLL.

## Setup & Running

The project runs as two processes — backend and frontend — in separate terminals.

### Backend

From the repository root:

```bash
cd backend
python -m venv venv

# Activate the virtual environment:
#   Windows (cmd):        venv\Scripts\activate
#   Windows (PowerShell): venv\Scripts\Activate.ps1
#   macOS / Linux:        source venv/bin/activate

pip install --upgrade pip
pip install -r ../requirements.txt
pip install uvicorn transformers torch pandas

python -m uvicorn main:app --reload --port 8000
```

`requirements.txt` lives in the repository root, hence the `../`. On first startup the LSTM models train on synthetic data and cache themselves to `backend/data/`; the Transformer model downloads (~250 MB) the first time the NLP parser is called. The API is then available at `http://localhost:8000` (interactive docs at `http://localhost:8000/docs`).

### Frontend

In a second terminal, from the repository root:

```bash
cd frontend
npm install
npm run dev
```

Open the URL it prints (default `http://localhost:5173`).

### Windows / PowerShell note

If PowerShell blocks `npm` with a script-execution error, either run the command in a **Command Prompt (cmd)** window instead, or allow scripts for the current session with:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Usage

1. Open the frontend in your browser and go to the **AI Autonomous Planner** tab.
2. Either fill in the form (From, To, dates, budget, travel style) or type a sentence into the **Describe your trip** box and click **Parse** to auto-fill it.
3. Click **Search & Plan**. The system generates the itinerary, the LSTM trend prediction, and the 7-day price forecast chart.
4. Click **Simulate Fluctuation & Re-optimize** to trigger a price surge and watch the plan recalculate.

## Project Structure

```
deep-learning-/
├── backend/
│   ├── main.py                      # FastAPI app and endpoints
│   ├── models.py                    # Pydantic data models
│   ├── train_lstm_real.py           # Retrain the LSTM on real Kaggle data
│   ├── agents/
│   │   ├── orchestrator.py          # Coordinates planning
│   │   ├── execution_agent.py       # Resolves transport / hotels (simulated APIs)
│   │   ├── simulator.py             # Trending destinations, offers, fluctuations
│   │   ├── lstm_price_predictor.py  # LSTM UP/DOWN classifier
│   │   ├── lstm_forecaster.py       # LSTM 7-day price forecaster
│   │   └── nlp_parser.py            # Transformer NLP trip parser
│   └── data/                        # Cached trained models
├── frontend/
│   └── src/
│       ├── App.tsx                  # Main UI
│       ├── api.ts                   # Backend API client
│       └── components/MapWidget.tsx # Leaflet map
└── requirements.txt
```

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/plan-trip` | Generate a full travel plan |
| POST | `/update-plan/{plan_id}` | Re-optimize after a simulated change |
| GET | `/parse-query` | NLP — parse a free-text trip request |
| GET | `/predict-price` | LSTM UP/DOWN price-trend prediction |
| GET | `/forecast-price` | LSTM 7-day price forecast |
| GET | `/lstm-model-info` | Model architecture summary |
| GET | `/search-transport` | Search flights / trains / buses |
| GET | `/search-hotels` | Search accommodation |
| GET | `/trending-destinations` | Trending destination cards |
| GET | `/offers` | Promotional offers |
| GET | `/weather` | Destination weather |
| GET | `/my-trips` | Previously generated plans |

## Retraining the LSTM on Real Data

1. Download the **Flight Price Prediction** dataset (`Clean_Dataset.csv`) from Kaggle and place it at `backend/data/Clean_Dataset.csv`.
2. With the backend venv active, run `python train_lstm_real.py`.
3. Copy the printed `scaler_min` / `scaler_max` values into `backend/agents/lstm_price_predictor.py`.
4. Restart the backend — it will load the retrained model from disk.

## Troubleshooting

- **`Could not find a version that satisfies tensorflow`** — you are on an unsupported Python version (e.g. 3.14). Use Python 3.10–3.13.
- **`uvicorn is not recognized`** — install it into the venv: `pip install uvicorn`.
- **PowerShell `running scripts is disabled`** — use cmd, or set the execution policy for the session (see above).
- **A stale or nonsensical Vite error after editing the frontend** — stop the dev server, delete the cache with `rmdir /s /q node_modules\.vite` (Windows) or `rm -rf node_modules/.vite`, restart, and hard-reload the browser (`Ctrl+Shift+R`).

## Limitations

- The LSTM models train on synthetic data by default; predictions demonstrate the technique rather than reflecting real market behavior until retrained on real data.
- Transport and accommodation results come from simulated APIs.
- The NLP parser recognizes a fixed dictionary of cities; unrecognized destinations are left unchanged.