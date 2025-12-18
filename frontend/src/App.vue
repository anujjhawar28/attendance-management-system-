<template>
  <div class="container">
    <h1>Face Recognition Attendance System</h1>
    
    <div class="video-section">
      <video ref="video" autoplay></video>
    </div>

    <div class="controls">
      <div class="register-section">
        <h2>Register New Face</h2>
        <input v-model="employeeName" placeholder="Enter Employee Name" />
        <button @click="register" :disabled="!employeeName">Register Face</button>
      </div>

      <div class="attendance-section">
        <h2>Mark Attendance</h2>
        <button @click="capture">Mark Attendance</button>
      </div>
    </div>

    <div v-if="message" class="message" :class="messageType">
      {{ message }}
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue"

const video = ref(null)
const employeeName = ref("")
const message = ref("")
const messageType = ref("")

// Generate UUID v4
function generateUUID() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0
    const v = c === 'x' ? r : (r & 0x3 | 0x8)
    return v.toString(16)
  })
}

onMounted(async () => {
  const stream = await navigator.mediaDevices.getUserMedia({ video: true })
  video.value.srcObject = stream
})

async function register() {
  if (!employeeName.value) {
    showMessage("Please enter an Employee Name", "error")
    return
  }

  // Generate a unique UUID for the employee
  const employeeId = generateUUID()
  
  const blob = await captureImage()
  const form = new FormData()
  form.append("file", blob)

  try {
    // Send name as query parameter
    const res = await fetch(`http://localhost:8000/register/${employeeId}?name=${encodeURIComponent(employeeName.value)}`, {
      method: "POST",
      body: form
    })

    const data = await res.json()
    console.log("Registration response:", data)

    if (data.error) {
      showMessage(`Registration failed: ${data.error}`, "error")
    } else {
      showMessage(`Successfully registered ${employeeName.value}`, "success")
      employeeName.value = ""
    }
  } catch (error) {
    showMessage(`Error: ${error.message}`, "error")
  }
}

async function capture() {
  const blob = await captureImage()
  const form = new FormData()
  form.append("file", blob)

  try {
    const res = await fetch("http://localhost:8000/attendance", {
      method: "POST",
      body: form
    })

    const data = await res.json()
    console.log("Attendance response:", data)

    if (data.matched) {
      const name = data.employee_name || data.employee_id
      const confidence = (data.confidence * 100).toFixed(1)
      const liveness = data.liveness_score ? ` | Liveness: ${(data.liveness_score * 100).toFixed(1)}%` : ''
      
      if (data.status === "already_marked") {
        showMessage(`⚠️ ${name} - ${data.message} (Confidence: ${confidence}%${liveness})`, "warning")
      } else if (data.status === "updated") {
        showMessage(`✓ ${name} - ${data.message} (New: ${confidence}%${liveness})`, "success")
      } else {
        showMessage(`✓ Attendance marked for ${name} (Confidence: ${confidence}%${liveness})`, "success")
      }
    } else {
      showMessage(data.error || data.message || "Face not recognized", "error")
    }
  } catch (error) {
    showMessage(`Error: ${error.message}`, "error")
  }
}

async function captureImage() {
  const canvas = document.createElement("canvas")
  canvas.width = video.value.videoWidth
  canvas.height = video.value.videoHeight
  canvas.getContext("2d").drawImage(video.value, 0, 0)
  return await new Promise(r => canvas.toBlob(r))
}

function showMessage(msg, type) {
  message.value = msg
  messageType.value = type
  setTimeout(() => {
    message.value = ""
  }, 5000)
}
</script>

<style scoped>
.container {
  max-width: 800px;
  margin: 0 auto;
  padding: 20px;
  font-family: Arial, sans-serif;
}

h1 {
  text-align: center;
  color: #333;
}

.video-section {
  display: flex;
  justify-content: center;
  margin: 20px 0;
}

video {
  width: 640px;
  height: 480px;
  border: 3px solid #333;
  border-radius: 8px;
  background: #000;
}

.controls {
  display: flex;
  gap: 20px;
  margin: 30px 0;
}

.register-section, .attendance-section {
  flex: 1;
  padding: 20px;
  background: #f5f5f5;
  border-radius: 8px;
}

h2 {
  margin-top: 0;
  color: #555;
  font-size: 18px;
}

input {
  width: 100%;
  padding: 10px;
  margin-bottom: 10px;
  border: 2px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
}

button {
  width: 100%;
  padding: 12px;
  font-size: 16px;
  font-weight: bold;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  transition: background 0.3s;
}

.register-section button {
  background: #4CAF50;
  color: white;
}

.register-section button:hover:not(:disabled) {
  background: #45a049;
}

.attendance-section button {
  background: #2196F3;
  color: white;
}

.attendance-section button:hover {
  background: #0b7dda;
}

button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.message {
  margin-top: 20px;
  padding: 15px;
  border-radius: 4px;
  font-weight: bold;
  text-align: center;
}

.message.success {
  background: #d4edda;
  color: #155724;
  border: 1px solid #c3e6cb;
}

.message.warning {
  background: #fff3cd;
  color: #856404;
  border: 1px solid #ffeaa7;
}

.message.error {
  background: #f8d7da;
  color: #721c24;
  border: 1px solid #f5c6cb;
}
</style>
