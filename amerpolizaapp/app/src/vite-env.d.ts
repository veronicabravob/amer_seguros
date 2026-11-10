/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Raíz del API. Si no se define, la SPA usa `/api` del mismo origen (proxy de Vite). */
  readonly VITE_API_URL?: string;
  /** Milisegundos mínimos entre revalidaciones de la sesión (por defecto 30000). */
  readonly VITE_REVALIDAR_SESION_MS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
