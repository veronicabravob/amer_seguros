/**
 * HU-059 — campos del plan de pago en «Prima y cobro» (emisión, edición y pestaña Cobros):
 * forma de pago, periodicidad, número de cuotas y día de pago.
 */

import {
  cambiosDePlan,
  formasPagoPara,
  NUMEROS_DE_CUOTAS,
  PERIODICIDADES,
  type CampoPlan,
  type ValoresPlan,
} from '../../api/expediente';

export type { CampoPlan, ValoresPlan } from '../../api/expediente';

type Props = {
  valores: ValoresPlan;
  onCambiar: (cambios: Partial<ValoresPlan>) => void;
  errores?: Partial<Record<CampoPlan, string | undefined>>;
  /** Motivo por el que no se puede cambiar (vacío o ausente = se puede). */
  bloqueo?: string;
  /** La forma que ya tiene la póliza (para ofrecer «Fraccionado» si la tiene). */
  formaActual?: string | null;
  /** Prefijo de `id` y `data-testid` (por omisión `campo-`, como el resto del formulario). */
  prefijo?: string;
  /** Prefijo del `data-testid` de los errores (por omisión `error-`). */
  prefijoError?: string;
};

export default function CamposPlanPago({
  valores,
  onCambiar,
  errores = {},
  bloqueo = '',
  formaActual,
  prefijo = 'campo-',
  prefijoError = 'error-',
}: Props) {
  const deshabilitado = bloqueo !== '';
  const aPlazos = valores.forma_pago !== '' && valores.forma_pago !== 'Contado';
  const cambiar = (campo: CampoPlan, valor: string) => onCambiar(cambiosDePlan(valores, campo, valor));
  const id = (campo: CampoPlan) => `${prefijo}${campo}`.replace(/^campo-/, '');
  const comun = (campo: CampoPlan) => ({
    id: id(campo),
    disabled: deshabilitado,
    title: bloqueo || undefined,
    'data-testid': `${prefijo}${campo}`,
    'aria-invalid': errores[campo] !== undefined || undefined,
  });
  const error = (campo: CampoPlan) =>
    errores[campo] !== undefined ? (
      <span className="hint err" role="alert" data-testid={`${prefijoError}${campo}`}>{errores[campo]}</span>
    ) : null;

  return (
    <>
      <div className="field">
        <label className="lbl" htmlFor={id('forma_pago')}>Forma de pago</label>
        <select
          {...comun('forma_pago')}
          className="sel"
          style={{ height: 42 }}
          value={valores.forma_pago}
          onChange={(e) => cambiar('forma_pago', e.target.value)}
        >
          {valores.forma_pago === '' && <option value="">Sin definir</option>}
          {formasPagoPara(formaActual ?? valores.forma_pago).map((f) => (
            <option key={f.valor} value={f.valor}>{f.texto}</option>
          ))}
        </select>
        {error('forma_pago')}
      </div>
      <div className="field">
        <label className="lbl" htmlFor={id('periodicidad')}>Periodicidad del pago</label>
        <select
          {...comun('periodicidad')}
          className="sel"
          style={{ height: 42 }}
          value={valores.periodicidad}
          onChange={(e) => cambiar('periodicidad', e.target.value)}
        >
          {valores.periodicidad === '' && <option value="">Sin definir</option>}
          {PERIODICIDADES.map((p) => (
            <option key={p.valor} value={p.valor}>{p.texto}</option>
          ))}
        </select>
        {error('periodicidad')}
      </div>
      {aPlazos && (
        <>
          <div className="field">
            <label className="lbl" htmlFor={id('numero_cuotas')}>Número de cuotas</label>
            <select
              {...comun('numero_cuotas')}
              className="sel"
              style={{ height: 42 }}
              value={valores.numero_cuotas}
              onChange={(e) => cambiar('numero_cuotas', e.target.value)}
            >
              <option value="">Según la vigencia</option>
              {NUMEROS_DE_CUOTAS.map((n) => (
                <option key={n} value={String(n)}>{n === 1 ? '1 cuota' : `${n} cuotas`}</option>
              ))}
            </select>
            {error('numero_cuotas')}
          </div>
          <div className="field">
            <label className="lbl" htmlFor={id('dia_pago')}>Día de pago</label>
            <input
              {...comun('dia_pago')}
              className={`inp${errores.dia_pago !== undefined ? ' err' : ''}`}
              inputMode="numeric"
              maxLength={2}
              placeholder="Ej.: 16"
              value={valores.dia_pago}
              onChange={(e) => cambiar('dia_pago', e.target.value)}
              aria-describedby={`${id('dia_pago')}-ayuda`}
            />
            {error('dia_pago') ?? (
              <span className="hint" id={`${id('dia_pago')}-ayuda`} data-testid={`${prefijo}dia_pago-ayuda`}>
                {valores.dia_pago === ''
                  ? 'Vacío: 30 días después del inicio del periodo'
                  : valores.periodicidad === 'Mensual'
                    ? `El ${valores.dia_pago} de cada mes`
                    : `El ${valores.dia_pago} del mes de cada cuota`}
              </span>
            )}
          </div>
        </>
      )}
    </>
  );
}
