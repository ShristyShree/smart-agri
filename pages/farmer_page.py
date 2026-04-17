"""
pages/farmer_page.py
Farmer Portal — Simple, mobile-friendly, Tamil/English toggle.
All predictions from real trained models.
"""
import streamlit as st
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from utils.model_loader import predict_crop, predict_yield, compute_risk
from utils.plant_predictor import predict_disease, is_model_available
from services.weather_service import get_weather_and_forecast
from services.voice_service import text_to_speech_gtts, get_tamil_response, get_english_response, audio_to_base64_html
from services.sms_service import send_alert
from PIL import Image

# ── Translations ───────────────────────────────────────────────────────────────
T = {
    "title":        {"en": "🌾 Farmer Portal", "ta": "🌾 விவசாயி நுழைவாயில்"},
    "soil_header":  {"en": "🧪 Soil & Field Details", "ta": "🧪 மண் மற்றும் வயல் விவரங்கள்"},
    "weather_hdr":  {"en": "🌤 Live Weather", "ta": "🌤 நேரடி வானிலை"},
    "disease_hdr":  {"en": "🍃 Leaf Disease Check", "ta": "🍃 இலை நோய் சரிபார்ப்பு"},
    "results_hdr":  {"en": "📊 AI Recommendations", "ta": "📊 AI பரிந்துரைகள்"},
    "risk_hdr":     {"en": "⚠️ Risk Assessment", "ta": "⚠️ ஆபத்து மதிப்பீடு"},
    "sms_hdr":      {"en": "📱 SMS Alerts", "ta": "📱 SMS எச்சரிக்கைகள்"},
    "analyze_btn":  {"en": "🔍 Analyze My Field", "ta": "🔍 என் வயலை பகுப்பாய்வு செய்"},
    "n_label":      {"en": "Nitrogen (N) kg/ha", "ta": "நைட்ரஜன் (N) கிலோ/ஹெக்டேர்"},
    "p_label":      {"en": "Phosphorus (P) kg/ha", "ta": "பாஸ்பரஸ் (P) கிலோ/ஹெக்டேர்"},
    "k_label":      {"en": "Potassium (K) kg/ha", "ta": "பொட்டாசியம் (K) கிலோ/ஹெக்டேர்"},
    "temp_label":   {"en": "Temperature (°C)", "ta": "வெப்பநிலை (°C)"},
    "hum_label":    {"en": "Humidity (%)", "ta": "ஈரப்பதம் (%)"},
    "ph_label":     {"en": "Soil pH", "ta": "மண் pH"},
    "rain_label":   {"en": "Rainfall (mm)", "ta": "மழை (mm)"},
    "city_label":   {"en": "Your Village / City", "ta": "உங்கள் கிராமம் / நகரம்"},
    "moisture_lbl": {"en": "Soil Moisture (%)", "ta": "மண் ஈரம் (%)"},
    "irrig_lbl":    {"en": "Do you have irrigation?", "ta": "நீர்ப்பாசனம் உள்ளதா?"},
    "area_lbl":     {"en": "Land Area (hectares)", "ta": "நில பரப்பு (ஹெக்டேர்)"},
    "crop_lbl":     {"en": "Current / Planned Crop", "ta": "தற்போதைய / திட்டமிட்ட பயிர்"},
    "upload_lbl":   {"en": "Upload Leaf Photo", "ta": "இலை புகைப்படம் பதிவேற்றவும்"},
    "phone_lbl":    {"en": "Mobile Number (for SMS)", "ta": "மொபைல் எண் (SMS-க்கு)"},
    "send_sms":     {"en": "Send SMS Alert", "ta": "SMS எச்சரிக்கை அனுப்பு"},
    "speak_btn":    {"en": "🔊 Speak Results (Tamil)", "ta": "🔊 முடிவுகளை கேளுங்கள்"},
    "back_btn":     {"en": "← Back to Home", "ta": "← முகப்புக்கு திரும்பு"},
}

def t(key, lang):
    return T.get(key, {}).get(lang, T.get(key, {}).get("en", key))


def show():
    # ── CSS additions for farmer page ─────────────────────────────────────────
    st.markdown("""
    <style>
    .farmer-header {
      background: linear-gradient(135deg, #1a3c2e, #2d6a4f);
      border-radius: 16px; padding: 28px 32px; margin-bottom: 28px;
      display: flex; align-items: center; gap: 20px;
    }
    .farmer-header-text h1 {
      font-family: 'Playfair Display', serif;
      color: white; font-size: 2rem; margin: 0;
    }
    .farmer-header-text p { color: #b7e4c7; margin: 6px 0 0; font-size: 0.95rem; }

    .result-card {
      background: white; border-radius: 16px; padding: 24px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.08); margin-bottom: 16px;
      border-left: 5px solid #52b788;
    }
    .result-card.danger { border-left-color: #e53e3e; }
    .result-card.warning { border-left-color: #d4a017; }

    .crop-badge {
      display: inline-block;
      background: linear-gradient(135deg, #2d6a4f, #52b788);
      color: white; font-size: 1.1rem; font-weight: 700;
      padding: 10px 24px; border-radius: 30px; margin-bottom: 8px;
      text-transform: capitalize;
    }
    .confidence-bar { height: 8px; border-radius: 4px; margin-top: 8px;
                      background: #e2e8f0; overflow: hidden; }
    .confidence-fill { height: 100%; border-radius: 4px;
                       background: linear-gradient(90deg, #52b788, #2d6a4f); }
    .risk-badge-low    { background: #c6f6d5; color: #276749; }
    .risk-badge-medium { background: #fefcbf; color: #7b6a00; }
    .risk-badge-high   { background: #fed7d7; color: #9b2335; }
    .risk-badge {
      display: inline-block; padding: 8px 20px; border-radius: 20px;
      font-weight: 700; font-size: 1rem;
    }
    .weather-strip {
      background: linear-gradient(135deg, #ebf8ff, #bee3f8);
      border-radius: 14px; padding: 20px 24px; margin-bottom: 20px;
    }
    .weath-val { font-size: 2rem; font-weight: 700; color: #1a3c2e; }
    .weath-lbl { font-size: 0.8rem; color: #4a5568; }
    </style>
    """, unsafe_allow_html=True)

    # ── Language toggle ───────────────────────────────────────────────────────
    col_back, col_lang = st.columns([6,1])
    with col_back:
        if st.button(t("back_btn", "en")):
            st.session_state.role = None
            st.rerun()
    with col_lang:
        lang = st.selectbox("", ["English", "தமிழ்"], label_visibility="collapsed",
                            key="farmer_lang")
        lang = "ta" if lang == "தமிழ்" else "en"

    st.markdown(f"""
    <div class="farmer-header">
      <span style="font-size:3.5rem">👨‍🌾</span>
      <div class="farmer-header-text">
        <h1>{t("title", lang)}</h1>
        <p>{"உங்கள் வயலுக்கான AI-அடிப்படையிலான பரிந்துரைகள்" if lang=="ta" else "AI-powered recommendations for your field — all from real models"}</p>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Input form ────────────────────────────────────────────────────────────
    st.markdown(f"### {t('soil_header', lang)}")
    c1, c2, c3 = st.columns(3)
    with c1:
        N    = st.number_input(t("n_label", lang),    0, 300, 90, help="Dataset range: 0-140")
        P    = st.number_input(t("p_label", lang),    0, 200, 42, help="Dataset range: 5-145")
        K    = st.number_input(t("k_label", lang),    0, 300, 43, help="Dataset range: 5-205")
    with c2:
        temp = st.number_input(t("temp_label", lang), 0.0, 60.0, 25.0, 0.1)
        hum  = st.number_input(t("hum_label", lang),  0.0, 100.0, 70.0, 0.1)
        ph   = st.number_input(t("ph_label", lang),   0.0, 14.0, 6.5, 0.1)
    with c3:
        rain     = st.number_input(t("rain_label", lang),   0.0, 500.0, 100.0, 1.0)
        moisture = st.slider(t("moisture_lbl", lang), 0, 100, 60)
        area     = st.number_input(t("area_lbl", lang), 0.1, 1000.0, 2.0, 0.1)

    c4, c5 = st.columns(2)
    with c4:
        city      = st.text_input(t("city_label", lang), "Chennai")
        irrigation = st.selectbox(t("irrig_lbl", lang), ["Yes", "No"]) == "Yes"
    with c5:
        yield_meta = __import__("utils.model_loader", fromlist=["get_yield_meta"]).get_yield_meta()
        crop_choice = st.selectbox(t("crop_lbl", lang), ["(Auto-detect)"] + yield_meta["crops"])
        season = st.selectbox("Season / பருவம்", yield_meta["seasons"])
        state  = st.selectbox("State / மாநிலம்",  yield_meta["states"])

    # ── Leaf upload ────────────────────────────────────────────────────────────
    st.markdown(f"### {t('disease_hdr', lang)}")
    uploaded_leaf = st.file_uploader(
        t("upload_lbl", lang),
        type=["jpg","jpeg","png"],
        key="leaf_upload",
        help="Upload a clear photo of a leaf to check for diseases"
    )
    if not is_model_available():
        st.info("🌿 **Leaf Disease Model:** Train it first with your PlantVillage data:\n```\npython training/train_plant_disease.py --data_dir data/PlantVillage\n```")

    # ── Analyze button ─────────────────────────────────────────────────────────
    if st.button(t("analyze_btn", lang), type="primary", use_container_width=True):
        st.markdown(f"---\n## {t('results_hdr', lang)}")

        # 1. Crop Recommendation
        with st.spinner("Running crop model..."):
            crop_result = predict_crop(N, P, K, temp, hum, ph, rain)
        st.markdown(f"### 🌱 {'பரிந்துரைக்கப்பட்ட பயிர்' if lang=='ta' else 'Recommended Crop'}")
        r1, r2 = st.columns([2, 1])
        with r1:
            st.markdown(f"""
            <div class="result-card">
              <div class="crop-badge">{crop_result['crop'].capitalize()}</div>
              <div style="margin-top:12px">
                <b>{"நம்பகத்தன்மை" if lang=="ta" else "Confidence"}:</b> {crop_result['confidence']}%
                <div class="confidence-bar">
                  <div class="confidence-fill" style="width:{crop_result['confidence']}%"></div>
                </div>
              </div>
              <div style="margin-top:16px; font-size:0.9rem; color:#4a5568">
                <b>{"மாற்று பயிர்கள்" if lang=="ta" else "Alternatives"}:</b><br>
                {"  |  ".join(f"{c.capitalize()} ({p}%)" for c,p in crop_result['top3'][1:])}
              </div>
            </div>
            """, unsafe_allow_html=True)
        with r2:
            st.markdown("**Feature Importances:**")
            for feat, imp in sorted(crop_result["feature_importances"].items(),
                                    key=lambda x: -x[1]):
                st.progress(imp, text=f"{feat}: {imp:.3f}")

        # 2. Yield Prediction
        with st.spinner("Running yield model..."):
            selected_crop = crop_result["crop"] if crop_choice == "(Auto-detect)" else crop_choice
            try:
                yield_result = predict_yield(
                    selected_crop, 2024, season, state,
                    area, rain, N*5, P*3  # fertilizer/pesticide proxy from nutrients
                )
                st.markdown(f"### 📈 {'எதிர்பார்க்கப்படும் மகசூல்' if lang=='ta' else 'Yield Forecast'}")
                y1, y2, y3 = st.columns(3)
                y1.metric("Yield / ha", f"{yield_result['yield_per_ha']} t/ha")
                y2.metric("Total Production", f"{yield_result['total_production']} tonnes")
                y3.metric("Model R²", f"{yield_result['r2']}")
            except Exception as e:
                st.warning(f"Yield prediction: {e}")

        # 3. Weather
        st.markdown(f"### {t('weather_hdr', lang)}")
        with st.spinner("Fetching weather..."):
            weather = get_weather_and_forecast(city=city)
        if weather.get("available"):
            wc1, wc2, wc3, wc4 = st.columns(4)
            wc1.metric("🌡 Temperature", f"{weather['temp']}°C", f"Feels {weather['feels_like']}°C")
            wc2.metric("💧 Humidity", f"{weather['humidity']}%")
            wc3.metric("💨 Wind", f"{weather['wind_kmh']} km/h")
            wc4.metric("🌧 7-Day Rain", f"{weather.get('rain_7d_mm', 0)} mm")

            if weather.get("forecast"):
                import plotly.graph_objects as go
                days   = [f["day"] for f in weather["forecast"]]
                rains  = [f["rain_mm"] for f in weather["forecast"]]
                temps  = [f["temp_max"] for f in weather["forecast"]]
                fig = go.Figure()
                fig.add_bar(x=days, y=rains, name="Rain (mm)", marker_color="#52b788", yaxis="y")
                fig.add_scatter(x=days, y=temps, name="Max Temp (°C)",
                                line=dict(color="#d4a017", width=2.5), yaxis="y2")
                fig.update_layout(
                    title="7-Day Weather Forecast",
                    yaxis=dict(title="Rainfall (mm)"),
                    yaxis2=dict(title="Temperature (°C)", overlaying="y", side="right"),
                    height=260, margin=dict(t=40, b=20),
                    legend=dict(orientation="h"),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)"
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info(f"Weather unavailable: {weather.get('error', 'Add OPENWEATHER_API_KEY to .env')}")
            weather = {"temp": temp, "humidity": hum, "rain_7d_mm": rain, "wind_kmh": 10}

        # 4. Disease Detection
        if uploaded_leaf:
            st.markdown(f"### {t('disease_hdr', lang)}")
            img = Image.open(uploaded_leaf)
            dc1, dc2 = st.columns([1, 2])
            dc1.image(img, caption="Uploaded leaf", use_container_width=True)
            with dc2:
                with st.spinner("Analyzing leaf..."):
                    disease_result = predict_disease(img)
                if disease_result.get("available"):
                    status_color = "#c6f6d5" if disease_result["is_healthy"] else "#fed7d7"
                    status_icon  = "✅" if disease_result["is_healthy"] else "⚠️"
                    st.markdown(f"""
                    <div style="background:{status_color}; border-radius:12px; padding:16px 20px">
                      <b style="font-size:1.1rem">{status_icon} {disease_result['plant']} — {disease_result['condition'] or 'Healthy'}</b><br>
                      <span style="font-size:0.9rem">Confidence: {disease_result['confidence']}%</span>
                    </div>
                    """, unsafe_allow_html=True)
                    remedies = disease_result.get("remedies", {})
                    if not disease_result["is_healthy"]:
                        st.markdown(f"**Action:** {remedies.get('action','')}")
                        st.markdown(f"**Severity:** {remedies.get('severity','')}")
                        if remedies.get("organic_option"):
                            st.markdown(f"**Organic:** {remedies['organic_option']}")
                else:
                    st.info(disease_result.get("message", "Model not available"))
                    disease_result = None
        else:
            disease_result = None

        # 5. Risk Assessment
        st.markdown(f"### {t('risk_hdr', lang)}")
        disease_conf = disease_result["confidence"] if disease_result and disease_result.get("available") and not disease_result.get("is_healthy") else 0
        yield_val    = yield_result["yield_per_ha"] if "yield_result" in dir() else None
        risk = compute_risk(
            weather_data={"temp": weather.get("temp", temp),
                          "humidity": weather.get("humidity", hum),
                          "rain_7d_mm": weather.get("rain_7d_mm", rain),
                          "wind_kmh": weather.get("wind_kmh", 10)},
            soil_moisture=moisture,
            has_irrigation=irrigation,
            disease_confidence=disease_conf,
            yield_per_ha=yield_val,
            crop=crop_result["crop"],
        )
        badge_cls = f"risk-badge-{risk['level'].lower()}"
        st.markdown(f"""
        <div class="result-card {'danger' if risk['level']=='High' else 'warning' if risk['level']=='Medium' else ''}">
          <span class="risk-badge {badge_cls}">{risk['level']} Risk — {risk['score']}/100</span>
          <div style="margin-top:14px">
        """, unsafe_allow_html=True)
        if risk["factors"]:
            for factor, desc in risk["factors"].items():
                st.markdown(f"- **{factor.replace('_',' ').title()}:** {desc}")
        else:
            st.markdown("- No significant risk factors detected.")
        st.markdown("</div></div>", unsafe_allow_html=True)

        # Fertilizer advice
        st.markdown(f"### 🌿 {'உர வழிகாட்டுதல்' if lang=='ta' else 'Fertilizer Guidance'}")
        fert_advice = {
            "N": ("low" if N < 40 else "high" if N > 100 else "ok",
                  "Increase nitrogen (Urea/DAP)" if N < 40 else "Reduce nitrogen — risk of burn" if N > 100 else "Nitrogen is optimal"),
            "P": ("low" if P < 20 else "high" if P > 100 else "ok",
                  "Add superphosphate" if P < 20 else "Phosphorus adequate" if P <= 100 else "High phosphorus"),
            "K": ("low" if K < 20 else "ok",
                  "Add MOP (potash)" if K < 20 else "Potassium is adequate"),
        }
        for nutrient, (status, advice) in fert_advice.items():
            icon = "🔴" if status == "low" else "🟡" if status == "high" else "🟢"
            st.markdown(f"{icon} **{nutrient}:** {advice}")
         
        # 6. Voice response
        st.markdown(f"---\n### 🔊 {'குரல் உதவியாளர்' if lang=='ta' else 'Voice Assistant'}")
        if st.button(t("speak_btn", lang)):
            query_type = f"risk_{risk['level'].lower()}"
            data = {**risk, "crop": crop_result["crop"], "confidence": crop_result["confidence"],
                    "rain_7d_mm": weather.get("rain_7d_mm", rain), "soil_moisture": moisture,
                    "yield_per_ha": yield_val or 0}
            if lang == "ta":
                text = get_tamil_response(query_type, data)
                audio_bytes = text_to_speech_gtts(text, lang="ta")
            else:
                text = get_english_response(query_type, data)
                audio_bytes = text_to_speech_gtts(text, lang="en")

            st.markdown(f"*{text}*")
            if audio_bytes:
                st.markdown(audio_to_base64_html(audio_bytes), unsafe_allow_html=True)
            else:
                st.info("Install gTTS for audio: pip install gTTS")

        # 7. SMS alerts
        st.markdown(f"### {t('sms_hdr', lang)}")
        phone = st.text_input(t("phone_lbl", lang), placeholder="+919876543210")
        alert_type = st.selectbox("Alert Type", ["rain_warning", "disease_risk",
                                                  "irrigation_reminder", "yield_warning"])
        if st.button(t("send_sms", lang)) and phone:
            result = send_alert(phone, alert_type,
                                f"Risk: {risk['level']}, Crop: {crop_result['crop']}",
                                lang=lang)
            if result.get("success"):
                st.success("✅ SMS sent successfully!")
            else:
                st.warning(f"SMS not sent: {result.get('error')}. Configure SMS API in .env")

    # Back button bottom
    st.markdown("---")
    if st.button(t("back_btn", lang), key="back_bottom"):
        st.session_state.role = None
        st.rerun()
