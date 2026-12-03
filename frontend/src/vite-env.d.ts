/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Address of the deployed API, e.g. https://api.example.com (empty in development). */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
