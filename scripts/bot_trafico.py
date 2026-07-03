import pandas as pd
from datetime import datetime, time, timedelta
import time as time_module
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from conexion import get_db_connection

INTERVALO_MINUTOS = 15  # Intervalo de consulta en minutos
HORA_INICIO = time(6, 0, 0)   # 06:00 AM
HORA_FIN = time(19, 30, 0)    # 07:30 PM

# Conexión a BD (Se crea una vez y se reutiliza)
engine = get_db_connection()

def obtener_datos_trafico():
    """
    Ejecuta la consulta de ventana deslizante (3 horas atrás).
    """
    #print(f"📡 [{datetime.now().strftime('%H:%M:%S')}] Consultando BD...")
    
    # Usamos la Opción 1 (SQL Directo) para que funcione YA sin crear funciones
    query = """
    SELECT *
    FROM vista_entrenamiento_lstm_2
    WHERE (fecha_completa + hora_del_dia) >= NOW() - INTERVAL '3 hours'
      AND (fecha_completa + hora_del_dia) <= NOW()
    ORDER BY fecha_completa, hora_del_dia ASC;
    """
    
    try:
        df = pd.read_sql(query, engine)
        
        if not df.empty:
            # AQUI VA TU LÓGICA DEL MODELO LSTM
            # prediccion = modelo.predict(df)
            #print(f"   ✅ Datos recuperados: {len(df)} filas.")
            #print(f"   📊 Último registro: {df.iloc[-1]['fecha_completa']} {df.iloc[-1]['hora_del_dia']}")
            # print(f"   🤖 Predicción: {prediccion}")
            pass
        else:
            #print("   ⚠️ La consulta no devolvió datos (¿Está vacía la vista en este horario?).")
            pass
            
    except Exception as e:
        print(f"   ❌ Error SQL: {e}")

def esperar_siguiente_intervalo():
    """
    Calcula cuántos segundos faltan para el próximo cuarto de hora exacto (:00, :15, :30, :45)
    para evitar que el script se descalibre.
    """
    ahora = datetime.now()
    
    # Calculamos el siguiente bloque de 15 min
    minutos_siguientes = (ahora.minute // INTERVALO_MINUTOS + 1) * INTERVALO_MINUTOS
    siguiente_ejecucion = ahora.replace(minute=0, second=0, microsecond=0) + timedelta(minutes=minutos_siguientes)
    
    segundos_espera = (siguiente_ejecucion - ahora).total_seconds()
    
    print(f"⏳ Esperando {int(segundos_espera)} seg para la siguiente ejecución ({siguiente_ejecucion.strftime('%H:%M:%S')})...")
    time_module.sleep(segundos_espera)

# --- 2. BUCLE PRINCIPAL ---
print("🚀 Iniciando Bot de Tráfico (06:00 - 19:30)")
print("------------------------------------------")

while True:
    ahora = datetime.now().time()
    
    # 1. VERIFICAMOS RANGO HORARIO
    if HORA_INICIO <= ahora <= HORA_FIN:
        # Estamos en horario laboral: EJECUTAR
        obtener_datos_trafico()
        
        # Esperar al siguiente intervalo exacto
        esperar_siguiente_intervalo()
        
    else:
        # Estamos fuera de horario (Noche)
        # Calculamos cuánto falta para las 6:00 AM de mañana (o de hoy si es madrugada)
        now_dt = datetime.now()
        
        if ahora > HORA_FIN:
            # Ya pasó la hora de salida, esperamos a mañana
            fecha_proxima = now_dt.date() + timedelta(days=1)
        else:
            # Es madrugada (antes de las 6), esperamos a hoy a las 6
            fecha_proxima = now_dt.date()
            
        proximo_inicio = datetime.combine(fecha_proxima, HORA_INICIO)
        segundos_dormir = (proximo_inicio - now_dt).total_seconds()
        
        print(f"🌙 Fuera de horario. Durmiendo hasta las {proximo_inicio}...")
        
        # Dormimos hasta las 6 AM (ahorramos CPU)
        time_module.sleep(segundos_dormir)

