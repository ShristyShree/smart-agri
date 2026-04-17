"""
pages/government_page.py
Government / Agriculture Officer Portal.
State-level dashboards built from real crop_yield.csv data + trained models.
"""
import streamlit as st
import pandas as pd
import numpy as np
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from utils.model_loader import get_yield_meta, predict_yield

DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data/crop_yield.csv")

@st.cache_data
def load_yield_data():
    df = pd.read_csv(DATA_PATH)
    df["State"]  = df["State"].str.strip()
    df["Season"] = df["Season"].str.strip()
    df["Crop"]   = df["Crop"].str.strip()
    # Remove outliers
    q99 = df["Yield"].quantile(0.99)
    return df[df["Yield"] <= q99].copy()

def show():
    st.markdown("""
    <style>
    .govt-header {
      background: linear-gradient(135deg, #1a3c2e 0%, #2d4a3e 60%, #1a5c3e 100%);
      border-radius: 16px; padding: 28px 32px; margin-bottom: 28px;
    }
    .govt-header h1 { font-family:'Playfair Display',serif; color:white; font-size:2rem; margin:0; }
    .govt-header p  { color:#b7e4c7; margin:6px 0 0; }

    .alert-card {
      border-radius: 12px; padding: 16px 20px; margin-bottom: 10px;
    }
    .alert-drought  { background:#fff5f5; border-left:4px solid #fc8181; }
    .alert-pest     { background:#fffbeb; border-left:4px solid #f6ad55; }
    .alert-good     { background:#f0fff4; border-left:4px solid #68d391; }

    .state-card {
      background:white; border-radius:14px; padding:18px; margin-bottom:10px;
      box-shadow:0 2px 12px rgba(0,0,0,0.07);
    }
    </style>
    """, unsafe_allow_html=True)

    col_back, _ = st.columns([1, 5])
    with col_back:
        if st.button("← Home"):
            st.session_state.role = None
            st.rerun()

    st.markdown("""
    <div class="govt-header">
      <span style="font-size:3rem">🏛️</span>
      <h1>Government Agriculture Intelligence Dashboard</h1>
      <p>State-level analytics · Real yield data · Drought & risk alerts · Policy insights</p>
    </div>
    """, unsafe_allow_html=True)

    df = load_yield_data()
    meta = get_yield_meta()

    # ── Filters ────────────────────────────────────────────────────────────────
    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        selected_states = st.multiselect("Filter States", sorted(df["State"].unique()),
                                          default=sorted(df["State"].unique())[:8])
    with fc2:
        selected_seasons = st.multiselect("Filter Seasons", sorted(df["Season"].unique()),
                                           default=sorted(df["Season"].unique()))
    with fc3:
        year_range = st.slider("Year Range", int(df["Crop_Year"].min()),
                                int(df["Crop_Year"].max()),
                                (int(df["Crop_Year"].min()), int(df["Crop_Year"].max())))

    filtered = df.copy()
    if selected_states:
        filtered = filtered[filtered["State"].isin(selected_states)]
    if selected_seasons:
        filtered = filtered[filtered["Season"].isin(selected_seasons)]
    filtered = filtered[(filtered["Crop_Year"] >= year_range[0]) &
                         (filtered["Crop_Year"] <= year_range[1])]

    # ── KPI row ────────────────────────────────────────────────────────────────
    st.markdown("### 📊 National Overview")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("States Covered", filtered["State"].nunique())
    k2.metric("Crop Varieties", filtered["Crop"].nunique())
    k3.metric("Avg Yield (t/ha)", f"{filtered['Yield'].mean():.2f}")
    k4.metric("Total Records", f"{len(filtered):,}")
    k5.metric("Year Span", f"{filtered['Crop_Year'].min()}–{filtered['Crop_Year'].max()}")

    st.markdown("---")

    # ── Tabs ───────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🗺️ State Risk Heatmap",
        "📈 Yield Trends",
        "⚠️ Alerts & Forecasts",
        "🌾 Crop Intelligence",
        "📋 Export Reports"
    ])

    import plotly.express as px
    import plotly.graph_objects as go

    # ── TAB 1: Heatmap ────────────────────────────────────────────────────────
    with tab1:
        st.markdown("### State-Level Yield Performance Heatmap")
        state_stats = filtered.groupby("State").agg(
            avg_yield=("Yield","mean"),
            total_records=("Yield","count"),
            max_yield=("Yield","max"),
        ).reset_index().sort_values("avg_yield", ascending=False)

        # Choropleth using plotly (India states)
        fig_heat = px.bar(
            state_stats, x="State", y="avg_yield", color="avg_yield",
            color_continuous_scale=["#fed7d7","#fefcbf","#c6f6d5","#2d6a4f"],
            title="Average Yield by State (t/ha) — Real Data",
            labels={"avg_yield": "Avg Yield (t/ha)"}
        )
        fig_heat.update_layout(height=420, xaxis_tickangle=-45,
                                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_heat, use_container_width=True)

        # Risk classification
        state_stats["risk_level"] = state_stats["avg_yield"].apply(
            lambda y: "High Risk" if y < 0.8 else "Medium Risk" if y < 2.0 else "Low Risk"
        )
        rc1, rc2 = st.columns(2)
        with rc1:
            risk_counts = state_stats["risk_level"].value_counts()
            fig_pie = px.pie(values=risk_counts.values, names=risk_counts.index,
                              color_discrete_map={"High Risk":"#fc8181","Medium Risk":"#f6ad55","Low Risk":"#68d391"},
                              title="State Risk Distribution")
            st.plotly_chart(fig_pie, use_container_width=True)
        with rc2:
            st.dataframe(state_stats[["State","avg_yield","risk_level","total_records"]].rename(
                columns={"avg_yield":"Avg Yield","risk_level":"Risk","total_records":"Records"}
            ), use_container_width=True)

    # ── TAB 2: Trends ─────────────────────────────────────────────────────────
    with tab2:
        st.markdown("### Yield Trends Over Years")
        yearly = filtered.groupby("Crop_Year")["Yield"].mean().reset_index()

        fig_trend = go.Figure()
        fig_trend.add_scatter(x=yearly["Crop_Year"], y=yearly["Yield"],
                               mode="lines+markers",
                               line=dict(color="#2d6a4f", width=2.5),
                               marker=dict(size=6, color="#52b788"),
                               name="Avg Yield")
        # Trend line
        z = np.polyfit(yearly["Crop_Year"], yearly["Yield"], 1)
        p = np.poly1d(z)
        fig_trend.add_scatter(x=yearly["Crop_Year"], y=p(yearly["Crop_Year"]),
                               mode="lines", line=dict(color="#d4a017", dash="dash", width=1.5),
                               name="Trend")
        fig_trend.update_layout(title="National Average Yield Trend", height=360,
                                  xaxis_title="Year", yaxis_title="Yield (t/ha)",
                                  plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_trend, use_container_width=True)

        # By season
        season_trend = filtered.groupby(["Crop_Year","Season"])["Yield"].mean().reset_index()
        fig_seas = px.line(season_trend, x="Crop_Year", y="Yield", color="Season",
                            title="Yield Trend by Season",
                            color_discrete_sequence=px.colors.qualitative.Set2)
        fig_seas.update_layout(height=360, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_seas, use_container_width=True)

        # State trends
        if selected_states:
            state_trend = filtered.groupby(["Crop_Year","State"])["Yield"].mean().reset_index()
            fig_st = px.line(state_trend, x="Crop_Year", y="Yield", color="State",
                              title="State Yield Trends",
                              color_discrete_sequence=px.colors.qualitative.Prism)
            fig_st.update_layout(height=380, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig_st, use_container_width=True)

    # ── TAB 3: Alerts ─────────────────────────────────────────────────────────
    with tab3:
        st.markdown("### ⚠️ Risk Alerts & AI Forecasts")

        # Identify low-yield states (drought/stress proxy)
        state_stats = filtered.groupby("State")["Yield"].mean()
        national_avg = state_stats.mean()
        drought_states  = state_stats[state_stats < national_avg * 0.5].index.tolist()
        good_states     = state_stats[state_stats > national_avg * 1.5].index.tolist()
        moderate_states = [s for s in state_stats.index
                           if s not in drought_states and s not in good_states]

        if drought_states:
            st.markdown("#### 🔴 Drought / Low Yield Risk States")
            for s in drought_states[:8]:
                st.markdown(f"""
                <div class="alert-card alert-drought">
                  <b>⚠️ {s}</b> — Avg yield: {state_stats[s]:.2f} t/ha
                  ({((state_stats[s]-national_avg)/national_avg*100):.1f}% below national avg)
                  <br><small>Recommended action: Assess soil moisture, check irrigation coverage,
                  evaluate drought-resistant varieties.</small>
                </div>
                """, unsafe_allow_html=True)

        if good_states:
            st.markdown("#### 🟢 High Performance States")
            for s in good_states[:5]:
                st.markdown(f"""
                <div class="alert-card alert-good">
                  <b>✅ {s}</b> — Avg yield: {state_stats[s]:.2f} t/ha
                  (+{((state_stats[s]-national_avg)/national_avg*100):.1f}% above avg)
                  <br><small>Best practice region — evaluate for model farm program.</small>
                </div>
                """, unsafe_allow_html=True)

        # AI Yield Forecast with model
        st.markdown("---\n#### 🤖 AI Yield Forecast for Next Season")
        fc1, fc2, fc3 = st.columns(3)
        with fc1: f_state  = st.selectbox("State", sorted(df["State"].unique()), key="f_state")
        with fc2: f_crop   = st.selectbox("Crop", sorted(df["Crop"].unique()), key="f_crop")
        with fc3: f_season = st.selectbox("Season", sorted(df["Season"].unique()), key="f_season")
        f_area = st.number_input("Area (ha)", 100, 100000, 1000)
        f_rain = st.number_input("Expected Rainfall (mm)", 100, 3000, 1000)

        if st.button("🔍 Generate AI Forecast", type="primary"):
            with st.spinner("Running yield model..."):
                forecast = predict_yield(f_crop, 2025, f_season, f_state,
                                          f_area, f_rain, 50000, 1500)
            fa, fb, fc_ = st.columns(3)
            fa.metric("Predicted Yield (t/ha)", f"{forecast['yield_per_ha']:.3f}")
            fb.metric("Total Production (t)", f"{forecast['total_production']:,.1f}")
            fc_.metric("Model R²", forecast["r2"])

            # Historical comparison
            hist = filtered[(filtered["State"]==f_state) &
                             (filtered["Crop"]==f_crop) &
                             (filtered["Season"]==f_season)]
            if len(hist) > 0:
                hist_avg = hist["Yield"].mean()
                diff = ((forecast["yield_per_ha"] - hist_avg) / hist_avg * 100) if hist_avg > 0 else 0
                st.info(f"Historical avg for {f_crop} in {f_state}: **{hist_avg:.3f} t/ha** | "
                         f"Forecast change: **{diff:+.1f}%**")

    # ── TAB 4: Crop intelligence ───────────────────────────────────────────────
    with tab4:
        st.markdown("### 🌾 National Crop Intelligence")

        top_n = st.slider("Show top N crops", 5, 30, 15)
        crop_intel = filtered.groupby("Crop").agg(
            avg_yield=("Yield","mean"),
            total_area=("Area","sum"),
            states=("State","nunique"),
            records=("Yield","count"),
        ).reset_index().nlargest(top_n, "avg_yield")

        fig_crop = px.scatter(crop_intel, x="total_area", y="avg_yield",
                               size="records", color="avg_yield", text="Crop",
                               color_continuous_scale=["#b7e4c7","#1a3c2e"],
                               title=f"Top {top_n} Crops: Yield vs. Cultivation Area",
                               labels={"total_area":"Total Area (ha)","avg_yield":"Avg Yield (t/ha)"})
        fig_crop.update_traces(textposition="top center")
        fig_crop.update_layout(height=500, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_crop, use_container_width=True)

        # Season-wise crop performance
        season_crop = filtered.groupby(["Season","Crop"])["Yield"].mean().reset_index()
        fig_sc = px.box(filtered[filtered["Crop"].isin(crop_intel["Crop"].tolist())],
                         x="Crop", y="Yield", color="Season",
                         title="Yield Distribution by Crop and Season",
                         color_discrete_sequence=px.colors.qualitative.Set3)
        fig_sc.update_layout(height=420, xaxis_tickangle=-45,
                               plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_sc, use_container_width=True)

    # ── TAB 5: Export ─────────────────────────────────────────────────────────
    with tab5:
        st.markdown("### 📋 Export Analytics Reports")

        # Summary report
        report = filtered.groupby(["State","Season","Crop"]).agg(
            avg_yield=("Yield","mean"),
            total_area=("Area","sum"),
            records=("Yield","count"),
            max_yield=("Yield","max"),
            min_yield=("Yield","min"),
        ).reset_index()
        report["risk_level"] = report["avg_yield"].apply(
            lambda y: "High" if y < 0.8 else "Medium" if y < 2.0 else "Low"
        )
        report = report.round(3)

        st.markdown(f"**{len(report):,} aggregated records ready for export**")
        st.dataframe(report.head(100), use_container_width=True)

        col_e1, col_e2 = st.columns(2)
        with col_e1:
            st.download_button(
                "⬇️ Download Full Report (CSV)",
                report.to_csv(index=False).encode(),
                "govt_agri_report.csv", "text/csv",
                use_container_width=True
            )
        with col_e2:
            st.download_button(
                "⬇️ Download Raw Filtered Data",
                filtered.to_csv(index=False).encode(),
                "filtered_yield_data.csv", "text/csv",
                use_container_width=True
            )

        # Model metrics export
        metrics_df = pd.DataFrame([
            {"Model": "Crop Recommendation", "Type": "Classification",
             "Accuracy": get_yield_meta()["r2"], "RMSE": "N/A", "Samples": 2200},
            {"Model": "Yield Prediction", "Type": "Regression",
             "Accuracy": get_yield_meta()["r2"], "RMSE": get_yield_meta()["rmse"],
             "Samples": get_yield_meta()["n_samples"]},
        ])
        st.markdown("**Model Performance Summary:**")
        st.dataframe(metrics_df, use_container_width=True)
        st.download_button("⬇️ Export Model Metrics",
                            metrics_df.to_csv(index=False).encode(),
                            "model_metrics.csv", "text/csv")

    st.markdown("---")
    if st.button("← Back to Home", key="back_govt"):
        st.session_state.role = None
        st.rerun()
