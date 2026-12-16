// Small formatting helpers for the dashboard.

export function fmtNum(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return Number(value).toFixed(digits)
}

export function fmtPct(value, digits = 1) {
  if (value === null || value === undefined) return '—'
  return `${Number(value).toFixed(digits)}%`
}

const SPEED_UNITS = ['B/s', 'KB/s', 'MB/s', 'GB/s', 'TB/s']
const SIZE_UNITS = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB']

// Bytes per second -> "1.23 MB/s"
export function fmtRate(bytesPerSec) {
  if (bytesPerSec === null || bytesPerSec === undefined || Number.isNaN(bytesPerSec)) {
    return '—'
  }
  let v = Math.abs(bytesPerSec)
  let i = 0
  while (v >= 1000 && i < SPEED_UNITS.length - 1) {
    v /= 1000
    i += 1
  }
  return `${v.toFixed(v >= 100 ? 0 : v >= 10 ? 1 : 2)} ${SPEED_UNITS[i]}`
}

// Bytes -> "6.9 GiB"
export function fmtBytes(bytes) {
  if (bytes === null || bytes === undefined || Number.isNaN(bytes)) return '—'
  let v = bytes
  let i = 0
  while (v >= 1024 && i < SIZE_UNITS.length - 1) {
    v /= 1024
    i += 1
  }
  return `${v.toFixed(v >= 100 ? 0 : 1)} ${SIZE_UNITS[i]}`
}

export function fmtClock(ts) {
  return new Date(ts * 1000).toLocaleTimeString()
}
