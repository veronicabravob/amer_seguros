import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { listarAseguradoras } from '../../api/aseguradoras';
import { ApiError } from '../../api/client';
import { listarClientes, obtenerCliente } from '../../api/clientes';
import {
  documentosAdicionales,
  documentosFaltantes,
  documentosRequeridos,
  type DocumentoExigible,
} from '../../api/documentos';
import {
  campoOtroDocumento,
  CRITERIOS_AGRUPACION,
  MENSAJE_NOMBRE_DOCUMENTO,
  TIPOS_COLECTIVO,
  aseguradosDerivados,
  descartarBorrador,
  emitirPoliza,
  formularioDeBorrador,
  formularioDeRenovacion,
  formularioVacio,
  guardarBorrador,
  listarVendedoresAsignables,
  MAX_OBSERVACIONES,
  obtenerBorrador,
  obtenerRenovacion,
  pasoDeCampo,
  porcentajeDe,
  primaDeRiesgos,
  renovarPoliza,
  soloDigitos,
  validarNumero,
  validarPaso,
  type ArchivosDocumentos,
  type Borrador,
  type Errores,
  type FormularioPoliza,
  type NumeroDisponible,
  type OtroDocumento,
  type PolizaExistente,
  type TipoPoliza,
} from '../../api/emision';
import { FORMAS_PAGO, PERIODICIDADES, validarArchivo } from '../../api/expediente';
import CamposPlanPago, { type ValoresPlan } from './CamposPlanPago';
import { fechaDeDia, liquidarPoliza, porcentaje, type LiquidacionCalculada } from '../../api/polizas';
import { listarRamos } from '../../api/ramos';
import { sumaPrimas, type RiesgoFormulario } from '../../api/riesgos';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import Switch from '../../components/ui/Switch';
import { pesos } from '../../data/helpers';
import ClienteRapidoDialogo from './ClienteRapidoDialogo';
import DocumentosObligatorios, { type ErroresDocumentos } from './DocumentosObligatorios';
import RiesgosColectiva from './RiesgosColectiva';
import { DIGITOS_CONTEO, LIMITE_BUSQUEDA, LIMITES } from '../../data/limites';

type Campo = keyof FormularioPoliza;

const STEP_DEFS = [
  { n: 1, title: 'Identificación', desc: 'Tipo, cliente, aseguradora' },
  { n: 2, title: 'Vigencia y riesgo', desc: 'Fechas y cobertura' },
  { n: 3, title: 'Prima y comisiones', desc: 'Valores y cálculo' },
  { n: 4, title: 'Vendedor', desc: 'Asesor y confirmación' },
];

/** D4: retardo antes de pedir la liquidación al backend. */
const RETARDO_LIQUIDAR_MS = 300;
/** D5: retardo del autoguardado del borrador. */
const RETARDO_BORRADOR_MS = 1000;
/** HU-044 D2: retardo antes de consultar si el número de póliza ya existe. */
const RETARDO_NUMERO_MS = 400;

/** "1234567" → "1.234.567" para mostrar en el campo. */
const miles = (digitos: string) => (digitos === '' ? '' : new Intl.NumberFormat('es-CO').format(Number(digitos)));

/** Número decimal del API ("19.00") como texto editable ("19"). */
const decimalDe = (valor: string | null | undefined) =>
  valor === null || valor === undefined ? '' : String(Number(valor));

function idDe(valor: string | null): number | null {
  return valor !== null && /^\d+$/.test(valor) ? Number(valor) : null;
}

/**
 * Asistente de emisión (HU-014): `/polizas/nueva`, o `/polizas/nueva?cliente=<id>` desde la
 * ficha del cliente. Cuatro pasos validados, total del backend (HU-015) y borrador privado.
 *
 * Modo renovación (HU-016 D8): `/polizas/<id>/renovar`, precargado con la propuesta del API, sin
 * borrador, y al confirmar abre el detalle de la nueva póliza.
 *
 * HU-032: el paso 4 pide los documentos obligatorios de la línea del ramo y no guarda sin ellos.
 * Los archivos viajan con la póliza (multipart) y no se guardan en el borrador.
 *
 * HU-052: en el paso 4 también se cargan otros documentos soporte, cada uno con su nombre.
 */
export default function PolizaCreatePage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const clienteInicial = idDe(params.get('cliente'));
  const { id: idRuta } = useParams<{ id: string }>();
  const renovarDe = idDe(idRuta ?? null);
  const renovando = renovarDe !== null;
  const puede = usePuede();
  const veComisiones = puede('comisiones.ver');
  // HU-044 D3: alta rápida del tomador sólo para quien puede crear clientes.
  const creaClientes = puede('clientes.crear');
  const [creandoCliente, setCreandoCliente] = useState(false);

  const [form, setForm] = useState<FormularioPoliza>(formularioVacio);
  const [step, setStep] = useState(1);
  const [alcanzado, setAlcanzado] = useState(1);
  const [errores, setErrores] = useState<Errores>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [validando, setValidando] = useState(false);
  const [sucio, setSucio] = useState(false);
  const [estadoBorrador, setEstadoBorrador] = useState<'' | 'guardando' | 'guardado'>('');
  const [pendiente, setPendiente] = useState<Borrador | null>(null);
  const [revisado, setRevisado] = useState(false);
  // Ajustes del paso 3 que la persona tocó: los demás muestran la propuesta (RN-4).
  const [tocados, setTocados] = useState<Set<Campo>>(new Set());
  // HU-032: archivos de los documentos obligatorios y sus errores (paso 4).
  const [archivosDocs, setArchivosDocs] = useState<ArchivosDocumentos>({});
  const [erroresDocs, setErroresDocs] = useState<ErroresDocumentos>({});
  // HU-052: otros documentos con nombre (por `clave`) y sus errores.
  const [otrosDocs, setOtrosDocs] = useState<OtroDocumento[]>([]);
  const [erroresOtros, setErroresOtros] = useState<Record<number, string>>({});
  const [errorOtro, setErrorOtro] = useState<string | null>(null);
  const [siguienteClave, setSiguienteClave] = useState(1);

  // --- catálogos ------------------------------------------------------------------------------
  const aseguradoras = useConsulta((signal) => listarAseguradoras({ activa: true }, signal), []);
  const ramos = useConsulta((signal) => listarRamos({ activo: true }, signal), []);
  const vendedores = useConsulta((signal) => listarVendedoresAsignables(signal), []);

  // Ramos asociados a la aseguradora elegida (tienen comisión configurada).
  const ramosDeAseguradora = useMemo(
    () =>
      (ramos.datos ?? []).filter((r) =>
        r.comisiones.some((c) => c.aseguradora_id === form.aseguradora_id),
      ),
    [ramos.datos, form.aseguradora_id],
  );
  const ramoElegido = (ramos.datos ?? []).find((r) => r.id === form.ramo_id) ?? null;
  const aseguradoraElegida = (aseguradoras.datos ?? []).find((a) => a.id === form.aseguradora_id) ?? null;
  const vendedorElegido = (vendedores.datos ?? []).find((a) => a.id === form.vendedor_id) ?? null;
  // HU-050 RN-1: en los ramos de vehículos los riesgos de la colectiva llevan placa.
  const conPlaca = ramoElegido?.riesgos_con_placa ?? false;
  const contextoPaso = { conPlaca };
  const asegurados = aseguradosDerivados(form, contextoPaso);
  const primaPorRiesgos = primaDeRiesgos(form);

  // --- documentos obligatorios (HU-032 D4) ---------------------------------------------------
  const docs = useConsulta(
    (signal) =>
      documentosRequeridos({ ramo: form.ramo_id!, cliente: form.cliente_id, origen: renovarDe, tipo: form.tipo }, signal),
    [form.ramo_id, form.cliente_id, renovarDe, form.tipo],
    { activa: form.ramo_id !== null },
  );
  const requeridos = form.ramo_id !== null ? (docs.datos ?? []) : [];
  // HU-044 D1: el contrato como documento adicional cuando la línea no lo exige.
  const adicionales = form.ramo_id !== null && docs.datos !== null ? documentosAdicionales(requeridos) : [];

  const elegirDocumento = (tipo: DocumentoExigible, archivo: File | null) => {
    // La validación de la pantalla es una ayuda: la que cuenta es la del backend.
    const aviso = archivo === null ? null : validarArchivo(archivo);
    setErroresDocs((e) => {
      const siguientes = { ...e };
      if (aviso === null) delete siguientes[tipo];
      else siguientes[tipo] = aviso;
      return siguientes;
    });
    if (aviso === null) setArchivosDocs((a) => ({ ...a, [tipo]: archivo }));
  };

  // --- HU-052: otros documentos con nombre ---------------------------------------------------
  const agregarOtro = (archivo: File) => {
    const aviso = validarArchivo(archivo);
    setErrorOtro(aviso);
    if (aviso !== null) return;
    setOtrosDocs((o) => [...o, { clave: siguienteClave, archivo, nombre: '' }]);
    setSiguienteClave((c) => c + 1);
  };
  const nombrarOtro = (clave: number, nombre: string) => {
    setOtrosDocs((o) => o.map((d) => (d.clave === clave ? { ...d, nombre } : d)));
    setErroresOtros(({ [clave]: _quitado, ...resto }) => resto);
  };
  const quitarOtro = (clave: number) => {
    setOtrosDocs((o) => o.filter((d) => d.clave !== clave));
    setErroresOtros(({ [clave]: _quitado, ...resto }) => resto);
  };

  // HU-017 D1: el vendedor por defecto es el primero que puede asignar (el Asesor, el suyo).
  useEffect(() => {
    const lista = vendedores.datos;
    if (lista === null || lista.length === 0 || form.vendedor_id !== null) return;
    setForm((f) => ({ ...f, vendedor_id: lista[0].id }));
  }, [vendedores.datos, form.vendedor_id]);

  // --- renovación (HU-016) --------------------------------------------------------------------
  const propuesta = useConsulta((signal) => obtenerRenovacion(renovarDe ?? 0, signal), [renovarDe], {
    activa: renovando,
  });
  useEffect(() => {
    const p = propuesta.datos;
    if (p === null || !p.disponible) return;
    setForm(formularioDeRenovacion(p));
    setAlcanzado(4);
  }, [propuesta.datos]);

  // --- borrador (CA-8) ------------------------------------------------------------------------
  useEffect(() => {
    // La renovación no usa el borrador de la emisión nueva (HU-016 D8): sin revisarlo, no se
    // ofrece ni se autoguarda.
    if (renovando) return;
    const control = new AbortController();
    obtenerBorrador(control.signal)
      .then((b) => setPendiente(b))
      .catch(() => undefined) // 404: no hay borrador.
      .finally(() => {
        if (!control.signal.aborted) setRevisado(true);
      });
    return () => control.abort();
  }, [renovando]);

  useEffect(() => {
    if (!revisado || pendiente !== null || !sucio) return;
    const temporizador = window.setTimeout(() => {
      setEstadoBorrador('guardando');
      guardarBorrador(form, step)
        .then(() => setEstadoBorrador('guardado'))
        .catch(() => setEstadoBorrador(''));
    }, RETARDO_BORRADOR_MS);
    return () => window.clearTimeout(temporizador);
  }, [form, step, sucio, revisado, pendiente]);

  const retomar = () => {
    if (pendiente === null) return;
    const recuperado = formularioDeBorrador(pendiente.datos);
    const paso = Math.min(4, Math.max(1, pendiente.paso || 1));
    setForm(recuperado);
    setStep(paso);
    setAlcanzado(paso);
    setPendiente(null);
    setEstadoBorrador('guardado');
  };

  const descartar = () => {
    setPendiente(null);
    descartarBorrador().catch(() => undefined);
  };

  // --- cliente preseleccionado (?cliente=<id>) ----------------------------------------------
  useEffect(() => {
    if (clienteInicial === null) return;
    const control = new AbortController();
    obtenerCliente(clienteInicial, control.signal)
      .then((c) => {
        if (c.estado === 'Inactivo') return;
        setForm((f) => (f.cliente_id === null ? { ...f, cliente_id: c.id, cliente_nombre: c.nombre } : f));
      })
      .catch(() => undefined);
    return () => control.abort();
  }, [clienteInicial]);

  // --- número de póliza (HU-044 D2) -----------------------------------------------------------
  // Mismo número en la misma aseguradora: bloquea. En otra (o sin aseguradora aún): sólo avisa,
  // y se vuelve a consultar al elegir la aseguradora.
  const [numeroExistente, setNumeroExistente] = useState<PolizaExistente | null>(null);
  const [mensajeExistente, setMensajeExistente] = useState('');
  const [numeroBloquea, setNumeroBloquea] = useState(false);
  const mostrarExistente = (r: NumeroDisponible) => {
    setNumeroExistente(r.poliza ?? null);
    setMensajeExistente(r.mensaje);
    setNumeroBloquea(!r.disponible && !!r.poliza);
  };
  useEffect(() => {
    const numero = form.numero.trim();
    setNumeroExistente(null);
    setNumeroBloquea(false);
    if (numero === '') return;
    const control = new AbortController();
    const temporizador = window.setTimeout(() => {
      validarNumero(numero, form.aseguradora_id, control.signal)
        .then((r) => {
          if (r.poliza) mostrarExistente(r);
        })
        .catch(() => undefined); // Sin respuesta no se bloquea: el guardado vuelve a validar.
    }, RETARDO_NUMERO_MS);
    return () => {
      window.clearTimeout(temporizador);
      control.abort();
    };
  }, [form.numero, form.aseguradora_id]);

  // --- riesgos de la colectiva (HU-050) -------------------------------------------------------
  // CA-4: con riesgos, la prima neta es su suma y los asegurados su cantidad (el backend igual).
  useEffect(() => {
    if (!primaDeRiesgos(form)) return;
    const suma = String(sumaPrimas(form.riesgos));
    const cantidad = String(form.riesgos.length);
    if (form.prima_neta !== suma || form.numero_asegurados !== cantidad) {
      setForm((f) => ({ ...f, prima_neta: suma, numero_asegurados: cantidad }));
    }
  }, [form]);

  const cambiarRiesgos = (riesgos: RiesgoFormulario[]) => {
    setForm((f) => ({ ...f, riesgos }));
    setSucio(true);
    setErrores((previos) =>
      Object.fromEntries(Object.entries(previos).filter(([campo]) => !campo.startsWith('riesgos'))),
    );
  };

  // --- edición --------------------------------------------------------------------------------
  const cambiar = <C extends Campo>(campo: C, valor: FormularioPoliza[C]) => {
    setForm((f) => ({ ...f, [campo]: valor }));
    if (campo === 'pct_iva' || campo === 'pct_comision' || campo === 'gastos_expedicion') {
      setTocados((t) => new Set(t).add(campo));
    }
    setSucio(true);
    setErrores((previos) => {
      if (!(campo in previos)) return previos;
      const siguientes = { ...previos };
      delete siguientes[campo];
      return siguientes;
    });
  };

  /** HU-059: la forma, la periodicidad, las cuotas y el día cambian juntos. */
  const cambiarPlan = (cambios: Partial<ValoresPlan>) => {
    setForm((f) => ({ ...f, ...(cambios as Partial<FormularioPoliza>) }));
    setSucio(true);
    setErrores((previos) => {
      const siguientes = { ...previos };
      for (const campo of Object.keys(cambios)) delete siguientes[campo as Campo];
      return siguientes;
    });
  };

  const cambiarAseguradora = (valor: string) => {
    const id = valor === '' ? null : Number(valor);
    cambiar('aseguradora_id', id);
    // Otra aseguradora: el ramo y los ajustes se vuelven a proponer (RN-4).
    setForm((f) => ({
      ...f,
      ramo_id: (ramos.datos ?? []).some((r) => r.id === f.ramo_id && r.comisiones.some((c) => c.aseguradora_id === id))
        ? f.ramo_id
        : null,
      pct_iva: '',
      pct_comision: '',
      gastos_expedicion: '',
    }));
    setTocados(new Set());
  };

  const cambiarRamo = (valor: string) => {
    cambiar('ramo_id', valor === '' ? null : Number(valor));
    setForm((f) => ({ ...f, pct_iva: '', pct_comision: '', gastos_expedicion: '' }));
    setTocados(new Set());
  };

  /** Lo que muestra un ajuste: lo escrito si se tocó (o venía del borrador), si no la propuesta. */
  const ajuste = (campo: 'pct_iva' | 'pct_comision' | 'gastos_expedicion', propuesta: string) =>
    tocados.has(campo) || form[campo] !== '' ? form[campo] : propuesta;

  // --- liquidación en vivo (CA-6, D4) --------------------------------------------------------
  const [liquidacion, setLiquidacion] = useState<LiquidacionCalculada | null>(null);
  const [calculando, setCalculando] = useState(false);
  const puedeLiquidar =
    form.ramo_id !== null && form.aseguradora_id !== null && Number(form.prima_neta || 0) > 0;

  useEffect(() => {
    if (!puedeLiquidar) {
      setLiquidacion(null);
      return;
    }
    const control = new AbortController();
    const temporizador = window.setTimeout(() => {
      setCalculando(true);
      liquidarPoliza(
        {
          ramo_id: form.ramo_id!,
          aseguradora_id: form.aseguradora_id!,
          prima: form.prima_neta,
          modo: 'neta',
          gastos_expedicion: form.gastos_expedicion === '' ? null : form.gastos_expedicion,
          pct_iva: porcentajeDe(form.pct_iva),
          pct_comision: veComisiones ? porcentajeDe(form.pct_comision) : null,
          valor_asegurado: form.valor_asegurado === '' ? null : form.valor_asegurado,
        },
        control.signal,
      )
        .then((r) => {
          setLiquidacion(r);
          // Un cálculo correcto limpia los errores de los ajustes del paso 3.
          setErrores((e) => {
            const resto = { ...e };
            delete resto.pct_iva;
            delete resto.pct_comision;
            delete resto.gastos_expedicion;
            return resto;
          });
        })
        .catch((fallo: unknown) => {
          if (control.signal.aborted) return;
          if (fallo instanceof ApiError && fallo.campo) {
            setErrores((e) => ({ ...e, [fallo.campo === 'prima' ? 'prima_neta' : fallo.campo!]: fallo.message }));
          }
        })
        .finally(() => {
          if (!control.signal.aborted) setCalculando(false);
        });
    }, RETARDO_LIQUIDAR_MS);
    return () => {
      window.clearTimeout(temporizador);
      control.abort();
    };
  }, [
    puedeLiquidar,
    form.ramo_id,
    form.aseguradora_id,
    form.prima_neta,
    form.gastos_expedicion,
    form.pct_iva,
    form.pct_comision,
    form.valor_asegurado,
    veComisiones,
  ]);

  // --- navegación entre pasos (CA-1, CA-2) ---------------------------------------------------
  const irA = (paso: number) => {
    if (paso <= alcanzado) setStep(paso);
  };

  const siguiente = async () => {
    setErrorGeneral(null);
    const faltan = validarPaso(step, form, contextoPaso);
    if (Object.keys(faltan).length > 0) {
      setErrores((e) => ({ ...e, ...faltan }));
      return;
    }
    if (step === 1) {
      // CA-5 y HU-044 D2: aviso temprano; el backend lo vuelve a exigir al emitir.
      if (numeroBloquea) return;
      setValidando(true);
      try {
        const r = await validarNumero(form.numero.trim(), form.aseguradora_id);
        if (r.poliza) mostrarExistente(r);
        if (!r.disponible) {
          if (!r.poliza) setErrores((e) => ({ ...e, numero: r.mensaje }));
          return;
        }
      } catch {
        // Sin respuesta no se bloquea: el guardado vuelve a validar.
      } finally {
        setValidando(false);
      }
    }
    const proximo = Math.min(4, step + 1);
    setStep(proximo);
    setAlcanzado((a) => Math.max(a, proximo));
  };

  const confirmar = async () => {
    setErrorGeneral(null);
    for (const paso of [1, 2, 3, 4]) {
      const faltan = validarPaso(paso, form, contextoPaso);
      if (Object.keys(faltan).length > 0) {
        setErrores(faltan);
        setStep(paso);
        return;
      }
    }
    // HU-032: sin la consulta de documentos (o con documentos por cargar) no se envía.
    if (form.ramo_id !== null && (docs.cargando || docs.error !== null)) {
      setStep(4);
      if (docs.error !== null) setErrorGeneral('Revisa los documentos obligatorios antes de guardar');
      return;
    }
    const faltan = documentosFaltantes(requeridos, archivosDocs);
    if (faltan.length > 0) {
      setErroresDocs(
        Object.fromEntries(faltan.map((d) => [d.tipo, `Carga ${d.etiqueta.toLowerCase()}: es obligatorio`])),
      );
      setStep(4);
      return;
    }
    // HU-052: cada otro documento necesita su nombre.
    const sinNombre = otrosDocs.filter((o) => o.nombre.trim() === '');
    if (sinNombre.length > 0) {
      setErroresOtros(Object.fromEntries(sinNombre.map((o) => [o.clave, MENSAJE_NOMBRE_DOCUMENTO])));
      setStep(4);
      return;
    }
    // Sólo viajan los documentos que exige la línea y los adicionales elegidos (HU-044).
    const enviar: ArchivosDocumentos = Object.fromEntries(
      [...requeridos, ...adicionales].filter((d) => archivosDocs[d.tipo]).map((d) => [d.tipo, archivosDocs[d.tipo]]),
    );
    setEnviando(true);
    try {
      if (renovarDe !== null) {
        const nueva = await renovarPoliza(renovarDe, form, enviar, otrosDocs);
        navigate(`/polizas/${nueva.id}`);
      } else {
        await emitirPoliza(form, enviar, otrosDocs);
        navigate('/polizas');
      }
    } catch (fallo) {
      setEnviando(false);
      if (fallo instanceof ApiError && fallo.campo?.startsWith('documento_')) {
        const tipo = fallo.campo.slice('documento_'.length) as DocumentoExigible;
        setErroresDocs({ [tipo]: fallo.message });
        setStep(4);
        // Otro documento pudo cambiar (p. ej. la cédula ya no está en la ficha del cliente).
        docs.recargar();
        return;
      }
      // HU-052: el error de un otro documento va a su fila (`otro_documento_<i>`, en orden).
      const fila = otrosDocs.findIndex((_, i) => fallo instanceof ApiError && fallo.campo === campoOtroDocumento(i));
      if (fila >= 0 && fallo instanceof ApiError) {
        setErroresOtros({ [otrosDocs[fila].clave]: fallo.message });
        setStep(4);
        return;
      }
      if (fallo instanceof ApiError && (fallo.campo === 'otros_documentos' || fallo.campo === 'otros_nombres')) {
        setErrorOtro(fallo.message);
        setStep(4);
        return;
      }
      if (fallo instanceof ApiError && fallo.campo) {
        setErrores({ [fallo.campo]: fallo.message });
        setStep(pasoDeCampo(fallo.campo) ?? step);
        return;
      }
      setErrorGeneral(
        fallo instanceof Error ? fallo.message : renovando ? 'No se pudo renovar la póliza' : 'No se pudo crear la póliza',
      );
    }
  };

  const steps = STEP_DEFS.map((s) => ({
    ...s,
    mark: step > s.n ? '✓' : String(s.n),
    cls: step === s.n ? 'on' : alcanzado > s.n || step > s.n ? 'done' : '',
  }));

  const nombreRamo = ramoElegido ? ramoElegido.subramo : '';
  const sSub = form.tipo + (nombreRamo ? ' · ' + nombreRamo : '');
  const ivaBloqueado = liquidacion !== null && !liquidacion.aplica_iva;

  // HU-016 CA-4: sin permiso, inexistente o no renovable, se explica en lugar del asistente.
  if (renovando && (propuesta.error !== null || (propuesta.datos !== null && !propuesta.datos.disponible))) {
    return (
      <div className="card empty" data-testid="poliza-no-renovable">
        {propuesta.error !== null
          ? propuesta.error.message
          : `La póliza ${propuesta.datos!.numero} no se puede renovar: ${propuesta.datos!.motivo}`}
        <div style={{ marginTop: 12 }}>
          <Link to={`/polizas/${renovarDe}`} className="btn btn-sm">Volver a la póliza</Link>
        </div>
      </div>
    );
  }
  if (renovando && propuesta.datos === null) {
    return <div className="card empty">Cargando la póliza a renovar…</div>;
  }

  return (
    <>
      <div className="det-back" onClick={() => navigate(renovando ? `/polizas/${renovarDe}` : '/polizas')}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        {renovando ? 'Volver a la póliza' : 'Volver al listado'}
      </div>

      {pendiente !== null && (
        <div className="card" style={{ padding: '14px 18px', marginBottom: 14, display: 'flex', alignItems: 'center', gap: 12 }} data-testid="borrador-aviso">
          <span style={{ fontSize: 13, color: 'var(--ink2)' }}>
            Tienes un borrador de póliza sin terminar
            {pendiente.datos.numero ? <b> ({pendiente.datos.numero})</b> : null}.
          </span>
          <div style={{ flex: 1 }} />
          <button className="btn" type="button" onClick={descartar} data-testid="btn-descartar-borrador">
            Descartar
          </button>
          <button className="btn btn-pri" type="button" onClick={retomar} data-testid="btn-retomar-borrador">
            Retomar borrador
          </button>
        </div>
      )}

      <div className="c2-wrap">
        <div className="card c2-scr">
          <div className="c2-top">
            <div>
              <div className="h1" style={{ fontSize: 18 }}>
                {renovando ? `Renovar póliza ${propuesta.datos?.numero ?? ''}` : 'Crear póliza'}
              </div>
              <div className="psub" style={{ marginTop: 2 }}>{sSub}</div>
              {renovando && (
                <div className="hint" data-testid="renovacion-origen">
                  Renovación de la {propuesta.datos?.numero}: captura el número que asignó la aseguradora.
                </div>
              )}
            </div>
            <div style={{ flex: 1 }} />
            {estadoBorrador !== '' && (
              <span className="c2-save" data-testid="borrador-estado">
                {estadoBorrador === 'guardado' && (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#0C8A62" strokeWidth="2.4">
                    <path d="M20 6L9 17l-5-5" />
                  </svg>
                )}
                {estadoBorrador === 'guardado' ? 'Borrador guardado' : 'Guardando borrador…'}
              </span>
            )}
          </div>

          <div className="c2-pane">
            <div className="c2-idx">
              {steps.map((s) => (
                <div
                  key={s.n}
                  className={`c2-item ${s.cls}`}
                  onClick={() => irA(s.n)}
                  data-testid={`paso-${s.n}`}
                  data-estado={s.cls || 'pendiente'}
                  aria-current={step === s.n ? 'step' : undefined}
                >
                  <span className="c2-dot">
                    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2">
                      <path d="M20 6L9 17l-5-5" />
                    </svg>
                  </span>
                  <div>
                    <div className="c2-it-t">{s.title}</div>
                    <div className="c2-it-d">{s.desc}</div>
                  </div>
                </div>
              ))}
            </div>

            <div className="c2-form">
              <div className="form-top">
                <span className="form-step" data-testid="paso-actual">Paso {step} de 4</span>
                <div className="mini-prog"><i style={{ width: (step / 4) * 100 + '%' }} /></div>
              </div>

              {step === 1 && (
                <>
                  <h2 className="form-h">Identificación</h2>
                  <p className="form-hd">Tipo de póliza, número, cliente y aseguradora.</p>
                  <div className="c2-seg">
                    {(['Individual', 'Colectiva', 'Agrupadora'] as TipoPoliza[]).map((t) => (
                      <div
                        key={t}
                        className={form.tipo === t ? 'on' : ''}
                        onClick={() => cambiar('tipo', t)}
                        data-testid={`poliza-tipo-${t}`}
                        role="radio"
                        aria-checked={form.tipo === t}
                      >
                        {t === 'Individual' && (
                          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <circle cx="12" cy="8" r="4" />
                            <path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1" />
                          </svg>
                        )}
                        {t}
                      </div>
                    ))}
                  </div>
                  <div className="fgrid">
                    <Campo
                      id="numero"
                      label="Número de póliza"
                      requerido
                      error={numeroBloquea ? undefined : errores.numero}
                    >
                      <input
                        id="numero"
                        className={`inp${errores.numero || numeroBloquea ? ' err' : ''}`}
                        placeholder="Ej. 994-0031-88"
                        value={form.numero}
                        onChange={(e) => cambiar('numero', e.target.value)}
                        aria-invalid={numeroBloquea || undefined}
                        aria-describedby={numeroExistente !== null ? 'numero-existente' : undefined}
                        maxLength={LIMITES.poliza.numero}
                        data-testid="campo-numero"
                      />
                      {/* HU-044 D2: el número ya existe (en cualquier aseguradora): ir a esa póliza. */}
                      {numeroExistente !== null && (
                        <span
                          className={`hint${numeroBloquea ? ' err' : ''}`}
                          role={numeroBloquea ? 'alert' : 'status'}
                          id="numero-existente"
                          data-testid="numero-existente"
                          data-bloquea={numeroBloquea ? 'si' : 'no'}
                          style={numeroBloquea ? undefined : { color: 'var(--amb)', fontWeight: 600 }}
                        >
                          {mensajeExistente}.{' '}
                          <Link to={`/polizas/${numeroExistente.id}?tab=archivos`} data-testid="link-poliza-existente">
                            Ir a la póliza para subir los anexos
                          </Link>
                        </span>
                      )}
                    </Campo>
                    <Campo id="cliente" label="Cliente" requerido error={errores.cliente_id} testError="cliente_id">
                      <BuscadorCliente
                        valor={form.cliente_nombre}
                        seleccionado={form.cliente_id !== null}
                        error={!!errores.cliente_id}
                        onElegir={(id, nombre) => {
                          cambiar('cliente_id', id);
                          setForm((f) => ({ ...f, cliente_nombre: nombre }));
                        }}
                        onEscribir={(texto) => {
                          setForm((f) => ({ ...f, cliente_id: null, cliente_nombre: texto }));
                          setSucio(true);
                        }}
                      />
                      {/* HU-044 D3: el tomador aún no está registrado: crearlo sin salir. */}
                      {creaClientes && form.cliente_id === null && (
                        <span className="hint">
                          ¿No está registrado?{' '}
                          <button
                            className="btn btn-sm"
                            type="button"
                            onClick={() => setCreandoCliente(true)}
                            data-testid="btn-crear-cliente-rapido"
                          >
                            Crear cliente
                          </button>
                        </span>
                      )}
                    </Campo>
                    <Campo id="aseguradora" label="Aseguradora" requerido error={errores.aseguradora_id} testError="aseguradora_id">
                      <select
                        id="aseguradora"
                        className={`inp${errores.aseguradora_id ? ' err' : ''}`}
                        value={form.aseguradora_id ?? ''}
                        onChange={(e) => cambiarAseguradora(e.target.value)}
                        data-testid="campo-aseguradora_id"
                      >
                        <option value="">Seleccionar…</option>
                        {(aseguradoras.datos ?? []).map((a) => (
                          <option key={a.id} value={a.id}>{a.nombre}</option>
                        ))}
                      </select>
                    </Campo>
                    <Campo id="ramo" label="Ramo" requerido error={errores.ramo_id} testError="ramo_id">
                      <select
                        id="ramo"
                        className={`inp${errores.ramo_id ? ' err' : ''}`}
                        value={form.ramo_id ?? ''}
                        onChange={(e) => cambiarRamo(e.target.value)}
                        disabled={form.aseguradora_id === null}
                        data-testid="campo-ramo_id"
                      >
                        <option value="">{form.aseguradora_id === null ? 'Elige primero la aseguradora' : 'Seleccionar…'}</option>
                        {ramosDeAseguradora.map((r) => (
                          <option key={r.id} value={r.id}>{r.ramo_principal} · {r.subramo}</option>
                        ))}
                      </select>
                    </Campo>
                  </div>

                  {form.tipo === 'Colectiva' && (
                    <>
                      <div className="fgrid" style={{ marginTop: 16 }}>
                        <Campo id="tipo_colectivo" label="Tipo de colectivo" requerido error={errores.tipo_colectivo}>
                          <select
                            id="tipo_colectivo"
                            className={`inp${errores.tipo_colectivo ? ' err' : ''}`}
                            value={form.tipo_colectivo}
                            onChange={(e) => cambiar('tipo_colectivo', e.target.value)}
                            data-testid="campo-tipo_colectivo"
                          >
                            <option value="">Seleccionar…</option>
                            {TIPOS_COLECTIVO.map((t) => <option key={t}>{t}</option>)}
                          </select>
                        </Campo>
                        <Campo id="numero_asegurados" label="Número de asegurados" requerido={!asegurados} error={errores.numero_asegurados}>
                          {/* HU-050 D9: con riesgos (o en vehículos) es la cantidad de riesgos del paso 2. */}
                          <input
                            id="numero_asegurados"
                            className={`inp${errores.numero_asegurados ? ' err' : ''}`}
                            placeholder="Ej. 45"
                            inputMode="numeric"
                            value={asegurados ? String(form.riesgos.length) : form.numero_asegurados}
                            onChange={(e) => cambiar('numero_asegurados', soloDigitos(e.target.value))}
                            readOnly={asegurados}
                            aria-describedby={asegurados ? 'numero-asegurados-ayuda' : undefined}
                            maxLength={DIGITOS_CONTEO}
                            data-testid="campo-numero_asegurados"
                          />
                          {asegurados && (
                            <span className="hint" id="numero-asegurados-ayuda">Se calcula con los riesgos del paso 2</span>
                          )}
                        </Campo>
                      </div>
                      <div className="hint" style={{ marginTop: 9 }} data-testid="colectiva-ayuda">
                        {conPlaca
                          ? 'En el paso 2 registras cada vehículo (placa, asegurado, identificación y prima); la suma es la prima de la póliza. Después se gestionan en la pestaña «Riesgos» de la póliza.'
                          : 'En el paso 2 puedes registrar cada asegurado con su prima; la suma es la prima de la póliza. Después se gestionan en la pestaña «Riesgos» de la póliza.'}
                      </div>
                    </>
                  )}
                  {form.tipo === 'Agrupadora' && (
                    <>
                      <div className="fgrid" style={{ marginTop: 16 }}>
                        <Campo id="criterio_agrupacion" label="Criterio de agrupación" requerido error={errores.criterio_agrupacion}>
                          <select
                            id="criterio_agrupacion"
                            className={`inp${errores.criterio_agrupacion ? ' err' : ''}`}
                            value={form.criterio_agrupacion}
                            onChange={(e) => cambiar('criterio_agrupacion', e.target.value)}
                            data-testid="campo-criterio_agrupacion"
                          >
                            <option value="">Seleccionar…</option>
                            {CRITERIOS_AGRUPACION.map((c) => <option key={c}>{c}</option>)}
                          </select>
                        </Campo>
                        <Campo id="polizas_a_agrupar" label="Nº de pólizas a agrupar" error={errores.polizas_a_agrupar}>
                          <input
                            id="polizas_a_agrupar"
                            className="inp"
                            placeholder="Ej. 6"
                            inputMode="numeric"
                            value={form.polizas_a_agrupar}
                            onChange={(e) => cambiar('polizas_a_agrupar', soloDigitos(e.target.value))}
                            maxLength={DIGITOS_CONTEO}
                            data-testid="campo-polizas_a_agrupar"
                          />
                        </Campo>
                      </div>
                      <div className="hint" style={{ marginTop: 9 }}>Una póliza agrupadora consolida varias pólizas hijas; la prima total es la suma de las agrupadas.</div>
                    </>
                  )}
                </>
              )}

              {step === 2 && (
                <>
                  <h2 className="form-h">Vigencia y riesgo</h2>
                  <p className="form-hd">Fechas de cobertura y descripción del riesgo asegurado.</p>
                  <div className="fgrid">
                    <Campo id="fecha_inicio" label="Fecha de inicio" requerido error={errores.fecha_inicio}>
                      <input
                        id="fecha_inicio"
                        className={`inp${errores.fecha_inicio ? ' err' : ''}`}
                        type="date"
                        value={form.fecha_inicio}
                        onChange={(e) => cambiar('fecha_inicio', e.target.value)}
                        data-testid="campo-fecha_inicio"
                      />
                    </Campo>
                    <Campo id="fecha_fin" label="Fecha de fin" requerido error={errores.fecha_fin}>
                      <input
                        id="fecha_fin"
                        className={`inp${errores.fecha_fin ? ' err' : ''}`}
                        type="date"
                        value={form.fecha_fin}
                        onChange={(e) => cambiar('fecha_fin', e.target.value)}
                        data-testid="campo-fecha_fin"
                      />
                    </Campo>
                    <div className="field">
                      <label className="lbl" htmlFor="estado">Estado de la póliza</label>
                      {/* CA-7: la póliza nace Vigente; la vigencia por fechas la calcula el listado. */}
                      <select id="estado" className="inp" value="Vigente" disabled data-testid="campo-estado">
                        <option>Vigente</option>
                      </select>
                    </div>
                    <div className="field">
                      <label className="lbl">¿Es renovable?</label>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 10, height: 42 }}>
                        <Switch
                          on={form.renovable}
                          onToggle={() => cambiar('renovable', !form.renovable)}
                          label="Es renovable"
                          testId="campo-renovable"
                        />
                        <span style={{ fontSize: 13, color: 'var(--ink2)' }}>
                          {form.renovable ? 'Sí — aviso 30 días antes' : 'No'}
                        </span>
                      </div>
                    </div>
                    <div className="field full">
                      <label className="lbl" htmlFor="riesgo">
                        {form.tipo === 'Individual'
                          ? 'Riesgo (placa, dirección, contrato…)'
                          : form.tipo === 'Colectiva'
                            ? 'Descripción del grupo asegurado'
                            : 'Alcance de la agrupación'}
                        {form.tipo === 'Individual' && <> <span className="req">*</span></>}
                      </label>
                      <input
                        id="riesgo"
                        className={`inp${errores.riesgo ? ' err' : ''}`}
                        placeholder={
                          form.tipo === 'Individual'
                            ? 'Descripción del riesgo asegurado'
                            : form.tipo === 'Colectiva'
                              ? 'Ej. Empleados de nómina 2026'
                              : 'Ej. Todas las pólizas de autos del cliente'
                        }
                        value={form.riesgo}
                        onChange={(e) => cambiar('riesgo', e.target.value)}
                        maxLength={LIMITES.poliza.riesgo}
                        data-testid="campo-riesgo"
                      />
                      {errores.riesgo && <span className="hint err" role="alert" data-testid="error-riesgo">{errores.riesgo}</span>}
                    </div>
                    {/* HU-050: los riesgos de la colectiva (vehículos o personas). */}
                    {form.tipo === 'Colectiva' && (
                      <RiesgosColectiva
                        riesgos={form.riesgos}
                        conPlaca={conPlaca}
                        fechaInicio={form.fecha_inicio}
                        errores={errores}
                        onCambiar={cambiarRiesgos}
                      />
                    )}
                    {/* HU-044 D4: notas libres de la póliza (opcional). */}
                    <div className="field full">
                      <label className="lbl" htmlFor="observaciones">Observaciones</label>
                      <textarea
                        id="observaciones"
                        className="inp"
                        rows={3}
                        maxLength={MAX_OBSERVACIONES}
                        placeholder="Notas internas sobre la póliza (opcional)"
                        value={form.observaciones}
                        onChange={(e) => cambiar('observaciones', e.target.value)}
                        data-testid="campo-observaciones"
                      />
                      {errores.observaciones && (
                        <span className="hint err" role="alert" data-testid="error-observaciones">{errores.observaciones}</span>
                      )}
                    </div>
                  </div>
                </>
              )}

              {step === 3 && (
                <>
                  <h2 className="form-h">Prima y comisiones</h2>
                  <p className="form-hd">Los gastos, IVA y comisión se autocalculan; puedes ajustarlos.</p>
                  <div className="fgrid">
                    <Campo id="prima_neta" label="Prima neta" requerido error={errores.prima_neta}>
                      <input
                        id="prima_neta"
                        className={`inp money${errores.prima_neta ? ' err' : ''}`}
                        placeholder="$ 0"
                        inputMode="numeric"
                        value={miles(form.prima_neta)}
                        onChange={(e) => cambiar('prima_neta', soloDigitos(e.target.value))}
                        readOnly={primaPorRiesgos}
                        aria-describedby={primaPorRiesgos ? 'prima-riesgos' : undefined}
                        data-testid="campo-prima_neta"
                      />
                      {/* HU-050 CA-4: la prima de la colectiva es la suma de sus riesgos. */}
                      {primaPorRiesgos && (
                        <span className="hint" id="prima-riesgos" data-testid="prima-riesgos">
                          Suma de {form.riesgos.length === 1 ? '1 riesgo' : `${form.riesgos.length} riesgos`} del paso 2
                        </span>
                      )}
                    </Campo>
                    {/* HU-033 D1 y HU-059: de aquí salen las cuotas de la cartera. */}
                    <CamposPlanPago
                      valores={form}
                      onCambiar={cambiarPlan}
                      errores={{ forma_pago: errores.forma_pago, periodicidad: errores.periodicidad, numero_cuotas: errores.numero_cuotas, dia_pago: errores.dia_pago }}
                    />
                    <Campo id="valor_asegurado" label="Valor asegurado" error={errores.valor_asegurado}>
                      <input
                        id="valor_asegurado"
                        className="inp money"
                        placeholder="$ 0"
                        inputMode="numeric"
                        value={miles(form.valor_asegurado)}
                        onChange={(e) => cambiar('valor_asegurado', soloDigitos(e.target.value))}
                        data-testid="campo-valor_asegurado"
                      />
                    </Campo>
                    <Campo id="gastos_expedicion" label="Gastos de expedición" error={errores.gastos_expedicion}>
                      <input
                        id="gastos_expedicion"
                        className="inp money"
                        placeholder={liquidacion ? miles(decimalDe(liquidacion.gastos_expedicion)) : '$ 0'}
                        inputMode="numeric"
                        value={miles(ajuste('gastos_expedicion', decimalDe(liquidacion?.gastos_expedicion)))}
                        onChange={(e) => cambiar('gastos_expedicion', soloDigitos(e.target.value))}
                        data-testid="campo-gastos_expedicion"
                      />
                    </Campo>
                    <Campo id="pct_iva" label="% IVA" error={errores.pct_iva}>
                      <input
                        id="pct_iva"
                        className={`inp${errores.pct_iva ? ' err' : ''}`}
                        value={ajuste('pct_iva', decimalDe(liquidacion?.pct_iva))}
                        onChange={(e) => cambiar('pct_iva', e.target.value)}
                        disabled={ivaBloqueado}
                        title={ivaBloqueado ? 'El ramo no aplica IVA' : undefined}
                        data-testid="campo-pct_iva"
                      />
                    </Campo>
                    {/* HU-020 RN-2: el porcentaje de comisión sólo para quien puede verlo. */}
                    {veComisiones && (
                      <div className="field" data-testid="poliza-campo-comision">
                        <label className="lbl" htmlFor="pct_comision">% Comisión</label>
                        <input
                          id="pct_comision"
                          className={`inp${errores.pct_comision ? ' err' : ''}`}
                          value={ajuste('pct_comision', decimalDe(liquidacion?.pct_comision))}
                          onChange={(e) => cambiar('pct_comision', e.target.value)}
                          data-testid="campo-pct_comision"
                        />
                        {errores.pct_comision && <span className="hint err" role="alert">{errores.pct_comision}</span>}
                      </div>
                    )}
                  </div>
                  <div className="c2-tot">
                    <span className="tl">Total estimado (IVA incluido)</span>
                    <span className="tv money" data-testid="total-estimado" aria-busy={calculando || undefined}>
                      {pesos(liquidacion?.total_pagar)}
                    </span>
                  </div>
                  {liquidacion !== null && (
                    <div className="hint" style={{ marginTop: 8 }} data-testid="total-detalle">
                      Prima neta {pesos(liquidacion.prima_neta)} · IVA ({porcentaje(liquidacion.pct_iva)}) {pesos(liquidacion.valor_iva)} · Gastos {pesos(liquidacion.gastos_expedicion)}
                      {veComisiones && liquidacion.valor_comision !== null && <> · Comisión {pesos(liquidacion.valor_comision)}</>}
                    </div>
                  )}
                </>
              )}

              {step === 4 && (
                <>
                  <h2 className="form-h">Vendedor y resumen</h2>
                  <p className="form-hd">Asigna el vendedor y revisa antes de guardar.</p>
                  <div className="fgrid" style={{ marginBottom: 22 }}>
                    <Campo id="vendedor" label="Vendedor asignado" requerido error={errores.vendedor_id} testError="vendedor_id">
                      {vendedores.datos !== null && vendedores.datos.length === 0 ? (
                        // HU-041 D7: sin vendedor que asignar, un mensaje claro en vez de un selector vacío.
                        <div className="aviso-wn" id="vendedor" role="alert" style={{ margin: 0 }} data-testid="vendedor-sin-enlace">
                          {puede('vendedores.gestionar')
                            ? 'No hay vendedores activos. Créalos en Configuración › Vendedores.'
                            : 'Tu cuenta no está enlazada a un vendedor. Pide al Administrador que la enlace en Configuración › Usuarios.'}
                        </div>
                      ) : (
                        <select
                          id="vendedor"
                          className={`inp${errores.vendedor_id ? ' err' : ''}`}
                          value={form.vendedor_id ?? ''}
                          onChange={(e) => cambiar('vendedor_id', e.target.value === '' ? null : Number(e.target.value))}
                          disabled={(vendedores.datos ?? []).length <= 1}
                          data-testid="campo-vendedor_id"
                        >
                          {(vendedores.datos ?? []).map((a) => (
                            <option key={a.id} value={a.id}>{a.nombre}{a.sede ? ` · ${a.sede}` : ''}</option>
                          ))}
                        </select>
                      )}
                    </Campo>
                    {/* HU-051: obligatoria y sin valor propuesto: la persona la captura a conciencia. */}
                    <Campo id="fecha_expedicion" label="Fecha de expedición" requerido error={errores.fecha_expedicion}>
                      <input
                        id="fecha_expedicion"
                        className={`inp${errores.fecha_expedicion ? ' err' : ''}`}
                        type="date"
                        required
                        aria-required="true"
                        value={form.fecha_expedicion}
                        onChange={(e) => cambiar('fecha_expedicion', e.target.value)}
                        data-testid="campo-fecha_expedicion"
                      />
                    </Campo>
                  </div>
                  <DocumentosObligatorios
                    requeridos={requeridos}
                    archivos={archivosDocs}
                    errores={erroresDocs}
                    linea={ramoElegido?.ramo_principal ?? ''}
                    cargando={docs.cargando}
                    error={form.ramo_id !== null && docs.error !== null ? docs.error.message : null}
                    onElegir={elegirDocumento}
                    onReintentar={docs.recargar}
                    adicionales={adicionales}
                    renovacion={renovando}
                    otros={otrosDocs}
                    erroresOtros={erroresOtros}
                    errorOtro={errorOtro}
                    onAgregarOtro={agregarOtro}
                    onNombreOtro={nombrarOtro}
                    onQuitarOtro={quitarOtro}
                  />
                  <div className="sum" data-testid="resumen">
                    <Fila etiqueta="Tipo de póliza" dato="tipo">{form.tipo}</Fila>
                    <Fila etiqueta="Número" dato="numero">{form.numero}</Fila>
                    <Fila etiqueta="Cliente" dato="cliente">{form.cliente_nombre}</Fila>
                    <Fila etiqueta="Aseguradora" dato="aseguradora">{aseguradoraElegida?.nombre ?? ''}</Fila>
                    <Fila etiqueta="Ramo" dato="ramo">{ramoElegido ? `${ramoElegido.ramo_principal} · ${ramoElegido.subramo}` : ''}</Fila>
                    <Fila etiqueta="Vigencia" dato="vigencia">
                      {form.fecha_inicio && form.fecha_fin ? `${fechaDeDia(form.fecha_inicio)} – ${fechaDeDia(form.fecha_fin)}` : ''}
                    </Fila>
                    {form.tipo === 'Colectiva' && (
                      <Fila etiqueta="Riesgos" dato="riesgos">
                        {form.riesgos.length === 0
                          ? 'Sin riesgos registrados'
                          : `${form.riesgos.length === 1 ? '1 riesgo' : `${form.riesgos.length} riesgos`} · ${pesos(sumaPrimas(form.riesgos))}`}
                      </Fila>
                    )}
                    <Fila etiqueta="Prima neta" dato="prima-neta">{pesos(liquidacion?.prima_neta ?? form.prima_neta)}</Fila>
                    <Fila etiqueta={`IVA (${porcentaje(liquidacion?.pct_iva ?? '0')})`} dato="iva">{pesos(liquidacion?.valor_iva)}</Fila>
                    <Fila etiqueta="Gastos de expedición" dato="gastos">{pesos(liquidacion?.gastos_expedicion)}</Fila>
                    {veComisiones && liquidacion?.valor_comision != null && (
                      <Fila etiqueta={`Comisión agencia (${porcentaje(liquidacion.pct_comision ?? '0')})`} dato="comision">
                        {pesos(liquidacion.valor_comision)}
                      </Fila>
                    )}
                    <Fila etiqueta="Total a pagar" dato="total">{pesos(liquidacion?.total_pagar)}</Fila>
                    <Fila etiqueta="Plan de pago" dato="plan">{textoDePlan(form)}</Fila>
                    <Fila etiqueta="Vendedor" dato="vendedor">{vendedorElegido?.nombre ?? ''}</Fila>
                    <Fila etiqueta="Observaciones" dato="observaciones">{form.observaciones.trim() || '—'}</Fila>
                  </div>
                </>
              )}

              {errorGeneral && (
                <div className="hint err" role="alert" style={{ marginTop: 14 }} data-testid="poliza-error-general">
                  {errorGeneral}
                </div>
              )}

              <div className="form-foot">
                {step > 1 ? (
                  <button className="btn" onClick={() => setStep((s) => Math.max(1, s - 1))} type="button" data-testid="btn-anterior">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M19 12H5M12 19l-7-7 7-7" />
                    </svg>
                    Anterior
                  </button>
                ) : <span />}
                {step < 4 ? (
                  <button className="btn btn-pri" onClick={siguiente} type="button" disabled={validando} data-testid="btn-siguiente">
                    Siguiente sección
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M5 12h14M12 5l7 7-7 7" />
                    </svg>
                  </button>
                ) : (
                  <button className="btn btn-pri" onClick={confirmar} type="button" disabled={enviando} data-testid="btn-confirmar-poliza">
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                      <path d="M20 6L9 17l-5-5" />
                    </svg>
                    {renovando ? (enviando ? 'Renovando…' : 'Renovar póliza') : enviando ? 'Creando…' : 'Crear póliza'}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {creandoCliente && (
        <ClienteRapidoDialogo
          texto={form.cliente_nombre}
          onCerrar={() => setCreandoCliente(false)}
          onElegir={(id, nombre) => {
            cambiar('cliente_id', id);
            setForm((f) => ({ ...f, cliente_nombre: nombre }));
            setCreandoCliente(false);
          }}
        />
      )}
    </>
  );
}

/** HU-059: «Financiado · Mensual · 10 cuotas · día 16» (sin número = el que da la vigencia). */
function textoDePlan(f: FormularioPoliza): string {
  const forma = FORMAS_PAGO.find((x) => x.valor === f.forma_pago)?.texto ?? f.forma_pago;
  if (f.forma_pago === 'Contado') return forma;
  const partes = [forma, PERIODICIDADES.find((p) => p.valor === f.periodicidad)?.texto ?? f.periodicidad];
  if (f.numero_cuotas !== '') partes.push(f.numero_cuotas === '1' ? '1 cuota' : `${f.numero_cuotas} cuotas`);
  if (f.dia_pago !== '') partes.push(`día ${f.dia_pago}`);
  return partes.join(' · ');
}

function Campo({
  id,
  label,
  requerido,
  error,
  testError,
  children,
}: {
  id: string;
  label: string;
  requerido?: boolean;
  error?: string;
  /** Nombre del campo en el `data-testid` del error (por defecto, `id`). */
  testError?: string;
  children: ReactNode;
}) {
  return (
    <div className="field">
      <label className="lbl" htmlFor={id}>
        {label} {requerido && <span className="req">*</span>}
      </label>
      {children}
      {error && (
        <span className="hint err" role="alert" data-testid={`error-${testError ?? id}`}>
          {error}
        </span>
      )}
    </div>
  );
}

function Fila({ etiqueta, dato, children }: { etiqueta: string; dato: string; children: ReactNode }) {
  return (
    <div className="sum-row">
      <span className="sum-l">{etiqueta}</span>
      <b data-testid={`resumen-${dato}`}>{children}</b>
    </div>
  );
}

/** Buscador de clientes activos (RN-3) sobre `GET /api/clientes?q=`. */
function BuscadorCliente({
  valor,
  seleccionado,
  error,
  onElegir,
  onEscribir,
}: {
  valor: string;
  seleccionado: boolean;
  error: boolean;
  onElegir: (id: number, nombre: string) => void;
  onEscribir: (texto: string) => void;
}) {
  const [abierto, setAbierto] = useState(false);
  const termino = valor.trim();
  const buscar = abierto && !seleccionado && termino.length >= 2;
  // Se busca 250 ms después de la última tecla.
  const [debounced, setDebounced] = useState(termino);
  useEffect(() => {
    const t = window.setTimeout(() => setDebounced(termino), 250);
    return () => window.clearTimeout(t);
  }, [termino]);
  const resultados = useConsulta((signal) => listarClientes({ q: debounced }, signal), [debounced], {
    activa: buscar && debounced.length >= 2,
  });
  const opciones = (resultados.datos?.resultados ?? []).filter((c) => c.estado !== 'Inactivo').slice(0, 8);

  return (
    <div style={{ position: 'relative' }}>
      <input
        id="cliente"
        className={`inp${error ? ' err' : ''}`}
        placeholder="Buscar cliente…"
        maxLength={LIMITE_BUSQUEDA}
        value={valor}
        autoComplete="off"
        onChange={(e) => {
          onEscribir(e.target.value);
          setAbierto(true);
        }}
        onFocus={() => setAbierto(true)}
        data-testid="campo-cliente_id"
        aria-autocomplete="list"
      />
      {buscar && opciones.length > 0 && (
        <div className="card" role="listbox" style={{ position: 'absolute', zIndex: 20, left: 0, right: 0, top: '100%', marginTop: 4, padding: 6, maxHeight: 280, overflowY: 'auto' }}>
          {opciones.map((c) => (
            <div
              key={c.id}
              className="ctype"
              role="option"
              aria-selected={false}
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => {
                onElegir(c.id, c.nombre);
                setAbierto(false);
              }}
              data-testid="cliente-opcion"
            >
              <div>
                <div className="ctype-t">{c.nombre}</div>
                <div className="ctype-d">{c.tipo_documento} {c.documento} · {c.estado}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
