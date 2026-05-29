import { useEffect, useRef, useState } from 'react'
import './App.css'

function App() {
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const socketRef = useRef(null)
  const sendTimerRef = useRef(null)
  const [status, setStatus] = useState('idle')
  const [gesture, setGesture] = useState('IDLE')
  const [latency, setLatency] = useState(0)

  useEffect(() => {
    return () => {
      if (sendTimerRef.current) clearInterval(sendTimerRef.current)
      if (socketRef.current) socketRef.current.close()
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop())
      }
    }
  }, [])

  const connectSocket = () => {
    if (socketRef.current?.readyState === WebSocket.OPEN) return
    const ws = new WebSocket('ws://127.0.0.1:8000/api/ws/drawing')

    ws.onopen = () => setStatus('connected')
    ws.onclose = () => setStatus('disconnected')
    ws.onerror = () => setStatus('socket_error')
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'gesture') {
          setGesture(data.gesture ?? 'IDLE')
          setLatency(data.latency_ms ?? 0)
        }
      } catch (_) {
        setStatus('parse_error')
      }
    }

    socketRef.current = ws
  }

  const sendFrame = () => {
    const video = videoRef.current
    const ws = socketRef.current
    if (!video || !ws || ws.readyState !== WebSocket.OPEN || video.videoWidth === 0) return

    const tempCanvas = document.createElement('canvas')
    tempCanvas.width = 320
    tempCanvas.height = 240
    const ctx = tempCanvas.getContext('2d')
    ctx.drawImage(video, 0, 0, tempCanvas.width, tempCanvas.height)

    // Lower JPEG quality reduces payload size and websocket lag.
    const frame = tempCanvas.toDataURL('image/jpeg', 0.45)
    ws.send(JSON.stringify({ frame }))
  }

  const startSession = async () => {
    try {
      setStatus('starting')
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 24 } },
        audio: false,
      })

      streamRef.current = stream
      if (videoRef.current) {
        videoRef.current.srcObject = stream
      }

      connectSocket()
      if (sendTimerRef.current) clearInterval(sendTimerRef.current)
      sendTimerRef.current = setInterval(sendFrame, 100) // 10 FPS to backend
    } catch (_) {
      setStatus('camera_error')
    }
  }

  const stopSession = () => {
    if (sendTimerRef.current) {
      clearInterval(sendTimerRef.current)
      sendTimerRef.current = null
    }
    if (socketRef.current) {
      socketRef.current.close()
      socketRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
    setStatus('stopped')
    setGesture('IDLE')
    setLatency(0)
  }

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <h1>Air Canvas Pro</h1>
          <p>Phase 2 frontend + FastAPI integration</p>
        </div>
        <div className="actions">
          <button onClick={startSession}>Start</button>
          <button className="secondary" onClick={stopSession}>
            Stop
          </button>
        </div>
      </header>

      <main className="content">
        <div className="panel video-panel">
          <video ref={videoRef} autoPlay muted playsInline />
        </div>

        <div className="panel info-panel">
          <h2>Live Metrics</h2>
          <div className="metric">
            <span>Status</span>
            <strong>{status}</strong>
          </div>
          <div className="metric">
            <span>Gesture</span>
            <strong>{gesture}</strong>
          </div>
          <div className="metric">
            <span>Backend Latency</span>
            <strong>{latency} ms</strong>
          </div>
          <p className="tip">
            Tip: keep this page open in light mode and run backend with
            <code> uvicorn backend.main:app --reload</code>.
          </p>
        </div>
      </main>
    </div>
  )
}

export default App
