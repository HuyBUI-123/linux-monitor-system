import { useState } from 'react'
import './App.css'
import { useStatsFeed } from './useStatsFeed'
import { fmtBytes, fmtClock, fmtNum, fmtPct, fmtRate } from './format'
import Tabs from './Tabs'

const STATUS_LABEL = {
  connecting: 'connecting…',
  live: 'live',
  polling: 'polling',
  disconnected: 'offline',
}

const PAGES = [
  { id: 'cpu', label: 'CPU', icon: '⚙' },
  { id: 'gpu', label: 'GPU', icon: '🎮' },
  { id: 'memory', label: 'RAM + Disks', icon: '▤' },
  { id: 'network', label: 'Network', icon: '⇅' },
]

// --- small shared building blocks -------------------------------------

function Bar({ percent, color }) {
  const value = percent === null || percent === undefined ? 0 : percent
  return (
    <div className="bar">
      <div
        className={`bar-fill ${color ? `bar-${color}` : ''}`}
        style={{ width: `${Math.min(Math.max(value, 0), 100)}%` }}
      />
    </div>
  )
}

function Card({ title, icon, accent, badge, children, className = '', wide = false }) {
  return (
    <section className={`card ${wide ? 'card-single' : ''} ${className}`}>
      <header className="card-header">
        <span className={`card-icon ${accent ? `accent-${accent}` : ''}`}>{icon}</span>
        <h2>{title}</h2>
        {badge && <span className="card-badge">{badge}</span>}
      </header>
      <div className="card-body">{children}</div>
    </section>
  )
}

function Row({ label, value, title }) {
  return (
    <div className="row">
      <span className="row-label" title={title}>{label}</span>
      <span className="row-value">{value}</span>
    </div>
  )
}

// --- CPU / GPU / RAM (overview page) -----------------------------------

function CpuCard({ cpu, wide }) {
  if (!cpu) return null
  const cores = cpu.per_core_percent || []
  const watts = cpu.power_watts ? Object.values(cpu.power_watts) : []
  const totalWatts = watts.length ? watts.reduce((a, b) => a + b, 0) : null
  return (
    <Card title="CPU" icon="⚙" accent="cpu" badge={fmtPct(cpu.total_percent, 0)} wide={wide}>
      <div className="big">
        {fmtPct(cpu.total_percent)}
        <span className="big-label">
          {cpu.physical_cores ?? '?'}c/{cpu.logical_cores ?? '?'}t
          {' · '}{fmtNum(cpu.frequency_mhz, 0)} MHz
        </span>
      </div>
      <Bar percent={cpu.total_percent} color="cpu" />
      {cores.length > 0 && (
        <div className="core-grid">
          {cores.map((pct, i) => (
            <div key={i} className="core" title={`Core ${i}: ${fmtPct(pct)}`}>
              <div
                className="core-fill"
                style={{ height: `${Math.min(Math.max(pct ?? 0, 0), 100)}%` }}
              />
            </div>
          ))}
        </div>
      )}
      <Row
        label="Temperature"
        value={cpu.temperature?.cpu_temp_c != null ? fmtNum(cpu.temperature.cpu_temp_c) + ' °C' : '—'}
      />
      <Row
        label="Package power"
        value={totalWatts != null ? fmtNum(totalWatts) + ' W' : 'unavailable'}
      />
    </Card>
  )
}

function GpuCard({ gpu, wide }) {
  if (!gpu || !gpu.available || !gpu.gpus || gpu.gpus.length === 0) {
    return (
      <Card title="GPU" icon="🎮" className="card-muted">
        <p className="empty">No supported GPU detected</p>
      </Card>
    )
  }
  return (
    <Card
      title="GPU"
      icon="🎮"
      accent="gpu"
      badge={gpu.gpus[0]?.utilization_percent != null ? fmtPct(gpu.gpus[0].utilization_percent, 0) : null}
     wide={wide}>
      {gpu.gpus.map((g) => (
        <div key={g.index ?? g.name} className="entry">
          <p className="entry-name">{g.name ?? 'Unknown GPU'}</p>
          <Row label="Utilization" value={fmtPct(g.utilization_percent)} />
          <Bar percent={g.utilization_percent} color="gpu" />
          <Row
            label="Temperature"
            value={g.temperature_c != null ? fmtNum(g.temperature_c) + ' °C' : '—'}
          />
          <Row
            label="Power"
            value={g.power_watts != null ? fmtNum(g.power_watts) + ' W' : '—'}
            title={g.power_limit_watts != null ? `Limit: ${g.power_limit_watts} W` : undefined}
          />
          {g.vram_total_bytes != null && (
            <Row
              label="VRAM"
              value={`${fmtBytes(g.vram_used_bytes)} / ${fmtBytes(g.vram_total_bytes)}`}
              title={`${fmtPct((g.vram_used_bytes / g.vram_total_bytes) * 100)}`}
            />
          )}
          {g.vram_total_bytes != null && (
            <Bar
              percent={(g.vram_used_bytes / g.vram_total_bytes) * 100}
              color="gpu"
            />
          )}
        </div>
      ))}
    </Card>
  )
}

function MemoryCard({ mem }) {
  if (!mem) return null
  return (
    <Card title="RAM" icon="🧠" accent="mem" badge={fmtPct(mem.percent, 0)}>
      <div className="big">
        {fmtPct(mem.percent)}
        <span className="big-label">
          {fmtBytes(mem.used_bytes)} / {fmtBytes(mem.total_bytes)}
        </span>
      </div>
      <Bar percent={mem.percent} color="mem" />
      <Row label="Available" value={fmtBytes(mem.available_bytes)} />
      {mem.cached_bytes != null && (
        <Row label="Cached + buffers" value={fmtBytes((mem.cached_bytes || 0) + (mem.buffers_bytes || 0))} />
      )}
      {mem.swap_total_bytes > 0 && (
        <>
          <Row
            label="Swap"
            value={`${fmtBytes(mem.swap_used_bytes)} / ${fmtBytes(mem.swap_total_bytes)} · ${fmtPct(mem.swap_percent)}`}
          />
          <Bar percent={mem.swap_percent} color="swap" />
        </>
      )}
    </Card>
  )
}

// --- Network page -------------------------------------------------------

function NetStat({ arrow, label, value, color }) {
  return (
    <div className="net-stat">
      <span className={`net-arrow ${color}`}>{arrow}</span>
      <div className="net-stat-text">
        <span className="net-stat-label">{label}</span>
        <span className="net-stat-value">{value}</span>
      </div>
    </div>
  )
}

function NetworkCard({ network, wide }) {
  if (!network) return null
  const names = Object.keys(network.rates || {})
  if (names.length === 0) {
    return (
      <Card title="Network" icon="⇅" className="card-muted">
        <p className="empty">No physical interfaces detected</p>
      </Card>
    )
  }
  return (
    <Card title="Network" icon="⇅" accent="net" badge={`${names.length} interface${names.length > 1 ? 's' : ''}`} className="card-wide" wide={wide}>
      <div className="net-grid">
        {names.map((name) => {
          const info = network.interfaces?.[name] || {}
          const rate = network.rates[name] || {}
          const rx = rate.bytes_recv
          const tx = rate.bytes_sent
          const busy = Math.min(
            Math.log10(1 + (rx || 0) + (tx || 0)) / 9 * 100, // log scale up to ~1 GB/s
            100,
          )
          return (
            <div key={name} className="net-entry">
              <div className="net-entry-head">
                <span className={`tag tag-kind ${info.kind === 'wifi' ? 'tag-wifi' : 'tag-eth'}`}>
                  {info.kind === 'wifi' ? 'WiFi' : info.kind === 'ethernet' ? 'Ethernet' : 'unknown'}
                </span>
                <span className="net-name">{name}</span>
                {info.ipv4 && <span className="tag tag-ip">{info.ipv4}</span>}
              </div>
              <div className="net-stats">
                <NetStat arrow="↓" label="Download" value={fmtRate(rx)} color="down" />
                <NetStat arrow="↑" label="Upload" value={fmtRate(tx)} color="up" />
              </div>
              <Bar percent={busy} color="net" />
            </div>
          )
        })}
      </div>
    </Card>
  )
}

// --- Disks page --------------------------------------------------------

function DiskCard({ disks }) {
  if (!disks) return null
  const names = Object.keys(disks.io_rates || {})
  const partitions = disks.partitions || []
  if (names.length === 0 && partitions.length === 0) {
    return (
      <Card title="Disks" icon="▤" className="card-muted">
        <p className="empty">No disks detected</p>
      </Card>
    )
  }
  return (
    <Card title="Disks" icon="▤" accent="disk" badge={`${names.length} disk${names.length !== 1 ? 's' : ''}`} className="card-wide">
      <div className="disk-grid">
        {names.map((name) => {
          const rate = disks.io_rates[name] || {}
          const total = (rate.read_bytes || 0) + (rate.write_bytes || 0)
          const busy = Math.min((Math.log10(1 + total) / 9) * 100, 100)
          return (
            <div key={name} className="disk-entry">
              <div className="net-entry-head">
                <span className="disk-name">{name}</span>
              </div>
              <div className="net-stats">
                <NetStat arrow="R" label="Read" value={fmtRate(rate.read_bytes)} color="read" />
                <NetStat arrow="W" label="Write" value={fmtRate(rate.write_bytes)} color="write" />
              </div>
              <Bar percent={busy} color="disk" />
            </div>
          )
        })}
        {partitions.length > 0 && (
          <div className="partitions">
            <h3 className="section-title">Partitions</h3>
            {partitions.map((p) => (
              <div key={`${p.device}:${p.mountpoint}`} className="partition">
                <div className="row">
                  <span className="row-label" title={`${p.device} · ${p.fstype}`}>
                    {p.mountpoint}
                  </span>
                  <span className="row-value">
                    {fmtBytes(p.used_bytes)} / {fmtBytes(p.total_bytes)} · {fmtPct(p.percent)}
                  </span>
                </div>
                <Bar percent={p.percent} color={p.percent >= 90 ? 'danger' : p.percent >= 75 ? 'warn' : 'disk'} />
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}

// --- App shell ----------------------------------------------------------

export default function App() {
  const { snapshot, status } = useStatsFeed()
  const [page, setPage] = useState('cpu')

  return (
    <div className="dashboard">
      <header className="topbar">
        <div className="topbar-title">
          <span className="logo-dot" />
          <h1>Linux Monitor</h1>
        </div>
        <div className="topbar-right">
          <span className={`status status-${status}`}>
            <span className="status-dot" />
            {STATUS_LABEL[status] ?? status}
          </span>
          {snapshot && (
            <span className="ts" title="Last update">{fmtClock(snapshot.timestamp)}</span>
          )}
        </div>
      </header>

      <Tabs tabs={PAGES} active={page} onChange={setPage} />

      {!snapshot && status !== 'disconnected' && (
        <div className="placeholder">
          <div className="spinner" />
          <p>Waiting for the first sample…</p>
        </div>
      )}
      {status === 'disconnected' && (
        <div className="placeholder">
          <p className="placeholder-title">Could not reach the backend</p>
          <p className="placeholder-hint">Is it running? Try: python -m monitor --serve</p>
        </div>
      )}

      {snapshot && page === 'cpu' && (
        <main className="grid grid-single">
          <CpuCard cpu={snapshot.cpu} wide />
        </main>
      )}

      {snapshot && page === 'gpu' && (
        <main className="grid grid-single">
          <GpuCard gpu={snapshot.gpu} wide />
        </main>
      )}

      {snapshot && page === 'memory' && (
        <main className="grid grid-two">
          <MemoryCard mem={snapshot.memory} />
          <DiskCard disks={snapshot.disks} />
        </main>
      )}

      {snapshot && page === 'network' && (
        <main className="grid grid-single">
          <NetworkCard network={snapshot.network} wide />
        </main>
      )}

      <footer className="footer">
        <span>linux-monitor · api v1</span>
      </footer>
    </div>
  )
}
