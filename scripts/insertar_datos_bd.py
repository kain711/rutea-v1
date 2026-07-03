import pandas as pd
import os
from datetime import datetime
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from conexion import get_db_connection

fecha_actual = datetime.now().strftime("%Y-%m-%d")
hora_actual = datetime.now().strftime("%H:%M:%S")
BUFFER_PATH = 'buffer_predicciones' + fecha_actual + '_' + hora_actual + '.csv'

def guardar_en_buffer(datos_dict):
    """
    Recibe el diccionario de la predicción y lo agrega al CSV local.
    """
    df_nuevo = pd.DataFrame([datos_dict])
    if not os.path.exists(BUFFER_PATH):
        df_nuevo.to_csv(BUFFER_PATH, index=False)
    else:
        df_nuevo.to_csv(BUFFER_PATH, mode='a', header=False, index=False)
    print("✅ Dato guardado en buffer local (CSV).")

def ejecutar_migracion_batch():
    """
    Lee el buffer CSV y migra los registros a PostgreSQL via psycopg2.
    Llama al procedimiento fn_insertar_historial_prediccion por cada fila.
    """
    if not os.path.exists(BUFFER_PATH):
        return 0

    df = pd.read_csv(BUFFER_PATH)
    if df.empty:
        return 0

    conn = None
    cursor = None
    insertados = 0
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        for _, fila in df.iterrows():
            cursor.execute(
                "CALL fn_insertar_historial_prediccion(%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    int(fila['interseccion_id']),
                    str(fila['fecha']),
                    str(fila['hora']),
                    str(fila['fecha_hora']),
                    int(fila['prediccion']),
                    int(fila['severidad']),
                    bool(fila['es_fin_de_semana']),
                    bool(fila['hay_clases'])
                )
            )
            insertados += 1
        conn.commit()
        os.remove(BUFFER_PATH)
        return insertados
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"Error en migración batch: {e}")
        return 0
    finally:
        if cursor: cursor.close()
        if conn: conn.close()
