"""
Retrain the LSTM price predictor on REAL flight-fare data.
Dataset: Clean_Dataset.csv (Flight Price Prediction, ~300k Indian fares).
Put Clean_Dataset.csv in backend/data/, then run:  python train_lstm_real.py

Turning cross-sectional fares into time series:
  For each (airline, source, destination) route, average price per `days_left`,
  order by days_left DESC (far-out booking -> last-minute) to get a real booking
  curve, slide a 10-step window, label 1 (UP) if the next price is higher.
"""
import os
import numpy as np
import pandas as pd
import tensorflow as tf

SEQUENCE_LENGTH = 10
HERE = os.path.dirname(__file__)
CSV_PATH = os.path.join(HERE, "data", "Clean_Dataset.csv")
MODEL_PATH = os.path.join(HERE, "data", "lstm_price_model.keras")


def build_sequences(df):
    X, y = [], []
    grouped = (df.groupby(["airline", "source_city", "destination_city", "days_left"])
                 ["price"].mean().reset_index())
    for _, route in grouped.groupby(["airline", "source_city", "destination_city"]):
        curve = route.sort_values("days_left", ascending=False)["price"].to_numpy()
        if len(curve) <= SEQUENCE_LENGTH:
            continue
        for i in range(len(curve) - SEQUENCE_LENGTH):
            window = curve[i:i + SEQUENCE_LENGTH]
            X.append(window)
            y.append(1.0 if curve[i + SEQUENCE_LENGTH] > window[-1] else 0.0)
    return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32)


def main():
    if not os.path.exists(CSV_PATH):
        raise SystemExit(f"Dataset not found at {CSV_PATH}. Download Clean_Dataset.csv first.")

    df = pd.read_csv(CSV_PATH)
    if "class" in df.columns:                       # economy only = sane price range
        df = df[df["class"].str.lower() == "economy"]

    X, y = build_sequences(df)
    print(f"Built {len(X)} sequences from real data. UP ratio: {y.mean():.2f}")

    pmin, pmax = float(X.min()), float(X.max())
    print(f">>> scaler_min = {pmin:.1f}   scaler_max = {pmax:.1f}   "
          f"(put these two numbers into lstm_price_predictor.py)")
    Xn = ((X - pmin) / (pmax - pmin + 1e-8)).reshape(-1, SEQUENCE_LENGTH, 1)

    idx = np.random.default_rng(42).permutation(len(Xn))
    Xn, y = Xn[idx], y[idx]
    split = int(0.8 * len(Xn))
    X_tr, X_val, y_tr, y_val = Xn[:split], Xn[split:], y[:split], y[split:]

    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(SEQUENCE_LENGTH, 1)),
        tf.keras.layers.LSTM(64, return_sequences=True),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.LSTM(32),
        tf.keras.layers.Dropout(0.2),
        tf.keras.layers.Dense(16, activation="relu"),
        tf.keras.layers.Dense(1, activation="sigmoid"),
    ], name="lstm_price_predictor")
    model.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
                  loss="binary_crossentropy", metrics=["accuracy"])

    model.fit(X_tr, y_tr, validation_data=(X_val, y_val),
              epochs=30, batch_size=64,
              callbacks=[tf.keras.callbacks.EarlyStopping(
                  monitor="val_loss", patience=4, restore_best_weights=True)],
              verbose=1)

    val_loss, val_acc = model.evaluate(X_val, y_val, verbose=0)
    print(f"\nValidation accuracy on REAL data: {val_acc:.3f}")

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    model.save(MODEL_PATH)
    print(f"Saved trained model -> {MODEL_PATH}")


if __name__ == "__main__":
    main()