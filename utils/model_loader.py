"""
utils/model_loader.py
Loads trained ML models and encoders. All models are real — trained on provided datasets.
"""
import joblib
import json
import os
import numpy as np
import pandas as pd
from pathlib import Path

BASE = Path(__file__).parent.parent / "models"

_cache = {}

def _load(name):
    if name not in _cache:
        _cache[name] = joblib.load(BASE / name)
    return _cache[name]

def _load_json(name):
    if name not in _cache:
        with open(BASE / name) as f:
            _cache[name] = json.load(f)
    return _cache[name]

# ── Crop Recommendation ───────────────────────────────────────────────────────

def predict_crop(N, P, K, temperature, humidity, ph, rainfall):
    """Returns (crop_name, confidence, feature_importances_dict)"""
    clf     = _load("crop_recommender.pkl")
    scaler  = _load("scaler_crop.pkl")
    le      = _load("le_crop.pkl")
    meta    = _load_json("crop_meta.json")

    X = np.array([[N, P, K, temperature, humidity, ph, rainfall]], dtype=float)
    X_s = scaler.transform(X)

    pred_idx  = clf.predict(X_s)[0]
    proba     = clf.predict_proba(X_s)[0]
    confidence = float(proba[pred_idx])
    crop_name  = le.classes_[pred_idx]

    # Top 3 crops
    top3_idx  = np.argsort(proba)[::-1][:3]
    top3      = [(le.classes_[i], round(float(proba[i]) * 100, 1)) for i in top3_idx]

    return {
        "crop": crop_name,
        "confidence": round(confidence * 100, 1),
        "top3": top3,
        "feature_importances": meta["feature_importances"],
        "model_accuracy": meta["accuracy"],
    }

def get_crop_meta():
    return _load_json("crop_meta.json")

# ── Yield Prediction ──────────────────────────────────────────────────────────

def predict_yield(crop, year, season, state, area, rainfall, fertilizer, pesticide):
    """Returns predicted yield (tonnes/ha) with model metrics"""
    reg           = _load("yield_predictor.pkl")
    scaler        = _load("scaler_yield.pkl")
    le_state      = _load("le_state.pkl")
    le_season     = _load("le_season.pkl")
    le_yieldcrop  = _load("le_yieldcrop.pkl")
    meta          = _load_json("yield_meta.json")

    # Encode — handle unseen labels gracefully
    def safe_encode(le, val):
        val = str(val).strip()
        classes = list(le.classes_)
        if val in classes:
            return classes.index(val)
        # Fallback to most frequent class index (0)
        return 0

    crop_enc   = safe_encode(le_yieldcrop, crop)
    season_enc = safe_encode(le_season, season)
    state_enc  = safe_encode(le_state, state)

    X = np.array([[crop_enc, int(year), season_enc, state_enc,
                   float(area), float(rainfall), float(fertilizer), float(pesticide)]])
    X_s = scaler.transform(X)
    yhat = float(reg.predict(X_s)[0])

    return {
        "yield_per_ha": round(max(yhat, 0), 3),
        "total_production": round(max(yhat, 0) * float(area), 2),
        "r2": meta["r2"],
        "rmse": meta["rmse"],
        "feature_importances": meta["feature_importances"],
        "available_states": meta["states"],
        "available_seasons": meta["seasons"],
        "available_crops": meta["crops"],
    }

def get_yield_meta():
    return _load_json("yield_meta.json")

# ── Risk Engine ───────────────────────────────────────────────────────────────

def compute_risk(weather_data, soil_moisture, has_irrigation,
                 disease_confidence=None, yield_per_ha=None, crop=None):
    """
    Real rule-based + weighted scoring risk engine.
    Uses actual weather values, model outputs, and agronomic thresholds.
    Returns: risk_level (Low/Medium/High), score (0-100), factors dict
    """
    score = 0
    factors = {}

    # Weather stress
    temp = weather_data.get("temp", 25)
    humidity = weather_data.get("humidity", 60)
    rain_forecast = weather_data.get("rain_7d_mm", 0)
    wind_speed = weather_data.get("wind_kmh", 0)

    # Temperature stress (crop-specific thresholds)
    heat_crops = {"rice", "cotton", "jute"}
    cold_crops = {"wheat", "barley", "mustard", "pea"}
    c = (crop or "").lower()

    if temp > 38:
        score += 20; factors["heat_stress"] = f"Extreme heat {temp}°C"
    elif temp > 34:
        score += 10; factors["heat_stress"] = f"High temperature {temp}°C"
    elif temp < 10 and c in cold_crops:
        score += 15; factors["cold_stress"] = f"Cold stress {temp}°C"

    # Humidity / disease risk
    if humidity > 85:
        score += 15; factors["humidity"] = f"High humidity {humidity}% — fungal risk"
    elif humidity > 75:
        score += 7; factors["humidity"] = f"Elevated humidity {humidity}%"

    # Rainfall forecast
    if rain_forecast > 150:
        score += 20; factors["flood_risk"] = f"Heavy rain forecast {rain_forecast}mm/7d"
    elif rain_forecast < 5 and not has_irrigation:
        score += 25; factors["drought_risk"] = f"No rain + no irrigation"
    elif rain_forecast < 15 and not has_irrigation:
        score += 12; factors["drought_risk"] = f"Low rainfall {rain_forecast}mm"

    # Soil moisture
    if soil_moisture < 20:
        score += 15; factors["soil_moisture"] = f"Low moisture {soil_moisture}%"
    elif soil_moisture > 90:
        score += 10; factors["waterlogging"] = f"Waterlogging risk {soil_moisture}%"

    # Disease detection confidence (if model ran)
    if disease_confidence is not None and disease_confidence > 0:
        if disease_confidence > 80:
            score += 20; factors["disease"] = f"High disease confidence {disease_confidence:.0f}%"
        elif disease_confidence > 50:
            score += 10; factors["disease"] = f"Possible disease detected {disease_confidence:.0f}%"

    # Low yield warning
    if yield_per_ha is not None and yield_per_ha < 0.5:
        score += 10; factors["low_yield"] = f"Predicted yield very low {yield_per_ha:.2f} t/ha"

    score = min(score, 100)
    if score >= 55:
        level = "High"
    elif score >= 25:
        level = "Medium"
    else:
        level = "Low"

    return {"level": level, "score": score, "factors": factors}

# ── Batch prediction (Cooperative) ───────────────────────────────────────────

def batch_crop_recommendation(df: pd.DataFrame):
    """Run crop recommendation on a DataFrame with correct columns."""
    required = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}. Found: {df.columns.tolist()}")

    clf    = _load("crop_recommender.pkl")
    scaler = _load("scaler_crop.pkl")
    le     = _load("le_crop.pkl")

    X = df[required].astype(float)
    X_s = scaler.transform(X)
    preds = clf.predict(X_s)
    probas = clf.predict_proba(X_s)

    df = df.copy()
    df["recommended_crop"] = le.inverse_transform(preds)
    df["confidence_%"] = (probas.max(axis=1) * 100).round(1)
    return df

def batch_yield_prediction(df: pd.DataFrame):
    """Run yield prediction on a DataFrame."""
    required = ["Crop", "Crop_Year", "Season", "State", "Area",
                "Annual_Rainfall", "Fertilizer", "Pesticide"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}. Found: {df.columns.tolist()}")

    reg          = _load("yield_predictor.pkl")
    scaler       = _load("scaler_yield.pkl")
    le_state     = _load("le_state.pkl")
    le_season    = _load("le_season.pkl")
    le_yieldcrop = _load("le_yieldcrop.pkl")

    df = df.copy()

    def safe_enc(le, series):
        classes = list(le.classes_)
        return series.astype(str).str.strip().map(
            lambda v: classes.index(v) if v in classes else 0
        )

    df["Crop_enc"]   = safe_enc(le_yieldcrop, df["Crop"])
    df["Season_enc"] = safe_enc(le_season, df["Season"])
    df["State_enc"]  = safe_enc(le_state, df["State"])

    feat = ["Crop_enc", "Crop_Year", "Season_enc", "State_enc",
            "Area", "Annual_Rainfall", "Fertilizer", "Pesticide"]
    X = df[feat].astype(float)
    X_s = scaler.transform(X)
    preds = reg.predict(X_s)

    df["predicted_yield_t_ha"] = np.maximum(preds, 0).round(3)
    df["predicted_production"]  = (df["predicted_yield_t_ha"] * df["Area"]).round(2)
    return df
