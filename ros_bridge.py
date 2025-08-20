"""
Comunicación con ROS2 via rosbridge
Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/ros_bridge.py
"""
import websocket
import json
import threading
import logging
from typing import Optional
from config import Config

class ROSBridge:
    def __init__(self):
        self.ws: Optional[websocket.WebSocket] = None
        self.connected = False
        self.logger = logging.getLogger(__name__)
        
        # Conectar al inicializar
        self._connect()
    
    def _connect(self):
        """Conectar a rosbridge"""
        try:
            self.logger.info(f"🌉 Conectando a rosbridge: {Config.ROSBRIDGE_URL}")
            
            self.ws = websocket.WebSocket()
            self.ws.connect(Config.ROSBRIDGE_URL)
            
            # Advertise del tópico de comandos de voz
            self._advertise_topic()
            
            self.connected = True
            self.logger.info("✅ Conectado a rosbridge")
            
        except Exception as e:
            self.logger.error(f"❌ Error conectando a rosbridge: {e}")
            self.connected = False
    
    def _advertise_topic(self):
        """Anunciar tópico para publicar comandos"""
        advertise_msg = {
            "op": "advertise",
            "topic": "/voice_commands",
            "type": "std_msgs/String"
        }
        
        try:
            self.ws.send(json.dumps(advertise_msg))
            self.logger.info("📢 Tópico /voice_commands anunciado")
        except Exception as e:
            self.logger.error(f"❌ Error anunciando tópico: {e}")
    
    def send_voice_command(self, command_text: str) -> bool:
        """Enviar comando de voz a ROS2"""
        if not self.connected:
            self.logger.warning("⚠️ No conectado a ROS2, intentando reconectar...")
            self._connect()
            
            if not self.connected:
                return False
        
        try:
            # Mensaje para ROS2
            ros_message = {
                "op": "publish",
                "topic": "/voice_commands",
                "msg": {
                    "data": command_text
                }
            }
            
            # Enviar mensaje
            self.ws.send(json.dumps(ros_message))
            self.logger.info(f"📤 Comando enviado a ROS2: '{command_text}'")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error enviando comando: {e}")
            self.connected = False
            return False
    
    def is_connected(self) -> bool:
        """Verificar conexión"""
        return self.connected
    
    def close(self):
        """Cerrar conexión"""
        if self.ws:
            try:
                self.ws.close()
                self.logger.info("🔌 Conexión rosbridge cerrada")
            except:
                pass
        self.connected = False