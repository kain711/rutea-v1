-- ================================================================
-- RUTEA — schema_funciones.sql
-- Ejecutar DESPUÉS de restaurar backup_rutea.sql
-- Contiene: tabla historial_predicciones, vista, funciones y
--           procedimiento que el sistema Python necesita en runtime.
-- Uso:
--   psql -U postgres -d rutea_db -f schema_funciones.sql
-- ================================================================

SET client_encoding = 'UTF8';
SELECT pg_catalog.set_config('search_path', 'public', false);

-- ================================================================
-- 1. TABLA historial_predicciones
--    Nueva — no está en backup_rutea.sql.
--    Almacena el resultado de cada predicción LSTM generada por
--    prediccion.py y migrada desde insertar_datos_bd.py.
-- ================================================================
CREATE TABLE IF NOT EXISTS public.historial_predicciones (
    prediccion_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    interseccion_id  BIGINT REFERENCES public.intersecciones(interseccion_id),
    fecha            DATE                     NOT NULL,
    hora             TIME                     NOT NULL,
    fecha_hora       TIMESTAMP WITH TIME ZONE NOT NULL,
    prediccion       INTEGER                  NOT NULL,
    severidad        INTEGER,
    es_fin_de_semana BOOLEAN,
    hay_clases       BOOLEAN,
    creado_en        TIMESTAMP WITH TIME ZONE DEFAULT now()
);

-- ================================================================
-- 2. VISTA vista_entrenamiento_lstm_2
--    Usada por bot_trafico.py (consulta con ventana de 3 horas)
--    y por obtener_datos_prediccion() para alimentar el modelo LSTM.
--
--    Factores HCM aplicados sobre el conteo base:
--      - meses 3 y 8 (vacaciones escolares) → × 0.90
--      - fines de semana (DOW 0=domingo, 6=sábado) → × 0.80
--    Los factores se multiplican si coinciden ambas condiciones.
--
--    severidad_pln = 0 siempre en la vista; prediccion.py inyecta
--    el valor real en Python antes de pasarle los datos al modelo.
-- ================================================================
CREATE OR REPLACE VIEW public.vista_entrenamiento_lstm_2 AS
SELECT
    s.interseccion_id,
    (s.fecha_aforo + c.hora_inicio)::TIMESTAMP AS fecha_completa,
    c.hora_inicio                               AS hora_del_dia,
    ROUND(
        SUM(c.cantidad)
        * CASE WHEN EXTRACT(MONTH FROM s.fecha_aforo) IN (3, 8)
               THEN 0.90 ELSE 1.0 END
        * CASE WHEN EXTRACT(DOW FROM s.fecha_aforo) IN (0, 6)
               THEN 0.80 ELSE 1.0 END
    )::INTEGER                                  AS conteo_simulado,
    (EXTRACT(DOW FROM s.fecha_aforo) IN (0, 6))          AS es_fin_de_semana,
    (EXTRACT(MONTH FROM s.fecha_aforo) NOT IN (3, 8))    AS hay_clases,
    0                                                     AS severidad_pln
FROM public.sesionesaforo s
JOIN public.conteodetalladotrafico c ON c.sesion_id = s.sesion_id
WHERE s.tipo_conteo = 'Vehicular'
GROUP BY s.interseccion_id, s.fecha_aforo, c.hora_inicio;

-- ================================================================
-- 3. FUNCIÓN obtener_datos_prediccion
--    Retorna las últimas 12 filas de la vista para la intersección,
--    ordenadas de más antiguo a más reciente (ventana LSTM de N_STEPS=12).
--
--    IMPORTANTE: prediccion.py renombra las columnas POR POSICIÓN:
--      df.columns = ['conteo_simulado','es_fin_de_semana','hay_clases','severidad_pln']
--    El orden de columnas en este RETURNS TABLE es crítico.
-- ================================================================
CREATE OR REPLACE FUNCTION public.obtener_datos_prediccion(
    p_interseccion_id INTEGER
)
RETURNS TABLE(
    conteo_simulado  INTEGER,
    es_fin_de_semana BOOLEAN,
    hay_clases       BOOLEAN,
    severidad_pln    INTEGER
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        sub.conteo_simulado,
        sub.es_fin_de_semana,
        sub.hay_clases,
        sub.severidad_pln
    FROM (
        SELECT
            v.conteo_simulado,
            v.es_fin_de_semana,
            v.hay_clases,
            v.severidad_pln,
            v.fecha_completa
        FROM public.vista_entrenamiento_lstm_2 v
        WHERE v.interseccion_id = p_interseccion_id
        ORDER BY v.fecha_completa DESC
        LIMIT 12
    ) sub
    ORDER BY sub.fecha_completa ASC;
$$;

-- ================================================================
-- 4. FUNCIÓN fn_estadistica_evolucion_diaria
--    Retorna el conteo vehicular total por hora para una fecha dada.
--    Llamada desde estadisticas.py → evolucion_trafico_dia()
--    Python espera columnas: hora (TIME), cantidad (INTEGER)
-- ================================================================
CREATE OR REPLACE FUNCTION public.fn_estadistica_evolucion_diaria(
    p_interseccion_id BIGINT,
    p_fecha           DATE
)
RETURNS TABLE(
    hora     TIME,
    cantidad INTEGER
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        c.hora_inicio             AS hora,
        SUM(c.cantidad)::INTEGER  AS cantidad
    FROM public.sesionesaforo s
    JOIN public.conteodetalladotrafico c ON c.sesion_id = s.sesion_id
    WHERE s.interseccion_id = p_interseccion_id
      AND s.fecha_aforo     = p_fecha
      AND s.tipo_conteo     = 'Vehicular'
    GROUP BY c.hora_inicio
    ORDER BY c.hora_inicio;
$$;

-- ================================================================
-- 5. FUNCIÓN fn_cantidad_detallada_vehiculos_hora
--    Retorna el conteo desglosado por tipo de vehículo para una hora.
--    Llamada desde estadisticas.py → obtener_datos_estadisticos()
-- ================================================================
CREATE OR REPLACE FUNCTION public.fn_cantidad_detallada_vehiculos_hora(
    p_interseccion_id BIGINT,
    p_hora            TIME
)
RETURNS TABLE(
    hora_inicio          TIME,
    hora_fin             TIME,
    nombre_tipo_vehiculo TEXT,
    cantidad             INTEGER
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        c.hora_inicio,
        c.hora_fin,
        t.nombre_sujeto           AS nombre_tipo_vehiculo,
        SUM(c.cantidad)::INTEGER  AS cantidad
    FROM public.sesionesaforo s
    JOIN public.conteodetalladotrafico c        ON c.sesion_id  = s.sesion_id
    JOIN public.mapeo_movimiento_interseccion m  ON m.mapeo_id  = c.mapeo_id
    JOIN public.tipos_sujeto_conteo t            ON t.sujeto_id = m.sujeto_id
    WHERE s.interseccion_id = p_interseccion_id
      AND s.tipo_conteo     = 'Vehicular'
      AND c.hora_inicio     = p_hora
    GROUP BY c.hora_inicio, c.hora_fin, t.nombre_sujeto
    ORDER BY c.hora_inicio, t.nombre_sujeto;
$$;

-- ================================================================
-- 6. FUNCIÓN fn_cantidad_detallada_vehiculos_diario
--    Retorna el conteo histórico completo por tipo de vehículo y hora.
--    Llamada desde estadisticas.py → distribucion_vehiculos()
--    Python espera: hora (TIME), nombre_tipo_vehiculo (TEXT), cantidad (INTEGER)
-- ================================================================
CREATE OR REPLACE FUNCTION public.fn_cantidad_detallada_vehiculos_diario(
    p_interseccion_id BIGINT
)
RETURNS TABLE(
    hora                 TIME,
    nombre_tipo_vehiculo TEXT,
    cantidad             INTEGER
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        c.hora_inicio             AS hora,
        t.nombre_sujeto           AS nombre_tipo_vehiculo,
        SUM(c.cantidad)::INTEGER  AS cantidad
    FROM public.sesionesaforo s
    JOIN public.conteodetalladotrafico c        ON c.sesion_id  = s.sesion_id
    JOIN public.mapeo_movimiento_interseccion m  ON m.mapeo_id  = c.mapeo_id
    JOIN public.tipos_sujeto_conteo t            ON t.sujeto_id = m.sujeto_id
    WHERE s.interseccion_id = p_interseccion_id
      AND s.tipo_conteo     = 'Vehicular'
    GROUP BY c.hora_inicio, t.nombre_sujeto
    ORDER BY c.hora_inicio, t.nombre_sujeto;
$$;

-- ================================================================
-- 7. FUNCIÓN fn_cantidad_detallada_movimiento_v
--    Retorna datos de movimiento vehicular para los KPIs de la interfaz.
--    Llamada desde estadisticas.py → movimiento_vehiculos() → kpi_vehiculos()
--
--    Python espera estas columnas (usadas en groupby y métricas):
--      hora_conteo, tipo_vehiculo, conteo,
--      nombre_via_origen, descripcion_movimiento, sentido_vehiculo
--
--    NOTA sobre nombre_via_origen y sentido_vehiculo:
--      El esquema actual no enlaza directamente cada mapeo_id con una
--      via de origen específica. Esta función usa las vias conectadas
--      a la intersección vía interseccionesvias; cada fila representa
--      la combinación (hora, tipo, via, movimiento).
--      Si en el futuro se agrega via_id a mapeo_movimiento_interseccion,
--      reemplazar el JOIN por ese campo directo.
-- ================================================================
CREATE OR REPLACE FUNCTION public.fn_cantidad_detallada_movimiento_v(
    p_interseccion_id BIGINT
)
RETURNS TABLE(
    hora_conteo            TIME,
    tipo_vehiculo          TEXT,
    conteo                 INTEGER,
    nombre_via_origen      TEXT,
    descripcion_movimiento TEXT,
    sentido_vehiculo       TEXT
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        c.hora_inicio                       AS hora_conteo,
        t.nombre_sujeto                     AS tipo_vehiculo,
        SUM(c.cantidad)::INTEGER            AS conteo,
        v.nombre                            AS nombre_via_origen,
        m.descripcion_movimiento,
        m.codigo_local                      AS sentido_vehiculo
    FROM public.sesionesaforo s
    JOIN public.conteodetalladotrafico c        ON c.sesion_id     = s.sesion_id
    JOIN public.mapeo_movimiento_interseccion m  ON m.mapeo_id     = c.mapeo_id
    JOIN public.tipos_sujeto_conteo t            ON t.sujeto_id   = m.sujeto_id
    JOIN public.interseccionesvias iv            ON iv.interseccion_id = s.interseccion_id
    JOIN public.vias v                           ON v.via_id       = iv.via_id
    WHERE s.interseccion_id = p_interseccion_id
      AND s.tipo_conteo     = 'Vehicular'
    GROUP BY
        c.hora_inicio,
        t.nombre_sujeto,
        v.nombre,
        m.descripcion_movimiento,
        m.codigo_local
    ORDER BY c.hora_inicio, t.nombre_sujeto;
$$;

-- ================================================================
-- 8. PROCEDIMIENTO fn_insertar_historial_prediccion
--    Inserta un registro de predicción en historial_predicciones.
--    Llamado desde insertar_datos_bd.py con:
--      CALL fn_insertar_historial_prediccion(%s,%s,%s,%s,%s,%s,%s,%s)
-- ================================================================
CREATE OR REPLACE PROCEDURE public.fn_insertar_historial_prediccion(
    p_interseccion_id  BIGINT,
    p_fecha            DATE,
    p_hora             TIME,
    p_fecha_hora       TIMESTAMP WITH TIME ZONE,
    p_prediccion       INTEGER,
    p_severidad        INTEGER,
    p_es_fin_de_semana BOOLEAN,
    p_hay_clases       BOOLEAN
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO public.historial_predicciones (
        interseccion_id,
        fecha,
        hora,
        fecha_hora,
        prediccion,
        severidad,
        es_fin_de_semana,
        hay_clases
    ) VALUES (
        p_interseccion_id,
        p_fecha,
        p_hora,
        p_fecha_hora,
        p_prediccion,
        p_severidad,
        p_es_fin_de_semana,
        p_hay_clases
    );
END;
$$;
