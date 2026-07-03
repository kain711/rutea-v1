import os
import sys
import io

# Force UTF-8 encoding for console output to handle emojis on Windows
try:
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    if hasattr(sys.stderr, 'buffer'):
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
except Exception:
    pass

import pandas as pd
import pymongo as pm
import numpy as np
import pickle
import random
from tensorflow.keras.models import load_model
import streamlit as st


# Configuración logs
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

def safe_print(*args, **kwargs):
    try:
        print(*args, **kwargs)
    except Exception:
        pass

safe_print("--- SISTEMA RUTEA: MODULO DE NOTICIAS ---")
# ==============================================================================
# 1. CONEXIÓN Y CARGA (OPTIMIZADA)
# ==============================================================================
@st.cache_data(ttl=600) # Cachear datos por 10 minutos
def cargar_datos_mongodb():
    """
    Conecta a MongoDB y descarga las noticias. 
    Usa cache para no conectar en cada recarga.
    """
    try:
        # Obtener link de secretos
        try:
            link = st.secrets["MONGO_URI"]
        except:
            link = os.environ.get("MONGO_URI", "")
            
        if not link:
             safe_print("❌ Faltan secretos de MongoDB.")
             return pd.DataFrame() # Retorna vacío si falla

        client = pm.MongoClient(link)
        db = client['sucesos_viales_rutea']
        collection = db['sucesos_viales_fecha']
        
        # Opcional: Limitar a las últimas N noticias si son muchas
        # data = list(collection.find({}).sort("fecha", -1).limit(100))
        data = list(collection.find({}).sort("fecha", -1).limit(100))
        
        df = pd.DataFrame(data)
        if not df.empty:
            df = df.fillna("")
            
        safe_print(f"✅ MongoDB: {len(df)} noticias cargadas.")
        return df

    except Exception as e:
        safe_print(f"❌ Error MongoDB: {e}")
        return pd.DataFrame()

# Variable global para compatibilidad (ya no se usa directamente al importar, 
# pero si alguien la referencia, mejor que llame a la función)
# df_mongo = cargar_datos_mongodb() <--- NO, esto bloquearía de nuevo. 
# Lo eliminamos y llamamos a la función dentro de obtener_severidad_por_noticia


# ==============================================================================
# 2. IA (MODELO + VECTORIZADOR) - CARGA OPTIMIZADA
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ruta_modelo = os.path.join(BASE_DIR, 'models', 'nlp', 'modelo_red_neuronal_multiclase(1).keras')
ruta_vector = os.path.join(BASE_DIR, 'models', 'nlp', 'vectorizador.pkl')

@st.cache_resource
def cargar_modelos_nlp():
    """
    Carga el modelo de Keras y el vectorizador de Pickle de forma cacheada.
    Esto evita recargar archivos pesados en cada interacción.
    """
    nlp_model_loaded = None
    vectorizer_loaded = None
    
    try:
        if os.path.exists(ruta_modelo) and os.path.exists(ruta_vector):
            nlp_model_loaded = load_model(ruta_modelo)
            with open(ruta_vector, 'rb') as f:
                vectorizer_loaded = pickle.load(f)
            safe_print("✅ Motores de IA listos (y cacheados).")
        else:
            safe_print("❌ Faltan archivos .keras o .pkl")
    except Exception as e:
        safe_print(f"❌ Error cargando Modelos: {e}")
        
    return nlp_model_loaded, vectorizer_loaded

# No cargamos globalmente, lo haremos dentro de la función principal


# ==============================================================================
# 3. CONFIGURACIÓN
# ==============================================================================
intersecciones = {
    "Puente Fabian Alarcon": {"id": 12, "keywords": ["Fabian Alarcon", "Puente", "Control Sur"]},
    "Avenida Las Américas y De las Laderas": {"id": 7, "keywords": ["Américas", "Laderas", "Feria Libre"]},
    "Calle Vieja y Avenida Elia Liut": {"id": 11, "keywords": ["Calle Vieja", "Elia Liut", "Parque Industrial"]},
    "Sebastián de Benalcazar y Avenida España": {"id": 10, "keywords": ["Benalcazar", "Avenida España", "Terminal Terrestre"]},
    "Sebastián de Benalcazar y Del Chorro": {"id": 9, "keywords": ["Benalcazar", "Del Chorro"]},
    "Avenida Gonzáles Suares y Avenida Guapondelig": {"id": 8, "keywords": ["Gonzales Suarez", "Guapondelig", "Monay"]},
}

# ==============================================================================
# 4. FUNCIÓN PRINCIPAL (Ahora devuelve un Diccionario)
# ==============================================================================
def obtener_severidad_por_noticia(id_interseccion):
    """
    Retorna un diccionario con: {severidad, titulo, resumen, fecha, url}
    """
    # Estructura de respuesta por defecto (Cuando no pasa nada)
    respuesta_vacia = {
        "severidad": 0,
        "titulo": "Tráfico fluido",
        "resumen": "No se reportan novedades en este sector.",
        "fecha": "",
        "url": "",
        "fuente": ""
    }

    # Gate aleatorio eliminado — comportamiento determinista en producción

    # B. Validaciones Técnicas
    nlp_model, vectorizer = cargar_modelos_nlp()
    
    if nlp_model is None or vectorizer is None:
        return respuesta_vacia

    info = None
    for k, v in intersecciones.items():
        if v['id'] == id_interseccion:
            info = v
            break
            
    if not info: return respuesta_vacia

    # C. Filtro de Noticias
    # Cargar datos aquí (ya no es global)
    df_mongo = cargar_datos_mongodb()
    
    if df_mongo.empty:
        return respuesta_vacia

    patron = "|".join(info["keywords"])
    filtro = (df_mongo['sector'].str.contains(patron, case=False, na=False) | 
             df_mongo['titulo'].str.contains(patron, case=False, na=False))
    
    noticias_filtradas = df_mongo[filtro]

    if noticias_filtradas.empty:
        return respuesta_vacia

    # D. Selección y Extracción
    noticia = noticias_filtradas.sample(n=1).iloc[0]
    
    # Preparamos los textos para el frontend
    titulo_frontend = noticia['titulo']
    resumen_frontend = noticia['resumen']
    fecha_frontend = str(noticia['fecha']) # Convertir a string por seguridad
    url_frontend = str(noticia.get('url', '')) # .get evita error si no existe columna url
    fuente_frontend = str(noticia.get('fuente', ''))

    texto_para_ia = f"{titulo_frontend}. {resumen_frontend}"

    # E. Predicción IA
    try:
        input_vector = vectorizer.transform([texto_para_ia]).toarray()
        prediccion = nlp_model.predict(input_vector, verbose=0)
        severidad = int(np.argmax(prediccion)) + 1
        
        #print(f"🚨 Evento encontrado: {titulo_frontend[:30]}... (Sev: {severidad})")

        # RETORNAMOS EL OBJETO COMPLETO
        return {
            "severidad": severidad,
            "titulo": titulo_frontend,
            "resumen": resumen_frontend,
            "fecha": fecha_frontend,
            "url": url_frontend,
            "fuente": fuente_frontend
        }

    except Exception as e:
        print(f"Error IA: {e}")
        return respuesta_vacia

# ==============================================================================
# 5. PRUEBA
# ==============================================================================
"""
if __name__ == "__main__":
    print("\n>>> PRUEBA DE RESPUESTA PARA FRONTEND <<<")
    
    # Hacemos 5 intentos para ver si pesca alguna noticia (por el factor 30%)
    for i in range(5):
        resultado = obtener_datos_noticia(7) # Feria Libre
        
        if resultado['severidad'] > 0:
            print(f"\n✅ INTENTO {i+1}: ¡HAY NOTICIA!")
            print(f"   Severidad: {resultado['severidad']}")
            print(f"   Título:    {resultado['titulo']}")
            print(f"   Resumen:   {resultado['resumen'][:50]}...")
            break # Dejamos de probar si encontramos una
        else:
            print(f"🔹 INTENTO {i+1}: Sin novedad.")
    """