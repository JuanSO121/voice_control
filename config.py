"""
Configuración del sistema de control por voz con IA
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/config.py
"""
import os

class Config:
    # Servidor FastAPI
    SERVER_PORT = 8000
    
    # Whisper Configuration
    WHISPER_MODEL = "openai/whisper-small"
    LANGUAGE = "es"
    MAX_TOKENS = 50
    
    # ROSBridge Configuration
    ROSBRIDGE_HOST = "127.0.0.1"
    ROSBRIDGE_PORT = 9090
    ROSBRIDGE_URL = f"ws://{ROSBRIDGE_HOST}:{ROSBRIDGE_PORT}"
    
    # 🆕 Gemini AI Configuration
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL = "gemini-2.0-flash"
    GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
    GEMINI_MAX_TOKENS = 150
    GEMINI_TEMPERATURE = 0.7  # Creatividad de respuestas (0.0-1.0)
    
    # Logging
    LOG_LEVEL = "INFO"
    
    # Audio Configuration
    SAMPLE_RATE = 16000
    MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB max
    
    # 🆕 IA Classification Thresholds
    COMMAND_CONFIDENCE_THRESHOLD = 0.7  # Mínima confianza para comandos
    AI_RESPONSE_REQUIRED_THRESHOLD = 0.5  # Cuándo generar respuesta IA
    
    # Comandos soportados (expandidos con IA)
    SUPPORTED_COMMANDS = [
        # Movimiento básico
        "adelante", "forward", "avanzar", "muévete adelante",
        "atrás", "backward", "retroceder", "ve hacia atrás", 
        "izquierda", "left", "girar izquierda", "voltea a la izquierda",
        "derecha", "right", "girar derecha", "voltea a la derecha",
        "parar", "stop", "detener", "alto", "quieto",
        
        # Exploración y navegación
        "explorar", "explore", "mapear", "mapping", "buscar",
        "pausar exploración", "pause exploration", "para de explorar",
        "continuar exploración", "continue exploration", "sigue explorando",
        "terminar exploración", "finish exploration", "completar mapa",
        
        # Estado e información
        "estado", "status", "cómo estás", "qué haces",
        "dónde estás", "where are you", "posición", "ubicación",
        "mostrar mapa", "show map", "información del mapa",
        
        # Control de velocidad
        "más rápido", "faster", "acelera", "speed up",
        "más lento", "slower", "desacelera", "slow down",
        "velocidad normal", "normal speed", "velocidad media",
        
        # Sistema y ayuda
        "ayuda", "help", "comandos", "qué puedes hacer",
        "reiniciar", "restart", "reset",
        "modo manual", "manual mode",
        "modo automático", "automatic mode"
    ]
    
    # 🆕 Respuestas predefinidas para casos comunes
    DEFAULT_RESPONSES = {
        "greeting": [
            "¡Hola! Soy tu robot explorador. ¿En qué puedo ayudarte?",
            "¡Saludos! Estoy listo para explorar. ¿Qué quieres que haga?",
            "¡Hola! ¿Vamos a explorar juntos?"
        ],
        "command_not_understood": [
            "No entendí ese comando. Puedes decir cosas como 'avanzar', 'explorar' o 'estado'.",
            "¿Podrías repetir? Los comandos que mejor entiendo son de movimiento y exploración.",
            "No reconocí ese comando. Di 'ayuda' para ver qué puedo hacer."
        ],
        "robot_error": [
            "Tuve un problema ejecutando ese comando. ¿Intentamos de nuevo?",
            "Algo salió mal. ¿Puedes verificar la conexión con el robot?",
            "No pude completar esa acción. ¿Todo está funcionando bien?"
        ]
    }
    
    @classmethod
    def validate_ai_config(cls) -> bool:
        """Validar configuración de IA"""
        if not cls.GEMINI_API_KEY:
            print("⚠️ GEMINI_API_KEY no configurada. Funcionalidad IA limitada.")
            return False
        
        if len(cls.GEMINI_API_KEY) < 20:  # API keys de Google son más largas
            print("⚠️ GEMINI_API_KEY parece inválida.")
            return False
            
        return True
    
    @classmethod
    def get_wsl_ip(cls):
        """Obtener IP de WSL2 automáticamente"""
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