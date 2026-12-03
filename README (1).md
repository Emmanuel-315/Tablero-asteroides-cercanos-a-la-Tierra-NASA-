# ☄️ Asteroides que pasan cerca de la Tierra

Tablero interactivo hecho con **Streamlit** que consume la API **NeoWs** (Near Earth Object Web Service) de NASA para explorar qué asteroides se han acercado a la Tierra en los últimos 35 días.

Proyecto de la materia Herramientas de Visualización (IDIA224), Unidad III, Universidad Politécnica de Querétaro.

**App publicada:** _pega aquí la liga .streamlit.app_

## Qué analiza

NeoWs registra, para cada día, los asteroides cuya trayectoria los acerca a la Tierra. De cada uno el tablero usa:

| Variable | Descripción | Unidad |
|---|---|---|
| Diámetro estimado | Promedio entre el diámetro mínimo y máximo estimado | metros |
| Velocidad relativa | Velocidad respecto a la Tierra en el momento del paso | km/s |
| Distancia mínima | Qué tan cerca pasa de la Tierra | distancias lunares (1 DL ≈ 384,400 km) |
| Potencialmente peligroso | Clasificación de NASA según tamaño y cercanía de la órbita | sí / no |
| Fecha del paso | Día del acercamiento | fecha |

Con el diámetro se construye una **clase de tamaño** (pequeño < 50 m, mediano 50-140 m, grande 140 m-1 km, muy grande > 1 km), que sirve como variable categórica para comparar grupos.

## Preguntas que responde

| Gráfica | Tipo | Pregunta |
|---|---|---|
| Histograma de velocidad | Distribución | ¿Qué tan rápido viajan la mayoría? ¿Hay casos extremos? |
| Barras por clase de tamaño | Comparación | ¿Qué clase de asteroides pasa más cerca? |
| Dispersión velocidad vs. diámetro | Relación | ¿Los asteroides más grandes son más rápidos (o más lentos)? ¿Dónde caen los potencialmente peligrosos? |
| Línea por día | Evolución | ¿Cómo cambia el número de pasos a lo largo del tiempo? ¿Hubo un día pico? |

Los títulos de las gráficas se calculan con los datos filtrados, así que siempre muestran el hallazgo actual.

## Controles (barra lateral)

- **Rango de fechas:** limita los días analizados.
- **Tamaño del asteroide:** selecciona una o varias clases.
- **Solo potencialmente peligrosos:** deja únicamente los clasificados así por NASA.

Los indicadores y las cuatro gráficas se recalculan con cada cambio.

## Manejo de errores y caché

- Si falta el token, la API responde con error, se agota el límite de peticiones o no hay datos con los filtros elegidos, la app muestra un mensaje claro y se detiene.
- La consulta a la API está en una función con `@st.cache_data` (1 hora), por lo que mover los controles no genera peticiones nuevas.

## Cómo ejecutarlo en tu equipo

1. Clona el repositorio e instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```
2. Obtén un token gratis en <https://api.nasa.gov> (no pide tarjeta).
3. Crea el archivo `.streamlit/secrets.toml` (usa `secrets.toml.ejemplo` como guía):
   ```toml
   nasa_token = "tu-token-real"
   ```
4. Ejecuta:
   ```bash
   python -m streamlit run app.py
   ```

## Manejo del token

El código nunca contiene el token: se lee con `st.secrets["nasa_token"]`.

- **En local:** vive en `.streamlit/secrets.toml`, que está en el `.gitignore` y no se sube.
- **En Streamlit Cloud:** se pega en Settings → Secrets.
- `secrets.toml.ejemplo` solo muestra la forma de la configuración, sin el valor real.

## Estructura

```
.
├── app.py                  # tablero completo
├── requirements.txt        # dependencias
├── secrets.toml.ejemplo    # forma de la configuración, sin valor real
├── .gitignore              # excluye secrets, venv, caché y .csv
└── README.md
```

## Fuente de datos

NASA Open APIs, NeoWs: <https://api.nasa.gov>
