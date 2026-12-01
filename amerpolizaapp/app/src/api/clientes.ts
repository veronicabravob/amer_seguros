/** Llamadas de clientes (HU-008..011) y utilidades de presentación. */

import { fechaCorta } from '../data/fechas';
import { pedir } from './client';
import {
  claveDe,
  enConsulta,
  escribirSeleccion,
  id,
  leerSeleccion,
  texto,
  todos,
  unoDe,
  type Seleccion,
} from '../components/filtros/seleccion';
import { hoyIso } from './expediente';

export type TipoCliente = 'Persona' | 'Empresa' | 'Consorcio';
export type EstadoCliente = 'Prospecto' | 'Cliente' | 'Inactivo';

export const TIPOS_CLIENTE: TipoCliente[] = ['Persona', 'Empresa', 'Consorcio'];

/** Una fila del listado (`GET /api/clientes`). */
export type ClienteFila = {
  id: number;
  tipo: TipoCliente;
  nombre: string;
  tipo_documento: string;
  documento: string;
  telefono: string;
  correo: string;
  ciudad: string;
  estado: EstadoCliente;
  /** Pólizas asociadas: lo calcula el backend. */
  polizas: number;
  creado_en: string;
};

export type ConteosClientes = { todos: number } & Record<EstadoCliente, number>;

export type PaginaClientes = {
  resultados: ClienteFila[];
  /** Clientes que cumplen todos los filtros. */
  total: number;
  /** Todos los clientes de la agencia. */
  total_agencia: number;
  pagina: number;
  tam: number;
  paginas: number;
  /** Por estado, con la búsqueda, el tipo y la ciudad aplicados (no el estado). */
  conteos: ConteosClientes;
  ciudades: string[];
};

export type FiltrosClientes = {
  q?: string;
  /** HU-047: uno o varios estados (vacío o sin definir: todos). */
  estado?: EstadoCliente | EstadoCliente[];
  tipo?: Seleccion<TipoCliente>;
  ciudad?: Seleccion<string>;
  pagina?: number;
};

export function listarClientes(
  filtros: FiltrosClientes = {},
  signal?: AbortSignal,
): Promise<PaginaClientes> {
  const q = filtros.q?.trim();
  return pedir<PaginaClientes>('/clientes', {
    query: {
      q: q === '' ? undefined : q,
      estado: filtros.estado,
      ...enConsulta('tipo', filtros.tipo ?? todos()),
      ...enConsulta('ciudad', filtros.ciudad ?? todos()),
      pagina: filtros.pagina,
    },
    signal,
  });
}

// --- filtros en la URL (HU-047) ---------------------------------------------------------------

export const ESTADOS_CLIENTE: EstadoCliente[] = ['Cliente', 'Prospecto', 'Inactivo'];

export type EstadoListadoClientes = {
  q: string;
  /** Vacío: «Todos». */
  estado: EstadoCliente[];
  tipo: Seleccion<TipoCliente>;
  ciudad: Seleccion<string>;
  pagina: number;
};

/** Lee `?q=&estado=&tipo=&tipo_excluir=&ciudad=&ciudad_excluir=&pagina=`. */
export function leerListadoClientes(params: URLSearchParams): EstadoListadoClientes {
  return {
    q: params.get('q') ?? '',
    estado: leerSeleccion(params, 'estado', unoDe(ESTADOS_CLIENTE)).valores,
    tipo: leerSeleccion(params, 'tipo', unoDe(TIPOS_CLIENTE)),
    ciudad: leerSeleccion(params, 'ciudad', texto),
    pagina: id(params.get('pagina') ?? '') ?? 1,
  };
}

export function escribirListadoClientes(e: EstadoListadoClientes): URLSearchParams {
  const params = new URLSearchParams();
  if (e.q !== '') params.set('q', e.q);
  for (const estado of e.estado) params.append('estado', estado);
  escribirSeleccion(params, 'tipo', e.tipo);
  escribirSeleccion(params, 'ciudad', e.ciudad);
  if (e.pagina > 1) params.set('pagina', String(e.pagina));
  return params;
}

export function claveListadoClientes(e: EstadoListadoClientes): string {
  return [e.q, e.estado.join('|'), claveDe(e.tipo), claveDe(e.ciudad), e.pagina].join(';');
}

// --- presentación ----------------------------------------------------------------------------

/** CA-7: iniciales del avatar (dos primeras palabras). "Álvaro Salgado" → "ÁS". */
export function iniciales(nombre: string): string {
  const partes = nombre.replace(/[—-].*/, '').trim().split(/\s+/);
  return (((partes[0] || '')[0] || '') + ((partes[1] || '')[0] || '')).toUpperCase();
}

/** Clases del avatar y de la etiqueta de tipo (`.cav`, `.tp`), como el prototipo. */
export function clasesDeTipo(tipo: TipoCliente) {
  return {
    avatar: tipo === 'Empresa' ? 'emp' : tipo === 'Consorcio' ? 'con' : '',
    etiqueta: tipo === 'Empresa' ? 'tp-emp' : tipo === 'Consorcio' ? 'tp-con' : 'tp-per',
    texto: tipo.toUpperCase(),
  };
}

/** Números de página a mostrar en el `.pager`: como mucho cinco alrededor de la actual. */
export function paginasVisibles(actual: number, total: number): number[] {
  const desde = Math.max(1, Math.min(actual - 2, total - 4));
  const hasta = Math.min(total, desde + 4);
  return Array.from({ length: hasta - desde + 1 }, (_, i) => desde + i);
}

/** Clase del `StatusBadge` según el estado del cliente. */
export function claseDeEstado(estado: EstadoCliente): string {
  return estado === 'Cliente' ? 'st-vigente' : estado === 'Prospecto' ? 'st-vencer' : 'st-off';
}

// --- alta y borradores (HU-009) -------------------------------------------------------------

export type TipoDocumento = 'C.C.' | 'C.E.' | 'NIT' | 'Pasaporte';

/** Tipos de documento por tipo de cliente (espejo de `services.TIPOS_DOCUMENTO_POR_TIPO`). */
export const TIPOS_DOCUMENTO_POR_TIPO: Record<TipoCliente, TipoDocumento[]> = {
  Persona: ['C.C.', 'C.E.', 'NIT', 'Pasaporte'],
  Empresa: ['NIT'],
  Consorcio: ['NIT'],
};

export const NOMBRE_TIPO_DOCUMENTO: Record<TipoDocumento, string> = {
  'C.C.': 'Cédula de ciudadanía',
  'C.E.': 'Cédula de extranjería',
  NIT: 'NIT',
  Pasaporte: 'Pasaporte',
};

/** HU-043: el representante legal es una persona natural (sin NIT); C.C. por omisión. */
export const TIPOS_DOCUMENTO_REPRESENTANTE: TipoDocumento[] = ['C.C.', 'C.E.', 'Pasaporte'];
export const EDAD_MINIMA_REPRESENTANTE = 18;

export const GENEROS = ['Femenino', 'Masculino', 'Otro'] as const;
export const ESTADOS_CIVILES = [
  'Soltero(a)',
  'Casado(a)',
  'Unión libre',
  'Divorciado(a)',
  'Viudo(a)',
] as const;
export const CATEGORIAS = ['VIP', 'Corporativo', 'Referido'] as const;

/** Preferencias de notificación, en el orden del formulario. */
export const PREFERENCIAS = [
  { campo: 'notif_poliza_por_vencer', etiqueta: 'Póliza por vencer' },
  { campo: 'notif_cobros_por_vencer', etiqueta: 'Cobros por vencer' },
  { campo: 'notif_soat_por_vencer', etiqueta: 'SOAT / Tecnomecánica por vencer' },
  { campo: 'notif_cumpleanos', etiqueta: 'Tarjeta de cumpleaños' },
  { campo: 'notif_aviso_cancelacion', etiqueta: 'Aviso de cancelación' },
] as const;

export type Preferencia = (typeof PREFERENCIAS)[number]['campo'];

/** Lo que escribe el formulario. Los números viajan como texto ("" = sin dato). */
export type ClienteEntrada = {
  tipo_documento: TipoDocumento;
  documento: string;
  nombres: string;
  apellidos: string;
  razon_social: string;
  fecha_nacimiento: string;
  genero: string;
  estado_civil: string;
  correo: string;
  telefono: string;
  direccion: string;
  pais: string;
  departamento: string;
  ciudad: string;
  categoria: string;
  referido_por: string;
  ingreso_mensual: string;
  patrimonio: string;
  casa_propia: boolean;
  tiene_hijos: boolean;
  vehiculo_propio: boolean;
  observaciones: string;
  /** HU-043: sólo Empresa y Consorcio. */
  representante_nombre: string;
  representante_tipo_documento: string;
  representante_documento: string;
  representante_fecha_nacimiento: string;
  autoriza_datos: boolean;
} & Record<Preferencia, boolean>;

/** El cliente completo, como lo devuelve el API (alta, borradores y ficha). */
export type ClienteApi = Omit<
  ClienteEntrada,
  'fecha_nacimiento' | 'ingreso_mensual' | 'patrimonio' | 'representante_fecha_nacimiento'
> & {
  id: number;
  tipo: TipoCliente;
  nombre: string;
  fecha_nacimiento: string | null;
  representante_fecha_nacimiento: string | null;
  ingreso_mensual: string | null;
  patrimonio: string | null;
  autoriza_datos_en: string | null;
  autoriza_datos_por: string | null;
  estado: EstadoCliente;
  es_borrador: boolean;
  creado_en: string;
  actualizado_en: string;
};

export type BorradorFila = {
  id: number;
  tipo: TipoCliente;
  nombre: string;
  documento: string;
  actualizado_en: string;
};

export type DocumentoDisponible = { disponible: boolean; documento: string; mensaje: string };

export function clienteVacio(tipo: TipoCliente): ClienteEntrada {
  return {
    tipo_documento: tipo === 'Persona' ? 'C.C.' : 'NIT',
    documento: '',
    nombres: '',
    apellidos: '',
    razon_social: '',
    fecha_nacimiento: '',
    genero: '',
    estado_civil: '',
    correo: '',
    telefono: '',
    direccion: '',
    pais: 'Colombia',
    departamento: '',
    ciudad: '',
    categoria: '',
    referido_por: '',
    ingreso_mensual: '',
    patrimonio: '',
    casa_propia: false,
    tiene_hijos: false,
    vehiculo_propio: false,
    observaciones: '',
    representante_nombre: '',
    representante_tipo_documento: 'C.C.',
    representante_documento: '',
    representante_fecha_nacimiento: '',
    autoriza_datos: false,
    notif_poliza_por_vencer: true,
    notif_cobros_por_vencer: true,
    notif_soat_por_vencer: false,
    notif_cumpleanos: false,
    notif_aviso_cancelacion: false,
  };
}

/** Del cliente del API a lo que edita el formulario. */
export function entradaDe(cliente: ClienteApi): ClienteEntrada {
  const vacio = clienteVacio(cliente.tipo);
  const entrada = { ...vacio } as Record<string, unknown>;
  for (const campo of Object.keys(vacio)) {
    const valor = (cliente as unknown as Record<string, unknown>)[campo];
    entrada[campo] = valor === null || valor === undefined ? (vacio as Record<string, unknown>)[campo] : valor;
  }
  // HU-043: sin documento del representante el API no guarda su tipo; el formulario propone C.C.
  if (entrada.representante_tipo_documento === '') entrada.representante_tipo_documento = 'C.C.';
  return entrada as ClienteEntrada;
}

export const MENSAJE_OBLIGATORIO = 'Este campo es obligatorio';
export const MENSAJE_CORREO = 'Ingresa un correo válido, p. ej. nombre@dominio.com';
export const MENSAJE_NUMERO = 'Ingresa un valor numérico mayor o igual a cero';
export const MENSAJE_FECHA_FUTURA = 'La fecha de nacimiento no puede ser futura';
export const MENSAJE_MENOR_DE_EDAD = 'El representante legal debe ser mayor de edad';
export const MENSAJE_REPRESENTANTE_NOMBRE = 'Escribe el nombre del representante legal';

/** Años cumplidos en `hoy` (ISO) por quien nació en `nacimiento` (ISO); `null` si falta una. */
export function edadEn(nacimiento: string, hoy: string = hoyIso()): number | null {
  const n = /^(\d{4})-(\d{2})-(\d{2})/.exec(nacimiento);
  const h = /^(\d{4})-(\d{2})-(\d{2})/.exec(hoy);
  if (!n || !h) return null;
  const antesDelCumple = h[2] + h[3] < n[2] + n[3];
  return Number(h[1]) - Number(n[1]) - (antesDelCumple ? 1 : 0);
}

const CORREO_VALIDO = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** "1.500.000,50" o "1500000.50" → "1500000.50"; "" → null; otra cosa → NaN. */
export function numeroDe(texto: string): string | null {
  const limpio = texto.trim().replace(/[$\s]/g, '');
  if (limpio === '') return null;
  let normal = limpio;
  if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(limpio) || /^\d+,\d{1,2}$/.test(limpio)) {
    // Estilo colombiano: puntos de miles y coma decimal ("1.500.000,50").
    normal = limpio.replace(/\./g, '').replace(',', '.');
  } else if (/^\d{1,3}(,\d{3})+(\.\d{1,2})?$/.test(limpio)) {
    normal = limpio.replace(/,/g, '');
  }
  return /^\d+(\.\d{1,2})?$/.test(normal) ? normal : 'NaN';
}

/**
 * Validaciones de la pantalla antes de enviar (HU-009 D3, CA-4, RN-4). Con `borrador` sólo se
 * revisa el formato de lo escrito, no los mínimos. El backend vuelve a validar todo.
 */
export function validarCliente(
  tipo: TipoCliente,
  valores: ClienteEntrada,
  borrador = false,
  hoy: string = hoyIso(),
): Record<string, string> {
  const errores: Record<string, string> = {};
  if (!borrador) {
    const minimos =
      tipo === 'Persona'
        ? (['documento', 'nombres', 'apellidos', 'telefono'] as const)
        : (['documento', 'razon_social', 'telefono'] as const);
    for (const campo of minimos) {
      if (valores[campo].trim() === '') errores[campo] = MENSAJE_OBLIGATORIO;
    }
  }
  if (valores.correo.trim() !== '' && !CORREO_VALIDO.test(valores.correo.trim())) {
    errores.correo = MENSAJE_CORREO;
  }
  for (const campo of ['ingreso_mensual', 'patrimonio'] as const) {
    if (numeroDe(valores[campo]) === 'NaN') errores[campo] = MENSAJE_NUMERO;
  }
  if (tipo !== 'Persona') Object.assign(errores, validarRepresentante(valores, borrador, hoy));
  return errores;
}

/**
 * HU-043 D2: fecha no futura, mayor de edad y nombre si hay documento o fecha (un borrador no
 * exige el nombre). El formato del documento lo valida el backend.
 */
function validarRepresentante(valores: ClienteEntrada, borrador: boolean, hoy: string): Record<string, string> {
  const errores: Record<string, string> = {};
  const fecha = valores.representante_fecha_nacimiento;
  if (fecha !== '') {
    const edad = edadEn(fecha, hoy);
    if (fecha > hoy) errores.representante_fecha_nacimiento = MENSAJE_FECHA_FUTURA;
    else if (edad !== null && edad < EDAD_MINIMA_REPRESENTANTE) {
      errores.representante_fecha_nacimiento = MENSAJE_MENOR_DE_EDAD;
    }
  }
  const hayDatos = valores.representante_documento.trim() !== '' || fecha !== '';
  if (!borrador && hayDatos && valores.representante_nombre.trim() === '') {
    errores.representante_nombre = MENSAJE_REPRESENTANTE_NOMBRE;
  }
  return errores;
}

/** Cuerpo para el API: números normalizados, fecha vacía como `null`. */
export function cuerpoDe(valores: ClienteEntrada): Record<string, unknown> {
  return {
    ...valores,
    fecha_nacimiento: valores.fecha_nacimiento || null,
    representante_fecha_nacimiento: valores.representante_fecha_nacimiento || null,
    ingreso_mensual: numeroDe(valores.ingreso_mensual),
    patrimonio: numeroDe(valores.patrimonio),
  };
}

export function crearCliente(
  tipo: TipoCliente,
  valores: ClienteEntrada,
  borrador = false,
): Promise<ClienteApi> {
  return pedir<ClienteApi>('/clientes', {
    metodo: 'POST',
    cuerpo: { ...cuerpoDe(valores), tipo, borrador },
  });
}

export function validarDocumento(
  tipoDocumento: TipoDocumento,
  documento: string,
  excluir?: number,
): Promise<DocumentoDisponible> {
  return pedir<DocumentoDisponible>('/clientes/validar-documento', {
    query: { tipo_documento: tipoDocumento, doc: documento, excluir },
  });
}

/** HU-040: un cliente registrado que podría ser el mismo que se está creando. */
export type PosibleDuplicado = {
  id: number;
  nombre: string;
  tipo: TipoCliente;
  tipo_documento: TipoDocumento;
  documento: string;
  telefono: string;
  correo: string;
  estado: EstadoCliente;
  motivos: string[];
};

/** ¿Hay datos suficientes para buscar posibles duplicados? (nombre de dos palabras, documento,
 * teléfono de 7 dígitos o correo). Evita consultar con cada letra del primer nombre. */
export function hayDatosParaDuplicados(valores: ClienteEntrada): boolean {
  const nombre = [valores.nombres, valores.apellidos, valores.razon_social].join(' ').trim();
  return (
    nombre.split(/\s+/).length >= 2 ||
    valores.documento.trim() !== '' ||
    valores.telefono.replace(/\D/g, '').length >= 7 ||
    valores.correo.trim() !== ''
  );
}

/** HU-040: clientes con el mismo nombre, teléfono, correo o número de documento (también con
 * otro tipo). Es un aviso: no impide crear el cliente. */
export function posiblesDuplicados(
  valores: ClienteEntrada,
  excluir?: number,
  signal?: AbortSignal,
): Promise<PosibleDuplicado[]> {
  return pedir<PosibleDuplicado[]>('/clientes/posibles-duplicados', {
    query: {
      nombres: valores.nombres,
      apellidos: valores.apellidos,
      razon_social: valores.razon_social,
      tipo_documento: valores.tipo_documento,
      doc: valores.documento,
      telefono: valores.telefono,
      correo: valores.correo,
      excluir,
    },
    signal,
  });
}

export function listarBorradores(signal?: AbortSignal): Promise<BorradorFila[]> {
  return pedir<BorradorFila[]>('/clientes/borradores', { signal });
}

export function obtenerBorrador(id: number, signal?: AbortSignal): Promise<ClienteApi> {
  return pedir<ClienteApi>(`/clientes/borradores/${id}`, { signal });
}

/** Guarda el borrador; con `borrador=false` lo completa como cliente Prospecto. */
export function actualizarBorrador(
  id: number,
  valores: ClienteEntrada,
  borrador: boolean,
): Promise<ClienteApi> {
  return pedir<ClienteApi>(`/clientes/borradores/${id}`, {
    metodo: 'PUT',
    cuerpo: { ...cuerpoDe(valores), borrador },
  });
}

export function descartarBorrador(id: number): Promise<void> {
  return pedir<void>(`/clientes/borradores/${id}`, { metodo: 'DELETE' });
}

// --- ficha (HU-010) -------------------------------------------------------------------------

export type ClienteFicha = ClienteApi & {
  /** Pólizas asociadas (tomador o asegurado), calculado por el backend. */
  polizas: number;
};

export type PolizaCliente = {
  id: number;
  numero: string;
  ramo: string;
  aseguradora: string;
  prima: string;
  estado: string;
};

export type EventoCliente = {
  id: number;
  accion: string;
  resumen: string;
  usuario: string | null;
  fecha: string;
  cambios: { campo: string; antes: unknown; despues: unknown }[];
};

export function obtenerCliente(id: number, signal?: AbortSignal): Promise<ClienteFicha> {
  return pedir<ClienteFicha>(`/clientes/${id}`, { signal });
}

export function polizasDelCliente(id: number, signal?: AbortSignal): Promise<PolizaCliente[]> {
  return pedir<PolizaCliente[]>(`/clientes/${id}/polizas`, { signal });
}

export function actividadDelCliente(id: number, signal?: AbortSignal): Promise<EventoCliente[]> {
  return pedir<EventoCliente[]>(`/clientes/${id}/actividad`, { signal });
}

export function cambiarPreferencias(
  id: number,
  cambios: Partial<Record<Preferencia | 'autoriza_datos', boolean>>,
): Promise<ClienteFicha> {
  return pedir<ClienteFicha>(`/clientes/${id}/notificaciones`, { metodo: 'PATCH', cuerpo: cambios });
}

/** "hace 5 min", "hace 3 h", "hace 2 días" o la fecha corta. */
export function haceCuanto(fecha: string, ahora: Date = new Date()): string {
  const ms = ahora.getTime() - new Date(fecha).getTime();
  const min = Math.floor(ms / 60_000);
  if (min < 1) return 'hace un momento';
  if (min < 60) return `hace ${min} min`;
  const horas = Math.floor(min / 60);
  if (horas < 24) return `hace ${horas} h`;
  const dias = Math.floor(horas / 24);
  if (dias < 30) return dias === 1 ? 'hace 1 día' : `hace ${dias} días`;
  return fechaCorta(fecha);
}

/** Nombre legible de un campo en la actividad ("notif_cumpleanos" → "Tarjeta de cumpleaños"). */
export const ETIQUETA_CAMPO: Record<string, string> = {
  ...Object.fromEntries(PREFERENCIAS.map((p) => [p.campo, p.etiqueta])),
  autoriza_datos: 'Autoriza datos',
  telefono: 'Teléfono',
  correo: 'Correo',
  direccion: 'Dirección',
  ciudad: 'Ciudad',
  documento: 'Documento',
  tipo_documento: 'Tipo de documento',
  nombres: 'Nombres',
  apellidos: 'Apellidos',
  razon_social: 'Razón social',
  estado: 'Estado',
  representante_nombre: 'Representante legal',
  representante_tipo_documento: 'Tipo de documento del representante',
  representante_documento: 'Documento del representante',
  representante_fecha_nacimiento: 'Nacimiento del representante',
};

export function textoDeValor(valor: unknown): string {
  if (valor === true) return 'Sí';
  if (valor === false) return 'No';
  if (valor === null || valor === undefined || valor === '') return '—';
  return String(valor);
}

// --- edición y estado (HU-011) --------------------------------------------------------------

/** RN-1: a qué estado puede pasar cada uno, y con qué acción (espejo de `services.TRANSICIONES`). */
export const ACCION_DE_ESTADO: Record<EstadoCliente, { destino: EstadoCliente; accion: string }> = {
  Prospecto: { destino: 'Cliente', accion: 'Marcar como cliente' },
  Cliente: { destino: 'Inactivo', accion: 'Inactivar' },
  Inactivo: { destino: 'Cliente', accion: 'Reactivar' },
};

export function editarCliente(id: number, valores: ClienteEntrada): Promise<ClienteFicha> {
  return pedir<ClienteFicha>(`/clientes/${id}`, { metodo: 'PUT', cuerpo: cuerpoDe(valores) });
}

export function cambiarEstadoCliente(id: number, estado: EstadoCliente): Promise<ClienteFicha> {
  return pedir<ClienteFicha>(`/clientes/${id}/estado`, { metodo: 'PATCH', cuerpo: { estado } });
}
