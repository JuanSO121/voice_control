"""
Servidor FastAPI para control por voz con IA integrada
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/app.py
"""
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
import uvicorn
import os
from pathlib import Path
import logging
from pydub import AudioSegment
import tempfile

# Importar servicios propios
from whisper_service import WhisperService
from ros_bridge import ROSBridge
from config import Config
from gemini_service import GeminiService
from command_processor import CommandProcessor

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Voice Control Server with AI", version="2.0.0")

# Inicializar servicios
whisper_service = WhisperService()
ros_bridge = ROSBridge()

# 🆕 Inicializar servicios de IA
try:
    gemini_service = GeminiService()
    command_processor = CommandProcessor(gemini_service, ros_bridge)
    ai_enabled = True
    logger.info("🧠 Servicios de IA inicializados correctamente")
except Exception as e:
    logger.warning(f"⚠️ Error inicializando IA: {e}")
    gemini_service = None
    command_processor = None
    ai_enabled = False

# Servir archivos estáticos
app.mount("/static", StaticFiles(directory="static"), name="static")

# Crear directorio temporal si no existe
temp_dir = Path("temp")
temp_dir.mkdir(exist_ok=True)

def convert_audio_to_wav(input_path: str, output_path: str) -> bool:
    """
    Convierte cualquier formato de audio a WAV usando pydub/FFmpeg
    """
    try:
        # Cargar el audio (pydub detecta automáticamente el formato)
        audio = AudioSegment.from_file(input_path)
        
        # Convertir a mono y ajustar frecuencia de muestreo si es necesario
        if audio.channels > 1:
            audio = audio.set_channels(1)  # Convertir a mono
        
        # Whisper funciona mejor con 16kHz
        if audio.frame_rate != 16000:
            audio = audio.set_frame_rate(16000)
        
        # Exportar como WAV
        audio.export(output_path, format="wav")
        logger.info(f"Audio convertido exitosamente: {input_path} -> {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error convirtiendo audio: {e}")
        return False

@app.get("/", response_class=HTMLResponse)
async def read_root():
    """Página principal con interfaz de grabación"""
    try:
        with open("static/index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(
            content="<h1>Error: No se encontró el archivo index.html en static/</h1>",
            status_code=404
        )

@app.post("/upload_audio")
async def upload_audio(file: UploadFile = File(...)):
    """Procesar archivo de audio subido con IA"""
    try:
        # Validar tipo de archivo
        if not file.content_type.startswith("audio/"):
            raise HTTPException(status_code=400, detail="El archivo debe ser de audio")
        
        # Crear archivos temporales
        temp_input = temp_dir / f"input_{file.filename}"
        temp_wav = temp_dir / f"converted_{Path(file.filename).stem}.wav"
        
        try:
            # Guardar archivo original
            with open(temp_input, "wb") as buffer:
                content = await file.read()
                buffer.write(content)
            
            # Convertir a WAV si no es WAV
            if not file.filename.lower().endswith('.wav'):
                if not convert_audio_to_wav(str(temp_input), str(temp_wav)):
                    raise HTTPException(status_code=500, detail="Error convirtiendo audio")
                audio_file = str(temp_wav)
            else:
                audio_file = str(temp_input)
            
            # Procesar con Whisper
            logger.info(f"Procesando audio con Whisper: {audio_file}")
            text = whisper_service.transcribe_audio(audio_file)
            logger.info(f"Transcripción obtenida: {text}")
            
            # 🆕 Procesar con IA si está disponible
            if ai_enabled and command_processor:
                ai_result = command_processor.process_voice_input(text)
                
                return JSONResponse({
                    "success": True,
                    "transcription": text,
                    "ai_classification": ai_result.get("type", "unknown"),
                    "confidence": ai_result.get("confidence", 0.0),
                    "robot_command_sent": ai_result.get("ros_sent", False),
                    "ai_response": ai_result.get("ai_response", ""),
                    "processing_method": ai_result.get("method", "ai_integrated"),
                    "message": f"Procesado con IA: '{text}'"
                })
            else:
                # Fallback: envío directo a ROS2 sin IA
                success = ros_bridge.send_voice_command(text)
                return JSONResponse({
                    "success": True,
                    "transcription": text,
                    "ros_sent": success,
                    "message": f"Comando procesado (sin IA): '{text}'"
                })
            
        finally:
            # Limpiar archivos temporales
            for temp_file in [temp_input, temp_wav]:
                if temp_file.exists():
                    os.remove(temp_file)
        
    except Exception as e:
        logger.error(f"Error en upload_audio: {e}")
        return JSONResponse({
            "success": False,
            "error": str(e)
        }, status_code=500)

@app.post("/process_audio_blob")
async def process_audio_blob(file: UploadFile = File(...)):
    """Procesar audio grabado desde el navegador con IA integrada"""
    try:
        logger.info("Procesando blob de audio con IA...")
        
        # Crear archivos temporales con nombres únicos
        temp_webm = temp_dir / f"recorded_audio_{os.getpid()}.webm"
        temp_wav = temp_dir / f"converted_audio_{os.getpid()}.wav"
        
        try:
            # Guardar blob WebM
            with open(temp_webm, "wb") as buffer:
                content = await file.read()
                buffer.write(content)
            
            logger.info(f"Archivo WebM guardado: {temp_webm} ({len(content)} bytes)")
            
            # Convertir WebM a WAV
            if not convert_audio_to_wav(str(temp_webm), str(temp_wav)):
                raise HTTPException(status_code=500, detail="Error convirtiendo WebM a WAV")
            
            # Verificar que el archivo WAV se creó correctamente
            if not temp_wav.exists() or temp_wav.stat().st_size == 0:
                raise HTTPException(status_code=500, detail="El archivo WAV convertido está vacío")
            
            logger.info(f"Archivo WAV creado: {temp_wav} ({temp_wav.stat().st_size} bytes)")
            
            # Procesar con Whisper
            logger.info("Enviando a Whisper para transcripción...")
            text = whisper_service.transcribe_audio(str(temp_wav))
            logger.info(f"Transcripción obtenida: '{text}'")
            
            if not text or text.strip() == "":
                logger.warning("Whisper devolvió texto vacío")
                text = "[No se detectó habla]"
            
            # 🆕 Procesamiento inteligente con IA
            if ai_enabled and command_processor:
                ai_result = command_processor.process_voice_input(text)
                
                return JSONResponse({
                    "success": True,
                    "transcription": text,
                    "ai_classification": ai_result.get("type", "unknown"),
                    "confidence": ai_result.get("confidence", 0.0),
                    "robot_command_sent": ai_result.get("ros_sent", False),
                    "ai_response": ai_result.get("ai_response", ""),
                    "processing_method": ai_result.get("method", "ai_integrated"),
                    "message": f"Procesado con IA: '{text}'"
                })
            else:
                # Fallback: envío directo sin IA
                success = ros_bridge.send_voice_command(text)
                return JSONResponse({
                    "success": True,
                    "transcription": text,
                    "ros_sent": success,
                    "message": f"Comando de voz procesado (sin IA): '{text}'"
                })
            
        finally:
            # Limpiar archivos temporales
            for temp_file in [temp_webm, temp_wav]:
                if temp_file.exists():
                    try:
                        os.remove(temp_file)
                        logger.info(f"Archivo temporal eliminado: {temp_file}")
                    except Exception as e:
                        logger.warning(f"No se pudo eliminar {temp_file}: {e}")
        
    except Exception as e:
        logger.error(f"Error en process_audio_blob: {e}")
        return JSONResponse({
            "success": False,
            "error": str(e),
            "ai_response": "Lo siento, tuve problemas procesando tu audio.",
            "details": "Error procesando audio del navegador"
        }, status_code=500)

@app.post("/chat")
async def chat_with_ai(request: dict):
    """Endpoint para chat directo con IA"""
    try:
        user_message = request.get("message", "")
        if not user_message:
            raise HTTPException(status_code=400, detail="Mensaje vacío")
        
        if not ai_enabled or not command_processor:
            return JSONResponse({
                "success": False,
                "error": "IA no disponible",
                "ai_response": "Lo siento, los servicios de IA no están disponibles."
            })
        
        # Procesar con IA
        result = command_processor.process_voice_input(user_message)
        
        return JSONResponse({
            "success": True,
            "user_input": user_message,
            "ai_response": result.get("ai_response", ""),
            "classification": result.get("type", "unknown"),
            "confidence": result.get("confidence", 0.0),
            "robot_action": result.get("ros_sent", False)
        })
        
    except Exception as e:
        logger.error(f"Error en chat: {e}")
        return JSONResponse({
            "success": False,
            "error": str(e),
            "ai_response": "Disculpa, tuve un problema procesando tu mensaje."
        }, status_code=500)

@app.get("/status")
async def get_status():
    """Estado completo de todos los servicios"""
    return {
        "whisper_ready": whisper_service.is_ready(),
        "ros_connected": ros_bridge.is_connected(),
        "ai_enabled": ai_enabled,
        "gemini_available": gemini_service is not None,
        "command_processor_ready": command_processor is not None,
        "server_status": "running",
        "temp_dir": str(temp_dir.absolute()),
        "ffmpeg_available": check_ffmpeg()
    }

@app.get("/ai/status")
async def get_ai_status():
    """Estado específico de servicios IA"""
    if not ai_enabled:
        return {
            "ai_enabled": False,
            "error": "Servicios de IA no disponibles"
        }
    
    try:
        # Test básico de Gemini
        test_response = gemini_service.generate_response("Test de conexión")
        gemini_working = len(test_response) > 0
    except:
        gemini_working = False
    
    return {
        "ai_enabled": ai_enabled,
        "gemini_api_available": gemini_working,
        "gemini_api_key_set": bool(os.getenv('GEMINI_API_KEY')),
        "conversation_history_length": len(gemini_service.conversation_history) if gemini_service else 0,
        "whisper_ready": whisper_service.is_ready(),
        "ros_connected": ros_bridge.is_connected()
    }

@app.post("/ai/clear_history")
async def clear_ai_history():
    """Limpiar historial de conversación"""
    if not ai_enabled or not gemini_service:
        return {"success": False, "error": "IA no disponible"}
    
    try:
        gemini_service.clear_history()
        return {"success": True, "message": "Historial limpiado"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.get("/ai/available_commands")
async def get_available_commands():
    """Obtener comandos disponibles con explicación IA"""
    if not ai_enabled or not command_processor:
        return {
            "success": False, 
            "error": "IA no disponible",
            "raw_commands": Config.SUPPORTED_COMMANDS
        }
    
    try:
        commands_explanation = command_processor.get_available_commands()
        return {
            "success": True,
            "ai_explanation": commands_explanation,
            "raw_commands": Config.SUPPORTED_COMMANDS
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

def check_ffmpeg() -> bool:
    """Verificar si FFmpeg está disponible"""
    try:
        from pydub.utils import which
        return which("ffmpeg") is not None
    except:
        return False

@app.get("/debug/temp")
async def debug_temp_files():
    """Endpoint de debug para ver archivos temporales"""
    try:
        files = list(temp_dir.glob("*"))
        return {
            "temp_directory": str(temp_dir.absolute()),
            "files": [{"name": f.name, "size": f.stat().st_size} for f in files if f.is_file()]
        }
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print("🤖🧠 Iniciando Servidor de Control por Voz + IA...")
    print(f"📁 Directorio de trabajo: {os.getcwd()}")
    print(f"🌐 Interfaz web: http://localhost:{Config.SERVER_PORT}")
    
    # Verificar configuración
    if not check_ffmpeg():
        print("⚠️  ADVERTENCIA: FFmpeg no detectado. Instala FFmpeg para conversión de audio.")
    
    if not Config.validate_ai_config():
        print("⚠️  ADVERTENCIA: Configuración de IA incompleta. Algunas funciones no estarán disponibles.")
    
    if ai_enabled:
        print("✅ Servicios de IA inicializados correctamente")
    else:
        print("❌ Servicios de IA no disponibles - Funcionamiento básico solamente")
    
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=Config.SERVER_PORT,
        reload=True
    )