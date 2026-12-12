import { useEffect, useRef, useState } from 'react'
import Hero from './component/hero.jsx'
import Form from './component/form.jsx'
import { TEMPLATES } from './data/templates.js'

export default function App() {
  const [template, setTemplate] = useState(() => {
    try { const t = localStorage.getItem('folio:template'); return TEMPLATES.some((x) => x.id === t) ? t : 'classic' } catch { return 'classic' }
  })
  const cur = TEMPLATES.find((t) => t.id === template) || TEMPLATES[0]
  const { theme } = cur
  const ref = useRef(null)
  useEffect(() => {
    document.title = `NextStep CV · ${cur.name} resume`
    let m = document.querySelector('meta[name="theme-color"]')
    if (!m) { m = document.createElement('meta'); m.name = 'theme-color'; document.head.appendChild(m) }
    m.content = theme.bg
    try { localStorage.setItem('folio:template', template) } catch {}
  }, [template]) // eslint-disable-line react-hooks/exhaustive-deps

  const bar = useRef(null)
  useEffect(() => {
    const on = () => {
      const h = document.documentElement
      const max = h.scrollHeight - h.clientHeight
      if (bar.current) bar.current.style.transform = `scaleX(${max > 0 ? h.scrollTop / max : 0})`
    }
    on()
    window.addEventListener('scroll', on, { passive: true })
    return () => window.removeEventListener('scroll', on)
  }, [])
  const start = () => document.getElementById('builder')?.scrollIntoView({ behavior: 'smooth' })
  const move = (e) => {
    const s = ref.current?.style
    if (!s) return
    s.setProperty('--mx', `${e.clientX}px`)
    s.setProperty('--my', `${e.clientY}px`)
  }

  return (
    <main
      ref={ref}
      onPointerMove={move}
      className="relative min-h-screen"
      style={{ '--accent': theme.accent, '--on-accent': theme.bg, '--mx': '70vw', '--my': '20vh', color: theme.ink, transition: 'color .8s ease' }}
    >
      <style>{`button, input, textarea { transition: background-color .6s, border-color .6s, color .6s; }`}</style>

      {/* Background worlds: one layer per resume, cross-faded */}
      <div aria-hidden className="pointer-events-none fixed inset-0 z-0 print:hidden">
        {TEMPLATES.map((t) => (
          <div
            key={t.id}
            className="absolute inset-0"
            style={{
              backgroundColor: t.theme.bg,
              backgroundImage: `${t.theme.pattern}, radial-gradient(70% 55% at 82% 12%, ${t.theme.glow}66, transparent 70%), radial-gradient(55% 45% at 8% 95%, ${t.theme.accent}22, transparent 70%)`,
              backgroundSize: `${t.theme.size}, auto, auto`,
              opacity: t.id === template ? 1 : 0,
              transition: 'opacity 1s ease',
            }}
          />
        ))}
        {/* pointer-follow spotlight */}
        <div
          className="absolute inset-0"
          style={{ background: `radial-gradient(420px circle at var(--mx) var(--my), ${theme.accent}1f, transparent 60%)`, transition: 'background .8s' }}
        />
        {/* oversized watermark of the active template */}
        <div
          className="display absolute -bottom-[6vw] left-0 right-0 select-none whitespace-nowrap text-center italic leading-none"
          style={{ fontSize: '24vw', color: theme.accent, opacity: 0.05, transition: 'color .8s' }}
        >
          {cur.name}
        </div>
        <div className="grain absolute inset-0" />
      </div>

      <div
        ref={bar}
        aria-hidden
        className="fixed left-0 top-0 z-50 h-[2px] w-full origin-left bg-[var(--accent)] print:hidden"
        style={{ transform: 'scaleX(0)' }}
      />

      <div className="relative z-10">
        <Hero selected={template} onSelect={setTemplate} onStart={start} />
        <Form template={template} onTemplate={setTemplate} />
        <footer className="mono print:hidden mx-auto flex max-w-7xl items-center justify-between border-t border-current/10 px-6 py-8 opacity-50">
          <span>NextStep CV · Resume Atelier</span>
          <span>Nothing leaves your browser</span>
        </footer>
      </div>
    </main>
  )
}