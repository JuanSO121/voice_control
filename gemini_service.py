"""
Servicio de IA Conversacional con Gemini
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/gemini_service.py
"""
import requests
import json
import logging
import os
from typing import Optional, Dict, List
from config import Config

class GeminiService:
    def __init__(self):
        self.api_key = os.getenv('GEMINI_API_KEY')
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY no encontrada en variables de entorno")
        
        self.base_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent"
        self.logger = logging.getLogger(__name__)
        
        # Contexto del robot para respuestas coherentes
        self.robot_context = {
            "name": "Explorador",
            "capabilities": [
                "navegar por entornos",
                "crear mapas con SLAM",
                "exploración autónoma",
                "responder a comandos de voz"
            ],
            "current_state": {
                "location": "laboratorio",
                "status": "esperando comandos",
                "mapping_active": False
            }
        }
        
        self.conversation_history = []
        
    def generate_response(self, user_input: str, context: Optional[Dict] = None) -> str:
        """
        Generar respuesta conversacional usando Gemini
        """
        try:
            # Construir prompt con contexto del robot
            system_prompt = self._build_system_prompt(context)
            full_prompt = f"{system_prompt}\n\nUsuario: {user_input}\nRobot:"
            
            # Preparar solicitud a Gemini
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": full_prompt
                            }
                        ]
                    }
                ]
            }
            
            headers = {
                'Content-Type': 'application/json',
                'X-goog-api-key': self.api_key
            }
            
            # Enviar solicitud
            response = requests.post(
                self.base_url,
                headers=headers,
                json=payload,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                ai_response = result['candidates'][0]['content']['parts'][0]['text']
                
                # Guardar en historial
                self.conversation_history.append({
                    "user": user_input,
                    "assistant": ai_response,
                    "timestamp": self._get_timestamp()
                })
                
                # Limpiar historial si es muy largo (mantener últimas 10 interacciones)
                if len(self.conversation_history) > 10:
                    self.conversation_history = self.conversation_history[-10:]
                
                self.logger.info(f"🤖 Respuesta IA generada: {ai_response[:100]}...")
                return ai_response.strip()
            
            else:
                self.logger.error(f"Error API Gemini: {response.status_code} - {response.text}")
                return "Lo siento, tengo problemas para procesar tu mensaje en este momento."
                
        except Exception as e:
            self.logger.error(f"Error generando respuesta IA: {e}")
            return "Disculpa, algo salió mal. ¿Puedes repetir tu pregunta?"
    
    def _build_system_prompt(self, context: Optional[Dict] = None) -> str:
        """
        Construir prompt del sistema con contexto del robot
        """
        prompt = f"""Eres {self.robot_context['name']}, un robot de exploración inteligente que puede:
- {', '.join(self.robot_context['capabilities'])}

Estado actual:
- Ubicación: {self.robot_context['current_state']['location']}
- Estado: {self.robot_context['current_state']['status']}
- Mapeo activo: {'Sí' if self.robot_context['current_state']['mapping_active'] else 'No'}

Instrucciones:
1. Responde de manera amigable y natural en español
2. Si te preguntan sobre comandos de movimiento, explica que puedes: avanzar, retroceder, girar, parar, explorar
3. Si no entiendes algo, pide aclaración de forma educada
4. Mantén respuestas concisas (máximo 2-3 oraciones)
5. Actúa como un compañero de exploración inteligente

Historial reciente:"""
        
        # Agregar historial reciente
        for interaction in self.conversation_history[-3:]:
            prompt += f"\nUsuario: {interaction['user']}\nRobot: {interaction['assistant']}"
        
        if context:
            prompt += f"\n\nContexto adicional: {context}"
        
        return prompt
    
    def update_robot_state(self, state_update: Dict):
        """
        Actualizar estado del robot para contexto
        """
        if "status" in state_update:
            self.robot_context["current_state"]["status"] = state_update["status"]
        
        if "mapping_active" in state_update:
            self.robot_context["current_state"]["mapping_active"] = state_update["mapping_active"]
        
        if "location" in state_update:
            self.robot_context["current_state"]["location"] = state_update["location"]
        
        self.logger.info(f"🔄 Estado del robot actualizado: {state_update}")
    
    def classify_intent(self, user_input: str) -> Dict[str, any]:
        """
        Clasificar intención del usuario usando IA
        """
        classification_prompt = f"""Clasifica la siguiente entrada del usuario:
"{user_input}"

Responde SOLO con un JSON válido con esta estructura:
{{
    "intent": "robot_command|conversation|question|greeting",
    "confidence": 0.0-1.0,
    "extracted_command": "comando específico si es robot_command, null si no",
    "requires_response": true/false
}}

Intenciones:
- robot_command: comandos para controlar el robot (moverse, mapear, etc.)
- conversation: charla casual, bromas, comentarios
- question: preguntas sobre el robot o sus capacidades
- greeting: saludos, despedidas"""

        try:
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": classification_prompt
                            }
                        ]
                    }
                ]
            }
            
            headers = {
                'Content-Type': 'application/json',
                'X-goog-api-key': self.api_key
            }
            
            response = requests.post(self.base_url, headers=headers, json=payload, timeout=5)
            
            if response.status_code == 200:
                result = response.json()
                ai_response = result['candidates'][0]['content']['parts'][0]['text']
                
                # Extraer JSON de la respuesta
                import re
                json_match = re.search(r'\{.*\}', ai_response, re.DOTALL)
                if json_match:
                    return json.loads(json_match.group())
            
        except Exception as e:
            self.logger.error(f"Error clasificando intención: {e}")
        
        # Fallback si falla la clasificación IA
        return {
            "intent": "conversation",
            "confidence": 0.5,
            "extracted_command": None,
            "requires_response": True
        }
    
    def _get_timestamp(self) -> str:
        """Obtener timestamp actual"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    def clear_history(self):
        """Limpiar historial de conversación"""
        self.conversation_history = []
        self.logger.info("🗑️ Historial de conversación limpiado")