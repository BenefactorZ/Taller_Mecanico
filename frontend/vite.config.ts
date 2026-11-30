import { defineConfig, loadEnv, type Plugin } from 'vite'
import vue from '@vitejs/plugin-vue'

/**
 * Genera `dist/serve.json` para publicar con `npx serve -s dist`:
 * - cabeceras de seguridad, con una CSP que sólo permite llamar a la API configurada en `VITE_API_URL`;
 * - `cleanUrls: false`, para que `serve` no redirija cualquier `algo.html` (los escáneres lo reportaban como rutas encontradas).
 */
function configuracionServe(apiUrl: string): Plugin {
  // Una URL relativa (p. ej. «/api») queda cubierta por 'self'
  const origenApi = /^https?:\/\//.test(apiUrl) ? new URL(apiUrl).origin : ''
  const csp = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com", // Vuetify inserta estilos en línea
    "font-src 'self' data: https://fonts.gstatic.com",
    "img-src 'self' data: blob:", // las fotos protegidas se muestran como blob
    `connect-src 'self' ${origenApi}`.trim(),
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'"
  ].join('; ')
  const cabeceras = {
    'Content-Security-Policy': csp,
    'X-Frame-Options': 'DENY',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'no-referrer',
    'Strict-Transport-Security': 'max-age=31536000'
  }
  return {
    name: 'configuracion-serve',
    apply: 'build',
    generateBundle() {
      const config = { cleanUrls: false, headers: [{ source: '**', headers: Object.entries(cabeceras).map(([key, value]) => ({ key, value })) }] }
      this.emitFile({ type: 'asset', fileName: 'serve.json', source: JSON.stringify(config, null, 2) })
    }
  }
}

export default defineConfig(({ mode }) => {
  const apiUrl = loadEnv(mode, '.', 'VITE_').VITE_API_URL ?? 'http://localhost:8000/api'
  return { plugins: [vue(), configuracionServe(apiUrl)] }
})
