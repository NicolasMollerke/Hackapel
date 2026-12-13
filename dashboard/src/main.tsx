import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/lato/latin-400.css'
import '@fontsource/lato/latin-700.css'
import '@fontsource/red-hat-mono/latin-600.css'
import '@fontsource/red-hat-text/latin-600.css'
import '@fontsource/red-hat-text/latin-700.css'
import '@fontsource-variable/material-symbols-outlined/fill.css'
import './index.css'
import App from './App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
