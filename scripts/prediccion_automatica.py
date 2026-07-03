# prediccion_automatica.py

import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytz
import psycopg2
from datetime import datetime, time
from prediccion import predecir_trafico_core

# =====================================================================
# CONFIGURACIÓN
# =====================================================================

# Lista de intersecciones a procesar
INTERSECCIONES = [7, 8, 9, 10, 11, 12]

# Horario de operación: 6:00 AM a 8:00 PM
HORA_INICIO = time(6, 0)
HORA_FIN = time(20, 0)
ZONA_HORARIA = pytz.timezone('America/Guayaquil')

# Credenciales de Base de Datos (Variables de Entorno)
DB_HOST = os.getenv('DB_HOST')
DB_NAME = os.getenv('DB_NAME')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_PORT = os.getenv('DB_PORT', '5432')

# =====================================================================
# FUNCIONES AUXILIARES
# =====================================================================

def obtener_conexion():
    """Conecta a la base de datos PostgreSQL en Neon."""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
            port=DB_PORT,
            sslmode='require'
        )
        return conn
    except Exception as e:
        print(f"❌ Error de conexión: {e}")
        return None

def esta_en_horario():
    """Revisa si la hora actual (Ecuador) está entre las 6 AM y 8 PM."""
    hora_actual = datetime.now(ZONA_HORARIA).time()
    return HORA_INICIO <= hora_actual <= HORA_FIN

# =====================================================================
# FUNCIÓN PRINCIPAL: ejecutar_accion
# =====================================================================

def ejecutar_accion():
    """
    Función Principal:
    1. Verifica si estamos en horario laboral (6 AM - 8 PM).
    2. Recorre todas las intersecciones.
    3. Para cada una:
       A. Realiza la predicción (IA).
       B. Consulta la 'vista_entrenamiento_lstm_2' para ver datos reales actuales.
       C. Inserta todo en la Base de Datos.
    """
    
    print(f"\n🚀 INICIANDO PROCESO AUTOMÁTICO: {datetime.now(ZONA_HORARIA)}")
    
    # 1. Verificar Horario
    if not esta_en_horario():
        print("⏸️ Fuera de horario (6 AM - 8 PM). Finalizando sin acciones.")
        return 0  # Retorna 0 si no hizo nada

    conn = obtener_conexion()
    if not conn:
        print("❌ No hay conexión a BD. Abortando.")
        return 0

    try:
        cursor = conn.cursor()
        
        for id_interseccion in INTERSECCIONES:
            print(f"\n🚦 Procesando Intersección ID: {id_interseccion}...")

            # ---------------------------------------------------------
            # PASO 1: Realizar Predicción (Usando tu función Core)
            # ---------------------------------------------------------
            resultado_prediccion = predecir_trafico_core(
                id_interseccion, 
                conn=conn, 
                usar_noticias=True
            )

            if not resultado_prediccion['exito']:
                print(f"   ⚠️ Falló la predicción: {resultado_prediccion.get('error')}")
                continue # Pasamos a la siguiente intersección

            valor_predicho = resultado_prediccion['valor_predicho']
            severidad_evento = resultado_prediccion['severidad_evento'] # 0, 1, 2, 3 (PLN)

            # ---------------------------------------------------------
            # PASO 2: Consultar Datos Reales de la Vista (Ground Truth)
            # ---------------------------------------------------------
            # Obtenemos conteo, si es finde, etc., de la base de datos
            query_vista = """
                SELECT conteo, es_fin_de_semana, hay_clases
                FROM vista_entrenamiento_lstm_2
                WHERE id_interseccion = %s
                LIMIT 1;
            """
            cursor.execute(query_vista, (id_interseccion,))
            fila_vista = cursor.fetchone()

            if fila_vista:
                conteo_real = fila_vista[0]
                es_finde = fila_vista[1]
                hay_clases = fila_vista[2]
            else:
                # Si no hay datos en la vista, usamos valores por defecto
                print("   ⚠️ No se hallaron datos en vista_entrenamiento_lstm_2")
                conteo_real = 0 
                es_finde = resultado_prediccion['es_fin_de_semana']
                hay_clases = resultado_prediccion['hay_clases']

            # ---------------------------------------------------------
            # PASO 3: Insertar en Base de Datos
            # ---------------------------------------------------------
            # Usamos el procedimiento almacenado para guardar
            # Nota: Estoy mandando 'conteo_real' obtenido de la vista.
            # Si prefieres guardar el 'valor_predicho', cambia la variable abajo.
            
            sql_insertar = """
                SELECT * FROM sp_insertar_prediccion_con_evento(
                    %s, %s, %s, %s, %s
                );
            """
            
            # Parametros: id, hora, fecha, VALOR, severidad
            # OJO: Aquí estoy guardando la PREDICCIÓN (valor_predicho).
            # Si querías guardar el dato real de la vista, avísame.
            
            cursor.execute(sql_insertar, (
                id_interseccion,
                resultado_prediccion['hora_prediccion'], 
                resultado_prediccion['fecha_prediccion'],
                valor_predicho, 
                severidad_evento
            ))
            
            print(f"   ✅ Guardado: Predicción={valor_predicho} | Evento={severidad_evento}")
            conn.commit()

        cursor.close()
        conn.close()
        print("\n✅ Proceso Finalizado con Éxito.")
        return 1  # Retorna 1 indicando éxito
        
    except Exception as e:
        print(f"❌ Error Crítico: {e}")
        if conn: conn.close()
        return 0

# =====================================================================
# EJECUCIÓN DIRECTA
# =====================================================================
if __name__ == "__main__":
    ejecutar_accion()
