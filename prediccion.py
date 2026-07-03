import os
os.environ['CUDA_VISIBLE_DEVICES'] = '-1' # Forzar uso de CPU antes de importar tensorflow
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0' # Desactivar optimizaciones OneDNN que causan crash en Cloud
import gc # Garbage collector
import streamlit as st
import pandas as pd
import numpy as np
import joblib
import os
import altair as alt 
# from tensorflow.keras.models import load_model # REMOVIDO: Importación diferida
from conexion import get_db_connection
from noticias import obtener_severidad_por_noticia
from estadisticas import datos_grafico_lineas

# --- CONFIGURACIÓN ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARPETA_MODELOS = os.path.join(BASE_DIR, 'models', 'lstm') 
N_STEPS = 12      # Ventana de tiempo (horas hacia atrás)
N_FEATURES = 4   # Variables: Conteo, Finde, Clases, Severidad

# --- 1. FUNCIÓN DE CARGA DINÁMICA ---
@st.cache_resource
def cargar_modelo_especifico(id_interseccion):
    """
    Carga el modelo .keras y el scaler .gz correspondientes al ID seleccionado.
    """
    path_modelo = os.path.join(CARPETA_MODELOS, f"modelo_id_{id_interseccion}.keras")
    
    # Buscamos el scaler (prioridad .gz, luego .pkl)
    path_scaler_gz = os.path.join(CARPETA_MODELOS, f"scaler_id_{id_interseccion}.gz")
    path_scaler_pkl = os.path.join(CARPETA_MODELOS, f"scaler_id_{id_interseccion}.pkl")
    
    if not os.path.exists(path_modelo):
        return None, None, f"Falta modelo: {path_modelo}"
        
    path_scaler_final = None
    if os.path.exists(path_scaler_gz):
        path_scaler_final = path_scaler_gz
    elif os.path.exists(path_scaler_pkl):
        path_scaler_final = path_scaler_pkl
    else:
        return None, None, f"Falta scaler para ID {id_interseccion}"

    try:
        gc.collect() # Liberar memoria antes de cargar modelo
        from tensorflow.keras.models import load_model # Importación diferida para no bloquear inicio
        model = load_model(path_modelo)
        scaler = joblib.load(path_scaler_final)
        return model, scaler, "OK"
    except Exception as e:
        return None, None, str(e)

# --- 2. OBTENER DATOS DE ENTRADA DESDE SQL + INYECCIÓN ---
def obtener_inputs_historicos(id_interseccion,severidad_actual_externa):
    conn = get_db_connection()
    if not conn:
        return None
    #obtener severidad
    
    # Traemos los registros necesarios para la ventana de tiempo (N_STEPS)
    query = f"SELECT * FROM obtener_datos_prediccion({id_interseccion});"
    try:
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty: return None
        #renombrar columnas del df
        df.columns = ['conteo_simulado', 'es_fin_de_semana', 'hay_clases', 'severidad_pln']
        # SQL devuelve (Nuevo -> Viejo), Pandas lo necesita (Viejo -> Nuevo)
        #df = df.iloc[::-1].reset_index(drop=True)
        
        # --- LÓGICA DE INYECCIÓN DEL EVENTO (PNL) ---
        # Si el slider (o la API futura) dice que hay evento AHORA MISMO (severidad > 0),
        # sobrescribimos el valor de severidad del último registro (el más reciente).
        if severidad_actual_externa > 0:
            # 'severidad_pln' es el nombre que le pusimos en la función SQL
            df.at[df.index[-1], 'severidad_pln'] = severidad_actual_externa
            
        return df
    except Exception as e:
        st.error(f"Error SQL Input: {e}")
        return None

def mostrar_seccion_prediccion(id_interseccion):
    existe_noticia = False
    datos_noticia = obtener_severidad_por_noticia(id_interseccion)
    severidad_actual_externa = datos_noticia['severidad']
    
    st.title("🔮 Predicción de Tráfico")
    
    # Explicación breve
    st.info("Esta sección utiliza modelos de Deep Learning (LSTM) para predecir el flujo vehicular")

    if st.button("Calcular Predicción 🚀"):
        with st.spinner("Procesando datos y generando predicción..."):
            # 1. Cargar Modelo y Scaler
            modelo, scaler, mensaje = cargar_modelo_especifico(id_interseccion)
            
            if modelo is None:
                st.error(f"❌ Error cargando archivos: {mensaje}")
                return

            # 2. Obtener Datos Históricos
            df = obtener_inputs_historicos(id_interseccion,severidad_actual_externa)
            #st.write(df)
            if df is None or len(df) < N_STEPS:
                st.warning(f"⚠️ No hay suficientes datos históricos para esta intersección (se requieren al menos {N_STEPS} registros).")
                if df is not None:
                    st.write(f"Registros encontrados: {len(df)}")
                return

            # 3. Preparar los datos para el modelo
            # Aseguramos que usamos solo la cantidad de pasos necesaria (N_STEPS)
            #df_input = df.tail(N_STEPS).copy()
            
            # 4. Escalar los datos
            # El scaler fue entrenado con las mismas columnas: conteo, es_fin_de_semana, hay_clases, severidad_pln
            try:
                data_scaled = scaler.transform(df)
                
                # 5. Reshape para LSTM: (1, N_STEPS, N_FEATURES)
                X_input = np.reshape(data_scaled, (1, N_STEPS, N_FEATURES))
                
                # 6. Realizar Predicción
                prediccion_scaled = modelo.predict(X_input)
                
                # 7. Invertir el escalado
                # Como el scaler se aplicó a 4 columnas, necesitamos un array de la misma forma para invertirlo
                # Creamos un array "dummy" para la inversión
                # ADVERTENCIA: inverse_transform asume que conteo_simulado es la columna 0
                # del scaler. Si el orden de features cambia al reentrenar, esto produce
                # valores incorrectos silenciosamente. Verificar contra el script de entrenamiento.
                temp_array = np.zeros((1, N_FEATURES))
                temp_array[0, 0] = prediccion_scaled[0, 0] # La predicción es sobre la primera columna (conteo)

                prediccion_final = scaler.inverse_transform(temp_array)[0, 0]
                st.metric(label="Flujo Vehicular(próximos 15 minutos)", value=f"{int(abs(prediccion_final))} vehículos")
                # 8. Mostrar Resultados
                st.success("✅ Predicción completada con éxito")
                if severidad_actual_externa == 1:
                    st.warning("Se detectó un evento PNL en la intersección.Probablemente un embotellamiento.")
                    existe_noticia = True
                elif severidad_actual_externa == 2:
                    st.warning("Se detectó un evento PNL en la intersección.Probablemente debido a trabajos/desvios en la carretera.")
                    existe_noticia = True
                elif severidad_actual_externa == 3:
                    st.warning("Se detectó un evento PNL en la intersección.Probablemente un accidente. Tome precauciones")
                    existe_noticia = True
                
                
          
                st.write("---") 
                st.write("Evolución del Flujo Vehicular (Ultimas 3 horas)")
                datos_grafico_lineas(df)

            except Exception as e:
                st.error(f"Error durante la predicción: {e}")
                return existe_noticia
                
def validar_eventos(id_interseccion,fecha_actual,severidad_actual_externa=0):
    df = obtener_inputs_historicos(id_interseccion, severidad_actual_externa)
    
    if df is None or df.empty:
        return False, True # Default values
        
    try:
        es_fin_de_semana = bool(df['es_fin_de_semana'].iloc[0])
        hay_clases = bool(df['hay_clases'].iloc[0])
        return es_fin_de_semana, hay_clases
    except:
        return False, True