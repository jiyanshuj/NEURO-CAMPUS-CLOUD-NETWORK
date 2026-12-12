// Each template is its own "world": page bg, accent, ink, glow, plus a background pattern.
// image/fit/bg are unchanged (used by the 3D carousel in Hero).
export const TEMPLATES = [
  {
    id: 'classic', name: 'Classic', note: 'Single column. Ruled-paper calm, ATS-safe.',
    theme: {
      bg: '#14100c', accent: '#f2b84b', ink: '#f4eadb', glow: '#b4531a',
      pattern: 'repeating-linear-gradient(0deg, transparent 0 39px, rgba(255,235,200,.045) 39px 40px)', size: 'auto',
    },
    image: './templates/1st%20resume.png', fit: 'cover', bg: '#fff',
  },
  {
    id: 'minimal', name: 'Minimal', note: 'Airy columns. Quiet slate, lots of room.',
    theme: {
      bg: '#11151b', accent: '#aebfd3', ink: '#e8edf3', glow: '#4b6a8f',
      pattern: 'repeating-linear-gradient(90deg, transparent 0 119px, rgba(200,220,255,.05) 119px 120px)', size: 'auto',
    },
    image: './templates/2st%20resume.png', fit: 'cover', bg: '#fff',
  },
  {
    id: 'modern', name: 'Modern', note: 'Two columns, chips, icon headings.',
    theme: {
      bg: '#06121e', accent: '#38bdf8', ink: '#e6f4ff', glow: '#0b6fb5',
      pattern: 'radial-gradient(rgba(150,215,255,.12) 1px, transparent 1.3px)', size: '22px 22px',
    },
    image: './templates/3rd%20resume.png', fit: 'cover', bg: '#fff',
  },
  {
    id: 'sidebar', name: 'Sidebar', note: 'Navy rail + content. Blueprint grid.',
    theme: {
      bg: '#020f1f', accent: '#5eead4', ink: '#e3fbf6', glow: '#0f766e',
      pattern: 'linear-gradient(rgba(94,234,212,.06) 1px, transparent 1px), linear-gradient(90deg, rgba(94,234,212,.06) 1px, transparent 1px)', size: '48px 48px, 48px 48px',
    },
    image: './templates/4rd%20resume.png', fit: 'contain',
    // navy sidebar is 304px of the 794px-wide image = 38.3%
    bg: 'linear-gradient(to right, #021428 38.3%, #fff 38.3%)',
  },
  {
    id: 'academic', name: 'Academic', note: 'Serif CV. Burgundy small-caps, two columns.',
    theme: {
      bg: '#19090d', accent: '#f0d28a', ink: '#f6ebe4', glow: '#8a1c2e',
      pattern: 'repeating-linear-gradient(135deg, transparent 0 17px, rgba(255,220,200,.035) 17px 18px)', size: 'auto',
    },
    image: './templates/5th%20resume.png', fit: 'cover', bg: '#fff',
  },
]