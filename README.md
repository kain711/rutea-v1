# RUTEA — Sistema Inteligente de Predicción Vial para Cuenca 🚦

<p align="center">
  <img src="assets/logo_rutea.png" alt="RUTEA Logo" width="280">
</p>

<p align="center">
  <b>Ruteo Urbano Temporal Estratégico Azuayo</b><br>
  <i>Modelado Predictivo de la Congestión Vehicular en Cuenca Mediante Arquitectura de Datos Híbrida y Deep Learning</i>
</p>

<p align="center">
  <a href="https://rutea-cuenca.streamlit.app/">
    <img src="https://static.streamlit.io/badges/streamlit_badge_black_white.svg" alt="Streamlit App">
  </a>
  <img src="https://img.shields.io/badge/License-GPL%20v3-blue.svg" alt="License GPL v3">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue" alt="Python Version">
</p>

---

## 📺 Pitch del Proyecto (Video)

RUTEA participó en el Concurso Nacional de Proyectos de Innovación. Puedes ver el video pitch completo del proyecto haciendo clic en la imagen a continuación:

<p align="center">
  <a href="https://www.youtube.com/watch?v=DYwRiCTXfBI" target="_blank">
    <img src="https://img.youtube.com/vi/DYwRiCTXfBI/maxresdefault.jpg" alt="RUTEA Pitch Video" width="560" style="border-radius: 8px; box-shadow: 0 4px 8px rgba(0,0,0,0.2);">
  </a>
</p>

---

## 📖 Descripción del Sistema

RUTEA es una plataforma de análisis y estimación de tráfico en tiempo real diseñada para intersecciones críticas en la ciudad de **Cuenca, Ecuador**. El sistema combina:

1. **Datos de Aforo Histórico**: Recopilados mediante conteos reales en campo.
2. **Deep Learning (LSTM)**: Para predecir el comportamiento del flujo vehicular a 15 minutos en el futuro basándose en series temporales.
3. **Procesamiento de Lenguaje Natural (PLN/NLP)**: Para analizar reportes viales locales desde MongoDB (noticias viales, redes sociales) y clasificar incidentes en severidad (Leve, Moderado, Crítico) inyectándolos dinámicamente al predictor.

---

## 🏗️ Arquitectura de Datos

El flujo del sistema se basa en una arquitectura híbrida donde los datos históricos e incidentes en tiempo real convergen para alimentar la red neuronal:

<p align="center">
  <img src="assets/arquitectura_rutea.png" alt="Arquitectura del Sistema RUTEA" width="700">
</p>

### 📡 Ingesta y Clasificación de Noticias (n8n + NLP)
El scraping automático de noticias viales y reportes viales por sectores se ejecuta mediante un flujo en **n8n**, el cual filtra reportes mediante la API de Perplexity y los inyecta en MongoDB. Luego, el clasificador NLP de RUTEA lee estos datos y les asigna su nivel de severidad:

<p align="center">
  <img src="assets/automatizacion_n8n.png" alt="Flujo de Automatización n8n" width="700">
</p>

---

## 🛠️ Instalación y Configuración Local

### Requisitos Previos
* **Python 3.11+**
* **PostgreSQL 14+**
* **MongoDB Atlas** (con colección de noticias viales)

### Paso 1: Clonar y Preparar el Entorno
```bash
git clone <url-del-repositorio>
cd rutea-v1
```

Crear e inicializar el entorno virtual de Python:
```bash
python -m venv venv
# En Windows:
venv\Scripts\activate
# En Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### Paso 2: Configurar la Base de Datos
1. Crea una base de datos PostgreSQL local o remota.
2. Restaura las tablas del proyecto usando el backup provisto:
   ```bash
   pg_restore -U tu_usuario -d tu_bd database/backup_rutea.sql
   ```
3. Ejecuta las vistas y funciones almacenadas requeridas en runtime:
   ```bash
   psql -U tu_usuario -d tu_bd -f database/schema_funciones.sql
   ```

### Paso 3: Configurar Secretos (`secrets.toml`)
Crea el archivo `.streamlit/secrets.toml` con las credenciales de tus bases de datos:
```toml
DATABASE_URL = "postgresql://usuario:contrasena@host:5432/nombre_bd"
MONGO_URI = "mongodb+srv://usuario:contrasena@cluster.mongodb.net/"
```

### Paso 4: Ejecutar la Aplicación
```bash
streamlit run inicio.py
```

---

## 🚦 Puntos Viales Piloto Monitoreados

El modelo de red neuronal está calibrado y cuenta con arquitecturas LSTM específicas para las siguientes intersecciones en Cuenca:

| ID | Intersección |
|---|---|
| **7** | Avenida Las Américas y De las Laderas |
| **8** | Avenida Gonzáles Suárez y Avenida Guapondelig |
| **9** | Sebastián de Benalcázar y Del Chorro |
| **10** | Sebastián de Benalcázar y Avenida España |
| **11** | Calle Vieja y Avenida Elia Liut |
| **12** | Puente Fabián Alarcón |

---

## 📄 Licencia

Este proyecto está licenciado bajo la **Licencia Pública General de GNU v3 (GPL v3)**. Consulta el archivo [LICENSE](LICENSE) para más detalles.
