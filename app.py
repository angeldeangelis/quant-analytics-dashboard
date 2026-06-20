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
    
    # Métrica de anomalía base
    df['volume_anomaly_ratio'] = df['volume_base'] / df['rolling_avg_volume']
    return df

# --- CAPA 2: CLASIFICACIÓN DINÁMICA (EN TIEMPO REAL - RAM) ---
def process_market_regimes(df: pd.DataFrame, z_threshold: float) -> pd.DataFrame:
    """
    Aplica la clasificación de regímenes en la RAM usando un umbral mutable.
    Ejecución ultra veloz a nivel de hardware.
    """
    # Clonamos el DataFrame base para no mutar los datos cacheados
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

# 🎛️ PANEL LATERAL (SIDEBAR): Inyección de parámetros mutables
st.sidebar.header("🔬 Algorithmic Tuning")
st.sidebar.markdown("Modifica los límites de esfuerzo de la estructura en la RAM.")

# Control dinámico del Z-Score (El usuario altera la constante matemática)
volatility_cutoff = st.sidebar.slider(
    label="Volatility Z-Score Threshold (σ)",
    min_value=0.5,
    max_value=3.0,
    value=1.5,
    step=0.1
)

# Ejecución secuencial del Pipeline
df_raw = load_raw_data_from_db()

if df_raw.empty:
    st.error("Critical Error: Empty core dataset.")
else:
    # Clasificación en tiempo de ejecución de pantalla usando el parámetro del slider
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

    # TIMELINE DE MICROESTRUCTURA (Plotly)
    st.write("### 📉 Market Microstructure Timeline")
    
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_data['timestamp'], y=df_data['close_price'],
        mode='lines', name='BTC Close Price', line=dict(color='#4A90E2', width=2)
    ))

    # Capa de Esfuerzos Críticos (Usa las filas mutadas por el slider)
    anomalies = df_data[df_data['market_regime'].isin(['EUPHORIC_BREAKOUT', 'PANIC_CAPITULATION'])]
    fig.add_trace(go.Scatter(
        x=anomalies['timestamp'], y=anomalies['close_price'],
        mode='markers', name='Anomalies (Breakout/Panic)',
        marker=dict(color='#FF4B4B', size=8, symbol='circle')
    ))

    # Capa de Squeeze
    squeeze_nodes = df_data[df_data['market_regime'] == 'LIQUIDITY_SQUEEZE']
    fig.add_trace(go.Scatter(
        x=squeeze_nodes['timestamp'], y=squeeze_nodes['close_price'],
        mode='markers', name='Liquidity Squeeze',
        marker=dict(color='#F1C40F', size=6, symbol='diamond')
    ))

    fig.update_layout(
        template="plotly_dark", margin=dict(l=20, r=20, t=20, b=20), height=450,
        xaxis=dict(showgrid=False), yaxis=dict(showgrid=True, gridcolor='#222222'),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")

    # MATRIZ REFINADA
    st.write("### 🗃️ Refined Market Matrix")
    ordered_cols = ['timestamp', 'close_price', 'market_regime', 'volatility_zscore', 'volume_anomaly_ratio']
    st.dataframe(df_data[ordered_cols].tail(100), use_container_width=True)