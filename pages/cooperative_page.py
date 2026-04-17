"""
pages/cooperative_page.py
Cooperative / FPO / Corporate Portal — Batch predictions, SHAP, charts.
All analysis runs on real data via trained models.
"""
import streamlit as st
import pandas as pd
import numpy as np
import io
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from utils.model_loader import batch_crop_recommendation, batch_yield_prediction, get_crop_meta, get_yield_meta


def show():
    st.markdown("""
    <style>
    .corp-header {
      background: linear-gradient(135deg, #1a1a2e, #2d4a7a, #1a3c6e);
      border-radius: 16px; padding: 28px 32px; margin-bottom: 28px;
    }
    .corp-header h1 { font-family:'Playfair Display',serif; color:white; font-size:2rem; margin:0; }
    .corp-header p  { color:#bee3f8; margin:6px 0 0; }

    .kpi-card {
      background:white; border-radius:14px; padding:22px 20px;
      box-shadow:0 4px 20px rgba(0,0,0,0.08); text-align:center;
    }
    .kpi-val { font-family:'Playfair Display',serif; font-size:2.2rem;
               font-weight:700; color:#1a3c2e; }
    .kpi-lbl { font-size:0.82rem; color:#718096; text-transform:uppercase;
               letter-spacing:0.8px; margin-top:4px; }
    .kpi-delta { font-size:0.8rem; color:#52b788; font-weight:600; }

    .upload-zone {
      border: 2px dashed #52b788; border-radius: 14px;
      padding: 32px; text-align: center; background: #f0fff4;
      margin-bottom: 20px;
    }
    .section-title {
      font-family:'Playfair Display',serif; font-size:1.5rem;
      color:#1a3c2e; margin:28px 0 16px; font-weight:700;
    }
    </style>
    """, unsafe_allow_html=True)

    # Header
    col_back, _ = st.columns([1, 5])
    with col_back:
        if st.button("← Home"):
            st.session_state.role = None
            st.rerun()

    st.markdown("""
    <div class="corp-header">
      <span style="font-size:3rem">🏢</span>
      <h1>Cooperative / FPO Analytics Portal</h1>
      <p>Batch predictions · SHAP explainability · Real ML models · Export-ready reports</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Model KPI cards ────────────────────────────────────────────────────────
    st.markdown('<div class="section-title">📊 Model Performance Dashboard</div>', unsafe_allow_html=True)
    crop_meta  = get_crop_meta()
    yield_meta = get_yield_meta()

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.markdown(f'<div class="kpi-card"><div class="kpi-val">{crop_meta["accuracy"]*100:.1f}%</div><div class="kpi-lbl">Crop Model Accuracy</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="kpi-card"><div class="kpi-val">{yield_meta["r2"]}</div><div class="kpi-lbl">Yield Model R²</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="kpi-card"><div class="kpi-val">{crop_meta["n_samples"]:,}</div><div class="kpi-lbl">Crop Training Samples</div></div>', unsafe_allow_html=True)
    k4.markdown(f'<div class="kpi-card"><div class="kpi-val">{yield_meta["n_samples"]:,}</div><div class="kpi-lbl">Yield Training Records</div></div>', unsafe_allow_html=True)
    k5.markdown(f'<div class="kpi-card"><div class="kpi-val">{len(crop_meta["classes"])}</div><div class="kpi-lbl">Crop Classes</div></div>', unsafe_allow_html=True)

    st.markdown("---")

    # ── Tabs ───────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs([
        "🌱 Batch Crop Prediction",
        "📈 Batch Yield Prediction",
        "🔍 Feature Importance (SHAP-Style)",
        "📋 Dataset Explorer"
    ])

    # ── TAB 1: Batch crop ──────────────────────────────────────────────────────
    with tab1:
        st.markdown("### Upload Farmer Records for Batch Crop Recommendation")
        st.markdown("""
        **Required CSV columns:** `N, P, K, temperature, humidity, ph, rainfall`
        
        Download template below, fill in your farmer data, and upload.
        """)

        # Template download
        template_df = pd.DataFrame({
            "farmer_name": ["Farmer 1","Farmer 2","Farmer 3"],
            "village": ["Thanjavur","Madurai","Coimbatore"],
            "N":   [90, 40, 60],  "P":  [42, 68, 30],
            "K":   [43, 85, 20],  "temperature": [25, 28, 22],
            "humidity": [80, 70, 65], "ph": [6.5, 5.8, 7.2],
            "rainfall": [200, 100, 150],
        })
        csv_template = template_df.to_csv(index=False).encode()
        st.download_button("⬇️ Download Template CSV", csv_template,
                           "crop_recommendation_template.csv", "text/csv")

        uploaded = st.file_uploader("Upload your CSV/XLSX", type=["csv","xlsx"],
                                    key="crop_batch_upload")
        if uploaded:
            try:
                if uploaded.name.endswith(".xlsx"):
                    df = pd.read_excel(uploaded)
                else:
                    df = pd.read_csv(uploaded)
                st.markdown(f"**Loaded {len(df)} records. Columns:** {list(df.columns)}")

                if st.button("🔍 Run Batch Crop Prediction", type="primary"):
                    with st.spinner(f"Running predictions on {len(df)} records..."):
                        result_df = batch_crop_recommendation(df)

                    st.success(f"✅ Predictions complete for {len(result_df)} farmers!")

                    # KPIs
                    ka, kb, kc = st.columns(3)
                    top_crop = result_df["recommended_crop"].value_counts().index[0]
                    avg_conf = result_df["confidence_%"].mean()
                    high_conf = (result_df["confidence_%"] >= 90).sum()
                    ka.metric("Most Recommended Crop", top_crop.capitalize())
                    kb.metric("Avg Confidence", f"{avg_conf:.1f}%")
                    kc.metric("High-Confidence (≥90%)", f"{high_conf} farmers")

                    # Crop distribution chart
                    import plotly.express as px
                    crop_counts = result_df["recommended_crop"].value_counts().reset_index()
                    crop_counts.columns = ["Crop", "Count"]
                    fig = px.bar(crop_counts, x="Crop", y="Count", color="Count",
                                  color_continuous_scale=["#b7e4c7","#2d6a4f"],
                                  title="Crop Distribution Across Farmers")
                    fig.update_layout(showlegend=False, height=340,
                                      plot_bgcolor="rgba(0,0,0,0)",
                                      paper_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig, use_container_width=True)

                    # Confidence histogram
                    fig2 = px.histogram(result_df, x="confidence_%", nbins=20,
                                         color_discrete_sequence=["#52b788"],
                                         title="Prediction Confidence Distribution")
                    fig2.update_layout(height=280, plot_bgcolor="rgba(0,0,0,0)",
                                       paper_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig2, use_container_width=True)

                    st.dataframe(result_df, use_container_width=True)
                    st.download_button("⬇️ Download Results",
                                       result_df.to_csv(index=False).encode(),
                                       "batch_crop_predictions.csv", "text/csv")
            except Exception as e:
                st.error(f"Error processing file: {e}")

    # ── TAB 2: Batch yield ─────────────────────────────────────────────────────
    with tab2:
        st.markdown("### Upload Records for Batch Yield Prediction")
        st.markdown("""
        **Required columns:** `Crop, Crop_Year, Season, State, Area, Annual_Rainfall, Fertilizer, Pesticide`
        """)

        template_yield = pd.DataFrame({
            "Crop": ["Rice","Wheat","Maize"],
            "Crop_Year": [2024,2024,2024],
            "Season": ["Kharif","Rabi","Kharif"],
            "State": ["Tamil Nadu","Punjab","Karnataka"],
            "Area": [100, 250, 80],
            "Annual_Rainfall": [1200, 650, 900],
            "Fertilizer": [50000, 120000, 40000],
            "Pesticide": [1500, 3000, 1200],
        })
        st.download_button("⬇️ Download Yield Template", template_yield.to_csv(index=False).encode(),
                           "yield_template.csv", "text/csv")

        uploaded_y = st.file_uploader("Upload CSV/XLSX", type=["csv","xlsx"], key="yield_batch")
        if uploaded_y:
            try:
                df_y = pd.read_csv(uploaded_y) if uploaded_y.name.endswith(".csv") else pd.read_excel(uploaded_y)
                if st.button("🔍 Run Batch Yield Prediction", type="primary", key="run_yield"):
                    with st.spinner("Running yield predictions..."):
                        res_y = batch_yield_prediction(df_y)
                    st.success(f"✅ Yield predictions for {len(res_y)} records")

                    ya, yb, yc = st.columns(3)
                    ya.metric("Avg Yield (t/ha)", f"{res_y['predicted_yield_t_ha'].mean():.2f}")
                    yb.metric("Total Production (t)", f"{res_y['predicted_production'].sum():,.0f}")
                    yc.metric("Records", len(res_y))

                    import plotly.express as px
                    if "State" in res_y.columns:
                        state_yield = res_y.groupby("State")["predicted_yield_t_ha"].mean().reset_index()
                        fig = px.bar(state_yield.sort_values("predicted_yield_t_ha", ascending=False),
                                     x="State", y="predicted_yield_t_ha",
                                     color="predicted_yield_t_ha",
                                     color_continuous_scale=["#b7e4c7","#1a3c2e"],
                                     title="Average Predicted Yield by State")
                        fig.update_layout(height=350, plot_bgcolor="rgba(0,0,0,0)",
                                          paper_bgcolor="rgba(0,0,0,0)")
                        st.plotly_chart(fig, use_container_width=True)

                    st.dataframe(res_y[["Crop","State","Season","Area","predicted_yield_t_ha","predicted_production"]],
                                 use_container_width=True)
                    st.download_button("⬇️ Download Yield Results",
                                       res_y.to_csv(index=False).encode(),
                                       "batch_yield_predictions.csv", "text/csv")
            except Exception as e:
                st.error(f"Error: {e}")

    # ── TAB 3: Feature importance (SHAP-style) ─────────────────────────────────
    with tab3:
        st.markdown("### Model Explainability — Feature Contributions")
        st.info("Showing real feature importances from trained GradientBoosting models (SHAP-equivalent for tree ensembles).")

        import plotly.graph_objects as go

        exp_tab1, exp_tab2 = st.tabs(["Crop Recommendation Model", "Yield Prediction Model"])

        with exp_tab1:
            fi = crop_meta["feature_importances"]
            feats = list(fi.keys())
            imps  = list(fi.values())
            sorted_pairs = sorted(zip(feats, imps), key=lambda x: x[1])
            fig = go.Figure(go.Bar(
                x=[p[1] for p in sorted_pairs],
                y=[p[0] for p in sorted_pairs],
                orientation="h",
                marker=dict(color=[p[1] for p in sorted_pairs],
                            colorscale=[[0,"#b7e4c7"],[1,"#1a3c2e"]]),
            ))
            fig.update_layout(title="Crop Model — Feature Importance", height=350,
                               xaxis_title="Importance", yaxis_title="Feature",
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
            st.markdown(f"""
            **Key Insights:**
            - **{feats[imps.index(max(imps))]}** is the most influential feature ({max(imps):.3f})
            - Rainfall and humidity together account for {sum([fi.get('rainfall',0), fi.get('humidity',0)]):.2%} of decisions
            - Model accuracy: **{crop_meta['accuracy']*100:.1f}%** on held-out test data
            """)

        with exp_tab2:
            fi_y = yield_meta["feature_importances"]
            feats_y = list(fi_y.keys())
            imps_y  = list(fi_y.values())
            sorted_y = sorted(zip(feats_y, imps_y), key=lambda x: x[1])
            fig2 = go.Figure(go.Bar(
                x=[p[1] for p in sorted_y],
                y=[p[0] for p in sorted_y],
                orientation="h",
                marker=dict(color=[p[1] for p in sorted_y],
                            colorscale=[[0,"#bee3f8"],[1,"#1a3c6e"]]),
            ))
            fig2.update_layout(title="Yield Model — Feature Importance", height=350,
                                xaxis_title="Importance",
                                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, use_container_width=True)
            top_yield_feat = feats_y[imps_y.index(max(imps_y))]
            st.markdown(f"""
            **Key Insights:**
            - **{top_yield_feat}** dominates yield prediction ({max(imps_y):.3f})
            - Model R²: **{yield_meta['r2']}** · RMSE: **{yield_meta['rmse']}** t/ha
            """)

    # ── TAB 4: Dataset explorer ────────────────────────────────────────────────
    with tab4:
        st.markdown("### Explore Training Datasets")
        ds = st.radio("Select dataset", ["Crop Recommendation", "Yield India"])

        if ds == "Crop Recommendation":
            df_raw = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                              "data/Crop_recommendation.csv"))
            st.markdown(f"**{len(df_raw)} records · {len(df_raw.columns)} columns**")
            col_a, col_b = st.columns(2)
            with col_a:
                st.dataframe(df_raw.head(50), use_container_width=True)
            with col_b:
                import plotly.express as px
                fig = px.histogram(df_raw, x="label", color="label",
                                    color_discrete_sequence=px.colors.sequential.Greens_r,
                                    title="Crop Distribution (Training Data)")
                fig.update_layout(showlegend=False, height=350,
                                   plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df_raw.describe().round(3), use_container_width=True)
        else:
            df_raw2 = pd.read_csv(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                               "data/crop_yield.csv"))
            st.markdown(f"**{len(df_raw2)} records · {len(df_raw2.columns)} columns**")
            import plotly.express as px
            top_crops = df_raw2.groupby("Crop")["Yield"].mean().nlargest(20).reset_index()
            fig = px.bar(top_crops, x="Crop", y="Yield", color="Yield",
                          color_continuous_scale=["#b7e4c7","#1a3c2e"],
                          title="Top 20 Crops by Average Yield (India)")
            fig.update_layout(height=380, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(df_raw2.head(100), use_container_width=True)

    if st.button("← Back to Home", key="back_corp"):
        st.session_state.role = None
        st.rerun()
