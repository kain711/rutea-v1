CREATE DATABASE rutea_metadata;
USE rutea_metadata;

-- 1. Tabla de Intersecciones (Tus 6 puntos piloto de Cuenca)
CREATE TABLE intersecciones (
    id_interseccion INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    latitud DECIMAL(10, 8),
    longitud DECIMAL(10, 8),
    descripcion VARCHAR(255)
);

-- 2. Historial de Tráfico (Conteo real cada 15 minutos)
CREATE TABLE historial_trafico (
    id_registro BIGINT AUTO_INCREMENT PRIMARY KEY,
    id_interseccion INT,
    fecha_hora DATETIME NOT NULL,
    conteo_real INT NOT NULL,
    FOREIGN KEY (id_interseccion) REFERENCES intersecciones(id_interseccion)
);

-- 3. Registro de Incidentes procesados por PLN
CREATE TABLE incidentes_pln (
    id_incidente INT AUTO_INCREMENT PRIMARY KEY,
    id_interseccion INT,
    fecha_hora DATETIME NOT NULL,
    texto_reporte TEXT,
    severidad INT CHECK (severidad IN (1, 2, 3)), -- 1: Congestión, 2: Cierre, 3: Accidente
    FOREIGN KEY (id_interseccion) REFERENCES intersecciones(id_interseccion)
);

-- 4. LA VISTA CRÍTICA: vista_entrenamiento_lstm
-- Aquí unimos todo y aplicamos los factores del 58% de calibración base, clases y fin de semana
CREATE OR REPLACE VIEW vista_entrenamiento_lstm AS
SELECT 
    ht.id_registro,
    ht.id_interseccion,
    ht.fecha_hora,
    -- Variables estacionales binarias
    IF(WEEKDAY(ht.fecha_hora) IN (5,6), 1, 0) AS es_fin_de_semana,
    -- Suponiendo periodo lectivo estándar (puedes ajustar los meses según Cuenca)
    IF(MONTH(ht.fecha_hora) NOT IN (7, 8), 1, 0) AS hay_clases,
    
    -- Lógica del Conteo Simulado Calibrado (Ajuste base + Impacto relativo del incidente)
    ROUND(
        (ht.conteo_real * 0.42) * -- Corregimos la sobreestimación del 58% del HCM (100% - 58% = 42%)
        CASE 
            WHEN inc.severidad = 1 THEN 0.97  -- Reducción del 3% por congestión
            WHEN inc.severidad = 2 THEN 0.43  -- Reducción del 57% por desvíos/cierres
            WHEN inc.severidad = 3 THEN 0.19  -- Reducción del 81% por accidentes
            ELSE 1.0 
        END *
        CASE WHEN WEEKDAY(ht.fecha_hora) IN (5,6) THEN 0.80 ELSE 1.0 END * -- -20% fin de semana
        CASE WHEN MONTH(ht.fecha_hora) IN (7, 8) THEN 0.90 ELSE 1.0 END    -- -10% vacaciones escolar
    ) AS conteo_simulado
FROM historial_trafico ht
LEFT JOIN incidentes_pln inc 
    ON ht.id_interseccion = inc.id_interseccion 
    AND ht.fecha_hora BETWEEN inc.fecha_hora AND DATE_ADD(inc.fecha_hora, INTERVAL 1 HOUR);