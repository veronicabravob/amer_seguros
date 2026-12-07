/**
 * HU-050 — tabla «Riesgos» del paso 2 del asistente para la póliza Colectiva: cada vehículo (con
 * placa, en los ramos de vehículos) o cada persona asegurada, con su prima. La suma es la prima
 * neta del paso 3 (CA-4). Los errores llegan con la ruta del API (`riesgos[2].placa`).
 */

import { claveError, riesgoVacio, sumaPrimas, type CampoRiesgo, type RiesgoFormulario } from '../../api/riesgos';
import { soloDigitos } from '../../api/emision';
import { fmt } from '../../data/helpers';
import { LIMITES } from '../../data/limites';

type Props = {
  riesgos: RiesgoFormulario[];
  /** Ramo de vehículos: se pide la placa y al menos un riesgo (RN-1). */
  conPlaca: boolean;
  /** Fecha de ingreso por omisión de una fila nueva (el inicio de la vigencia). */
  fechaInicio: string;
  errores: Record<string, string | undefined>;
  onCambiar: (riesgos: RiesgoFormulario[]) => void;
};

const miles = (digitos: string) => (digitos === '' ? '' : new Intl.NumberFormat('es-CO').format(Number(digitos)));

export default function RiesgosColectiva({ riesgos, conPlaca, fechaInicio, errores, onCambiar }: Props) {
  const cambiar = (indice: number, campo: CampoRiesgo, valor: string) =>
    onCambiar(riesgos.map((r, i) => (i === indice ? { ...r, [campo]: valor } : r)));
  const agregar = () => onCambiar([...riesgos, riesgoVacio(fechaInicio)]);
  const quitar = (indice: number) => onCambiar(riesgos.filter((_, i) => i !== indice));
  const total = sumaPrimas(riesgos);

  const celda = (indice: number, campo: CampoRiesgo) => {
    const clave = claveError(indice, campo);
    const error = errores[clave];
    return { error, invalido: error !== undefined, id: `riesgo-${indice}-${campo}` };
  };

  return (
    <div className="field full" data-testid="riesgos-colectiva">
      <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
        <span className="lbl" style={{ flex: 1, marginBottom: 0 }}>
          Riesgos {conPlaca ? '(vehículos)' : '(asegurados)'} {conPlaca && <span className="req">*</span>}
        </span>
        <button className="btn btn-sm" type="button" onClick={agregar} data-testid="btn-agregar-riesgo">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" aria-hidden="true">
            <path d="M12 5v14M5 12h14" />
          </svg>
          Agregar riesgo
        </button>
      </div>
      <p className="hint" style={{ margin: '4px 0 8px' }}>
        {conPlaca
          ? 'Cada vehículo de la póliza con su placa, a quién pertenece y su prima. La suma es la prima neta de la póliza.'
          : 'Cada persona asegurada con su prima (opcional). Si los registras, la suma es la prima neta de la póliza.'}
      </p>
      {errores.riesgos && (
        <span className="hint err" role="alert" data-testid="error-riesgos">{errores.riesgos}</span>
      )}
      {riesgos.length > 0 && (
        <div className="tblwrap" style={{ border: '1px solid var(--line)', borderRadius: 10 }}>
          <table className="tbl" data-testid="riesgos-tabla">
            <thead>
              <tr>
                <th>#</th>
                <th>Fecha de ingreso</th>
                {conPlaca && <th>Placa</th>}
                <th>Nombre del asegurado</th>
                <th>Identificación</th>
                <th>Prima neta</th>
                <th aria-label="Acciones" />
              </tr>
            </thead>
            <tbody>
              {riesgos.map((r, i) => {
                const fecha = celda(i, 'fecha_ingreso');
                const placa = celda(i, 'placa');
                const nombre = celda(i, 'nombre_asegurado');
                const identificacion = celda(i, 'numero_identificacion');
                const prima = celda(i, 'prima_neta');
                return (
                  <tr key={i} data-testid="riesgo-fila">
                    <td className="mono">{i + 1}</td>
                    <td>
                      <input
                        id={fecha.id}
                        className={`inp${fecha.invalido ? ' err' : ''}`}
                        type="date"
                        aria-label={`Fecha de ingreso del riesgo ${i + 1}`}
                        aria-invalid={fecha.invalido || undefined}
                        value={r.fecha_ingreso}
                        onChange={(e) => cambiar(i, 'fecha_ingreso', e.target.value)}
                        data-testid="riesgo-fecha_ingreso"
                      />
                      <ErrorRiesgo mensaje={fecha.error} campo="fecha_ingreso" />
                    </td>
                    {conPlaca && (
                      <td>
                        <input
                          id={placa.id}
                          className={`inp mono${placa.invalido ? ' err' : ''}`}
                          style={{ width: 110, textTransform: 'uppercase' }}
                          placeholder="ABC123"
                          aria-label={`Placa del riesgo ${i + 1}`}
                          aria-invalid={placa.invalido || undefined}
                          maxLength={LIMITES.riesgo.placa}
                          value={r.placa}
                          onChange={(e) => cambiar(i, 'placa', e.target.value)}
                          data-testid="riesgo-placa"
                        />
                        <ErrorRiesgo mensaje={placa.error} campo="placa" />
                      </td>
                    )}
                    <td>
                      <input
                        id={nombre.id}
                        className={`inp${nombre.invalido ? ' err' : ''}`}
                        aria-label={`Nombre del asegurado del riesgo ${i + 1}`}
                        aria-invalid={nombre.invalido || undefined}
                        maxLength={LIMITES.riesgo.nombre_asegurado}
                        value={r.nombre_asegurado}
                        onChange={(e) => cambiar(i, 'nombre_asegurado', e.target.value)}
                        data-testid="riesgo-nombre_asegurado"
                      />
                      <ErrorRiesgo mensaje={nombre.error} campo="nombre_asegurado" />
                    </td>
                    <td>
                      <input
                        id={identificacion.id}
                        className={`inp mono${identificacion.invalido ? ' err' : ''}`}
                        style={{ width: 140 }}
                        aria-label={`Número de identificación del riesgo ${i + 1}`}
                        aria-invalid={identificacion.invalido || undefined}
                        maxLength={LIMITES.riesgo.numero_identificacion}
                        value={r.numero_identificacion}
                        onChange={(e) => cambiar(i, 'numero_identificacion', e.target.value)}
                        data-testid="riesgo-numero_identificacion"
                      />
                      <ErrorRiesgo mensaje={identificacion.error} campo="numero_identificacion" />
                    </td>
                    <td>
                      <input
                        id={prima.id}
                        className={`inp money${prima.invalido ? ' err' : ''}`}
                        style={{ width: 140 }}
                        placeholder="$ 0"
                        inputMode="numeric"
                        aria-label={`Prima neta del riesgo ${i + 1}`}
                        aria-invalid={prima.invalido || undefined}
                        value={miles(r.prima_neta)}
                        onChange={(e) => cambiar(i, 'prima_neta', soloDigitos(e.target.value))}
                        data-testid="riesgo-prima_neta"
                      />
                      <ErrorRiesgo mensaje={prima.error} campo="prima_neta" />
                    </td>
                    <td>
                      <button
                        className="actbtn del"
                        type="button"
                        aria-label={`Quitar el riesgo ${i + 1}`}
                        onClick={() => quitar(i)}
                        data-testid="btn-quitar-riesgo"
                      >
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                          <path d="M18 6L6 18M6 6l12 12" />
                        </svg>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <div className="c2-tot" style={{ marginTop: 10 }}>
        <span className="tl" data-testid="riesgos-conteo">
          {riesgos.length === 1 ? '1 riesgo' : `${riesgos.length} riesgos`}
        </span>
        <span className="tv money" data-testid="riesgos-total">{fmt(total)}</span>
      </div>
    </div>
  );
}

function ErrorRiesgo({ mensaje, campo }: { mensaje: string | undefined; campo: CampoRiesgo }) {
  if (mensaje === undefined) return null;
  return (
    <span className="hint err" role="alert" style={{ display: 'block' }} data-testid={`error-riesgo-${campo}`}>
      {mensaje}
    </span>
  );
}
