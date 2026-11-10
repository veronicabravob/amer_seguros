import type { EntradaEstadoSiniestro, EstadoSiniestro } from '../../api/parametros';
import CatalogoSimple, { type CamposExtraProps, type ColumnaExtra } from './CatalogoSimple';

const PALETTE = ['#1466D6', '#0E9F6E', '#C77A05', '#DC2F3B', '#6D4BD6'];

/** La etiqueta del estado con su color: la misma que llevará el siniestro (CA-5). */
function EtiquetaEstado({ estado }: { estado: EstadoSiniestro }) {
  return (
    <span
      className="badge"
      style={{ background: estado.color + '22', color: estado.color }}
      data-testid="estado-siniestro-etiqueta"
    >
      <span className="b-dot" style={{ background: estado.color }} />
      {estado.nombre}
    </span>
  );
}

const COLUMNAS: ColumnaExtra<EstadoSiniestro>[] = [
  {
    encabezado: 'Color',
    celda: (s) => (
      <span className="sini-sw" style={{ background: s.color }} data-testid="estado-siniestro-color" data-color={s.color} />
    ),
  },
];

function CampoColor({ entrada, cambiar, errores }: CamposExtraProps<EntradaEstadoSiniestro>) {
  return (
    <div className="field">
      <label className="lbl">Color</label>
      <div style={{ display: 'flex', gap: 10 }} role="radiogroup" aria-label="Color">
        {PALETTE.map((c) => (
          <span
            key={c}
            className={`sini-pick${entrada.color === c ? ' on' : ''}`}
            style={{ background: c }}
            onClick={() => cambiar({ color: c })}
            role="radio"
            aria-checked={entrada.color === c}
            aria-label={c}
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                cambiar({ color: c });
              }
            }}
            data-testid={`estado-siniestro-paleta-${c.slice(1)}`}
          />
        ))}
      </div>
      {errores.color !== undefined && (
        <span className="hint req" data-testid="estado-siniestro-color-error">{errores.color}</span>
      )}
    </div>
  );
}

export default function SiniestrosPage() {
  return (
    <CatalogoSimple<EstadoSiniestro, EntradaEstadoSiniestro>
      recurso="estados-siniestro"
      prefijo="estado-siniestro"
      titulo="Estados de siniestros"
      subtitulo="Etapas del proceso de atención de siniestros"
      textoCrear="Crear estado"
      tituloCrear="Crear estado de siniestro"
      tituloEditar="Editar estado de siniestro"
      buscarPlaceholder="Buscar estado…"
      nombrePlaceholder="Ej. Solicitado, En proceso, Pagado…"
      plural="estados"
      entradaVacia={{ nombre: '', color: PALETTE[0] }}
      aEntrada={({ nombre, color }) => ({ nombre, color })}
      celdaNombre={(s) => <EtiquetaEstado estado={s} />}
      columnasExtra={COLUMNAS}
      CamposExtra={CampoColor}
    />
  );
}
