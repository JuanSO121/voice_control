"""
Procesador inteligente de comandos con IA
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/command_processor.py
"""
import logging
from typing import Dict, Optional, Tuple
from gemini_service import GeminiService
from ros_bridge import ROSBridge
import re

class CommandProcessor:
    def __init__(self, gemini_service: GeminiService, ros_bridge: ROSBridge):
        self.gemini_service = gemini_service
        self.ros_bridge = ros_bridge
        self.logger = logging.getLogger(__name__)
        
        # Comandos de robot reconocidos (para verificación rápida)
        self.robot_commands = [
            "adelante", "avanzar", "forward", "move forward",
            "atrás", "retroceder", "backward", "move backward",
            "izquierda", "left", "girar izquierda", "turn left",
            "derecha", "right", "girar derecha", "turn right",
            "parar", "stop", "detener", "halt",
            "explorar", "explore", "mapear", "mapping",
            "pausar", "pause", "continuar", "continue",
            "estado", "status", "posición", "position"
        ]
        
    def process_voice_input(self, transcription: str) -> Dict[str, any]:
        """
        Procesar entrada de voz con IA y determinar acción
        """
        self.logger.info(f"🔍 Procesando: '{transcription}'")
        
        # Paso 1: Clasificación rápida con patrones locales
        quick_classification = self._quick_classify(transcription)
        
        # Paso 2: Clasificación inteligente con IA
        ai_classification = self.gemini_service.classify_intent(transcription)
        
        # Paso 3: Combinar resultados y tomar decisión
        final_decision = self._combine_classifications(
            quick_classification, ai_classification, transcription
        )
        
        # Paso 4: Ejecutar acción correspondiente
        return self._execute_decision(final_decision, transcription)
    
    def _quick_classify(self, text: str) -> Dict[str, any]:
        """
        Clasificación rápida usando patrones regex
        """
        text_lower = text.lower()
        
        # Buscar comandos de robot
        for command in self.robot_commands:
            if command.lower() in text_lower:
                return {
                    "type": "robot_command",
                    "confidence": 0.9,
                    "command": command,
                    "method": "regex"
                }
        
        # Detectar saludos
        greetings = ["hola", "buenos", "buenas", "qué tal", "cómo estás", "hello", "hi"]
        if any(greeting in text_lower for greeting in greetings):
            return {
                "type": "greeting",
                "confidence": 0.8,
                "command": None,
                "method": "regex"
            }
        
        # Detectar preguntas
        question_words = ["qué", "cómo", "cuándo", "dónde", "por qué", "what", "how", "when", "where", "why"]
        if any(word in text_lower for word in question_words) or "?" in text:
            return {
                "type": "question",
                "confidence": 0.7,
                "command": None,
                "method": "regex"
            }
        
        # Por defecto: conversación
        return {
            "type": "conversation",
            "confidence": 0.5,
            "command": None,
            "method": "regex"
        }
    
    def _combine_classifications(self, quick: Dict, ai: Dict, original_text: str) -> Dict[str, any]:
        """
        Combinar clasificación rápida y de IA para decisión final
        """
        # Si ambas coinciden en robot_command con alta confianza
        if (quick["type"] == "robot_command" and 
            ai["intent"] == "robot_command" and
            quick["confidence"] > 0.8):
            return {
                "action": "robot_command",
                "confidence": min(quick["confidence"], ai["confidence"]),
                "command": ai.get("extracted_command") or quick["command"],
                "original_text": original_text,
                "method": "combined_high_confidence"
            }
        
        # Si regex detecta comando pero IA no está segura
        if (quick["type"] == "robot_command" and 
            quick["confidence"] > 0.8 and 
            ai["confidence"] < 0.7):
            return {
                "action": "robot_command",
                "confidence": quick["confidence"],
                "command": quick["command"],
                "original_text": original_text,
                "method": "regex_override"
            }
        
        # Si IA detecta comando pero regex no
        if (ai["intent"] == "robot_command" and 
            ai["confidence"] > 0.8 and 
            ai.get("extracted_command")):
            return {
                "action": "robot_command",
                "confidence": ai["confidence"],
                "command": ai["extracted_command"],
                "original_text": original_text,
                "method": "ai_override"
            }
        
        # Para todo lo demás, usar IA
        return {
            "action": ai["intent"],
            "confidence": ai["confidence"],
            "command": ai.get("extracted_command"),
            "original_text": original_text,
            "requires_response": ai.get("requires_response", True),
            "method": "ai_primary"
        }
    
    def _execute_decision(self, decision: Dict[str, any], original_text: str) -> Dict[str, any]:
        """
        Ejecutar la decisión tomada
        """
        action = decision["action"]
        
        try:
            if action == "robot_command":
                return self._handle_robot_command(decision, original_text)
            
            elif action in ["conversation", "question", "greeting"]:
                return self._handle_conversational_input(decision, original_text)
            
            else:
                return self._handle_unknown_input(original_text)
                
        except Exception as e:
            self.logger.error(f"Error ejecutando decisión: {e}")
            return {
                "success": False,
                "error": str(e),
                "response": "Lo siento, tuve un problema procesando tu solicitud."
            }
    
    def _handle_robot_command(self, decision: Dict, original_text: str) -> Dict[str, any]:
        """
        Manejar comando de robot
        """
        command = decision.get("command") or original_text
        
        # Enviar comando a ROS2
        ros_success = self.ros_bridge.send_voice_command(command)
        
        # Actualizar estado del robot en IA
        if ros_success:
            if "explorar" in command.lower() or "mapear" in command.lower():
                self.gemini_service.update_robot_state({"status": "explorando", "mapping_active": True})
            elif "parar" in command.lower() or "stop" in command.lower():
                self.gemini_service.update_robot_state({"status": "detenido"})
            else:
                self.gemini_service.update_robot_state({"status": f"ejecutando: {command}"})
        
        # Generar respuesta contextual con IA
        context = {
            "command_executed": command,
            "execution_success": ros_success,
            "method": decision.get("method")
        }
        
        ai_response = self.gemini_service.generate_response(
            f"Comando ejecutado: {command}. ¿Éxito?: {ros_success}", 
            context
        )
        
        return {
            "success": True,
            "type": "robot_command",
            "command": command,
            "ros_sent": ros_success,
            "ai_response": ai_response,
            "confidence": decision["confidence"],
            "method": decision.get("method")
        }
    
    def _handle_conversational_input(self, decision: Dict, original_text: str) -> Dict[str, any]:
        """
        Manejar entrada conversacional
        """
        # Generar respuesta con IA
        ai_response = self.gemini_service.generate_response(original_text)
        
        # Publicar en ROS2 para feedback (opcional)
        feedback_msg = f"Conversación: {ai_response}"
        self.ros_bridge.send_voice_command(feedback_msg)
        
        return {
            "success": True,
            "type": decision["action"],
            "ai_response": ai_response,
            "confidence": decision["confidence"],
            "requires_robot_action": False
        }
    
    def _handle_unknown_input(self, original_text: str) -> Dict[str, any]:
        """
        Manejar entrada no reconocida
        """
        ai_response = self.gemini_service.generate_response(
            f"No estoy seguro de qué quieres decir con: {original_text}"
        )
        
        return {
            "success": True,
            "type": "unknown",
            "ai_response": ai_response,
            "confidence": 0.1,
            "original_text": original_text
        }
    
    def get_available_commands(self) -> str:
        """
        Obtener lista de comandos disponibles
        """
        commands_context = {
            "request_type": "available_commands",
            "robot_capabilities": self.robot_commands
        }
        
        return self.gemini_service.generate_response(
            "¿Qué comandos puedes entender?", 
            commands_context
        )