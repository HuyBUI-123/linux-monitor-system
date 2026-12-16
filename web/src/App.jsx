import './App.css'
import { useStatsFeed } from './useStatsFeed'
import { fmtBytes, fmtClock, fmtNum, fmtPct, fmtRate } from './format'

const STATUS_LABEL = {
  connecting: 'connecting…',
  live: 'live (websocket)',
  polling: 'polling (REST fallback)',
  disconnected: 'backend unreachable',
}

function Bar({ percent }) {
  const value = percent === null || percent === undefined ? 0 : percent
  return (
    <div className="bar">
      <div
        className="bar-fill"
        style={{ width: `${Math.min(Math.max(value, 0), 100)}%` }}
      />
    </div>
  )
}

function Card({ title, children }) {
  return (
    <section className="card">
      <h2>{title}</h2>
      {children}
    </section>
  )
}

function Row({ label, value }) {
  return (
    <div className="row">
      <span className="row-label">{label}</span>
      <span className="row-value">{value}</span>
    </div>
  )
}

function CpuCard({ cpu }) {
  if (!cpu) return null
  const cores = cpu.per_core_percent || []
  const watts = cpu.power_watts ? Object.values(cpu.power_watts) : []
  const totalWatts = watts.length
    ? watts.reduce((a, b) => a + b, 0)
    : null
  return (
    <Card title="CPU">
      <div className="big">
        {fmtPct(cpu.total_percent)}
        <span className="big-label">
          {cpu.logical_cores ?? '?'} cores @ {fmtNum(cpu.frequency_mhz, 0)} MHz
        </span>
      </div>
      <Bar percent={cpu.total_percent} />
      {cores.length > 0 && (
        <div className="core-grid">
          {cores.map((pct, i) => (
            <div key={i} className="core" title={`core ${i}: ${fmtPct(pct)}`}>
              <div
                className="core-fill"
                style={{ height: `${Math.min(Math.max(pct ?? 0, 0), 100)}%` }}
              />
            </div>
          ))}
        </div>
      )}
      <Row label="Temperature" value={fmtNum(cpu.temperature?.cpu_temp_c) + ' °C'} />
      <Row
        label="Package power"
        value={totalWatts !== null ? fmtNum(totalWatts) + ' W' : 'unavailable'}
      />
    </Card>
  )
}

function GpuCard({ gpu }) {
  if (!gpu || !gpu.available || !gpu.gpus || gpu.gpus.length === 0) {
    return (
      <Card title="GPU">
        <p className="empty">No supported GPU detected</p>
      </Card>
    )
  }
  return (
    <Card title={`GPU (${gpu.backend})`}>
      {gpu.gpus.map((g) => (
        <div key={g.index ?? g.name} className="gpu-entry">
          <p className="gpu-name">{g.name ?? 'Unknown GPU'}</p>
          <Row label="Utilization" value={fmtPct(g.utilization_percent)} />
          <Bar percent={g.utilization_percent} />
          <Row label="Temperature" value={fmtNum(g.temperature_c) + ' °C'} />
          <Row label="Power" value={g.power_watts != null ? fmtNum(g.power_watts) + ' W' : '—'} />
          {g.vram_total_bytes != null && (
            <Row
              label="VRAM"
              value={`${fmtBytes(g.vram_used_bytes)} / ${fmtBytes(g.vram_total_bytes)}`}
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
    <Card title="Memory">
      <div className="big">
        {fmtPct(mem.percent)}
        <span className="big-label">
          {fmtBytes(mem.used_bytes)} / {fmtBytes(mem.total_bytes)}
        </span>
      </div>
      <Bar percent={mem.percent} />
      <Row label="Available" value={fmtBytes(mem.available_bytes)} />
      {mem.swap_total_bytes > 0 && (
        <Row
          label="Swap"
          value={`${fmtBytes(mem.swap_used_bytes)} / ${fmtBytes(mem.swap_total_bytes)} (${fmtPct(mem.swap_percent)})`}
        />
      )}
    </Card>
  )
}

function NetworkCard({ network }) {
  if (!network) return null
  const names = Object.keys(network.rates || {})
  return (
    <Card title="Network">
      {names.length === 0 && <p className="empty">No physical interfaces</p>}
      {names.map((name) => {
        const info = network.interfaces?.[name] || {}
        const rate = network.rates[name] || {}
        return (
          <div key={name} className="net-entry">
            <p className="gpu-name">
              {name} <span className="tag">{info.kind ?? 'unknown'}</span>
              {info.ipv4 && <span className="tag">{info.ipv4}</span>}
            </p>
            <Row label="↓ Download" value={fmtRate(rate.bytes_recv)} />
            <Row label="↑ Upload" value={fmtRate(rate.bytes_sent)} />
          </div>
        )
      })}
    </Card>
  )
}

function DiskCard({ disks }) {
  if (!disks) return null
  const names = Object.keys(disks.io_rates || {})
  const partitions = disks.partitions || []
  return (
    <Card title="Disks">
      {names.length === 0 && <p className="empty">No physical disks</p>}
      {names.map((name) => {
        const rate = disks.io_rates[name] || {}
        return (
          <div key={name} className="net-entry">
            <p className="gpu-name">{name}</p>
            <Row label="Read" value={fmtRate(rate.read_bytes)} />
            <Row label="Write" value={fmtRate(rate.write_bytes)} />
          </div>
        )
      })}
      {partitions.length > 0 && (
        <div className="partitions">
          {partitions.map((p) => (
            <div key={`${p.device}:${p.mountpoint}`} className="partition">
              <div className="row">
                <span className="row-label" title={p.device}>
                  {p.mountpoint}
                </span>
                <span className="row-value">
                  {fmtBytes(p.used_bytes)} / {fmtBytes(p.total_bytes)} ({fmtPct(p.percent)})
                </span>
              </div>
              <Bar percent={p.percent} />
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

export default function App() {
  const { snapshot, status } = useStatsFeed()

  return (
    <div className="dashboard">
      <header className="topbar">
        <h1>Linux Monitor</h1>
        <div className="topbar-right">
          <span className={`status status-${status}`}>
            ● {STATUS_LABEL[status] ?? status}
          </span>
          {snapshot && (
            <span className="ts">updated {fmtClock(snapshot.timestamp)}</span>
          )}
        </div>
      </header>

      {!snapshot && status !== 'disconnected' && (
        <p className="empty">Waiting for the first sample…</p>
      )}
      {status === 'disconnected' && (
        <p className="empty">Could not reach the backend. Is it running? (python -m monitor --serve)</p>
      )}

      {snapshot && (
        <main className="grid">
          <CpuCard cpu={snapshot.cpu} />
          <GpuCard gpu={snapshot.gpu} />
          <MemoryCard mem={snapshot.memory} />
          <NetworkCard network={snapshot.network} />
          <DiskCard disks={snapshot.disks} />
        </main>
      )}
    </div>
  )
}
