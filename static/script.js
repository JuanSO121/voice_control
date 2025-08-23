/**
 * Frontend para Control por Voz con IA
 * Ubicación: C:/Users/sanch/Documents/Tesis/voice_control/static/script.js
 */

// Variables globales
let mediaRecorder;
let audioChunks = [];
let isRecording = false;

// Elementos del DOM
const recordBtn = document.getElementById('recordBtn');
const stopBtn = document.getElementById('stopBtn');
const uploadBtn = document.getElementById('uploadBtn');
const chatBtn = document.getElementById('chatBtn');
const audioFile = document.getElementById('audioFile');
const chatInput = document.getElementById('chatInput');
const recordingStatus = document.getElementById('recording-status');

// Resultados
const transcriptionDiv = document.getElementById('transcription');
const aiAnalysisDiv = document.getElementById('ai-analysis');
const robotResponseDiv = document.getElementById('robot-response');

// Estado
const whisperStatus = document.getElementById('whisper-status');
const rosStatus = document.getElementById('ros-status');
const aiStatus = document.getElementById('ai-status');

// Inicialización
document.addEventListener('DOMContentLoaded', () => {
    checkStatus();
    setupEventListeners();
    
    // Verificar soporte de audio
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showError('Tu navegador no soporta grabación de audio');
    }
});

function setupEventListeners() {
    recordBtn.addEventListener('click', startRecording);
    stopBtn.addEventListener('click', stopRecording);
    uploadBtn.addEventListener('click', uploadAudioFile);
    chatBtn.addEventListener('click', sendChatMessage);
    
    // Enter en el chat
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendChatMessage();
        }
    });
}

// === 🎤 GRABACIÓN DE VOZ ===
async function startRecording() {
    try {
        console.log('🎤 Iniciando grabación...');
        
        const stream = await navigator.mediaDevices.getUserMedia({ 
            audio: {
                sampleRate: 16000,
                channelCount: 1,
                echoCancellation: true,
                noiseSuppression: true
            }
        });
        
        mediaRecorder = new MediaRecorder(stream, {
            mimeType: 'audio/webm;codecs=opus'
        });
        
        audioChunks = [];
        
        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };
        
        mediaRecorder.onstop = () => {
            console.log('🎤 Grabación terminada, procesando...');
            processRecordedAudio();
            stream.getTracks().forEach(track => track.stop());
        };
        
        mediaRecorder.start();
        isRecording = true;
        
        // Actualizar UI
        recordBtn.disabled = true;
        stopBtn.disabled = false;
        recordingStatus.textContent = '🔴 GRABANDO - Habla ahora...';
        recordingStatus.className = 'recording-status recording';
        
    } catch (error) {
        console.error('❌ Error iniciando grabación:', error);
        showError('Error accediendo al micrófono: ' + error.message);
    }
}

function stopRecording() {
    if (mediaRecorder && isRecording) {
        mediaRecorder.stop();
        isRecording = false;
        
        // Actualizar UI
        recordBtn.disabled = false;
        stopBtn.disabled = true;
        recordingStatus.textContent = '🔄 Procesando con IA...';
        recordingStatus.className = 'recording-status processing';
    }
}

async function processRecordedAudio() {
    try {
        // Crear blob de audio
        const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
        console.log(`📦 Audio blob creado: ${audioBlob.size} bytes`);
        
        // Crear FormData para envío
        const formData = new FormData();
        formData.append('file', audioBlob, 'recording.webm');
        
        // Enviar a servidor con IA
        const response = await fetch('/process_audio_blob', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (result.success) {
            showAIProcessingResults(result);
        } else {
            showError('Error procesando audio: ' + (result.error || 'Desconocido'));
        }
        
    } catch (error) {
        console.error('❌ Error procesando audio:', error);
        showError('Error de conexión: ' + error.message);
    } finally {
        // Resetear UI
        recordingStatus.textContent = 'Listo para escuchar - Habla naturalmente';
        recordingStatus.className = 'recording-status';
    }
}

// === 📁 SUBIDA DE ARCHIVO ===
async function uploadAudioFile() {
    const file = audioFile.files[0];
    
    if (!file) {
        showError('Selecciona un archivo de audio primero');
        return;
    }
    
    if (!file.type.startsWith('audio/')) {
        showError('El archivo debe ser de audio');
        return;
    }
    
    try {
        uploadBtn.disabled = true;
        uploadBtn.textContent = '🔄 Procesando con IA...';
        
        const formData = new FormData();
        formData.append('file', file);
        
        const response = await fetch('/upload_audio', {
            method: 'POST',
            body: formData
        });
        
        const result = await response.json();
        
        if (result.success) {
            showAIProcessingResults(result);
        } else {
            showError('Error procesando archivo: ' + (result.error || 'Desconocido'));
        }
        
    } catch (error) {
        console.error('❌ Error subiendo archivo:', error);
        showError('Error de conexión: ' + error.message);
    } finally {
        uploadBtn.disabled = false;
        uploadBtn.textContent = '📤 Procesar con IA';
    }
}

// === 💬 CHAT DE TEXTO ===
async function sendChatMessage() {
    const message = chatInput.value.trim();
    
    if (!message) {
        showError('Escribe un mensaje primero');
        return;
    }
    
    try {
        chatBtn.disabled = true;
        chatBtn.textContent = '🔄 Procesando...';
        
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ message: message })
        });
        
        const result = await response.json();
        
        if (result.success) {
            showAIProcessingResults({
                ...result,
                transcription: result.user_input,
                ai_classification: result.classification,
                robot_command_sent: result.robot_action
            });
            chatInput.value = ''; // Limpiar input
        } else {
            showError('Error en chat: ' + (result.error || 'Desconocido'));
        }
        
    } catch (error) {
        console.error('❌ Error en chat:', error);
        showError('Error de conexión: ' + error.message);
    } finally {
        chatBtn.disabled = false;
        chatBtn.textContent = '📤 Enviar';
    }
}

// === 🎯 MOSTRAR RESULTADOS CON IA ===
function showAIProcessingResults(result) {
    console.log('🧠 Resultado con IA:', result);
    
    // 1. Mostrar transcripción
    if (result.transcription) {
        transcriptionDiv.style.display = 'block';
        transcriptionDiv.querySelector('.transcription-text').textContent = result.transcription;
    }
    
    // 2. Mostrar análisis de IA
    if (result.ai_classification || result.confidence !== undefined) {
        aiAnalysisDiv.style.display = 'block';
        
        const analysisText = aiAnalysisDiv.querySelector('.ai-analysis-text');
        const confidenceFill = aiAnalysisDiv.querySelector('.confidence-fill');
        const confidenceText = aiAnalysisDiv.querySelector('.confidence-text');
        
        // Texto de análisis
        let analysisInfo = `Tipo: ${result.ai_classification || 'Desconocido'}`;
        if (result.processing_method) {
            analysisInfo += ` (${result.processing_method})`;
        }
        analysisText.textContent = analysisInfo;
        
        // Barra de confianza
        const confidence = (result.confidence || 0) * 100;
        confidenceFill.style.width = `${confidence}%`;
        confidenceText.textContent = `Confianza: ${confidence.toFixed(1)}%`;
    }
    
    // 3. Respuesta del robot/IA
    robotResponseDiv.style.display = 'block';
    const responseText = robotResponseDiv.querySelector('.robot-response-text');
    
    let response = '';
    if (result.ai_response) {
        response = result.ai_response;
    } else if (result.robot_command_sent) {
        response = '✅ Comando enviado al robot correctamente';
    } else {
        response = '❓ Procesado pero sin acción específica';
    }
    
    responseText.textContent = response;
    
    // Estilo según éxito
    if (result.success !== false) {
        robotResponseDiv.className = 'result-box response success';
    } else {
        robotResponseDiv.className = 'result-box response error';
    }
    
    // Scroll hacia resultados
    document.querySelector('.results-section').scrollIntoView({ 
        behavior: 'smooth' 
    });
}

// === 📊 ESTADO DE SERVICIOS ===
async function checkStatus() {
    try {
        const response = await fetch('/status');
        const status = await response.json();
        
        // Actualizar estado visual
        updateStatusIndicator(whisperStatus, status.whisper_ready, 'Whisper');
        updateStatusIndicator(rosStatus, status.ros_connected, 'ROS');
        updateStatusIndicator(aiStatus, status.gemini_api_available, 'IA');
        
        console.log('📊 Estado de servicios:', status);
        
    } catch (error) {
        console.error('❌ Error verificando estado:', error);
        updateStatusIndicator(whisperStatus, false, 'Whisper');
        updateStatusIndicator(rosStatus, false, 'ROS');
        updateStatusIndicator(aiStatus, false, 'IA');
    }
}

function updateStatusIndicator(element, isOnline, serviceName) {
    if (isOnline) {
        element.textContent = `${serviceName}: ✅`;
        element.style.background = '#c6f6d5';
        element.style.borderColor = '#48bb78';
        element.style.color = '#2f855a';
    } else {
        element.textContent = `${serviceName}: ❌`;
        element.style.background = '#fed7d7';
        element.style.borderColor = '#f56565';
        element.style.color = '#c53030';
    }
}

// === 🚨 MANEJO DE ERRORES ===
function showError(message) {
    // Mostrar en resultados
    robotResponseDiv.style.display = 'block';
    robotResponseDiv.className = 'result-box response error';
    robotResponseDiv.querySelector('.robot-response-text').textContent = '❌ Error: ' + message;
    
    console.error('🚨', message);
}

// Verificar estado cada 30 segundos
setInterval(checkStatus, 30000);