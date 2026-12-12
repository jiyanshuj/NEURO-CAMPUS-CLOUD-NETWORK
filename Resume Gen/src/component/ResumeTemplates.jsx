// Live-preview layouts mirroring the five template images.
// `d` shape: name, title, email, phone, location, linkedin, github, portfolio (optional), summary,
//            exp[{role,company,period,tech,details}], proj[{name,tech,link,details}],
//            edu[{school,degree,period,grade (optional)}], skills (comma string), ach (one achievement per line)
const lines = (s = '') => s.split('\n').filter(Boolean)
const csv = (s = '') => s.split(',').map((x) => x.trim()).filter(Boolean)
const expOf = (d) => d.exp.filter((x) => x.role || x.company)
const projOf = (d) => d.proj.filter((x) => x.name)
const eduOf = (d) => d.edu.filter((x) => x.school)
const contacts = (d) =>
  [['Email', d.email], ['Phone', d.phone], ['Location', d.location], ['LinkedIn', d.linkedin], ['GitHub', d.github], ['Website', d.portfolio]].filter(([, v]) => v)

function Bullets({ text, cls = '' }) {
  return <ul className={`list-disc pl-5 ${cls}`}>{lines(text).map((l, i) => <li key={i}>{l}</li>)}</ul>
}
const Tech = ({ t }) => (t ? <div className="italic text-stone-500">Tech: {t}</div> : null)

/* ---------- Classic ---------- */
function Classic({ d }) {
  const top = [d.email, d.phone, d.linkedin, d.github, d.portfolio].filter(Boolean)
  const H = ({ children }) => <h4 className="mt-4 border-b border-stone-700 pb-0.5 text-sm">{children}</h4>
  return (
    <div className="text-[12px] leading-snug">
      <h3 className="text-center text-3xl font-bold">{d.name || 'First Last'}</h3>
      <p className="text-center text-[11px]">{top.join('  |  ')}</p>
      {d.summary && <p className="mt-3">{d.summary}</p>}
      {eduOf(d).length > 0 && <H>Education</H>}
      {eduOf(d).map((x) => (
        <div key={x.id} className="mt-1 flex justify-between"><span><b>{x.school}</b><br /><i>{x.degree}{x.grade && ` (${x.grade})`}</i></span><span>{x.period}</span></div>
      ))}
      {expOf(d).length > 0 && <H>Experience</H>}
      {expOf(d).map((x) => (
        <div key={x.id} className="mt-2">
          <div className="flex justify-between"><b>{x.company}</b><span>{x.period}</span></div>
          <i>{x.role}</i><Tech t={x.tech} /><Bullets text={x.details} />
        </div>
      ))}
      {projOf(d).length > 0 && <H>Projects</H>}
      {projOf(d).map((x) => (
        <div key={x.id} className="mt-2">
          <b>{x.name}</b>{x.tech && <i> | {x.tech}</i>}{x.link && <span> | {x.link}</span>}
          <Bullets text={x.details} />
        </div>
      ))}
      {lines(d.ach).length > 0 && <><H>Achievements</H><Bullets text={d.ach} /></>}
      {csv(d.skills).length > 0 && <><H>Technical Skills</H><p className="mt-1">{csv(d.skills).join(', ')}</p></>}
    </div>
  )
}

/* ---------- Minimal ---------- */
function Minimal({ d }) {
  const Row = ({ label, children }) => (
    <div className="mt-4 grid grid-cols-[90px_1fr] gap-3 border-t border-stone-800 pt-2">
      <span className="text-[10px] font-semibold uppercase tracking-widest">{label}</span><div>{children}</div>
    </div>
  )
  const [first, ...rest] = (d.name || 'Your Name').split(' ')
  return (
    <div className="text-[11px] leading-snug text-stone-600">
      <div className="border-l-2 border-stone-800 pl-3">
        <div className="text-2xl font-light uppercase tracking-[0.3em] text-slate-500">{first}</div>
        <div className="text-lg font-light uppercase tracking-widest">{rest.join(' ')}</div>
      </div>
      {contacts(d).length > 0 && (
        <Row label="Contact">
          {contacts(d).map(([k, v]) => <div key={k}><b className="inline-block w-16 text-stone-800">{k}</b>{v}</div>)}
        </Row>
      )}
      {d.summary && <Row label="About me"><p>{d.summary}</p></Row>}
      {expOf(d).length > 0 && (
        <Row label="Experience">{expOf(d).map((x) => (
          <div key={x.id} className="mb-2">
            <div className="flex justify-between font-semibold uppercase text-stone-800"><span>{x.role}</span><span className="text-slate-500">{x.period}</span></div>
            <i className="text-slate-500">{x.company}</i><Tech t={x.tech} /><Bullets text={x.details} />
          </div>))}
        </Row>
      )}
      {projOf(d).length > 0 && (
        <Row label="Projects">{projOf(d).map((x) => (
          <div key={x.id} className="mb-2">
            <div className="font-semibold uppercase text-stone-800">{x.name}</div>
            <i className="text-slate-500">{[x.tech, x.link].filter(Boolean).join(' | ')}</i><Bullets text={x.details} />
          </div>))}
        </Row>
      )}
      {eduOf(d).length > 0 && (
        <Row label="Education">{eduOf(d).map((x) => (
          <div key={x.id} className="mb-2">
            <div className="flex justify-between font-semibold uppercase text-stone-800"><span>{x.degree}</span><span className="text-slate-500">{x.period}</span></div>
            <i className="text-slate-500">{x.school}</i>{x.grade && <div>Grade: {x.grade}</div>}
          </div>))}
        </Row>
      )}
      {lines(d.ach).length > 0 && <Row label="Achievements"><Bullets text={d.ach} /></Row>}
      {csv(d.skills).length > 0 && <Row label="Skills"><p>{csv(d.skills).join(' · ')}</p></Row>}
    </div>
  )
}

/* ---------- Modern (two columns, icon headings, chips) ---------- */
function Modern({ d }) {
  const H = ({ icon, children }) => (
    <h4 className="mb-1 mt-4 flex items-center gap-2 text-[15px] font-bold uppercase text-sky-500">
      <span className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-black text-[11px] text-white">{icon}</span>
      {children}
    </h4>
  )
  const Chips = ({ list }) =>
    list.length > 0 ? <div className="mt-1 flex flex-wrap gap-1">{list.map((s, i) => <span key={i} className="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] text-sky-900">{s}</span>)}</div> : null
  const hasRight = projOf(d).length > 0 || eduOf(d).length > 0 || lines(d.ach).length > 0
  return (
    <div className="text-[11px] leading-snug">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h3 className="text-4xl font-black leading-none tracking-tight">{d.name || 'Your Name'}</h3>
          <p className="mt-1 text-[11px] text-stone-500">{d.title}</p>
        </div>
        <div className="text-right text-[10.5px] text-stone-500">
          {contacts(d).map(([k, v]) => <div key={k}>{k} <b className="text-stone-900">{v}</b></div>)}
        </div>
      </div>

      {d.summary && <><H icon="¶">Summary</H><p>{d.summary}</p></>}

      <div className={`grid gap-x-5 ${hasRight ? 'grid-cols-[1.15fr_1fr]' : ''}`}>
        <div>
          {expOf(d).length > 0 && <H icon="✎">Work</H>}
          {expOf(d).map((x) => (
            <div key={x.id} className="mb-3">
              <b className="text-[13px]">{[x.role, x.period].filter(Boolean).join(' / ')}</b>
              {x.company && <div className="font-semibold">{x.company}</div>}
              <Bullets text={x.details} />
              <Chips list={csv(x.tech)} />
            </div>
          ))}
          {csv(d.skills).length > 0 && <><H icon="☰">Skills</H><Chips list={csv(d.skills)} /></>}
        </div>

        {hasRight && (
          <div>
            {projOf(d).length > 0 && <H icon="✦">Projects</H>}
            <ul className="list-disc pl-4">
              {projOf(d).map((x) => (
                <li key={x.id} className="mb-1">
                  <b>{x.name}</b>{lines(x.details).length > 0 && <> — {lines(x.details).join(' ')}</>}
                  {x.tech && <> – <b>{x.tech}</b></>}{x.link && <span className="text-sky-600"> {x.link}</span>}
                </li>
              ))}
            </ul>
            {eduOf(d).length > 0 && <H icon="◆">Education</H>}
            {eduOf(d).map((x) => (
              <div key={x.id} className="mb-2"><b className="text-[12px]">{[x.degree, x.period].filter(Boolean).join(' - ')}</b><div>{x.school}</div>{x.grade && <div className="text-stone-500">Grade: {x.grade}</div>}</div>
            ))}
            {lines(d.ach).length > 0 && <><H icon="★">Awards</H><Bullets cls="pl-4" text={d.ach} /></>}
          </div>
        )}
      </div>
    </div>
  )
}

/* ---------- Sidebar ---------- */
function Sidebar({ d }) {
  const S = ({ t, children }) => <div className="border-t border-white/30 py-3">{t && <div className="mb-1 text-sm">{t}</div>}{children}</div>
  const H = ({ children }) => <h4 className="mt-4 flex items-center gap-2 text-sm"><span>{children}</span><span className="h-px flex-1 bg-stone-700" /></h4>
  const links = [['LinkedIn', d.linkedin], ['GitHub', d.github], ['Portfolio', d.portfolio]].filter(([, v]) => v)
  return (
    <div className="-m-8 flex min-h-[640px] print:min-h-[296mm] text-[11px] leading-snug">
      <aside className="w-[38%] bg-[#021428] p-4 text-white">
        <div className="pb-3 text-sm">Personal info</div>
        <S>{[d.phone, d.email, d.location].filter(Boolean).map((x, i) => <div key={i} className="mb-1 break-words">{x}</div>)}</S>
        {links.length > 0 && <S t="Links">{links.map(([k, v]) => <div key={k} className="mb-1 break-words"><span className="opacity-60">{k}</span><br />{v}</div>)}</S>}
        {csv(d.skills).length > 0 && <S t="Skills">{csv(d.skills).map((x, i) => <div key={i}>○ {x}</div>)}</S>}
      </aside>
      <div className="flex-1 p-4">
        <h3 className="text-2xl">{d.name || 'John Doe'}</h3><p>{d.title || 'Title'}</p>
        {d.summary && <p className="mt-3">{d.summary}</p>}
        {expOf(d).length > 0 && <H>Work Experience</H>}
        {expOf(d).map((x) => (
          <div key={x.id} className="mt-2"><b className="text-sm">{[x.role, x.company].filter(Boolean).join(', ')}</b><div className="text-[10px]">{x.period}</div><Tech t={x.tech} /><Bullets text={x.details} /></div>
        ))}
        {projOf(d).length > 0 && <H>Projects</H>}
        {projOf(d).map((x) => (
          <div key={x.id} className="mt-2"><b className="text-sm">{x.name}</b>{x.tech && <div className="text-[10px] italic">{x.tech}</div>}<Bullets text={x.details} /></div>
        ))}
        {eduOf(d).length > 0 && <H>Education</H>}
        {eduOf(d).map((x) => (<div key={x.id} className="mt-2"><b className="text-sm">{[x.degree, x.school].filter(Boolean).join(', ')}</b><div className="text-[10px]">{x.period}</div>{x.grade && <div className="text-[10px]">Grade: {x.grade}</div>}</div>))}
        {lines(d.ach).length > 0 && <><H>Achievements</H><Bullets text={d.ach} /></>}
      </div>
    </div>
  )
}

/* ---------- Academic (serif, two columns, burgundy small-caps headings) ---------- */
function Academic({ d }) {
  const H = ({ children }) => (
    <h4 className="mb-2 mt-4 border-b border-stone-500 pb-0.5 text-[13px]" style={{ color: '#7a1020', fontVariant: 'small-caps' }}>{children}</h4>
  )
  return (
    <div className="font-serif text-[11px] leading-snug text-stone-800">
      <h3 className="text-center text-3xl">{d.name || 'Your Name'}</h3>
      <p className="text-center text-xl italic">{d.title || 'Curriculum Vitae'}</p>
      <div className="mt-3 grid grid-cols-[1.1fr_1fr] gap-x-6">
        <div>
          {expOf(d).length > 0 && <H>Work experience</H>}
          {expOf(d).map((x) => (
            <div key={x.id} className="mb-3">
              <div className="text-right text-[10px]" style={{ fontVariant: 'small-caps' }}>{x.period}</div>
              <div>{x.company}</div>
              <div className="text-[14px] italic">{x.role}</div>
              <Tech t={x.tech} /><Bullets cls="mt-1" text={x.details} />
            </div>
          ))}
          {eduOf(d).length > 0 && <H>Education</H>}
          {eduOf(d).map((x) => (
            <div key={x.id} className="mb-2 grid grid-cols-[70px_1fr] gap-2">
              <span>{x.period}</span>
              <div><b>{x.degree}</b><div className="italic">{x.school}{x.grade && ` (${x.grade})`}</div></div>
            </div>
          ))}
        </div>
        <div>
          {contacts(d).length > 0 && (
            <div className="rounded-sm p-2 text-stone-600" style={{ background: '#f5dd9e' }}>
              {contacts(d).map(([k, v]) => <div key={k} className="break-words">{v}</div>)}
            </div>
          )}
          {d.summary && <><H>Profile</H><p>{d.summary}</p></>}
          {projOf(d).length > 0 && <H>Projects</H>}
          {projOf(d).map((x) => (
            <div key={x.id} className="mb-2">
              <b>{x.name}</b>{x.tech && <div className="italic">{x.tech}</div>}{x.link && <div>{x.link}</div>}
              <Bullets text={x.details} />
            </div>
          ))}
          {lines(d.ach).length > 0 && <><H>Achievements</H><Bullets text={d.ach} /></>}
          {csv(d.skills).length > 0 && <><H>Skills</H><p>{csv(d.skills).join(', ')}</p></>}
        </div>
      </div>
    </div>
  )
}

const MAP = { classic: Classic, minimal: Minimal, modern: Modern, sidebar: Sidebar, academic: Academic }

export default function ResumePreview({ template, data }) {
  const T = MAP[template] || Classic
  return (
    <>
      {/* Print only the resume: everything else is removed from the layout (no blank/black pages). */}
      <style>{`
        @media print {
          @page { size: A4; margin: 0; }
          html, body, main { background: #fff !important; background-image: none !important; margin: 0 !important; padding: 0 !important; height: auto !important; }
          #builder { display: block !important; padding: 0 !important; margin: 0 !important; max-width: none !important; }
          #builder aside { position: static !important; }
          #resume-preview {
            position: static !important; visibility: visible !important; box-shadow: none !important; border-radius: 0 !important;
            min-height: 296mm !important; width: 100% !important;
            -webkit-print-color-adjust: exact; print-color-adjust: exact;
          }
          #resume-preview * { visibility: visible !important; }
        }
      `}</style>
      <article id="resume-preview" className="min-h-[640px] overflow-hidden rounded-lg bg-white p-8 text-stone-800 shadow-2xl">
        <T d={data} />
      </article>
    </>
  )
}