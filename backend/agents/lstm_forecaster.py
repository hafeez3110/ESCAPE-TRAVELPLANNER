"""
Multi-step LSTM price FORECASTER.
Unlike the classifier (which predicts UP/DOWN), this predicts the actual
price for each of the next N days — a regression model you can plot.

  Input(10,1) -> LSTM(64) -> Dropout -> LSTM(32) -> Dropout
              -> Dense(16, relu) -> Dense(7)   [linear, one value per future day]
  Loss: mean squared error.
"""
import numpy as np
import os
import warnings
warnings.filterwarnings("ignore")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

from typing import Dict, List

SEQUENCE_LENGTH = 10
FORECAST_HORIZON = 7
MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "lstm_forecast_model.keras")


class LSTMForecaster:
    def __init__(self):
        self.model = None
        self.scaler_min = 500.0
        self.scaler_max = 15000.0
        self._init_model()

    def _generate_sequences(self, n: int = 1500, base: float = 5000.0):
        X, Y = [], []
        rng = np.random.default_rng(7)
        total = SEQUENCE_LENGTH + FORECAST_HORIZON
        for _ in range(n):
            trend_dir = rng.choice([-1, 1])
            price = base * rng.uniform(0.6, 1.4)
            seq = []
            for t in range(total):
                weekly = np.sin(2 * np.pi * t / 7) * base * 0.04
                trend = trend_dir * base * 0.015
                noise = rng.normal(0, base * 0.02)
                price = max(price + trend + weekly + noise, base * 0.25)
                seq.append(price)
            X.append(seq[:SEQUENCE_LENGTH])
            Y.append(seq[SEQUENCE_LENGTH:])
        return np.array(X, dtype=np.float32), np.array(Y, dtype=np.float32)

    def _normalize(self, x):
        return (x - self.scaler_min) / (self.scaler_max - self.scaler_min + 1e-8)

    def _denormalize(self, x):
        return x * (self.scaler_max - self.scaler_min) + self.scaler_min

    def _build_model(self, tf):
        model = tf.keras.Sequential([
            tf.keras.layers.Input(shape=(SEQUENCE_LENGTH, 1)),
            tf.keras.layers.LSTM(64, return_sequences=True),
            tf.keras.layers.Dropout(0.2),
            tf.keras.layers.LSTM(32),
            tf.keras.layers.Dropout(0.2),
            tf.keras.layers.Dense(16, activation="relu"),
            tf.keras.layers.Dense(FORECAST_HORIZON),          # linear: 7 prices
        ], name="lstm_forecaster")
        model.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss="mse", metrics=["mae"])
        return model

    def _init_model(self):
        try:
            import tensorflow as tf
            if os.path.exists(MODEL_PATH):
                self.model = tf.keras.models.load_model(MODEL_PATH)
                print("[FORECAST] Loaded cached forecaster from disk.")
                return
            print("[FORECAST] Training multi-step forecaster…")
            X, Y = self._generate_sequences()
            Xn = self._normalize(X).reshape(-1, SEQUENCE_LENGTH, 1)
            Yn = self._normalize(Y)
            split = int(0.8 * len(Xn))
            self.model = self._build_model(tf)
            self.model.fit(Xn[:split], Yn[:split],
                           validation_data=(Xn[split:], Yn[split:]),
                           epochs=40, batch_size=32,
                           callbacks=[tf.keras.callbacks.EarlyStopping(
                               monitor="val_loss", patience=5, restore_best_weights=True)],
                           verbose=0)
            os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
            self.model.save(MODEL_PATH)
            print(f"[FORECAST] Saved → {MODEL_PATH}")
        except Exception as e:
            print(f"[FORECAST] Init failed ({e}); using heuristic forecast.")
            self.model = None

    def _simulate_history(self, base_price: float, route_key: str) -> List[float]:
        seed = abs(hash(route_key)) % (2 ** 31)
        rng = np.random.default_rng(seed)
        prices = [base_price]
        for _ in range(SEQUENCE_LENGTH - 1):
            delta = prices[-1] * rng.uniform(-0.04, 0.04)
            prices.append(max(prices[-1] + delta, base_price * 0.4))
        return prices

    def forecast(self, base_price: float, route_key: str = "") -> Dict:
        if self.model is None:
            return self._heuristic(base_price, route_key)
        try:
            history = self._simulate_history(base_price, route_key)
            x = self._normalize(np.array(history, dtype=np.float32)).reshape(1, SEQUENCE_LENGTH, 1)
            pred_norm = self.model.predict(x, verbose=0)[0]
            prices = [int(self._denormalize(p)) for p in pred_norm]
            return self._package(base_price, prices, "LSTM forecaster (Dense(7) regression, TensorFlow)")
        except Exception:
            return self._heuristic(base_price, route_key)

    def _heuristic(self, base_price: float, route_key: str) -> Dict:
        seed = abs(hash(route_key)) % (2 ** 31)
        rng = np.random.default_rng(seed)
        prices, p = [], base_price
        for _ in range(FORECAST_HORIZON):
            p = max(p * (1 + rng.uniform(-0.05, 0.06)), base_price * 0.5)
            prices.append(int(p))
        return self._package(base_price, prices, "Heuristic forecast (LSTM unavailable)")

    def _package(self, base_price, prices, model_name) -> Dict:
        best_i = int(np.argmin(prices))
        return {
            "current_price": int(base_price),
            "forecast": [{"day": i + 1, "price": pr} for i, pr in enumerate(prices)],
            "best_day": best_i + 1,
            "best_price": prices[best_i],
            "recommendation": (f"Cheapest in ~{best_i + 1} day(s) at ₹{prices[best_i]}"
                               if prices[best_i] < base_price else
                               "Book now — no cheaper day predicted"),
            "model": model_name,
        }


lstm_forecaster = LSTMForecaster()