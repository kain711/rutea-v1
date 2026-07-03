# conexion.py
import psycopg2
import streamlit as st
import os

def get_db_connection():
    """
    Establece la conexión con la base de datos PostgreSQL.
    Intenta usar spy st.secrets primero, luego variables de entorno.
    """
    conn_string = ""
    try:
        # Intento 1: Streamlit Secrets
        conn_string = st.secrets["DATABASE_URL"]
    except Exception:
        # Intento 2: Variable de entorno (útil para scripts locales como bot_trafico.py)
        conn_string = os.environ.get("DATABASE_URL", "")

    if not conn_string:
        st.error("❌ No se encontró la configuración de la base de datos (DATABASE_URL). Verifica secrets.toml o variables de entorno.")
        return None

    try:
        # Ejemplo de conexión (ajustar con credenciales reales)
        conn = psycopg2.connect(conn_string)

            
        #st.success("Conexión a la base de datos establecida.")
        return conn
    except Exception as e:
        st.error(f"Error al conectar a la base de datos: {e}")
        return None