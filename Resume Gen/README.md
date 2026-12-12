# NextStep CV — Resume Atelier

A premium React + Vite resume builder for creating polished resumes with a live preview, five presentation styles, browser autosave, and print-to-PDF export.

This project is a frontend-first application: users can build and export resumes entirely in the browser without needing a backend, database, or authentication flow.

---

## Overview

NextStep CV helps users move from blank page to production-ready resume quickly. The experience includes:

- template selection from a modern landing gallery
- structured personal, experience, project, education, skill, and achievement sections
- instant live preview on the right side
- browser-based PDF export through the print workflow
- local autosave so draft progress is preserved in the same browser
- a clean dark premium interface with animated interactions and responsive layout

The app is designed to feel lightweight and fast while still giving the user a professional final resume document.

---

## Key Features

- 5 resume templates: Classic, Minimal, Modern, Sidebar, and Academic
- Responsive builder form for personal information, experience, projects, education, skills, and achievements
- Real-time live preview panel
- Template switching with color themes and animated background treatment
- Keyboard navigation for selecting templates on the landing page
- Completion progress indicator for the resume form
- Auto-save using browser localStorage
- Clear-all action with confirmation
- PDF export via browser print dialog
- No sign-up required
- Frontend-only workflow with no backend dependency

---

## Tech Stack

### Frontend
- React 19
- Vite
- Tailwind CSS
- Motion animation library
- Three.js dependency for visual background support

### Project structure
- src/App.jsx — app shell, theme changes, global background, scroll progress, template state
- src/component/hero.jsx — template carousel / landing section
- src/component/form.jsx — form builder, data model, autosave, clear all, PDF export
- src/component/ResumeTemplates.jsx — live resume preview layouts for each template
- src/data/templates.js — reusable template definitions, theme settings, and preview image metadata
- public/templates/ — actual resume template preview images
- images/ — marketing and UI screenshots for documentation and presentation

---

## Current Project Structure

```bash
Resume Gen/
├── index.html
├── package.json
├── vite.config.js
├── postcss.config.js
├── tailwind.config.js
├── README.md
├── images/
│   ├── 01-hero-section.png
│   ├── 02-resume-templates.png
│   ├── 03-preview-section.png
│   ├── 04-form-section.png
│   ├── 05-Download.png
│   └── resume.png
├── public/
│   └── templates/
│       ├── 1st resume.png
│       ├── 2st resume.png
│       ├── 3rd resume.png
│       ├── 4rd resume.png
│       └── 5th resume.png
├── src/
│   ├── App.css
│   ├── App.jsx
│   ├── index.css
│   ├── main.jsx
│   ├── assets/
│   └── component/
│       ├── ResumeTemplates.jsx
│       ├── form.jsx
│       └── hero.jsx
└── src/data/
    └── templates.js
```

---

## Template Gallery

The app includes five different resume presentation styles:

1. Classic
2. Minimal
3. Modern
4. Sidebar
5. Academic

### Template preview images

![Hero section preview](./images/01-hero-section.png)

![Template selection preview](./images/02-resume-templates.png)

![Live preview section](./images/03-preview-section.png)

![Builder form section](./images/04-form-section.png)

![Download / PDF export preview](./images/05-Download.png)

![Final resume preview](./images/resume.png)

---

## How the App Works

1. User selects a resume template from the landing section.
2. The user fills personal, work, education, project, skill, and achievement details in the form builder.
3. The resume preview updates instantly on the right panel as entries change.
4. User can switch templates at any time without losing the draft.
5. The form is automatically saved in the browser with localStorage.
6. The user prints the document and saves it as a PDF through the browser print dialog.

This keeps the project lightweight and easy to run locally without any server setup.

---

## Installation and Setup

### Prerequisites
- Node.js 18 or newer
- npm

### Install dependencies

```bash
npm install
```

### Run locally

```bash
npm run dev
```

This starts the Vite development server. Open the local URL displayed in the terminal to use the app.

### Production build

```bash
npm run build
```

### Preview the production build

```bash
npm run preview
```

### Linting

```bash
npm run lint
```

---

## Current App Behavior

The current implementation includes:

- template switching with animated theme backgrounds
- carousel-style template selector with left/right keyboard navigation
- builder sections for:
  - full name and title
  - contact details
  - summary
  - experience entries
  - project entries
  - education entries
  - skills and achievements
- live resume preview panel
- PDF export using the browser print workflow
- autosave to browser storage
- clear-all reset option
- responsive layout for desktop and smaller screens

---

## Notes

### Browser-only app
This repository does not currently include:
- backend API
- database layer
- authentication
- user accounts
- AI evaluation service
- document generation server

The app works entirely on the frontend and stores resumes locally in the browser.

### Data persistence
Draft data is stored in localStorage under the project key used by the form logic, so the resume remains available after refresh in the same browser.

---

## Deployment

This project is suitable for static hosting platforms such as:

- Vercel
- Netlify
- GitHub Pages

### Example deployment flow

```bash
npm run build
```

Then publish the generated dist folder to your hosting provider.

---

## Customization Ideas

- add more resume templates
- add dark/light mode toggle
- add custom font selection
- support JSON resume import/export
- add cover letter generation
- add premium PDF/DOCX export with a backend service
- add resume analytics or ATS scoring

---

## License

This project is intended for personal and educational use. You can add your own license terms if you plan to distribute it publicly.

---

## Contact

This project is designed to be extended further with new templates, stronger styling, or backend-powered export features.

**Project:** NextStep CV
**Built with:** React + Vite + Tailwind CSS + Motion

---

Last updated: October 2026
