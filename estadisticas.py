# estadisticas.py
import streamlit as st
import pandas as pd
import plotly.express as px
from conexion import get_db_connection
import datetime
import altair as alt

def obtener_datos_estadisticos(id_interseccion,hora):
    
    #Consulta la BD postgesql usando la funcion almacenada
    conn=get_db_connection()
    if not conn:
        return pd.DataFrame()
    #consulta sql directa a la funcion 
    query="""
    SELECT * FROM fn_cantidad_detallada_vehiculos_hora(%s,%s);
    """
    try:
        df=pd.read_sql(query,conn,params=(id_interseccion,hora))
        conn.close()
        if df.empty:
            st.warning("No hay datos disponibles para la interseccion y hora seleccionada")
            return pd.DataFrame()
        #formateo para el grafico
        return df
      
    except Exception as e:
        st.error(f"Error SQL: {e}")
        return pd.DataFrame()
#**********************************************************************************************************

def datos_grafico_lineas(df_input):
    try:
        # 1. Generamos los horarios matemáticamente
        
        # Ajuste de Zona Horaria (Manual UTC-5 para Streamlit Cloud)
        # Usar hora local del servidor. Configurar TZ=America/Guayaquil en el entorno.
        ahora = datetime.datetime.now()
        
        # Pandas crea una secuencia de fechas perfecta hacia atrás
        periods=12
        tiempos_calculados = pd.date_range(end=ahora, periods=periods, freq='15min')

        # 2. Creamos el DataFrame exclusivo para el gráfico
        chart_data = pd.DataFrame({
            'Hora': tiempos_calculados,
            'Vehículos': df_input['conteo_simulado'].values # Usamos tus datos limpios
            })

        # 3. Gráfico con Altair (Eje X formateado como Hora)
        grafico = alt.Chart(chart_data).mark_line(
            point=True,
            color='#FF4B4B',
            strokeWidth=3
        ).encode(
            x=alt.X('Hora:T', axis=alt.Axis(format='%H:%M', title='Hora')), # %H:%M muestra 10:30
            y=alt.Y('Vehículos:Q', scale=alt.Scale(zero=False)),
            tooltip=[
                alt.Tooltip('Hora:T', format='%H:%M'), 
                alt.Tooltip('Vehículos')
            ]
        ).properties(
            height=300
        )

        st.altair_chart(grafico, use_container_width=True)

    except Exception as e:
        st.error(f"Error al graficar tendencia: {e}")

def evolucion_trafico_dia(id_interseccion, fecha):
    conn = get_db_connection()
    if not conn:
        return None
    
    # Aseguramos que 'fecha' y 'hoy' sean del mismo tipo (date)
    hoy = datetime.date.today()
    
    # Corregir comparación: fecha (date) vs hoy (date)
    if fecha == hoy:
        # Si es hoy, mostramos ayer (para tener datos completos o lo que sea la lógica deseada)
        fecha = hoy - datetime.timedelta(days=1)

    if fecha > hoy:
        st.error("La fecha seleccionada es mayor a la fecha actual")
        return None
        
    # Convertimos a string para la SQL
    fecha_str = fecha.strftime('%Y-%m-%d')
    query = f"SELECT * FROM fn_estadistica_evolucion_diaria({id_interseccion},'{fecha_str}');"

    try:
        df = pd.read_sql(query, conn)
        conn.close()
        
        if df.empty:
            st.warning("No hay datos disponibles para la intersección y fecha seleccionada")
            return None
        
        # 1. PREPARACIÓN
        # Convertimos la hora a texto para asegurar el orden correcto en el eje X
        df['hora_str'] = df['hora'].astype(str)

        # 2. DISEÑO DEL GRÁFICO
        grafico = alt.Chart(df).mark_line(point=True).encode(
            x=alt.X('hora_str', title='Hora'), 
            y=alt.Y('cantidad', title='Vehículos'), # Asegúrate que la columna de BD se llame 'cantidad'
            tooltip=['hora_str', 'cantidad'] 
        ).properties(
            title=f"Evolución del Tráfico ({fecha})"
        )

        # 3. MOSTRAR EN STREAMLIT
        st.altair_chart(grafico, use_container_width=True)
        
        # 4. RETORNAR (Opcional)
        # Ahora sí devolvemos el df por si lo necesitas para otra cosa,
        # pero ya después de haber dibujado.
        return df 
      
    except Exception as e:
        st.error(f"Error SQL: {e}")
        if conn: conn.close() # Aseguramos cerrar si hubo error
        return None

def calcular_picos_por_jornada(df):
    """
    Recibe el DataFrame de evolución diaria (columnas: 'hora', 'cantidad')
    Devuelve un diccionario con el pico de cada jornada.
    """
    if df is None or df.empty:
        return None

    # Definimos los cortes de horario
    # Mañana: 06:00 a 11:59
    # Tarde:  12:00 a 16:59
    # Noche:  17:00 en adelante
    hora_corte_tarde = datetime.time(12, 0, 0)
    hora_corte_noche = datetime.time(17, 0, 0)

    # Convertimos la columna hora a objeto time (por si viene como string)
    # Si ya viene como time desde SQL, esta línea no hace daño.
    # df['hora'] ya debería ser time object gracias a pd.read_sql
    
    # Filtramos los sub-dataframes
    df_manana = df[df['hora'] < hora_corte_tarde]
    df_tarde  = df[(df['hora'] >= hora_corte_tarde) & (df['hora'] < hora_corte_noche)]
    df_noche  = df[df['hora'] >= hora_corte_noche]

    # Función auxiliar para obtener el maximo de un trozo
    def obtener_max(sub_df):
        if sub_df.empty:
            return ("--:--", 0) # Si no hay datos (ej: aun no es de noche)
        
        # Encuentra la fila con el conteo máximo
        fila_max = sub_df.loc[sub_df['cantidad'].idxmax()]
        # Retorna (Hora en texto, Cantidad)
        return (str(fila_max['hora'])[:5], fila_max['cantidad'])

    return {
        "manana": obtener_max(df_manana),
        "tarde":  obtener_max(df_tarde),
        "noche":  obtener_max(df_noche)
    }
def distribucion_vehiculos(id_interseccion):
    conn = get_db_connection()
    if not conn:
        return None
    
    query = f"SELECT * FROM fn_cantidad_detallada_vehiculos_diario({id_interseccion});"
    try:
        df=pd.read_sql(query,conn)
        conn.close()
        if df.empty:
            st.warning('No hay datos disponibles para la interseccion seleccionada ❌')
            return None
        #formateo para el grafio
        #pasamos la hora a datetime
        df['hora']=pd.to_datetime(df['hora'],format='%H:%M:%S')
        #agregamos la columna hora_str para el grafico
        df['hora_str']=df['hora'].dt.strftime('%H:%M')
        #sumar los conteos por tipo de vehiculo
        df_sumado=df.groupby('nombre_tipo_vehiculo')['cantidad'].sum()
        #graficar
        base = alt.Chart(df_sumado.reset_index()).encode(
            theta=alt.Theta("cantidad", stack=True)
        )

        pie = base.mark_arc(outerRadius=120).encode(
            color=alt.Color("nombre_tipo_vehiculo", legend=alt.Legend(title="Tipo de Vehículo")),
            order=alt.Order("cantidad", sort="descending"),
            tooltip=["nombre_tipo_vehiculo", "cantidad"]
        )

        text = base.mark_text(radius=140).encode(
            text=alt.Text("cantidad", format="d"),
            order=alt.Order("cantidad", sort="descending"),
            color=alt.value("black")  
        )

        grafico_final = (pie + text).properties(
            title='Distribución de Vehículos por Tipo'
        )
        
        st.altair_chart(grafico_final, use_container_width=True)
    except Exception as e:
        st.error(f"Error SQL {e}")
        if conn: conn.close()
        return None 
    
def movimiento_vehiculos(id_interseccion):
    conn = get_db_connection()
    if not conn:
        return None
    
    query = f"SELECT * FROM fn_cantidad_detallada_movimiento_v({id_interseccion});"
    try:
        df=pd.read_sql(query,conn)
        conn.close()
        if df.empty:
            st.warning('No hay datos disponibles para la interseccion seleccionada ❌')
            return None
        #formateo para el grafio
        #agregamos la columna hora_str para el grafico
        # Convertimos a string y tomamos los primeros 5 caracteres (HH:MM)
        # Esto maneja tanto objetos datetime.time como strings
        df['hora_str'] = df['hora_conteo'].astype(str).str.slice(0, 5)
        return df
        
    except Exception as e:
        st.error(f"Error SQL {e}")
        if conn: conn.close()
        return None 
def kpi_vehiculos(id_interseccion):
  df=movimiento_vehiculos(id_interseccion)
  if df is not None:
    df['hora_datetime'] = pd.to_datetime(df['hora_str'], format='%H:%M')
    # Extraer solo la hora como número para facilitar la categorización
    df['hora_num'] = df['hora_datetime'].dt.hour + df['hora_datetime'].dt.minute/60
    bins=[6,12,17,19.5]
    labels=['Mañana','Tarde','Noche']
    df['periodo']=pd.cut(df['hora_num'],bins=bins,labels=labels,right=False)
    for tipo in df['tipo_vehiculo'].unique():
      st.markdown(f"#### HORAS PICO DE 🚘 {tipo}")
      st.markdown("---")
      
      df_tipo = df[df['tipo_vehiculo'] == tipo]
      
      # Creamos 3 columnas para Mañana, Tarde, Noche
      # Acabado simple y ordenado
      c1, c2, c3 = st.columns(3)
      columnas = [c1, c2, c3]
      periodos = ['Mañana', 'Tarde', 'Noche']
      iconos = ['🌅', '☀️', '🌙']
      
      for i, periodo in enumerate(periodos):
        with columnas[i]:
            st.markdown(f"**{iconos[i]} {periodo}**")
            df_periodo = df_tipo[df_tipo['periodo'] == periodo]
            
            if len(df_periodo) > 0:
                top3 = df_periodo.groupby('hora_str')['conteo'].sum().nlargest(3)
                for hora, conteo in top3.items():
                    st.metric(label=f"Hora: {hora}", value=f"{int(conteo)}")
            else:
                st.caption("Sin datos")
      
      st.write("") # Espaciado vertical extra entre tipos  
    st.divider()
      ##**************Analisis de comportamiento**************
      #----------------Que via es la que satura la interseccion?----------------------
    st.markdown('#### 🚛 Dinámica y Comportamiento del Cruce')
    st.markdown("---")
      #A.Carga por via de origen(Quien trae mas vehiculos?)
    df_origen=df.groupby('nombre_via_origen')['conteo'].sum().reset_index()
    df_origen=df_origen.sort_values(by='conteo',ascending=False)
      # B. Tipos de Maniobra (¿Giran o siguen recto?)
    df_maniobra = df.groupby('descripcion_movimiento')['conteo'].sum().reset_index()
    df_maniobra = df_maniobra.sort_values(by='conteo', ascending=False)
      #C. Sentido de circulacion
    df_sentido=df.groupby('sentido_vehiculo')['conteo'].sum().reset_index()
    df_sentido=df_sentido.sort_values(by='conteo',ascending=False)

    #mostrar datos
    col1,col2,col3=st.columns(3)
    with col1:
        if not df_origen.empty:
            top_via=df_origen.iloc[0]['nombre_via_origen']#quien envia mas vehiculos
            total_via=df_origen.iloc[0]['conteo']
            st.metric("🛣️ Via más saturada ",top_via,f"{total_via} veh.")
    with col2:
        if not df_maniobra.empty:
            top_mov = df_maniobra.iloc[0]['descripcion_movimiento']
            total_mov = df_maniobra.iloc[0]['conteo']
            st.metric("🔱 Movimiento Principal", top_mov, f"{total_mov} veh.")

    # KPI 3: Flujo Dominante
    with col3:
        if not df_sentido.empty:
            top_sent = df_sentido.iloc[0]['sentido_vehiculo']
            st.metric("🔄 Flujo Dominante", top_sent)
    st.divider()
    # --- 3. GRÁFICOS DETALLADOS ---
    c_izq, c_der = st.columns(2)

    # Gráfico A: Barras Horizontales (Vías de Origen)
    with c_izq:
        st.caption("**Distribución de Carga por Calle de Origen**")
        grafico_vias = alt.Chart(df_origen).mark_bar().encode(
            x=alt.X('conteo', title='Total Vehículos'),
            y=alt.Y('nombre_via_origen', sort='-x', title='Vía'), # '-x' ordena descendente
            color=alt.value('#3498db'), # Azul corporativo
            tooltip=['nombre_via_origen', 'conteo']
        )
        st.altair_chart(grafico_vias, use_container_width=True)

    # Gráfico B: Donut (Maniobras)
    with c_der:
        st.caption("**Tipos de Maniobras Realizadas**")
        base = alt.Chart(df_maniobra).encode(theta=alt.Theta("conteo", stack=True))
        pie = base.mark_arc(innerRadius=60).encode(
            color=alt.Color("descripcion_movimiento", legend=alt.Legend(title="Acción")),
            order=alt.Order("conteo", sort="descending"),
            tooltip=["descripcion_movimiento", "conteo"]
        )
        text = base.mark_text(radius=85).encode(
            text="conteo",
            order=alt.Order("conteo", sort="descending"),
            color=alt.value("black")  
        )
        st.altair_chart(pie + text, use_container_width=True)
    st.divider()
    st.subheader("🚛 Análisis de Transporte Pesado")
    
    col1, col2 = st.columns(2)

    # --- 1. CALLE CON MÁS CAMIONES ---
    with col1:
        # Filtramos solo camiones
        df_camiones = df[df['tipo_vehiculo'] == 'CAMIONES'] # Ajusta el nombre si en tu BD es 'PESADOS'
        
        if not df_camiones.empty:
            # Agrupamos por calle y sumamos
            ranking = df_camiones.groupby('nombre_via_origen')['conteo'].sum().sort_values(ascending=False)
            
            calle_top = ranking.index[0]      # Nombre de la calle
            total = ranking.iloc[0]           # Cantidad
            
            st.metric("🚛 Ruta de Carga (Camiones)", calle_top, f"{total} detectados")
        else:
            st.metric("🚛 Ruta de Carga (Camiones)", "Sin datos", "0")

    # --- 2. CALLE CON MÁS BUSES ---
    with col2:
        # Filtramos solo buses
        df_buses = df[df['tipo_vehiculo'] == 'BUSES'] # Ajusta el nombre si en tu BD es 'BUS'
        
        if not df_buses.empty:
            ranking = df_buses.groupby('nombre_via_origen')['conteo'].sum().sort_values(ascending=False)
            
            calle_top = ranking.index[0]
            total = ranking.iloc[0]
            
            st.metric("🚌 Ruta de Transporte (Buses)", calle_top, f"{total} detectados")
        else:
            st.metric("🚌 Ruta de Transporte (Buses)", "Sin datos", "0")

      
    
    