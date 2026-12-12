import { useEffect, useState } from 'react'
import { TEMPLATES } from '../data/templates.js'

const N = TEMPLATES.length

export default function Hero({ selected, onSelect, onStart }) {
  const [i, setI] = useState(Math.max(0, TEMPLATES.findIndex((t) => t.id === selected)))
  const go = (n) => setI(((n % N) + N) % N)

  useEffect(() => onSelect(TEMPLATES[i].id), [i]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'ArrowRight') go(i + 1)
      if (e.key === 'ArrowLeft') go(i - 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [i])

  return (
    <section className="print:hidden relative mx-auto grid min-h-screen max-w-7xl items-center gap-10 px-6 py-8 lg:grid-cols-2">
      <div>
        <div style={{ '--d': 0 }} className="rise mono mb-5 flex items-center gap-3 text-[color:var(--accent)]">
          <span className="h-px w-10 bg-[var(--accent)]" />
          NextStep CV · Resume Atelier
          <span className="opacity-60">Nº 0{i + 1}/0{N}</span>
        </div>

        <h1 style={{ '--d': 1 }} className="rise display text-5xl leading-[0.95] sm:text-6xl xl:text-7xl">
          Pick a page.
          <br />
          <em className="text-[color:var(--accent)]">Make it yours.</em>
        </h1>

        <p style={{ '--d': 2 }} className="rise mt-5 max-w-md text-base font-light opacity-70">
          Five resume styles. Fill in your story once, watch it set itself in type, live.
        </p>

        <ul
          style={{ '--d': 3, gridTemplateRows: `repeat(${Math.ceil(N / 2)}, auto)`, gridAutoFlow: 'column' }}
          className="rise mt-6 grid max-w-xl grid-cols-2 gap-x-8 border-t border-current/10"
        >
          {TEMPLATES.map((t, idx) => (
            <li key={t.id} className="border-b border-current/10">
              <button
                type="button"
                onClick={() => go(idx)}
                className={`flex w-full items-baseline gap-4 py-2 text-left transition-opacity ${idx === i ? 'opacity-100' : 'opacity-40 hover:opacity-80'}`}
              >
                <span className="mono w-6 text-[color:var(--accent)]">0{idx + 1}</span>
                <span className="display block text-2xl">{t.name}</span>
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-3 max-w-xl text-xs font-light opacity-60">{TEMPLATES[i].note}</p>

        <div style={{ '--d': 4 }} className="rise mt-6 flex flex-wrap items-center gap-5">
          <button
            type="button"
            onClick={onStart}
            className="group inline-flex items-center gap-3 rounded-full bg-[var(--accent)] py-3 pl-6 pr-2 text-sm font-semibold text-stone-900 transition hover:brightness-110"
          >
            Use {TEMPLATES[i].name} template
            <span className="grid h-9 w-9 place-items-center rounded-full bg-stone-900 text-[var(--accent)] transition-transform duration-300 group-hover:translate-x-1">→</span>
          </button>
          <span className="mono opacity-50">Free · No sign-up</span>
        </div>
      </div>

      <div>
        <div className="relative h-[480px] sm:h-[560px]" style={{ perspective: '1400px' }}>
          {TEMPLATES.map((t, idx) => {
            const half = Math.floor(N / 2)
            const off = ((idx - i + N + half) % N) - half
            const active = off === 0
            return (
              <button
                key={t.id}
                type="button"
                aria-label={`${t.name} template${active ? ' (selected)' : ''}`}
                onClick={() => (active ? onStart() : go(idx))}
                className="absolute left-1/2 top-1/2 overflow-hidden rounded-md shadow-2xl"
                style={{
                  width: 'min(300px, 58vw)',
                  aspectRatio: '0.77',
                  background: t.bg,
                  transform: `translate(-50%,-50%) translateX(${off * 38}%) translateZ(${-Math.abs(off) * 140}px) rotateY(${-off * 38}deg)`,
                  zIndex: 10 - Math.abs(off),
                  opacity: Math.abs(off) > 1 ? 0.55 : 1,
                  transition: 'transform .6s cubic-bezier(.2,.8,.2,1), opacity .6s',
                  outline: active ? '3px solid var(--accent)' : 'none',
                  cursor: 'pointer',
                }}
              >
                <img src={t.image} alt={`${t.name} resume template`} className={`h-full w-full object-top ${t.fit === 'contain' ? 'object-contain' : 'object-cover'}`} draggable={false} />
              </button>
            )
          })}
        </div>
        <div className="mt-4 flex items-center justify-center gap-5">
          <button type="button" onClick={() => go(i - 1)} aria-label="Previous template" className="h-10 w-10 rounded-full border border-current/20 hover:bg-white/10">←</button>
          <span className="mono w-28 text-center">{TEMPLATES[i].name}</span>
          <button type="button" onClick={() => go(i + 1)} aria-label="Next template" className="h-10 w-10 rounded-full border border-current/20 hover:bg-white/10">→</button>
        </div>
      </div>
      <div className="mono pointer-events-none absolute bottom-6 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-2 opacity-40 lg:flex">
        Scroll
        <span className="h-8 w-px animate-pulse bg-current" />
      </div>
    </section>
  )
}