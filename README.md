# 🌾 Smart Agriculture Intelligence Platform

A production-quality, AI-powered agriculture platform built on **real datasets** with **real trained models**. No mock data, no placeholders.

---

## 📊 Model Performance (Real Results)

| Model | Algorithm | Metric | Score |
|-------|-----------|--------|-------|
| Crop Recommendation | GradientBoostingClassifier | Accuracy | **98.6%** |
| Yield Prediction | GradientBoostingRegressor | R² | **0.924** |
| Yield Prediction | GradientBoostingRegressor | RMSE | **3.03 t/ha** |
| Leaf Disease | MobileNetV2 / HOG+GBM | Val Accuracy | *Train with your data* |

---

## 📁 Project Structure

```
smart_agri_ai/
├── app.py                          # Main Streamlit entry point
├── requirements.txt
├── .env.example                    # API keys template
├── README.md
│
├── data/
│   ├── Crop_recommendation.csv     # 2,200 records (N,P,K,temp,humidity,ph,rainfall)
│   ├── crop_yield.csv              # 19,692 records (India crop yield data)
│   └── PlantVillage/               # YOUR data → place here before training
│       ├── Apple___Apple_scab/
│       ├── Apple___healthy/
│       └── ...
│
├── models/                         # Auto-populated after training
│   ├── crop_recommender.pkl
│   ├── scaler_crop.pkl
│   ├── le_crop.pkl
│   ├── crop_meta.json
│   ├── yield_predictor.pkl
│   ├── scaler_yield.pkl
│   ├── le_state.pkl / le_season.pkl / le_yieldcrop.pkl
│   ├── yield_meta.json
│   ├── plant_disease_model.pkl     # After running train_plant_disease.py
│   ├── plant_disease_model.h5      # TF version (if TF installed)
│   ├── plant_classes.json
│   └── plant_meta.json
│
├── training/
│   └── train_plant_disease.py      # PlantVillage training script
│
├── pages/
│   ├── farmer_page.py              # Farmer portal (Tamil/English, voice, SMS)
│   ├── cooperative_page.py         # Batch analytics, SHAP, charts
│   └── government_page.py          # State-level dashboards, exports
│
├── utils/
│   ├── model_loader.py             # Crop & yield model inference + risk engine
│   └── plant_predictor.py          # Disease prediction (TF + sklearn backends)
│
└── services/
    ├── weather_service.py          # OpenWeatherMap real API
    ├── sms_service.py              # Twilio + Fast2SMS (India)
    └── voice_service.py            # gTTS Tamil/English voice
```

---

## ⚡ Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API keys (optional but recommended)
```bash
cp .env.example .env
# Edit .env with your keys
```

### 3. Models are already trained!
Crop recommendation and yield prediction models are pre-trained and saved in `models/`.
Just run the app.

### 4. Run the platform
```bash
streamlit run app.py
```

---

## 🌿 Train Leaf Disease Model (PlantVillage)

Since your PlantVillage dataset is >500MB, train it locally:

### Step 1 — Place your data
```
data/PlantVillage/
    Apple___Apple_scab/       ← folder per class
    Apple___Black_rot/
    Apple___Cedar_apple_rust/
    Apple___healthy/
    Corn___Cercospora_leaf_spot/
    ...
```

### Step 2 — Run training

**With TensorFlow (GPU recommended, best accuracy):**
```bash
pip install tensorflow
python training/train_plant_disease.py \
    --data_dir data/PlantVillage \
    --output models \
    --img_size 224 \
    --epochs 15
```

**Without TensorFlow (CPU-friendly, HOG + GradientBoosting):**
```bash
pip install scikit-image
python training/train_plant_disease.py \
    --data_dir data/PlantVillage \
    --output models
```

The script auto-detects TF availability and picks the best backend.
After training, `models/plant_disease_model.pkl` (or `.h5`) and `models/plant_meta.json` are saved.
The disease tab in Farmer Portal activates automatically.

---

## 🌐 API Keys Setup

### Weather (OpenWeatherMap)
1. Register at https://openweathermap.org/api (free tier: 1,000 calls/day)
2. Get your API key
3. Add to `.env`: `OPENWEATHER_API_KEY=your_key`

### SMS Alerts — Fast2SMS (India, recommended)
1. Register at https://www.fast2sms.com
2. Get API key from dashboard
3. Add to `.env`: `FAST2SMS_API_KEY=your_key`

### SMS Alerts — Twilio (international)
1. Register at https://console.twilio.com
2. Get Account SID, Auth Token, and a phone number
3. Add to `.env`:
   ```
   TWILIO_ACCOUNT_SID=ACxxx
   TWILIO_AUTH_TOKEN=xxx
   TWILIO_FROM_NUMBER=+1xxx
   ```

---

## 🤖 AI Features

### Model 1: Crop Recommendation
- **Input:** N, P, K, temperature, humidity, pH, rainfall
- **Output:** Best crop + confidence + top-3 alternatives
- **Algorithm:** GradientBoostingClassifier (200 estimators)
- **Training data:** `Crop_recommendation.csv` (2,200 samples, 22 crop classes)

### Model 2: Yield Prediction
- **Input:** Crop, Year, Season, State, Area, Rainfall, Fertilizer, Pesticide
- **Output:** Predicted yield (t/ha) + total production
- **Algorithm:** GradientBoostingRegressor
- **Training data:** `crop_yield.csv` (19,492 samples after outlier removal)

### Model 3: Leaf Disease Detection
- **Input:** Leaf image (JPG/PNG)
- **Output:** Disease class + confidence + treatment recommendations
- **Algorithm:** MobileNetV2 (TF) or HOG + GradientBoosting (sklearn)
- **Training data:** Your PlantVillage dataset

### Model 4: Risk Intelligence Engine
- **Input:** Weather data + soil moisture + irrigation + disease confidence + yield
- **Output:** Risk score (0–100) + Low/Medium/High + factor breakdown
- **Logic:** Weighted agronomic rules (temperature stress, drought, humidity, disease)

---

## 👥 User Portals

| Portal | Users | Key Features |
|--------|-------|--------------|
| 👨‍🌾 Farmer | Individual farmers | Soil input → recommendations, leaf upload, weather, Tamil/English voice, SMS alerts |
| 🏢 Cooperative | FPOs, Agri-businesses | CSV batch upload, bulk predictions, SHAP charts, export |
| 🏛️ Government | Agriculture officers | State heatmaps, yield trends, drought alerts, policy reports |

---

## 🔊 Tamil Voice Assistant

Powered by `gTTS` (Google Text-to-Speech):
```python
from services.voice_service import text_to_speech_gtts, get_tamil_response
text = get_tamil_response("risk_high", {"score": 75})
audio = text_to_speech_gtts(text, lang="ta")
```

Sample Tamil queries handled:
- "என் பயிருக்கு அபாயம் இருக்கா?" → Risk level response
- "மழை வருமா?" → Rainfall forecast
- "நீர் ஊற்ற வேண்டுமா?" → Irrigation advice

---

## 📦 Tech Stack

| Component | Library |
|-----------|---------|
| UI Framework | Streamlit |
| ML Models | scikit-learn (GradientBoosting) |
| Deep Learning | TensorFlow / Keras (optional) |
| Charts | Plotly |
| Weather API | OpenWeatherMap |
| SMS | Twilio / Fast2SMS |
| Voice | gTTS |
| Data | pandas, numpy |
| Model Persistence | joblib |

---

## 🚀 Deployment

### Local
```bash
streamlit run app.py --server.port 8501
```

### Streamlit Cloud
1. Push to GitHub
2. Connect at share.streamlit.io
3. Add secrets via Streamlit Cloud UI (same as `.env` keys)

### Docker
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
```

---

*Built with real data. No placeholders. No mock predictions.*
