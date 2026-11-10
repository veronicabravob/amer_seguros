/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Raíz del API. Si no se define, la SPA usa `/api` del mismo origen (proxy de Vite). */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
