import streamlit as st
import sqlite3
import pandas as pd
import numpy as np
import plotly.graph_objects as go

DB_NAME = "market_data.db"

st.set_page_config(page_title="Quant Analytics Dashboard", layout="wide")

# --- CAPA 1: EXTRACCIÓN ESTÁTICA (CACHEADA) ---
@st.cache_data
def load_raw_data_from_db():
    """
    Query Pushdown puro. Trae los datos base y cálculos lineales del disco.
    Solo se ejecuta una vez o cuando la base de datos se actualiza.
    """
    conn = sqlite3.connect(DB_NAME)
    query = """
        WITH volume_calculations AS (
            SELECT 
                timestamp,
                close_price,
                volume_base,
                volatility_zscore,
                AVG(volume_base) OVER (
                    ORDER BY timestamp 
                    ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
                ) AS rolling_avg_volume
            FROM btc_candles
        )
        SELECT * FROM volume_calculations
        WHERE volatility_zscore IS NOT NULL
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    
    df['volume_anomaly_ratio'] = df['volume_base'] / df['rolling_avg_volume']
    return df

# --- CAPA 2: CLASIFICACIÓN DINÁMICA (EN TIEMPO REAL - RAM) ---
def process_market_regimes(df: pd.DataFrame, z_threshold: float) -> pd.DataFrame:
    """
    Aplica la clasificación de regímenes en la RAM usando un umbral mutable.
    """
    df_processed = df.copy()
    
    conditions = [
        (df_processed['volatility_zscore'] > z_threshold) & (df_processed['volume_anomaly_ratio'] > 2.0),
        (df_processed['volatility_zscore'] < -z_threshold) & (df_processed['volume_anomaly_ratio'] > 2.0),
        (df_processed['volatility_zscore'].abs() > z_threshold) & (df_processed['volume_anomaly_ratio'] <= 1.0),
        (df_processed['volatility_zscore'].abs() <= 0.5) & (df_processed['volume_anomaly_ratio'] < 0.5)
    ]
    regime_labels = ['EUPHORIC_BREAKOUT', 'PANIC_CAPITULATION', 'ANOMALOUS_DIVERGENCE', 'LIQUIDITY_SQUEEZE']
    df_processed['market_regime'] = np.select(conditions, regime_labels, default='NORMAL_FLOW')
    
    return df_processed

# --- INTERFAZ DE USUARIO Y CONTROL (RENDER LAYER) ---

st.title("📊 Microstructure Market Regime Dashboard")
st.subheader("Bitcoin Real-Time Structural Analysis")

# 🎛️ PANEL LATERAL (SIDEBAR)
st.sidebar.header("🔬 Algorithmic Tuning")
st.sidebar.markdown("Modifica los límites de esfuerzo de la estructura en la RAM.")

# Control 1: Deslizador del Z-Score
volatility_cutoff = st.sidebar.slider(
    label="Volatility Z-Score Threshold (σ)",
    min_value=0.5,
    max_value=3.0,
    value=1.5,
    step=0.1
)

st.sidebar.markdown("---")
st.sidebar.header("🎯 Target Isolation")
st.sidebar.markdown("Filtra qué regímenes quieres proyectar en los gráficos.")

# Control 2: Selector Múltiple (Inyección de la compuerta visual)
all_regimes = ['EUPHORIC_BREAKOUT', 'PANIC_CAPITULATION', 'ANOMALOUS_DIVERGENCE', 'LIQUIDITY_SQUEEZE']
selected_regimes = st.sidebar.multiselect(
    label="Select Visible Regimes",
    options=all_regimes,
    default=['EUPHORIC_BREAKOUT', 'PANIC_CAPITULATION', 'LIQUIDITY_SQUEEZE'] # Dejamos la divergencia apagada por defecto
)

# Ejecución del Pipeline
df_raw = load_raw_data_from_db()

if df_raw.empty:
    st.error("Critical Error: Empty core dataset.")
else:
    df_data = process_market_regimes(df_raw, volatility_cutoff)

    # ALGORITMO DE TELEMETRÍA: Conteo de Racha del Squeeze
    regime_series = df_data['market_regime'].values[::-1]
    active_squeeze_minutes = 0
    for regime in regime_series:
        if regime == 'LIQUIDITY_SQUEEZE':
            active_squeeze_minutes += 1
        else:
            break

    # RENDER DE TARGETAS (KPIs)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric(label="Last Close Price (BTC)", value=f"${df_data['close_price'].iloc[-1]:,.2f}")
    with col2:
        st.metric(label="Analyzed Nodes (Minutes)", value=f"{len(df_data):,}")
    with col3:
        st.metric(label="Peak Volume Anomaly", value=f"{df_data['volume_anomaly_ratio'].max():.2f}x")
    with col4:
        if active_squeeze_minutes > 0:
            st.metric(label="⚡ ACTIVE SQUEEZE DURATION", value=f"{active_squeeze_minutes} Min", delta="Spring Compressing", delta_color="inverse")
        else:
            st.metric(label="💤 Active Squeeze Duration", value="0 Min", delta="No Compression", delta_color="normal")

    st.markdown("---")

    # =========================================================================
    # 📈 PANEL 1: TIMELINE DE PRECIOS Y REGÍMENES
    # =========================================================================
    st.write("### 📉 Market Microstructure Timeline")
    
    fig_price = go.Figure()

    # Vector base del precio (Siempre visible)
    fig_price.add_trace(go.Scatter(
        x=df_data['timestamp'], y=df_data['close_price'],
        mode='lines', name='BTC Close Price', line=dict(color='#4A90E2', width=2)
    ))

    # Diccionarios Semióticos: Mapeo de Colores y Geometrías por Régimen
    regime_styles = {
        'EUPHORIC_BREAKOUT': dict(color='#2ECC71', symbol='triangle-up', size=9),     # Verde - Fuerza Alcista
        'PANIC_CAPITULATION': dict(color='#E74C3C', symbol='triangle-down', size=9),   # Rojo - Colapso Bajista
        'ANOMALOUS_DIVERGENCE': dict(color='#9B59B6', symbol='diamond', size=7),       # Púrpura - Anomalía/Trampa
        'LIQUIDITY_SQUEEZE': dict(color='#F1C40F', symbol='circle', size=6)            # Dorado - Compresión
    }

    # Inyección Dinámica de Capas basada en el Multiselect
    for regime in selected_regimes:
        regime_df = df_data[df_data['market_regime'] == regime]
        if not regime_df.empty:
            fig_price.add_trace(go.Scatter(
                x=regime_df['timestamp'], y=regime_df['close_price'],
                mode='markers',
                name=regime,
                marker=dict(
                    color=regime_styles[regime]['color'],
                    size=regime_styles[regime]['size'],
                    symbol=regime_styles[regime]['symbol']
                )
            ))

    fig_price.update_layout(
        template="plotly_dark", margin=dict(l=20, r=20, t=10, b=10), height=350,
        xaxis=dict(showgrid=False, showticklabels=False),
        yaxis=dict(showgrid=True, gridcolor='#222222'),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_price, use_container_width=True)

    # =========================================================================
    # 🔬 PANEL 2: OSCILADOR DE AUDITORÍA CRUDA (Z-SCORE)
    # =========================================================================
    st.write("### 🎛️ Volatility Z-Score Mathematical Monitor")
    
    fig_z = go.Figure()

    fig_z.add_trace(go.Scatter(
        x=df_data['timestamp'], y=df_data['volatility_zscore'],
        mode='lines', name='Raw Z-Score', line=dict(color='#A0A0A0', width=1.5)
    ))

    fig_z.add_hline(y=volatility_cutoff, line_dash="dash", line_color="#FF4B4B", 
                    annotation_text=f"Upper Limit (+{volatility_cutoff}σ)", annotation_position="top left")
    fig_z.add_hline(y=-volatility_cutoff, line_dash="dash", line_color="#FF4B4B", 
                    annotation_text=f"Lower Limit (-{volatility_cutoff}σ)", annotation_position="bottom left")
    fig_z.add_hline(y=0.0, line_color="#444444", line_width=1)

    fig_z.update_layout(
        template="plotly_dark", margin=dict(l=20, r=20, t=10, b=20), height=220,
        xaxis=dict(showgrid=False), 
        yaxis=dict(showgrid=True, gridcolor='#222222', range=[-3.5, 3.5]),
        showlegend=False
    )
    st.plotly_chart(fig_z, use_container_width=True)

    st.markdown("---")

    # MATRIZ REFINADA
    st.write("### 🗃️ Refined Market Matrix")
    ordered_cols = ['timestamp', 'close_price', 'market_regime', 'volatility_zscore', 'volume_anomaly_ratio']
    st.dataframe(df_data[ordered_cols].tail(100), use_container_width=True)