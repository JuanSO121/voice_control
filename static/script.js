/**
 * JavaScript para Control por Voz
 * Ubicación: C:\Users\sanch\Documents\Tesis\voice_control\static\script.js
 */

class VoiceController {
    constructor() {
        this.mediaRecorder = null;
        this.audioChunks = [];
        this.isRecording = false;
        
        this.initializeElements();
        this.setupEventListeners();
        this.checkStatus();
    }

    initializeElements() {
        // Botones
        this.recordBtn = document.getElementById('recordBtn');
        this.stopBtn = document.getElementById('stopBtn');
        this.uploadBtn = document.getElementById('uploadBtn');
        
        // Inputs
        this.audioFile = document.getElementById('audioFile');
        
        // Status elements
        this.recordingStatus = document.getElementById('recording-status');
        this.transcription = document.getElementById('transcription');
        this.response = document.getElementById('response');
        this.whisperStatus = document.getElementById('whisper-status');
        this.rosStatus = document.getElementById('ros-status');
    }

    setupEventListeners() {
        this.recordBtn.addEventListener('click', () => this.startRecording());
        this.stopBtn.addEventListener('click', () => this.stopRecording());
        this.uploadBtn.addEventListener('click', () => this.uploadAudio());
    }

    async checkStatus() {
        try {
            const response = await fetch('/status');
            const status = await response.json();
            
            this.whisperStatus.textContent = `Whisper: ${status.whisper_ready ? '✅' : '❌'}`;
            this.rosStatus.textContent = `ROS: ${status.ros_connected ? '✅' : '❌'}`;
            
        } catch (error) {
            console.error('Error checking status:', error);
            this.whisperStatus.textContent = 'Whisper: ❌';
            this.rosStatus.textContent = 'ROS: ❌';
        }
        
        // Revisar estado cada 10 segundos
        setTimeout(() => this.checkStatus(), 10000);
    }

    async startRecording() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            
            this.mediaRecorder = new MediaRecorder(stream);
            this.audioChunks = [];
            
            this.mediaRecorder.ondataavailable = (event) => {
                if (event.data.size > 0) {
                    this.audioChunks.push(event.data);
                }
            };
            
            this.mediaRecorder.onstop = () => {
                this.processRecording();
            };
            
            this.mediaRecorder.start();
            this.isRecording = true;
            
            // UI Update
            this.recordBtn.disabled = true;
            this.stopBtn.disabled = false;
            this.recordingStatus.textContent = '🔴 Grabando... Di tu comando';
            this.recordingStatus.className = 'recording-status recording';
            
        } catch (error) {
            console.error('Error starting recording:', error);
            this.showError('Error accediendo al micrófono. Verifica permisos.');
        }
    }

    stopRecording() {
        if (this.mediaRecorder && this.isRecording) {
            this.mediaRecorder.stop();
            this.mediaRecorder.stream.getTracks().forEach(track => track.stop());
            this.isRecording = false;
            
            // UI Update
            this.recordBtn.disabled = false;
            this.stopBtn.disabled = true;
            this.recordingStatus.textContent = '⏳ Procesando audio...';
            this.recordingStatus.className = 'recording-status processing';
        }
    }

    async processRecording() {
        try {
            // Crear blob de audio
            const audioBlob = new Blob(this.audioChunks, { type: 'audio/webm' });
            
            // Enviar al servidor
            const formData = new FormData();
            formData.append('file', audioBlob, 'recording.webm');
            
            const response = await fetch('/process_audio_blob', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            this.handleResponse(result);
            
        } catch (error) {
            console.error('Error processing recording:', error);
            this.showError('Error procesando la grabación');
        }
    }

    async uploadAudio() {
        const file = this.audioFile.files[0];
        if (!file) {
            this.showError('Por favor selecciona un archivo de audio');
            return;
        }
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            this.uploadBtn.disabled = true;
            this.uploadBtn.textContent = '⏳ Procesando...';
            
            const response = await fetch('/upload_audio', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            this.handleResponse(result);
            
        } catch (error) {
            console.error('Error uploading audio:', error);
            this.showError('Error subiendo el archivo');
        } finally {
            this.uploadBtn.disabled = false;
            this.uploadBtn.textContent = '📤 Procesar Audio';
        }
    }

    handleResponse(result) {
        if (result.success) {
            this.transcription.textContent = `🎯 "${result.transcription}"`;
            this.transcription.className = 'transcription success';
            
            this.response.textContent = `${result.ros_sent ? '✅' : '❌'} ${result.message}`;
            this.response.className = `response ${result.ros_sent ? 'success' : 'error'}`;
            
            this.recordingStatus.textContent = 'Listo para grabar';
            this.recordingStatus.className = 'recording-status';
        } else {
            this.showError(result.error || 'Error desconocido');
        }
    }

    showError(message) {
        this.response.textContent = `❌ ${message}`;
        this.response.className = 'response error';
        
        this.recordingStatus.textContent = 'Error - Intenta de nuevo';
        this.recordingStatus.className = 'recording-status error';
    }
}

// Inicializar cuando cargue la página
document.addEventListener('DOMContentLoaded', () => {
    new VoiceController();
});