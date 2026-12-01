/**
 * HU-044 D3 — alta rápida del tomador sin salir del asistente de emisión.
 *
 * Reutiliza las reglas del alta de clientes (`api/clientes.ts`): mínimos, validación del
 * documento y aviso de posibles duplicados de HU-040, sin tocar `ClienteFormPage`. Al guardar,
 * el cliente nace Prospecto (el backend lo convierte en Cliente al emitir la póliza) y queda
 * elegido como tomador.
 */

import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { erroresPorCampo } from '../../api/aseguradoras';
import {
  NOMBRE_TIPO_DOCUMENTO,
  TIPOS_CLIENTE,
  TIPOS_DOCUMENTO_POR_TIPO,
  clienteVacio,
  crearCliente,
  hayDatosParaDuplicados,
  posiblesDuplicados,
  validarCliente,
  validarDocumento,
  type ClienteEntrada,
  type PosibleDuplicado,
  type TipoCliente,
  type TipoDocumento,
} from '../../api/clientes';
import Modal from '../../components/ui/Modal';

type Campo = 'tipo_documento' | 'documento' | 'nombres' | 'apellidos' | 'razon_social' | 'telefono' | 'correo' | 'ciudad';

const CAMPOS_DUPLICADOS = new Set<Campo>(['documento', 'nombres', 'apellidos', 'razon_social', 'telefono', 'correo']);

type Props = {
  /** Lo escrito en el buscador: se propone como documento (si son dígitos) o como nombres. */
  texto: string;
  onCerrar: () => void;
  /** El cliente creado o el posible duplicado elegido: queda como tomador. */
  onElegir: (id: number, nombre: string) => void;
};

function valoresIniciales(tipo: TipoCliente, texto: string): ClienteEntrada {
  const base = clienteVacio(tipo);
  const limpio = texto.trim();
  if (limpio === '') return base;
  if (/^[\d.\-\s]+$/.test(limpio)) return { ...base, documento: limpio.replace(/\D/g, '') };
  return tipo === 'Persona' ? { ...base, nombres: limpio } : { ...base, razon_social: limpio };
}

export default function ClienteRapidoDialogo({ texto, onCerrar, onElegir }: Props) {
  const [tipo, setTipo] = useState<TipoCliente>('Persona');
  const [valores, setValores] = useState<ClienteEntrada>(() => valoresIniciales('Persona', texto));
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [duplicados, setDuplicados] = useState<PosibleDuplicado[]>([]);
  // Sólo cuenta la última consulta: una respuesta vieja no pisa a una más nueva.
  const consulta = useRef(0);
  const persona = tipo === 'Persona';

  const cambiar = (campo: Campo, valor: string) => {
    setValores((v) => ({ ...v, [campo]: valor }));
    setErrores((previos) => {
      if (!(campo in previos)) return previos;
      const siguientes = { ...previos };
      delete siguientes[campo];
      return siguientes;
    });
  };

  const cambiarTipo = (nuevo: TipoCliente) => {
    setTipo(nuevo);
    // Se conservan los datos de contacto y el documento; el nombre cambia de campo.
    setValores((v) => {
      const nombre = nuevo === 'Persona' ? v.razon_social : [v.nombres, v.apellidos].join(' ').trim();
      return {
        ...clienteVacio(nuevo),
        documento: v.documento,
        telefono: v.telefono,
        correo: v.correo,
        ciudad: v.ciudad,
        ...(nuevo === 'Persona' ? { nombres: nombre } : { razon_social: nombre }),
      };
    });
    setErrores({});
  };

  const revisarDocumento = async () => {
    if (valores.documento.trim() === '') return;
    try {
      const r = await validarDocumento(valores.tipo_documento, valores.documento);
      if (!r.disponible) setErrores((e) => ({ ...e, documento: r.mensaje }));
      else if (r.documento !== valores.documento) cambiar('documento', r.documento);
    } catch {
      // Sin red la validación en vivo se omite: el guardado vuelve a validar.
    }
  };

  // HU-040: aviso (no bloqueo) de clientes registrados que podrían ser el mismo.
  const revisarDuplicados = async () => {
    const actual = ++consulta.current;
    if (!hayDatosParaDuplicados(valores)) {
      setDuplicados([]);
      return;
    }
    try {
      const encontrados = await posiblesDuplicados(valores);
      if (actual === consulta.current) setDuplicados(encontrados);
    } catch {
      // Sin red el aviso se omite: no impide crear el cliente.
    }
  };

  const guardar = async () => {
    setErrorGeneral(null);
    const locales = validarCliente(tipo, valores);
    if (Object.keys(locales).length > 0) {
      setErrores(locales);
      return;
    }
    setGuardando(true);
    try {
      const creado = await crearCliente(tipo, valores);
      onElegir(creado.id, creado.nombre);
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo crear el cliente');
      }
      setGuardando(false);
    }
  };

  const campoTexto = (campo: Campo, etiqueta: string, opciones: { req?: boolean; tipoInput?: string; alSalir?: () => void } = {}) => (
    <div className="field">
      <label className="lbl" htmlFor={`rapido-${campo}`}>
        {etiqueta} {opciones.req && <span className="req">*</span>}
      </label>
      <input
        id={`rapido-${campo}`}
        className={`inp${errores[campo] ? ' err' : ''}`}
        type={opciones.tipoInput ?? 'text'}
        value={valores[campo] as string}
        onChange={(e) => cambiar(campo, e.target.value)}
        onBlur={() => {
          opciones.alSalir?.();
          if (CAMPOS_DUPLICADOS.has(campo)) void revisarDuplicados();
        }}
        aria-invalid={errores[campo] ? true : undefined}
        data-testid={`rapido-${campo}`}
      />
      {errores[campo] && (
        <span className="hint err" role="alert" data-testid={`rapido-error-${campo}`}>
          {errores[campo]}
        </span>
      )}
    </div>
  );

  return (
    <Modal title="Crear cliente" onClose={onCerrar}>
      <div data-testid="cliente-rapido">
        <p className="hint" style={{ margin: '0 0 12px' }}>
          Datos mínimos del tomador. Podrás completar su ficha después en Clientes.
        </p>
        {errorGeneral && (
          <div className="login-err" role="alert" data-testid="rapido-error-general">
            {errorGeneral}
          </div>
        )}
        {duplicados.length > 0 && (
          <div className="aviso-wn" role="status" data-testid="cliente-posibles-duplicados">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
              <path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z" />
            </svg>
            <span>
              <b>Este cliente podría estar ya registrado.</b> Si es el mismo, úsalo como tomador; si es
              otra persona o empresa, puedes continuar.
              {duplicados.map((d) => (
                <span key={d.id} style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 4, flexWrap: 'wrap' }} data-testid="cliente-duplicado">
                  <span>
                    <Link to={`/clientes/${d.id}`} target="_blank" rel="noreferrer" data-testid="cliente-duplicado-link">
                      {d.nombre}
                    </Link>{' '}
                    · {d.tipo_documento} {d.documento || 'sin documento'} · {d.estado} — {d.motivos.join(', ')}
                  </span>
                  {d.estado !== 'Inactivo' && (
                    <button
                      className="btn btn-sm"
                      type="button"
                      onClick={() => onElegir(d.id, d.nombre)}
                      data-testid="btn-usar-duplicado"
                    >
                      Usar este cliente
                    </button>
                  )}
                </span>
              ))}
            </span>
          </div>
        )}
        <div className="c2-seg" style={{ marginBottom: 14 }}>
          {TIPOS_CLIENTE.map((t) => (
            <div
              key={t}
              className={tipo === t ? 'on' : ''}
              onClick={() => cambiarTipo(t)}
              role="radio"
              aria-checked={tipo === t}
              data-testid={`rapido-tipo-${t}`}
            >
              {t}
            </div>
          ))}
        </div>
        <div className="fgrid">
          <div className="field">
            <label className="lbl" htmlFor="rapido-tipo_documento">
              Tipo de documento <span className="req">*</span>
            </label>
            <select
              id="rapido-tipo_documento"
              className="inp"
              value={valores.tipo_documento}
              onChange={(e) => cambiar('tipo_documento', e.target.value as TipoDocumento)}
              disabled={TIPOS_DOCUMENTO_POR_TIPO[tipo].length === 1}
              data-testid="rapido-tipo_documento"
            >
              {TIPOS_DOCUMENTO_POR_TIPO[tipo].map((t) => (
                <option key={t} value={t}>{NOMBRE_TIPO_DOCUMENTO[t]}</option>
              ))}
            </select>
          </div>
          {campoTexto('documento', persona ? 'Número de documento' : 'NIT', { req: true, alSalir: revisarDocumento })}
          {persona ? (
            <>
              {campoTexto('nombres', 'Nombres', { req: true })}
              {campoTexto('apellidos', 'Apellidos', { req: true })}
            </>
          ) : (
            campoTexto('razon_social', tipo === 'Consorcio' ? 'Nombre del consorcio' : 'Razón social', { req: true })
          )}
          {campoTexto('telefono', 'Teléfono', { req: true, tipoInput: 'tel' })}
          {campoTexto('correo', 'Correo', { tipoInput: 'email' })}
          {campoTexto('ciudad', 'Ciudad')}
        </div>
        <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
          <button className="btn" style={{ flex: 1 }} type="button" onClick={onCerrar}>
            Cancelar
          </button>
          <button
            className="btn btn-pri"
            style={{ flex: 2, justifyContent: 'center' }}
            type="button"
            onClick={guardar}
            disabled={guardando}
            data-testid="btn-guardar-cliente-rapido"
          >
            {guardando ? 'Guardando…' : 'Crear y usar como tomador'}
          </button>
        </div>
      </div>
    </Modal>
  );
}
