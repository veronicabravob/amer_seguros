import { comisionDePoliza } from '../../api/comisiones';
import { porcentaje } from '../../api/polizas';
import { useConsulta } from '../../api/useConsulta';
import { pesos } from '../../data/helpers';

/**
 * HU-018 — tarjeta "Comisión del vendedor" del detalle de la póliza (sólo con `comisiones.ver`).
 * Muestra lo congelado al emitir (CA-5): la comisión de la agencia, la base, la comisión bruta del
 * vendedor, sus retenciones y el neto (CA-1, CA-2), o "Sin vendedor asignado" (CA-3).
 */
export default function ComisionVendedorCard({ polizaId }: { polizaId: number }) {
  const { datos: c, error } = useConsulta((signal) => comisionDePoliza(polizaId, signal), [polizaId]);

  return (
    <div className="card side-card" data-testid="comision-vendedor">
      <div className="sc-hd">Comisión del vendedor</div>
      {error !== null ? (
        <div className="empty">{error.message}</div>
      ) : c === null ? (
        <div className="empty">Cargando comisión…</div>
      ) : (
        <>
          <div className="kv" data-testid="comision-agencia">
            <span className="k">Comisión agencia ({porcentaje(c.agencia.pct_comision)})</span>
            <span className="v money">{pesos(c.agencia.valor_comision)}</span>
          </div>
          {c.sin_vendedor ? (
            <>
              <div className="kv" data-testid="comision-vendedor-nombre">
                <span className="k">Vendedor</span>
                <span className="v">Sin vendedor asignado</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-bruta">
                <span className="k">Comisión del vendedor</span>
                <span className="v money">{pesos('0')}</span>
              </div>
            </>
          ) : (
            <>
              <div className="kv" data-testid="comision-vendedor-nombre">
                <span className="k">Vendedor</span>
                <span className="v">{c.vendedor?.nombre}</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-base">
                <span className="k">Base · {c.base_texto}</span>
                <span className="v money">{pesos(c.valor_base)}</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-bruta">
                <span className="k">
                  Comisión bruta ({porcentaje(c.pct_comision)}
                  {c.anio > 1 ? ` · año ${c.anio}` : ''})
                </span>
                <span className="v money">{pesos(c.valor_comision)}</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-retencion">
                <span className="k">Retención ({porcentaje(c.pct_retencion)})</span>
                <span className="v money">{pesos(c.valor_retencion)}</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-ica">
                <span className="k">ICA ({porcentaje(c.pct_retencion_ica)})</span>
                <span className="v money">{pesos(c.valor_retencion_ica)}</span>
              </div>
              <div className="kv" data-testid="comision-vendedor-neto">
                <span className="k">Neto</span>
                <span className="v money">{pesos(c.neto)}</span>
              </div>
              {Number(c.valor_iva) > 0 && (
                <div className="kv" data-testid="comision-vendedor-iva">
                  <span className="k">IVA ({porcentaje(c.pct_iva)})</span>
                  <span className="v money">{pesos(c.valor_iva)}</span>
                </div>
              )}
              <div className="kv" data-testid="comision-vendedor-total">
                <span className="k" style={{ fontWeight: 700, color: 'var(--ink)' }}>A pagar al vendedor</span>
                <span className="v money" style={{ color: 'var(--ink)' }}>{pesos(c.total_pagar)}</span>
              </div>
              {c.excede_agencia && (
                <p className="hint" data-testid="comision-excede">
                  La comisión del vendedor supera la comisión de la agencia.
                </p>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
