import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
// Playwright levanta el API en otro puerto para no pisar el entorno de desarrollo.
const PUERTO_API = process.env.AMER_API_PUERTO ?? '8000'

// El API se sirve por el mismo origen que la SPA para que la cookie de sesión (HttpOnly)
// viaje como cookie de primera parte: sin CORS con credenciales y sin CSRF entre sitios.
// Ver design.md D2 de openspec/changes/archive/2026-09-11-hu-001-autenticacion.
const proxy = {
  '/api': {
    target: `http://127.0.0.1:${PUERTO_API}`,
    changeOrigin: false,
  },
}

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  // `vite preview` sirve el build con el mismo proxy, para probarlo igual que en desarrollo.
  preview: { proxy },
})
