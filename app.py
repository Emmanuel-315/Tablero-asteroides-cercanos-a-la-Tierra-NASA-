"""Tablero: asteroides cercanos a la Tierra (API NeoWs de NASA).

El token NUNCA va en este archivo: se lee de st.secrets["nasa_token"].
  - En tu equipo:  .streamlit/secrets.toml   (ignorado por git)
  - En la nube:    Streamlit Cloud > Settings > Secrets
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ----------------------------------------------------------------------
# Configuración general
# ----------------------------------------------------------------------
st.set_page_config(page_title="Asteroides cercanos a la Tierra", page_icon="☄️", layout="wide")

# Paleta del curso
GRIS = "#B9C3D1"
AZUL = "#1C4C9A"

URL_API = "https://api.nasa.gov/neo/rest/v1/feed"
DIAS_VENTANA = 35  # 5 tramos de 7 días (límite de la API por petición)

CLASES = ["Pequeño (<50 m)", "Mediano (50-140 m)", "Grande (140 m-1 km)", "Muy grande (>1 km)"]
CORTES = [0, 50, 140, 1000, np.inf]


class ErrorAPI(Exception):
    """Error con mensaje seguro para mostrar al usuario (nunca incluye el token)."""


# ----------------------------------------------------------------------
# Token
# ----------------------------------------------------------------------
def obtener_token():
    try:
        token = st.secrets["nasa_token"]
    except Exception:  # no hay secrets.toml o falta la llave
        return None
    token = str(token).strip()
    if not token or token == "AQUI_VA_TU_TOKEN":
        return None
    return token


# ----------------------------------------------------------------------
# Consulta a la API (con caché)
# ----------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def consultar_tramo(inicio: str, fin: str, _token: str) -> list:
    """Pide un tramo de máximo 7 días. `_token` no entra en la llave del caché."""
    try:
        resp = requests.get(
            URL_API,
            params={"start_date": inicio, "end_date": fin, "api_key": _token},
            timeout=20,
        )
    except requests.exceptions.RequestException:
        # No mostramos la excepción: su texto incluye la URL con el token.
        raise ErrorAPI("No pude conectarme a la API de NASA. Revisa tu conexión e intenta de nuevo.")

    if resp.status_code in (401, 403):
        raise ErrorAPI("La API rechazó el token. Verifica que sea válido o genera uno nuevo en api.nasa.gov.")
    if resp.status_code == 429:
        raise ErrorAPI("Se agotó el límite de peticiones por hora de la API. Espera un rato e intenta de nuevo.")
    if resp.status_code != 200:
        raise ErrorAPI(f"La API respondió con un error ({resp.status_code}). Intenta más tarde.")

    try:
        datos = resp.json()
    except ValueError:
        raise ErrorAPI("La API devolvió una respuesta que no es JSON válido.")

    filas = []
    for fecha, objetos in datos.get("near_earth_objects", {}).items():
        for o in objetos:
            try:
                paso = o["close_approach_data"][0]
                diam = o["estimated_diameter"]["meters"]
                filas.append(
                    {
                        "id": o["id"],
                        "nombre": o["name"],
                        "fecha": fecha,
                        "diametro_min_m": float(diam["estimated_diameter_min"]),
                        "diametro_max_m": float(diam["estimated_diameter_max"]),
                        "velocidad_kms": float(paso["relative_velocity"]["kilometers_per_second"]),
                        "distancia_lunar": float(paso["miss_distance"]["lunar"]),
                        "peligroso": bool(o["is_potentially_hazardous_asteroid"]),
                    }
                )
            except (KeyError, IndexError, ValueError, TypeError):
                continue  # registro incompleto: se descarta
    return filas


def cargar_datos(token: str):
    hoy = date.today()
    inicio = hoy - timedelta(days=DIAS_VENTANA - 1)
    filas, cursor = [], inicio
    while cursor <= hoy:
        fin = min(cursor + timedelta(days=6), hoy)
        filas += consultar_tramo(cursor.isoformat(), fin.isoformat(), token)
        cursor = fin + timedelta(days=1)
    return filas, inicio, hoy


def preparar(filas: list) -> pd.DataFrame:
    df = pd.DataFrame(filas)
    if df.empty:
        return df
    df = df.drop_duplicates(subset=["id", "fecha"]).dropna()
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["diametro_m"] = (df["diametro_min_m"] + df["diametro_max_m"]) / 2
    df = df[df["diametro_m"] > 0].copy()
    df["clase"] = pd.cut(df["diametro_m"], bins=CORTES, labels=CLASES, right=False)
    return df


# ----------------------------------------------------------------------
# Gráficas (el título dice el hallazgo)
# ----------------------------------------------------------------------
def estilo(fig, titulo, x, y):
    fig.update_layout(
        title=dict(text=titulo, x=0, font=dict(size=15)),
        xaxis_title=x,
        yaxis_title=y,
        template="plotly_white",
        margin=dict(t=70, l=10, r=10, b=10),
        height=380,
    )
    return fig


def grafica_distribucion(d):
    mediana, maximo = d["velocidad_kms"].median(), d["velocidad_kms"].max()
    fig = go.Figure(go.Histogram(x=d["velocidad_kms"], nbinsx=30, marker_color=GRIS, name="Asteroides"))
    fig.add_vline(x=mediana, line_color=AZUL, line_width=3,
                  annotation_text=f"Mediana: {mediana:.1f}", annotation_font_color=AZUL)
    fig.update_layout(showlegend=False)
    titulo = f"La mitad viaja a menos de {mediana:.1f} km/s; el más veloz llega a {maximo:.1f} km/s"
    return estilo(fig, titulo, "Velocidad relativa (km/s)", "Número de asteroides")


def grafica_comparacion(d):
    g = d.groupby("clase", observed=True).agg(mediana=("distancia_lunar", "median"), n=("id", "count"))
    etiquetas = [f"{c}<br>(n={int(n)})" for c, n in zip(g.index, g["n"])]
    cercano = g["mediana"].idxmin()
    colores = [AZUL if c == cercano else GRIS for c in g.index]
    fig = go.Figure(go.Bar(x=etiquetas, y=g["mediana"], marker_color=colores,
                           text=[f"{v:.1f}" for v in g["mediana"]], textposition="outside"))
    fig.update_layout(showlegend=False)
    if len(g) > 1:
        titulo = f"Los de tamaño «{cercano}» pasan más cerca: mediana de {g['mediana'].min():.1f} distancias lunares"
    else:
        titulo = f"Con estos filtros solo hay asteroides «{cercano}» (mediana: {g['mediana'].iloc[0]:.1f} distancias lunares)"
    return estilo(fig, titulo, "Clase de tamaño (diámetro estimado)", "Distancia mínima mediana (distancias lunares)")


def grafica_relacion(d):
    x, y = d["velocidad_kms"], np.log10(d["diametro_m"])
    r = x.corr(y) if len(d) > 2 else np.nan
    if np.isnan(r):
        lectura = "no hay datos suficientes para medir la relación"
    elif abs(r) < 0.2:
        lectura = f"casi no hay relación (r = {r:.2f})"
    elif abs(r) < 0.5:
        lectura = f"relación débil (r = {r:.2f})"
    else:
        lectura = f"relación marcada (r = {r:.2f})"
    fig = go.Figure()
    for flag, nombre, color in [(False, "No peligroso", GRIS), (True, "Potencialmente peligroso", AZUL)]:
        s = d[d["peligroso"] == flag]
        fig.add_trace(go.Scatter(x=s["velocidad_kms"], y=s["diametro_m"], mode="markers", name=nombre,
                                 marker=dict(color=color, size=7, opacity=0.75),
                                 text=s["nombre"], hovertemplate="%{text}<br>%{x:.1f} km/s<br>%{y:.0f} m<extra></extra>"))
    fig.update_yaxes(type="log")
    fig.update_layout(legend=dict(orientation="h", y=-0.2))
    return estilo(fig, f"Velocidad y tamaño: {lectura}", "Velocidad relativa (km/s)", "Diámetro estimado (m, escala log)")


def grafica_evolucion(d, f_ini, f_fin):
    por_dia = d.groupby("fecha").size().reindex(pd.date_range(f_ini, f_fin), fill_value=0)
    pico = por_dia.idxmax()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=por_dia.index, y=por_dia.values, mode="lines+markers",
                             line=dict(color=GRIS, width=2), marker=dict(color=GRIS, size=6)))
    fig.add_trace(go.Scatter(x=[pico], y=[por_dia.max()], mode="markers",
                             marker=dict(color=AZUL, size=13)))
    fig.update_layout(showlegend=False)
    titulo = f"El pico fue el {pico:%d/%m}: {int(por_dia.max())} asteroides en un día (promedio {por_dia.mean():.1f})"
    return estilo(fig, titulo, "Fecha del paso más cercano", "Asteroides por día (cantidad)")


# ----------------------------------------------------------------------
# App
# ----------------------------------------------------------------------
st.title("☄️ Asteroides que pasan cerca de la Tierra")
st.caption("Fuente: API NeoWs de NASA (Near Earth Object Web Service). Últimos 35 días.")

token = obtener_token()
if token is None:
    st.error(
        "Falta el token de la API de NASA. Agrégalo como `nasa_token` en "
        "`.streamlit/secrets.toml` (local) o en Settings > Secrets (Streamlit Cloud). "
        "Puedes obtenerlo gratis en https://api.nasa.gov."
    )
    st.stop()

try:
    with st.spinner("Consultando a NASA..."):
        filas, f_min, f_max = cargar_datos(token)
except ErrorAPI as e:
    st.error(str(e))
    st.stop()

df = preparar(filas)
if df.empty:
    st.warning("La API no devolvió asteroides para este periodo. Intenta más tarde.")
    st.stop()

# --- Barra lateral: controles que sí filtran ---
st.sidebar.header("Filtros")
rango = st.sidebar.date_input("Rango de fechas", value=(f_min, f_max), min_value=f_min, max_value=f_max)
clases_sel = st.sidebar.multiselect("Tamaño del asteroide", CLASES, default=CLASES)
solo_peligrosos = st.sidebar.checkbox("Solo potencialmente peligrosos")

if not isinstance(rango, (tuple, list)) or len(rango) != 2:
    st.info("Elige también la fecha final del rango en la barra lateral.")
    st.stop()

f_ini, f_fin = pd.Timestamp(rango[0]), pd.Timestamp(rango[1])
filtro = df["fecha"].between(f_ini, f_fin) & df["clase"].isin(clases_sel)
if solo_peligrosos:
    filtro &= df["peligroso"]
d = df[filtro]

if d.empty:
    st.warning("No hay asteroides con los filtros elegidos. Amplía el rango de fechas o selecciona más tamaños.")
    st.stop()

# --- Indicadores ---
c1, c2, c3, c4 = st.columns(4)
n_pel = int(d["peligroso"].sum())
c1.metric("Asteroides en la selección", f"{len(d):,}")
c2.metric("Potencialmente peligrosos", f"{n_pel} ({n_pel / len(d):.0%})")
c3.metric("Paso más cercano", f"{d['distancia_lunar'].min():.2f} DL",
          help="DL = distancia lunar (1 DL ≈ 384,400 km, la distancia Tierra-Luna).")
c4.metric("Velocidad máxima", f"{d['velocidad_kms'].max():.1f} km/s")

# --- Gráficas ---
col_a, col_b = st.columns(2)
with col_a:
    st.plotly_chart(grafica_distribucion(d))
with col_b:
    st.plotly_chart(grafica_comparacion(d))
col_c, col_d = st.columns(2)
with col_c:
    st.plotly_chart(grafica_relacion(d))
with col_d:
    st.plotly_chart(grafica_evolucion(d, f_ini, f_fin))
