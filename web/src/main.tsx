import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { Story } from './components/Story.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {window.location.hash === '#story' ? <Story /> : <App />}
  </StrictMode>,
)
