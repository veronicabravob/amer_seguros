/**
 * HU-060 CA-5 — Configuración → Plantillas de cobro.
 *
 * Los textos del recordatorio de pago por WhatsApp: recordatorio (cuota por vencer), riesgo de
 * cancelación (cuota vencida, la póliza se cancela sola a los 40 días) y varias pólizas del
 * cliente. Cada uno admite sus campos entre llaves (`{cliente}`, `{valor}`, `{link}`…); el servidor
 * rechaza un campo que la plantilla no admite. Una línea cuyo campo queda vacío (sin link, sin
 * recibo, sin placa) no sale en el mensaje. Se editan con `cobros.registrar`.
 */

import { useRef, useState } from 'react';
import {
  guardarPlantilla,
  insertarCampo,
  listarPlantillas,
  restaurarPlantilla,
  type PlantillaCobro,
} from '../../api/cobros';
import { erroresDe } from '../../api/expediente';
import { useConsulta } from '../../api/useConsulta';
import { usePuede } from '../../components/auth/permisos';
import { AvisoError } from './CatalogoSimple';

export default function PlantillasCobroPage() {
  const puede = usePuede();
  const editable = puede('cobros.registrar');
  const { datos, error, recargar } = useConsulta((signal) => listarPlantillas(signal), []);

  return (
    <>
      <div className="pagehd">
        <div>
          <h1 className="h1">Plantillas de cobro</h1>
          <p className="psub">
            Textos del recordatorio de pago que se envía por WhatsApp. Los campos entre llaves se llenan solos.
          </p>
        </div>
      </div>

      {error !== null ? (
        <div className="card empty" data-testid="plantillas-error">
          {error.message}
          <div style={{ marginTop: 12 }}>
            <button className="btn btn-sm" type="button" onClick={recargar}>Reintentar</button>
          </div>
        </div>
      ) : datos === null ? (
        <div className="card empty" role="status">Cargando plantillas…</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {datos.map((p) => (
            <EditorPlantilla key={p.clave} plantilla={p} editable={editable} />
          ))}
        </div>
      )}
    </>
  );
}

function EditorPlantilla({ plantilla, editable }: { plantilla: PlantillaCobro; editable: boolean }) {
  const [actual, setActual] = useState(plantilla);
  const [texto, setTexto] = useState(plantilla.texto);
  const [error, setError] = useState<string | null>(null);
  const [general, setGeneral] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  const [guardado, setGuardado] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const clave = plantilla.clave;
  const cambiado = texto !== actual.texto;

  function aplicar(nueva: PlantillaCobro) {
    setActual(nueva);
    setTexto(nueva.texto);
    setGuardado(true);
  }

  async function ejecutar(accion: () => Promise<PlantillaCobro>) {
    setGuardando(true);
    setError(null);
    setGeneral(null);
    setGuardado(false);
    try {
      aplicar(await accion());
    } catch (fallo) {
      const e = erroresDe(fallo);
      if (e.campos.texto !== undefined) setError(e.campos.texto);
      else setGeneral(e.general ?? 'No se pudo guardar la plantilla');
    } finally {
      setGuardando(false);
    }
  }

  function insertar(campo: string) {
    const el = area.current;
    const inicio = el?.selectionStart ?? texto.length;
    const fin = el?.selectionEnd ?? inicio;
    setTexto(insertarCampo(texto, campo, inicio, fin));
    setGuardado(false);
    requestAnimationFrame(() => {
      if (el === null) return;
      const pos = inicio + campo.length + 2;
      el.focus();
      el.setSelectionRange(pos, pos);
    });
  }

  return (
    <div className="card" style={{ padding: '18px 20px' }} data-testid={`plantilla-${clave}`}>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: 4 }}>
        <div className="sec-t" style={{ flex: 1 }}>{actual.nombre}</div>
        {actual.por_omision && <span className="badge st-off">Texto original</span>}
      </div>
      <p className="hint" style={{ margin: '0 0 12px' }}>{actual.descripcion}</p>
      {general !== null && <AvisoError mensaje={general} testid={`plantilla-error-${clave}`} />}
      <div className="field">
        <label className="lbl" htmlFor={`plantilla-texto-${clave}`}>Texto del mensaje</label>
        <textarea
          ref={area}
          id={`plantilla-texto-${clave}`}
          className={`inp${error !== null ? ' err' : ''}`}
          rows={10}
          maxLength={2000}
          readOnly={!editable}
          value={texto}
          onChange={(e) => {
            setTexto(e.target.value);
            setGuardado(false);
          }}
          aria-invalid={error !== null || undefined}
          aria-describedby={error !== null ? `error-plantilla-${clave}` : undefined}
          data-testid={`plantilla-texto-${clave}`}
          style={{ height: 'auto' }}
        />
        {error !== null && (
          <span id={`error-plantilla-${clave}`} className="hint err" role="alert" data-testid={`error-plantilla-${clave}`}>
            {error}
          </span>
        )}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center', marginTop: 10 }}>
        <span className="hint">Campos:</span>
        {actual.campos.map((c) =>
          editable ? (
            <button
              key={c}
              type="button"
              className="ftag mono"
              style={{ cursor: 'pointer' }}
              title={`Insertar {${c}} donde está el cursor`}
              onClick={() => insertar(c)}
              data-testid={`plantilla-campo-${clave}-${c}`}
            >
              {`{${c}}`}
            </button>
          ) : (
            <span key={c} className="ftag mono">{`{${c}}`}</span>
          ),
        )}
      </div>
      {editable && (
        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginTop: 14 }}>
          {guardado && !cambiado && (
            <span className="hint" role="status" style={{ color: 'var(--grn)' }} data-testid={`plantilla-guardada-${clave}`}>
              Cambios guardados
            </span>
          )}
          <div style={{ flex: 1 }} />
          {!actual.por_omision && (
            <button
              className="btn"
              type="button"
              disabled={guardando}
              onClick={() => ejecutar(() => restaurarPlantilla(clave))}
              data-testid={`btn-restaurar-plantilla-${clave}`}
            >
              Restaurar texto original
            </button>
          )}
          <button
            className="btn btn-pri"
            type="button"
            disabled={guardando || !cambiado}
            onClick={() => ejecutar(() => guardarPlantilla(clave, texto))}
            data-testid={`btn-guardar-plantilla-${clave}`}
          >
            {guardando ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      )}
    </div>
  );
}
