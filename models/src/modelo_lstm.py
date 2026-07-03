import numpy as np
import pandas as pd
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
from sklearn.preprocessing import MinMaxScaler

def preparar_datos_lstm(dataframe, look_back=12):
    """
    Transforma la serie temporal en ventanas para entrenamiento de la LSTM.
    look_back = 12 (3 horas de historia en pasos de 15 minutos)
    """
    # Usamos como features: conteo_simulado, es_fin_de_semana, hay_clases
    data_features = dataframe[['conteo_simulado', 'es_fin_de_semana', 'hay_clases']].values
    target = dataframe['conteo_simulado'].values
    
    X, y = [], []
    for i in range(len(data_features) - look_back):
        X.append(data_features[i:(i + look_back), :])
        y.append(target[i + look_back])
        
    return np.array(X), np.array(y)

def construir_modelo_lstm(input_shape):
    """
    Arquitectura de la red neuronal para RUTEA
    """
    model = Sequential([
        # Primera capa LSTM
        LSTM(units=64, return_sequences=True, input_shape=input_shape),
        Dropout(0.2),
        
        # Segunda capa LSTM (procesa la secuencia para extraer patrones profundos)
        LSTM(units=32, return_sequences=False),
        Dropout(0.2),
        
        # Capa densa de salida (Predicción del siguiente intervalo)
        Dense(units=1)
    ])
    
    model.compile(optimizer='adam', loss='mean_squared_error', metrics=['mae'])
    return model

# Ejemplo de uso con datos simulados si necesitas reentrenar rápido:
if __name__ == "__main__":
    print("🧠 Inicializando arquitectura RUTEA LSTM...")
    # Creamos un ejemplo dummy para verificar que compila perfectamente
    X_dummy = np.random.rand(100, 12, 3) # 100 muestras, 12 pasos de tiempo, 3 variables
    y_dummy = np.random.rand(100, 1)
    
    modelo = construir_modelo_lstm(input_shape=(12, 3))
    modelo.summary()
    print("✅ ¡Arquitectura de la red compilada con éxito!")