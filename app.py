"""
Servidor FastAPI para control por voz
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

from whisper_service import WhisperService
from ros_bridge import ROSBridge
from config import Config

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Voice Control Server", version="1.0.0")

# Inicializar servicios
whisper_service = WhisperService()
ros_bridge = ROSBridge()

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
    """Procesar archivo de audio subido"""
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
            
            # Enviar a ROS2
            success = ros_bridge.send_voice_command(text)
            
            return JSONResponse({
                "success": True,
                "transcription": text,
                "ros_sent": success,
                "message": f"Comando procesado: '{text}'"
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
    """Procesar audio grabado desde el navegador (WebM -> WAV -> Whisper)"""
    try:
        logger.info("Procesando blob de audio del navegador...")
        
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
            
            # Enviar a ROS2
            success = ros_bridge.send_voice_command(text)
            
            return JSONResponse({
                "success": True,
                "transcription": text,
                "ros_sent": success,
                "message": f"Comando de voz procesado: '{text}'"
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
            "details": "Error procesando audio del navegador"
        }, status_code=500)

@app.get("/status")
async def get_status():
    """Estado de los servicios"""
    return {
        "whisper_ready": whisper_service.is_ready(),
        "ros_connected": ros_bridge.is_connected(),
        "server_status": "running",
        "temp_dir": str(temp_dir.absolute()),
        "ffmpeg_available": check_ffmpeg()
    }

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
    print("🎤 Iniciando Servidor de Control por Voz...")
    print(f"📁 Directorio de trabajo: {os.getcwd()}")
    print(f"🌐 Interfaz web: http://localhost:{Config.SERVER_PORT}")
    
    # Verificar dependencias
    if not check_ffmpeg():
        print("⚠️  ADVERTENCIA: FFmpeg no detectado. Instala FFmpeg para conversión de audio.")
    
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=Config.SERVER_PORT,
        reload=True
    )