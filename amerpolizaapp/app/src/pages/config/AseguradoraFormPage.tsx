import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ASEGURADORA_VACIA,
  actualizarAseguradora,
  editablesDe,
  cambiarEstadoAseguradora,
  crearAseguradora,
  erroresPorCampo,
  obtenerAseguradora,
  validarObligatorios,
  type AseguradoraEntrada,
} from '../../api/aseguradoras';
import { useConsulta } from '../../api/useConsulta';
import Switch from '../../components/ui/Switch';
import { LIMITES } from '../../data/limites';

type Campo = keyof AseguradoraEntrada;

const PORCENTAJES: Campo[] = ['pct_iva', 'pct_retencion', 'pct_retencion_iva', 'pct_retencion_ica'];

const CONTACTO: { campo: Campo; etiqueta: string; placeholder: string; req?: boolean }[] = [
  { campo: 'nombre', etiqueta: 'Nombre', placeholder: 'Nombre de la aseguradora', req: true },
  { campo: 'nit', etiqueta: 'NIT', placeholder: 'Ej. 860.026.182-5', req: true },
  { campo: 'email', etiqueta: 'Email', placeholder: 'correo@ejemplo.com' },
  { campo: 'telefono', etiqueta: 'Teléfono', placeholder: '+57' },
  { campo: 'direccion', etiqueta: 'Dirección', placeholder: 'Dirección' },
  { campo: 'cuenta_bancaria', etiqueta: 'Cuenta bancaria', placeholder: 'Nº de cuenta' },
  { campo: 'link_pago', etiqueta: 'Link de pago', placeholder: 'www.linkdepago.com' },
  { campo: 'codigo_intermediario', etiqueta: 'Código intermediario', placeholder: 'Código' },
];

const RETENCIONES: { campo: Campo; etiqueta: string }[] = [
  { campo: 'pct_retencion', etiqueta: '% Retención' },
  { campo: 'pct_iva', etiqueta: '% IVA' },
  { campo: 'pct_retencion_iva', etiqueta: '% ReteIVA (sobre el IVA de la comisión)' },
  { campo: 'pct_retencion_ica', etiqueta: '% Retención ICA' },
];

/** Acepta coma decimal ("19,5") y la envía con punto. */
function comoEnvio(valores: AseguradoraEntrada): AseguradoraEntrada {
  const envio = { ...valores };
  for (const campo of PORCENTAJES) envio[campo] = envio[campo].trim().replace(',', '.');
  return envio;
}

export default function AseguradoraFormPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const idTexto = params.get('id');
  const id = idTexto !== null && /^\d+$/.test(idTexto) ? Number(idTexto) : null;
  const editando = id !== null;
  const back = () => navigate('/configuracion/aseguradoras');

  const [valores, setValores] = useState<AseguradoraEntrada>(ASEGURADORA_VACIA);
  const [activa, setActiva] = useState(true);
  const [giraNeto, setGiraNeto] = useState(false);
  const [errores, setErrores] = useState<Record<string, string>>({});
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const carga = useConsulta((signal) => obtenerAseguradora(id ?? 0, signal), [id], {
    activa: editando,
  });

  useEffect(() => {
    if (carga.datos === null) return;
    setValores(editablesDe(carga.datos));
    setActiva(carga.datos.activa);
    setGiraNeto(carga.datos.gira_neto);
  }, [carga.datos]);

  const cambiar = (campo: Campo, valor: string) => {
    setValores((v) => ({ ...v, [campo]: valor }));
    setErrores((previos) => {
      const siguientes = { ...previos };
      delete siguientes[campo];
      return siguientes;
    });
  };

  const guardar = async () => {
    setErrorGeneral(null);
    const faltantes = validarObligatorios(valores);
    if (Object.keys(faltantes).length > 0) {
      setErrores(faltantes);
      return;
    }
    setEnviando(true);
    try {
      const envio = { ...comoEnvio(valores), gira_neto: giraNeto };
      if (id !== null) await actualizarAseguradora(id, envio);
      else await crearAseguradora(envio);
      back();
    } catch (fallo) {
      const porCampo = erroresPorCampo(fallo);
      setErrores(porCampo);
      if (Object.keys(porCampo).length === 0) {
        setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo guardar');
      }
    } finally {
      setEnviando(false);
    }
  };

  const alternarEstado = async () => {
    if (id === null) return;
    setErrorGeneral(null);
    setEnviando(true);
    try {
      const actualizada = await cambiarEstadoAseguradora(id, !activa);
      setActiva(actualizada.activa);
    } catch (fallo) {
      setErrorGeneral(fallo instanceof Error ? fallo.message : 'No se pudo cambiar el estado');
    } finally {
      setEnviando(false);
    }
  };

  const input = (campo: Campo, etiqueta: string, placeholder: string, req = false) => (
    <div className="field" key={campo}>
      <label className="lbl" htmlFor={`aseg-${campo}`}>
        {etiqueta} {req && <span className="req">*</span>}
      </label>
      <input
        id={`aseg-${campo}`}
        className={`inp${errores[campo] ? ' err' : ''}`}
        placeholder={placeholder}
        value={valores[campo]}
        onChange={(e) => cambiar(campo, e.target.value)}
        maxLength={(LIMITES.aseguradora as Record<string, number>)[campo]}
        aria-invalid={errores[campo] ? true : undefined}
        data-testid={`campo-${campo}`}
        inputMode={PORCENTAJES.includes(campo) ? 'decimal' : undefined}
      />
      {errores[campo] && (
        <span className="hint err" role="alert" data-testid={`error-${campo}`}>
          {errores[campo]}
        </span>
      )}
    </div>
  );

  if (editando && carga.error !== null) {
    return (
      <>
        <div className="det-back" onClick={back}>
          Volver a aseguradoras
        </div>
        <div className="card empty" data-testid="aseguradora-error">
          {carga.error.message}
        </div>
      </>
    );
  }

  return (
    <>
      <div className="det-back" onClick={back}>
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M19 12H5M12 19l-7-7 7-7" />
        </svg>
        Volver a aseguradoras
      </div>

      <div className="cf-bar">
        <div>
          <div className="h1" style={{ fontSize: 19 }}>
            {editando ? 'Editar aseguradora' : 'Nueva aseguradora'}
          </div>
          <div className="psub" style={{ marginTop: 2 }}>
            {editando
              ? `${activa ? 'Activa' : 'Inactiva'} · datos de contacto y retenciones`
              : 'Datos de contacto y retenciones'}
          </div>
        </div>
        <div style={{ flex: 1 }} />
        <button className="btn btn-gh" onClick={back} type="button">Cancelar</button>
        {editando && (
          <button
            className="btn"
            type="button"
            onClick={alternarEstado}
            disabled={enviando || carga.cargando}
            data-testid="btn-estado-aseguradora"
          >
            {activa ? 'Inactivar' : 'Activar'}
          </button>
        )}
        <button
          className="btn btn-pri"
          onClick={guardar}
          type="button"
          disabled={enviando || (editando && carga.cargando)}
          data-testid="btn-guardar-aseguradora"
        >
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
            <path d="M20 6L9 17l-5-5" />
          </svg>
          {editando ? 'Guardar cambios' : 'Crear aseguradora'}
        </button>
      </div>

      {errorGeneral !== null && (
        <div className="login-err" role="alert" data-testid="aseguradora-error">
          {errorGeneral}
        </div>
      )}

      <div className="cf-grid">
        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Datos de la aseguradora</div>
              <div className="fsec-d">Identificación y contacto</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {CONTACTO.map((c) => input(c.campo, c.etiqueta, c.placeholder, c.req))}
            </div>
          </div>
        </div>

        <div className="card fsec">
          <div className="fsec-h">
            <div className="fsec-ic">
              <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M12 1v22M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
            <div>
              <div className="fsec-t">Retenciones e impuestos</div>
              <div className="fsec-d">Porcentajes aplicables a esta aseguradora</div>
            </div>
          </div>
          <div className="fsec-b">
            <div className="fgrid">
              {RETENCIONES.map((r) => input(r.campo, r.etiqueta, '0.00', true))}
            </div>
            {/* HU-035 D4: AMER descuenta su comisión al girarle las primas que recibió. */}
            <div className="trow" style={{ marginTop: 6, borderBottom: 'none' }}>
              <span className="trow-l">
                Gira neto de comisión
                <span className="hint" style={{ display: 'block' }}>AMER descuenta su comisión al girarle las primas</span>
              </span>
              <Switch on={giraNeto} onToggle={() => setGiraNeto((v) => !v)} label="Gira neto de comisión" testId="switch-gira-neto" />
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
