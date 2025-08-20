"""
Configuración del sistema de control por voz
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/config.py
"""
import os

class Config:
    # Servidor FastAPI
    SERVER_PORT = 8000
    
    # Whisper Configuration
    WHISPER_MODEL = "openai/whisper-small"  # Cambiar a "medium" o "large" para mejor precisión
    LANGUAGE = "es"  # "es" para español, "en" para inglés, "auto" para detección automática
    MAX_TOKENS = 50  # Máximo tokens para transcripción
    
    # ROSBridge Configuration
    ROSBRIDGE_HOST = "127.0.0.1"  # IP de tu WSL2 (cambiar si es necesario)
    ROSBRIDGE_PORT = 9090
    ROSBRIDGE_URL = f"ws://{ROSBRIDGE_HOST}:{ROSBRIDGE_PORT}"
    
    # Logging
    LOG_LEVEL = "INFO"
    
    # Audio Configuration
    SAMPLE_RATE = 16000  # Sample rate esperado por Whisper
    MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB max de archivo de audio
    
    # Comandos soportados (expandir según necesidades)
    SUPPORTED_COMMANDS = [
        # Movimiento básico
        "adelante", "forward", "avanzar",
        "atras", "backward", "retroceder",
        "izquierda", "left", "girar izquierda",
        "derecha", "right", "girar derecha",
        "parar", "stop", "detener",
        
        # Exploración
        "explorar", "explore", "mapear",
        "pausar exploracion", "pause exploration",
        "continuar exploracion", "continue exploration",
        
        # Estado
        "estado", "status",
        "donde estas", "where are you", "posicion",
        
        # Sistema
        "reiniciar", "restart",
        "apagar", "shutdown"
    ]
    
    @classmethod
    def get_wsl_ip(cls):
        """Obtener IP de WSL2 automáticamente (opcional)"""
        try:
            import subprocess
            result = subprocess.run(
                ["wsl", "hostname", "-I"], 
                capture_output=True, 
                text=True
            )
            wsl_ip = result.stdout.strip().split()[0]
            return wsl_ip
        except:
            return cls.ROSBRIDGE_HOST