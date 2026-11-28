/**
 * Cliente único del API.
 *
 * Todas las llamadas pasan por aquí para que el token (cookie HttpOnly) viaje siempre, para
 * que el encabezado anti-CSRF vaya en todas las peticiones y para que los errores lleguen
 * a las pantallas con una sola forma (`ApiError`): caducidad, cuenta desactivada, sin
 * permiso, conflicto o caída de la red se tratan igual en cualquier pantalla.
 */

/** Un error de validación tal como lo entrega Ninja en `detalle` (422 `entrada_invalida`). */
export type DetalleValidacion = {
  type?: string;
  loc?: (string | number)[];
  msg?: string;
  [extra: string]: unknown;
};

/** Cuerpo de error del API: `{codigo, mensaje, campo, detalle?}`. */
export type ErrorApi = {
  codigo: string;
  mensaje: string;
  campo?: string | null;
  detalle?: DetalleValidacion[];
};

/** Códigos de error conocidos del API (el backend puede añadir más). */
export const CODIGOS = {
  sinConexion: 'sin_conexion',
  sinSesion: 'sin_sesion',
  sinPermiso: 'sin_permiso',
  csrf: 'csrf',
  noEncontrado: 'no_encontrado',
  conflicto: 'conflicto',
  entradaInvalida: 'entrada_invalida',
  respuestaNoValida: 'respuesta_no_valida',
} as const;

export class ApiError extends Error {
  /** Código HTTP; `0` cuando la petición ni siquiera llegó al servidor. */
  readonly estado: number;
  readonly codigo: string;
  readonly campo: string | null;
  readonly detalle: DetalleValidacion[] | null;

  constructor(estado: number, cuerpo: Partial<ErrorApi>) {
    super(cuerpo.mensaje ?? 'No se pudo completar la operación');
    this.name = 'ApiError';
    this.estado = estado;
    this.codigo = cuerpo.codigo ?? 'error_desconocido';
    this.campo = cuerpo.campo ?? null;
    this.detalle = Array.isArray(cuerpo.detalle) ? cuerpo.detalle : null;
  }

  /** La petición no llegó al servidor (sin red, servidor caído, CORS…). */
  get sinConexion(): boolean {
    return this.estado === 0;
  }

  /** No hay sesión válida (401). */
  get sinSesion(): boolean {
    return this.estado === 401;
  }

  /** Hay sesión pero no alcanza (403: sin permiso, CSRF, cuenta inactiva en el login). */
  get prohibido(): boolean {
    return this.estado === 403;
  }

  /** Fallo del servidor o de la red: vale la pena ofrecer "reintentar". */
  get transitorio(): boolean {
    return this.estado === 0 || this.estado >= 500;
  }
}

/** Para no confundir una cancelación (desmontaje, cambio de filtros) con un error. */
export function esCancelacion(fallo: unknown): boolean {
  return fallo instanceof DOMException
    ? fallo.name === 'AbortError'
    : fallo instanceof Error && fallo.name === 'AbortError';
}

type Escucha = () => void;

const escuchasSinSesion = new Set<Escucha>();

/** Avisa cuando el API responde 401, para que la sesión se limpie y se vaya a /login. */
export function alPerderLaSesion(escucha: Escucha): () => void {
  escuchasSinSesion.add(escucha);
  return () => {
    escuchasSinSesion.delete(escucha);
  };
}

function avisarSinSesion() {
  escuchasSinSesion.forEach((escucha) => escucha());
}

/** Raíz del API. Por defecto el mismo origen (`/api`, servido por el proxy de Vite). */
export const URL_API: string = import.meta.env.VITE_API_URL ?? '/api';

/** Encabezado que el API exige en todo método que no sea GET/HEAD/OPTIONS (anti-CSRF). */
export const ENCABEZADO_CSRF = { 'X-AMER-Solicitud': '1' } as const;

export type ValorQuery = string | number | boolean | null | undefined;

export type Opciones = {
  metodo?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  cuerpo?: unknown;
  /** Parámetros de la URL; los `undefined`/`null` se omiten. Un arreglo repite la clave. */
  query?: Record<string, ValorQuery | ValorQuery[]>;
  /** Para cancelar la petición (ver `useConsulta`). */
  signal?: AbortSignal;
  /** Encabezados adicionales; no pueden quitar el de CSRF ni el Content-Type. */
  headers?: Record<string, string>;
  /** Para el propio login: un 401 ahí es "credenciales malas", no "perdí la sesión". */
  silenciarSinSesion?: boolean;
};

/** Arma `?a=1&b=2` omitiendo los valores vacíos. */
export function armarQuery(query: Opciones['query']): string {
  if (query === undefined) return '';
  const params = new URLSearchParams();
  for (const [clave, valor] of Object.entries(query)) {
    const valores = Array.isArray(valor) ? valor : [valor];
    for (const v of valores) {
      if (v === undefined || v === null) continue;
      params.append(clave, String(v));
    }
  }
  const texto = params.toString();
  return texto === '' ? '' : `?${texto}`;
}

/** Hace la petición y traduce los errores a `ApiError`; devuelve la respuesta correcta. */
async function enviar(ruta: string, opciones: Opciones): Promise<Response> {
  const { metodo = 'GET', cuerpo, query, signal, headers, silenciarSinSesion = false } = opciones;

  const esFormulario = typeof FormData !== 'undefined' && cuerpo instanceof FormData;
  let respuesta: Response;
  try {
    respuesta = await fetch(`${URL_API}${ruta}${armarQuery(query)}`, {
      method: metodo,
      // La cookie de sesión es HttpOnly: sin esto no viaja.
      credentials: 'include',
      headers: {
        ...headers,
        // Siempre, también en GET: no estorba y el API lo exige en el resto de métodos. Con
        // `FormData` (carga de archivos, HU-028) el navegador pone el multipart con su límite.
        ...(esFormulario ? {} : { 'Content-Type': 'application/json' }),
        ...ENCABEZADO_CSRF,
      },
      body: cuerpo === undefined ? undefined : esFormulario ? cuerpo : JSON.stringify(cuerpo),
      signal,
    });
  } catch (fallo) {
    // Una cancelación se propaga tal cual: quien canceló no espera un mensaje de error.
    if (esCancelacion(fallo)) throw fallo;
    throw new ApiError(0, {
      codigo: CODIGOS.sinConexion,
      mensaje: 'No se pudo conectar con el servidor',
    });
  }

  if (respuesta.status === 401 && !silenciarSinSesion) {
    avisarSinSesion();
  }

  if (!respuesta.ok) {
    throw new ApiError(respuesta.status, await leerError(respuesta));
  }
  return respuesta;
}

export async function pedir<T>(ruta: string, opciones: Opciones = {}): Promise<T> {
  const respuesta = await enviar(ruta, opciones);

  if (respuesta.status === 204) {
    return undefined as T;
  }

  return (await respuesta.json()) as T;
}

/** Nombre del archivo de `Content-Disposition: attachment; filename="x.xlsx"` (o `null`). */
export function nombreDeArchivo(disposicion: string | null): string | null {
  if (!disposicion) return null;
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposicion);
  if (utf8) return decodeURIComponent(utf8[1].trim());
  const simple = /filename="?([^";]+)"?/i.exec(disposicion);
  return simple ? simple[1].trim() : null;
}

export type ArchivoDescargado = { blob: Blob; nombre: string | null; encabezados: Headers };

/**
 * Como `pedir`, pero para respuestas que son un archivo (HU-025): mismos errores, mismo CSRF y
 * misma cookie; devuelve el contenido y el nombre que manda el backend.
 */
export async function descargar(ruta: string, opciones: Opciones = {}): Promise<ArchivoDescargado> {
  const respuesta = await enviar(ruta, opciones);
  return {
    blob: await respuesta.blob(),
    nombre: nombreDeArchivo(respuesta.headers.get('Content-Disposition')),
    encabezados: respuesta.headers,
  };
}

async function leerError(respuesta: Response): Promise<Partial<ErrorApi>> {
  let cuerpo: Partial<ErrorApi> | null = null;
  try {
    cuerpo = (await respuesta.json()) as Partial<ErrorApi>;
  } catch {
    // El backend siempre responde JSON; si llega otra cosa (un 502 del proxy, por
    // ejemplo) hace falta un mensaje igualmente.
  }
  if (cuerpo === null || typeof cuerpo !== 'object') {
    return {
      codigo: CODIGOS.respuestaNoValida,
      mensaje: 'El servidor no respondió correctamente',
    };
  }
  if (respuesta.status === 403 && cuerpo.codigo === undefined) {
    return { ...cuerpo, codigo: CODIGOS.sinPermiso };
  }
  return cuerpo;
}
