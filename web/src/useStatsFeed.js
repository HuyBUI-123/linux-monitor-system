import { useEffect, useRef, useState } from 'react'
import { fetchStats, statsWebSocketUrl } from './api.js'

// Live stats feed: tries the WebSocket first and falls back to REST polling
// when the socket isn't usable (e.g. backend not running yet).
export function useStatsFeed() {
  const [snapshot, setSnapshot] = useState(null)
  const [status, setStatus] = useState('connecting') // connecting | live | polling | disconnected
  const wsRef = useRef(null)
  const everOpenedRef = useRef(false)

  useEffect(() => {
    let disposed = false
    let retryTimer = null
    let pollTimer = null
    let openTimer = null

    const clearTimers = () => {
      clearTimeout(retryTimer)
      clearTimeout(openTimer)
    }

    const startPolling = () => {
      if (disposed || pollTimer !== null) return
      setStatus('polling')
      const poll = async () => {
        try {
          const data = await fetchStats()
          if (!disposed) {
            setSnapshot(data)
            setStatus('polling')
          }
        } catch {
          if (!disposed) setStatus('disconnected')
        }
      }
      poll()
      pollTimer = setInterval(poll, 2000)
    }

    const connect = () => {
      if (disposed) return
      setStatus('connecting')
      let ws
      try {
        ws = new WebSocket(statsWebSocketUrl())
      } catch {
        startPolling()
        return
      }
      wsRef.current = ws

      // If it doesn't open within 5s, assume the socket is unusable
      // and switch to polling.
      openTimer = setTimeout(() => ws.close(), 5000)

      ws.onopen = () => {
        clearTimeout(openTimer)
        everOpenedRef.current = true
      }

      ws.onmessage = (event) => {
        if (disposed) return
        try {
          setSnapshot(JSON.parse(event.data))
          setStatus('live')
        } catch {
          // ignore malformed frames
        }
      }

      ws.onerror = () => clearTimeout(openTimer)

      ws.onclose = () => {
        clearTimeout(openTimer)
        if (disposed) return
        // If a socket worked before, retry it; otherwise fall back to
        // polling right away.
        if (everOpenedRef.current) {
          retryTimer = setTimeout(connect, 1000)
        } else {
          startPolling()
        }
      }
    }

    connect()

    return () => {
      disposed = true
      clearTimers()
      if (pollTimer !== null) clearInterval(pollTimer)
      const ws = wsRef.current
      if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
        ws.onclose = null
        ws.close()
      }
    }
  }, [])

  return { snapshot, status }
}
