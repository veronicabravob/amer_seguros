// Generado por `python manage.py limites_frontend` (HU-048): no editar a mano.
// Son los `max_length` de los esquemas de entrada del API, con sus nombres de campo.
// Una prueba de pytest falla si cambian en el backend y este archivo no se regenera.

export const LIMITES = {
  cliente: {
    documento: 20,
    nombres: 80,
    apellidos: 80,
    razon_social: 160,
    correo: 254,
    telefono: 30,
    direccion: 160,
    pais: 60,
    departamento: 60,
    ciudad: 80,
    referido_por: 120,
    observaciones: 2000,
  },
  usuario: {
    nombre: 120,
    correo: 254,
    nombre_usuario: 40,
    telefono: 30,
    password: 128,
  },
  vendedor: {
    nombre: 120,
    documento: 20,
    celular: 30,
    correo: 254,
    cuenta_bancaria: 40,
  },
  aseguradora: {
    nombre: 150,
    nit: 30,
    email: 254,
    telefono: 40,
    direccion: 200,
    codigo_intermediario: 40,
    cuenta_bancaria: 60,
    link_pago: 255,
  },
  ramo: {
    subramo: 120,
  },
  sede: {
    nombre: 80,
    correo: 254,
    telefono: 30,
    direccion: 160,
    ciudad: 80,
  },
  catalogo: {
    nombre: 120,
  },
  estadoSiniestro: {
    nombre: 120,
    color: 7,
  },
  poliza: {
    numero: 40,
    riesgo: 200,
  },
  riesgo: {
    placa: 10,
    nombre_asegurado: 160,
    numero_identificacion: 20,
  },
  retiroRiesgo: {
    observacion: 500,
  },
} as const;

/** Máximo del texto de búsqueda (`q`) de los listados. */
export const LIMITE_BUSQUEDA = 100;
/** Años admitidos en las fechas de clientes, pagos, giros y recibos. */
export const ANIO_MINIMO = 1900;
export const ANIO_MAXIMO = 2100;
/** Dígitos de los conteos de la póliza (asegurados, pólizas a agrupar). */
export const DIGITOS_CONTEO = 6;
