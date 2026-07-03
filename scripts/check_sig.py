import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from conexion import get_db_connection
import pandas as pd
import streamlit as st
import os

# Mock st.secrets/environ so conexion.py works if run directly
if not hasattr(st, "secrets"):
    # Attempt to load from .streamlit/secrets.toml manual parse or just env
    # But conexion.py should handle it if env var is set.
    # Let's rely on conexion.py fallback or set env var temporarily if needed.
    pass

try:
    conn = get_db_connection()
    if conn:
        st.write("Connected!")
        # Print connection details securely (checking host)
        dsn = conn.get_dsn_parameters()
        st.write(f"Connected to Host: {dsn.get('host')}")
        st.write(f"Database Name: {dsn.get('dbname')}")
        
        # Check tables again
        query = "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema = 'public';"
        df = pd.read_sql(query, conn)
        st.write("Tables in public schema:")
        st.dataframe(df)

        # Check function
        st.write("Checking for 'prediccion' function...")
        query_func = "SELECT routine_name FROM information_schema.routines WHERE routine_name LIKE '%prediccion%';"
        df_func = pd.read_sql(query_func, conn)
        st.dataframe(df_func)
        
        conn.close()
    else:
        st.error("Failed to connect.")






except Exception as e:
    print(f"Error: {e}")
