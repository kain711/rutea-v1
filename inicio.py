import streamlit as st
import folium
from folium.plugins import HeatMap
from streamlit_folium import folium_static
import datetime
import numpy as np
from noticias import obtener_severidad_por_noticia
from prediccion import mostrar_seccion_prediccion
from estadisticas import evolucion_trafico_dia,calcular_picos_por_jornada,distribucion_vehiculos,kpi_vehiculos
from scripts.insertar_datos_bd import guardar_en_buffer, ejecutar_migracion_batch
import os
# FORZAR TENSORFLOW A USAR SOLO CPU
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'  # Reducir logs de TensorFlow
#--Inicio de sesion para guardar las predicciones--
if 'historial_predicciones' not in st.session_state:
    st.session_state['historial_predicciones'] = []


# Obtener hora actual y redondear
ahora_real = datetime.datetime.now()
minutos_redondeados = (ahora_real.minute // 15) * 15
hora_actual = ahora_real.replace(minute=minutos_redondeados, second=0, microsecond=0).time()

# --- Configuración Estética ---
st.set_page_config(
    page_title="Monitor de Tráfico en Intersecciones",
    layout="wide",
    initial_sidebar_state="expanded" 
)

# --- Título ---
st.title(" Monitoreo y Predicción de Tráfico en Intersecciones Clave")

# --- Datos de Intersecciones ---
intersecciones = {
    "Puente Fabian Alarcon": {"lat":-2.8821409505998576, "lon": -78.97422069357202,"id":12},
    "Avenida Las Américas y De las Laderas": {"lat": -2.8815303000846275, "lon": -78.98484554693506,"id":7},
    "Calle Vieja y Avenida Elia Liut":{"lat":-2.8869811177042193, "lon":-78.98933358324021,"id":11},
    "Sebastián de Benalcazar y Avenida España":{"lat":-2.893505312543697, "lon":-78.99369201580791,"id":10},
    "Sebastián de Benalcazar y Del Chorro":{"lat":-2.892780027043797, "lon":-78.99441976968603,"id":9},
    "Avenida Gonzáles Suares y Avenida Guapondelig": {"lat": -2.899054710658174, "lon": -78.99061009861815,"id":8},
}

# --- Barra Lateral ---
st.sidebar.header(" Parámetros de Análisis")

# 1. Selector de Intersección
interseccion_seleccionada = st.sidebar.selectbox(
    "Selecciona una Intersección:",
    list(intersecciones.keys()),
    index=1 
)
datos_elegidos = intersecciones[interseccion_seleccionada]
id_final = datos_elegidos["id"]
coords_central = intersecciones[interseccion_seleccionada]
id_interseccion_actual = coords_central["id"]

# Obtener severidad inicial para el mapa
datos_noti = obtener_severidad_por_noticia(id_final)
severidad = datos_noti.get('severidad', 0) # Uso .get para seguridad si falla la función

# 2. Selector de Fecha
fecha_seleccionada = st.sidebar.date_input("Selecciona la Fecha:", datetime.date.today())
hora_seleccionada = hora_actual

# --- Función Heatmap ---
@st.cache_data
def generar_datos_heatmap(lat, lon, severidad, num_puntos=100):
    if severidad == 0:
        dispersion = 0.0040
        intensidad_base = 0.3
    elif severidad == 1:
        dispersion = 0.0030
        intensidad_base = 0.5
    elif severidad == 2:
        dispersion = 0.0015
        intensidad_base = 0.8
    else: 
        dispersion = 0.0005
        intensidad_base = 1.0

    lats = lat + (np.random.randn(num_puntos) * dispersion)
    lons = lon + (np.random.randn(num_puntos) * dispersion)
    
    data = []
    for i in range(num_puntos):
        peso = np.clip(intensidad_base + np.random.normal(0, 0.1), 0.1, 1.0)
        data.append([lats[i], lons[i], peso])
    return data

# --- DISPOSICIÓN EN COLUMNAS ---
col1, col2 = st.columns([2, 1]) 

# 1. Columna del Mapa de Calor (CORREGIDO: TODO EL CÓDIGO DENTRO DEL WITH)
with col1:
    st.subheader("🔥 Densidad de Tráfico en Tiempo Real")

    # Configuración del Mapa Base
    m = folium.Map(
        location=[coords_central["lat"], coords_central["lon"]], 
        zoom_start=16, 
        tiles="CartoDB positron" 
    )

    # Generar y Añadir el Mapa de Calor
    heatmap_data = generar_datos_heatmap(coords_central["lat"], coords_central["lon"], severidad)

    HeatMap(
        heatmap_data, 
        radius=18, 
        blur=15, 
        min_opacity=0.4,
        gradient={0.4: 'green', 0.65: 'yellow', 1: 'red'} 
    ).add_to(m)

    # Marcador
    folium.Marker(
        [coords_central["lat"], coords_central["lon"]],
        popup=f"<b>{interseccion_seleccionada}</b>",
        tooltip="Ver intersección",
        icon=folium.Icon(color="black", icon="car", prefix='fa')
    ).add_to(m)

    # Mostrar en Streamlit
    st.caption(f"📍 Visualizando flujo vehicular estimado en: **{interseccion_seleccionada}**")
    folium_static(m, width=700, height=400)


# 2. Columna de Predicción y Estadísticas
with col2:
    st.header("Análisis de Tráfico")
    
    tab_pred, tab_noticias = st.tabs([" Predicción de Tráfico", "Noticias Viales"])
    
    with tab_pred:
        existe_noticia = mostrar_seccion_prediccion(id_final)
       
    with tab_noticias:
        # Inicializamos en 0 por seguridad para evitar errores abajo
        severidad_actual_externa = 0 
        
        if existe_noticia: # Simplificado (no hace falta != False)
            datos_noticias = datos_noti  # Reutilizar resultado ya obtenido, evitar doble llamada a MongoDB
            
            severidad_actual_externa = datos_noticias.get('severidad', 0)
            titulo_para_mostrar = datos_noticias.get('titulo', 'Sin título')
            texto_resumen = datos_noticias.get('resumen', '')
            link_noticia = datos_noticias.get('url', '#')
            
            st.markdown(f"**Título:** {titulo_para_mostrar}")
            st.markdown(f"**Resumen:** {texto_resumen}")
            st.markdown(f"**Enlace:** {link_noticia}")
        else:
            st.markdown("No hay noticias relevantes reportadas.")

        # Alertas Visuales (Ahora es seguro porque severidad_actual_externa existe siempre)
        if severidad_actual_externa == 3:
            st.error("🚨 ALERTA CRÍTICA: Severidad 3 detectada")
        elif severidad_actual_externa == 2:
            st.warning("⚠️ PRECAUCIÓN: Severidad 2 detectada")
        elif severidad_actual_externa == 1:
            st.success("ℹ️ INFO: Evento Leve (Severidad 1)")

#agregar la seccion de estadisticas
st.markdown("---")
st.header("Estadísticas de Tráfico 🚦")
st.caption(f"📍 Visualizando datos históricos de : **{interseccion_seleccionada}**")
if st.button("Ver datos históricos"):
    d2=evolucion_trafico_dia(id_final,fecha_seleccionada)
    st.subheader("🕐 Horas Pico por Jornada")
    picos_por_jornada = calcular_picos_por_jornada(d2)
    #mostrar tres columnas
    if picos_por_jornada is not None:
        kp1,kp2,kp3=st.columns(3)
        with kp1:
            hora,cantidad=picos_por_jornada["manana"]
            st.metric("🌅 Mañana",hora,cantidad)
        with kp2:
            hora,cantidad=picos_por_jornada["tarde"]
            st.metric("🌆 Tarde",hora,cantidad)
        with kp3:
            hora,cantidad=picos_por_jornada["noche"]
            st.metric("🌙 Noche",hora,cantidad)
    else:
        st.warning("No hay datos disponibles para la intersección y fecha seleccionada")
    st.divider()
    st.subheader("🚗 Distribución de Vehículos")
    distribucion_vehiculos(id_final)
    st.divider()
    st.subheader("🚗 KPI de Vehículos")
    kpi_vehiculos(id_final)

    

# --- Pie de página ---
st.markdown("---")
st.caption(f"Aplicación desarrollada en Streamlit. Última recarga: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")