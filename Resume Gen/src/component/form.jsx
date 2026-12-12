import { forwardRef, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { motion } from 'motion/react' // npm i motion
import { TEMPLATES } from '../data/templates.js'
import ResumePreview from './ResumeTemplates.jsx'

const blankExp = () => ({ id: crypto.randomUUID(), role: '', company: '', period: '', tech: '', details: '' })
const blankProj = () => ({ id: crypto.randomUUID(), name: '', tech: '', link: '', details: '' })
const blankEdu = () => ({ id: crypto.randomUUID(), school: '', degree: '', period: '', grade: '' })


/* ---------- OriginButton (21st.dev): fill grows from the pointer/focus origin ---------- */
const cn = (...c) => c.filter(Boolean).join(' ')
const FILL = { duration: 0.5, ease: [0.16, 1, 0.3, 1] }

const coverDiameter = (w, h, x, y) =>
  Math.ceil(2 * Math.max(Math.hypot(x, y), Math.hypot(w - x, y), Math.hypot(x, h - y), Math.hypot(w - x, h - y)))

const OriginButton = forwardRef(function OriginButton(
  { children, className, disabled = false, loading = false, type = 'button',
    onBlur, onFocus, onKeyDown, onKeyUp, onPointerCancel, onPointerDown, onPointerEnter, onPointerLeave, onPointerUp, ...props },
  ref,
) {
  const btn = useRef(null)
  const off = Boolean(disabled || loading)
  const [hovered, setHovered] = useState(false)
  const [pressed, setPressed] = useState(false)
  const [origin, setOrigin] = useState({ x: 0, y: 0 })
  const [cover, setCover] = useState(0)

  const setOriginAt = useCallback((x, y) => {
    const n = btn.current
    if (!n) return
    const r = n.getBoundingClientRect()
    setOrigin({ x, y })
    setCover(coverDiameter(r.width, r.height, x, y))
  }, [])
  const fromPointer = useCallback((e) => {
    const r = e.currentTarget.getBoundingClientRect()
    setOriginAt(e.clientX - r.left, e.clientY - r.top)
  }, [setOriginAt])
  const fromCenter = useCallback(() => {
    const n = btn.current
    if (n) { const r = n.getBoundingClientRect(); setOriginAt(r.width / 2, r.height / 2) }
  }, [setOriginAt])

  const showFill = !off && (hovered || pressed)

  useEffect(() => {
    if (import.meta.env.PROD) return
    if (!children && !props['aria-label'] && !props['aria-labelledby']) console.warn('OriginButton: needs a label or aria-label.')
  }, [children, props])

  useLayoutEffect(() => {
    const n = btn.current
    if (!n || !showFill) return
    const measure = () => { const r = n.getBoundingClientRect(); setCover(coverDiameter(r.width, r.height, origin.x, origin.y)) }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(n)
    document.fonts?.ready?.then(measure).catch(() => {})
    return () => ro.disconnect()
  }, [showFill, origin.x, origin.y])

  const setRef = useCallback((n) => {
    btn.current = n
    if (typeof ref === 'function') ref(n)
    else if (ref) ref.current = n
  }, [ref])

  return (
    <motion.button
      {...props}
      ref={setRef}
      type={type}
      disabled={off}
      aria-busy={loading || undefined}
      data-pressed={pressed ? 'true' : 'false'}
      whileTap={off ? undefined : { scale: 0.985 }}
      className={cn(
        'relative inline-flex h-12 cursor-pointer touch-manipulation select-none items-center justify-center overflow-hidden rounded-full px-8 text-[15px] font-medium tracking-[-0.02em]',
        'border border-[var(--accent)] bg-[color-mix(in_srgb,var(--accent)_10%,transparent)] text-[color:var(--accent)] transition-[color,box-shadow] duration-300 ease-[cubic-bezier(0.16,1,0.3,1)]',
        'disabled:pointer-events-none disabled:opacity-50',
        showFill && '!text-[color:var(--on-accent)] shadow-[0_0_32px_-4px_var(--accent)]',
        className,
      )}
      onBlur={(e) => { onBlur?.(e); setPressed(false); if (!e.defaultPrevented) setHovered(false) }}
      onFocus={(e) => {
        onFocus?.(e)
        if (off || e.defaultPrevented) return
        if (e.currentTarget.matches(':focus-visible')) { fromCenter(); setHovered(true) }
      }}
      onKeyDown={(e) => {
        onKeyDown?.(e)
        if (e.defaultPrevented || off || e.repeat || (e.key !== ' ' && e.key !== 'Enter')) return
        if (e.key === ' ') e.preventDefault()
        fromCenter(); setPressed(true); setHovered(true)
      }}
      onKeyUp={(e) => {
        onKeyUp?.(e)
        if (e.key === ' ' || e.key === 'Enter') {
          setPressed(false)
          if (!e.currentTarget.matches(':focus-visible')) setHovered(false)
        }
      }}
      onPointerCancel={(e) => { onPointerCancel?.(e); setPressed(false) }}
      onPointerDown={(e) => {
        onPointerDown?.(e)
        if (e.defaultPrevented || off || e.button !== 0) return
        fromPointer(e); setPressed(true); setHovered(true)
      }}
      onPointerEnter={(e) => { onPointerEnter?.(e); if (off || e.defaultPrevented) return; fromPointer(e); setHovered(true) }}
      onPointerLeave={(e) => { onPointerLeave?.(e); setHovered(false); setPressed(false) }}
      onPointerUp={(e) => { onPointerUp?.(e); setPressed(false) }}
    >
      <motion.span
        aria-hidden
        initial={false}
        animate={{ scale: showFill && cover > 0 ? 1 : 0 }}
        transition={FILL}
        className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded-full bg-[var(--accent)]"
        style={{ height: cover, left: origin.x, top: origin.y, width: cover }}
      />
      <span className="relative z-10 inline-flex items-center justify-center gap-2">{children}</span>
    </motion.button>
  )
})

const KEY = 'folio:data:v1'
const BLANK_P = { name: '', title: '', email: '', phone: '', location: '', linkedin: '', github: '', portfolio: '', summary: '' }
const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) } catch { return null } }

const input = 'field'
const card = 'space-y-3 rounded-2xl border border-current/10 bg-white/[0.03] p-5 backdrop-blur-sm'
const addBtn = 'mono text-[color:var(--accent)] hover:underline underline-offset-4'
const rmBtn = 'mono text-red-300/80 hover:underline underline-offset-4'

function Field({ label, children }) {
  return (
    <label className="block">
      <span className="mono mb-1 block opacity-50">{label}</span>
      {children}
    </label>
  )
}

function Section({ no, title, children }) {
  return (
    <fieldset className="space-y-4">
      <legend className="mb-3 flex w-full items-baseline gap-3 border-b border-current/10 pb-2">
        <span className="mono text-[color:var(--accent)]">{no}</span>
        <span className="display text-2xl">{title}</span>
      </legend>
      {children}
    </fieldset>
  )
}

export default function Form({ template, onTemplate }) {
  const [saved] = useState(load)
  const [p, setP] = useState(saved?.p ?? BLANK_P)
  const [exp, setExp] = useState(saved?.exp?.length ? saved.exp : [blankExp()])
  const [edu, setEdu] = useState(saved?.edu?.length ? saved.edu : [blankEdu()])
  const [proj, setProj] = useState(saved?.proj?.length ? saved.proj : [blankProj()])
  const [skills, setSkills] = useState(saved?.skills ?? '')
  const [ach, setAch] = useState(saved?.ach ?? '')

  // autosave to this browser only
  useEffect(() => {
    try { localStorage.setItem(KEY, JSON.stringify({ p, exp, edu, proj, skills, ach })) } catch {}
  }, [p, exp, edu, proj, skills, ach])

  const clearAll = () => {
    if (!window.confirm('Clear everything you have typed?')) return
    setP(BLANK_P); setExp([blankExp()]); setEdu([blankEdu()]); setProj([blankProj()]); setSkills(''); setAch('')
    try { localStorage.removeItem(KEY) } catch {}
  }

  // nicer PDF filename: "Name - Resume"
  const printPdf = () => {
    const prev = document.title
    document.title = `${p.name || 'Resume'} - Resume`
    window.addEventListener('afterprint', () => { document.title = prev }, { once: true })
    window.print()
  }

  const setField = (k) => (e) => setP((s) => ({ ...s, [k]: e.target.value }))
  const upd = (set) => (id, k, v) => set((l) => l.map((x) => (x.id === id ? { ...x, [k]: v } : x)))
  const updExp = upd(setExp)
  const updEdu = upd(setEdu)
  const updProj = upd(setProj)

  const checks = [p.name, p.title, p.email, p.phone, p.summary, exp.some((x) => x.role && x.details), proj.some((x) => x.name), edu.some((x) => x.school), skills, ach]
  const pct = Math.round((checks.filter(Boolean).length / checks.length) * 100)

  const personal = [
    ['name', 'Full name', 'Ada Lovelace'], ['title', 'Job title', 'Software Engineer'],
    ['email', 'Email', 'ada@example.com'], ['phone', 'Phone', '+91 98765 43210'],
    ['linkedin', 'LinkedIn', 'linkedin.com/in/ada'], ['github', 'GitHub', 'github.com/ada'],
    ['portfolio', 'Portfolio (optional)', 'ada.dev'],
  ]

  return (
    <section id="builder" className="mx-auto grid max-w-7xl gap-12 px-6 py-24 lg:grid-cols-2">
      <div className="space-y-10 print:hidden">
        <div>
          <p className="mono mb-3 text-[color:var(--accent)]">The builder</p>
          <h2 className="display text-5xl sm:text-6xl">Tell your <em>story</em></h2>
        </div>

        <div>
          <div className="mono mb-2 flex justify-between opacity-60"><span>Completeness</span><span>{pct}%</span></div>
          <div className="h-px w-full bg-current/15">
            <div className="h-px bg-[var(--accent)] transition-all duration-700" style={{ width: `${pct}%` }} />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {TEMPLATES.map((t) => (
            <button key={t.id} type="button" onClick={() => onTemplate(t.id)}
              className={`mono rounded-full border px-4 py-2 ${template === t.id ? 'border-[color:var(--accent)] bg-[var(--accent)] text-stone-900' : 'border-current/20 hover:bg-white/10'}`}>
              {t.name}
            </button>
          ))}
        </div>

        <Section no="01" title="Personal">
          <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            {personal.map(([k, label, ph]) => (
              <Field key={k} label={label}><input type={k === 'email' ? 'email' : 'text'} className={input} value={p[k]} onChange={setField(k)} placeholder={ph} /></Field>
            ))}
          </div>
          <Field label="Location"><input className={input} value={p.location} onChange={setField('location')} placeholder="Indore, India" /></Field>
          <Field label="Summary"><textarea rows={4} className={input} value={p.summary} onChange={setField('summary')} placeholder="Two or three lines about what you do best." /></Field>
        </Section>

        <Section no="02" title="Experience">
          {exp.map((x) => (
            <div key={x.id} className={card}>
              <div className="grid gap-x-5 gap-y-3 sm:grid-cols-3">
                <input className={input} placeholder="Role" value={x.role} onChange={(e) => updExp(x.id, 'role', e.target.value)} />
                <input className={input} placeholder="Company" value={x.company} onChange={(e) => updExp(x.id, 'company', e.target.value)} />
                <input className={input} placeholder="2022 – Present" value={x.period} onChange={(e) => updExp(x.id, 'period', e.target.value)} />
              </div>
              <textarea rows={3} className={input} placeholder="What did you achieve? One point per line." value={x.details} onChange={(e) => updExp(x.id, 'details', e.target.value)} />
              <input className={input} placeholder="Tech used, comma separated (optional)" value={x.tech} onChange={(e) => updExp(x.id, 'tech', e.target.value)} />
              {exp.length > 1 && <button type="button" onClick={() => setExp((l) => l.filter((i) => i.id !== x.id))} className={rmBtn}>Remove</button>}
            </div>
          ))}
          <button type="button" onClick={() => setExp((l) => [...l, blankExp()])} className={addBtn}>+ Add experience</button>
        </Section>

        <Section no="03" title="Projects">
          {proj.map((x) => (
            <div key={x.id} className={card}>
              <div className="grid gap-x-5 gap-y-3 sm:grid-cols-3">
                <input className={input} placeholder="Project name" value={x.name} onChange={(e) => updProj(x.id, 'name', e.target.value)} />
                <input className={input} placeholder="Tech stack" value={x.tech} onChange={(e) => updProj(x.id, 'tech', e.target.value)} />
                <input className={input} placeholder="Link (optional)" value={x.link} onChange={(e) => updProj(x.id, 'link', e.target.value)} />
              </div>
              <textarea rows={3} className={input} placeholder="What does it do? One point per line." value={x.details} onChange={(e) => updProj(x.id, 'details', e.target.value)} />
              {proj.length > 1 && <button type="button" onClick={() => setProj((l) => l.filter((i) => i.id !== x.id))} className={rmBtn}>Remove</button>}
            </div>
          ))}
          <button type="button" onClick={() => setProj((l) => [...l, blankProj()])} className={addBtn}>+ Add project</button>
        </Section>

        <Section no="04" title="Education">
          {edu.map((x) => (
            <div key={x.id} className={card}>
              <div className="grid gap-x-5 gap-y-3 sm:grid-cols-2">
                <input className={input} placeholder="School" value={x.school} onChange={(e) => updEdu(x.id, 'school', e.target.value)} />
                <input className={input} placeholder="Degree" value={x.degree} onChange={(e) => updEdu(x.id, 'degree', e.target.value)} />
                <input className={input} placeholder="2018 – 2022" value={x.period} onChange={(e) => updEdu(x.id, 'period', e.target.value)} />
                <input className={input} placeholder="Grade / CGPA (optional) e.g. 8.5 CGPA" value={x.grade} onChange={(e) => updEdu(x.id, 'grade', e.target.value)} />
              </div>
              {edu.length > 1 && <button type="button" onClick={() => setEdu((l) => l.filter((i) => i.id !== x.id))} className={rmBtn}>Remove</button>}
            </div>
          ))}
          <button type="button" onClick={() => setEdu((l) => [...l, blankEdu()])} className={addBtn}>+ Add education</button>
        </Section>

        <Section no="05" title="Extras">
          <Field label="Achievements / Awards (one per line)">
            <textarea rows={3} className={input} value={ach} onChange={(e) => setAch(e.target.value)} placeholder="Winner, Smart India Hackathon 2025" />
          </Field>
          <Field label="Skills (comma separated)">
            <input className={input} value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="React, Node.js, SQL" />
          </Field>
        </Section>

        <div className="flex flex-wrap items-center gap-5">
          <OriginButton onClick={printPdf}>
            Download / Print PDF <span aria-hidden>↓</span>
          </OriginButton>
          <button type="button" onClick={clearAll} className={rmBtn}>Clear all</button>
          <span className="mono opacity-40">Autosaved in this browser</span>
        </div>
      </div>

      <aside className="lg:sticky lg:top-6 lg:self-start">
        <p className="mono mb-3 opacity-50 print:hidden">Live preview · {TEMPLATES.find((t) => t.id === template)?.name}</p>
        <ResumePreview template={template} data={{ ...p, exp, proj, edu, skills, ach }} />
      </aside>
    </section>
  )
}