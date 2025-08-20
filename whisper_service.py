"""
Servicio de transcripción con Whisper
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/whisper_service.py
"""
import torch
from transformers import WhisperProcessor, WhisperForConditionalGeneration
import librosa
import logging
from config import Config

class WhisperService:
    def __init__(self):
        self.model = None
        self.processor = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self._ready = False
        self.logger = logging.getLogger(__name__)
        
        self._load_model()
    
    def _load_model(self):
        """Cargar modelo Whisper"""
        try:
            self.logger.info(f"🧠 Cargando Whisper modelo: {Config.WHISPER_MODEL}")
            self.logger.info(f"🔧 Usando dispositivo: {self.device}")
            
            self.processor = WhisperProcessor.from_pretrained(Config.WHISPER_MODEL)
            self.model = WhisperForConditionalGeneration.from_pretrained(Config.WHISPER_MODEL)
            self.model.to(self.device)
            
            # Configurar para español si es necesario
            if Config.LANGUAGE == "es":
                self.model.config.forced_decoder_ids = self.processor.get_decoder_prompt_ids(
                    language="spanish", 
                    task="transcribe"
                )
            
            self._ready = True
            self.logger.info("✅ Whisper cargado correctamente")
            
        except Exception as e:
            self.logger.error(f"❌ Error cargando Whisper: {e}")
            self._ready = False
    
    def transcribe_audio(self, audio_path: str) -> str:
        """Transcribir archivo de audio a texto"""
        if not self._ready:
            raise RuntimeError("Whisper no está listo")
        
        try:
            # Cargar y procesar audio
            self.logger.info(f"🎵 Procesando audio: {audio_path}")
            
            # Cargar audio con librosa (Whisper espera 16kHz)
            audio_array, sample_rate = librosa.load(audio_path, sr=16000)
            
            # Procesar con Whisper
            input_features = self.processor(
                audio_array, 
                sampling_rate=16000, 
                return_tensors="pt"
            ).input_features.to(self.device)
            
            # Generar transcripción
            with torch.no_grad():
                predicted_ids = self.model.generate(
                    input_features,
                    max_new_tokens=Config.MAX_TOKENS
                )
            
            # Decodificar resultado
            transcription = self.processor.batch_decode(
                predicted_ids, 
                skip_special_tokens=True
            )[0]
            
            # Limpiar transcripción
            transcription = self._clean_transcription(transcription)
            
            self.logger.info(f"📝 Transcripción: '{transcription}'")
            return transcription
            
        except Exception as e:
            self.logger.error(f"❌ Error transcribiendo: {e}")
            raise
    
    def _clean_transcription(self, text: str) -> str:
        """Limpiar y normalizar transcripción"""
        # Remover espacios extra
        text = " ".join(text.split())
        
        # Convertir a minúsculas
        text = text.lower().strip()
        
        # Remover puntuación innecesaria para comandos
        import string
        text = text.translate(str.maketrans("", "", string.punctuation))
        
        return text
    
    def is_ready(self) -> bool:
        """Verificar si Whisper está listo"""
        return self._ready