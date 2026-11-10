import type { EntradaMotivo, MotivoPoliza } from '../../api/parametros';
import { agFlag } from '../../data/helpers';
import Switch from '../../components/ui/Switch';
import CatalogoSimple, { type CamposExtraProps, type ColumnaExtra } from './CatalogoSimple';

type Marca = 'cancelacion' | 'no_renovacion' | 'anexo';

const MARCAS: { marca: Marca; etiqueta: string; encabezado: string }[] = [
  { marca: 'cancelacion', etiqueta: 'Cancelación', encabezado: 'Cancelación' },
  { marca: 'no_renovacion', etiqueta: 'No renovación', encabezado: 'No renovación' },
  { marca: 'anexo', etiqueta: 'Creación de anexo', encabezado: 'Creación anexo' },
];

function Marca({ on, testid }: { on: boolean; testid: string }) {
  return (
    <span className={agFlag(on)} data-testid={testid} data-activa={on} aria-label={on ? 'Sí' : 'No'}>
      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
        <path d="M20 6L9 17l-5-5" />
      </svg>
    </span>
  );
}

const COLUMNAS: ColumnaExtra<MotivoPoliza>[] = MARCAS.map(({ marca, encabezado }) => ({
  encabezado,
  centrada: true,
  celda: (m) => <Marca on={m[marca]} testid={`motivo-marca-${marca}`} />,
}));

function CamposMarcas({ entrada, cambiar, errores }: CamposExtraProps<EntradaMotivo>) {
  return (
    <>
      <div className="hint" style={{ marginTop: 2 }}>¿En qué acciones aplica este motivo?</div>
      {MARCAS.map(({ marca, etiqueta }, i) => (
        <div className="trow" key={marca} style={i === MARCAS.length - 1 ? { borderBottom: 'none' } : undefined}>
          <span className="trow-l">{etiqueta}</span>
          <span data-testid={`motivo-switch-${marca}`}>
            <Switch on={entrada[marca]} onToggle={() => cambiar({ [marca]: !entrada[marca] })} />
          </span>
        </div>
      ))}
      {errores.cancelacion !== undefined && (
        <span className="hint req" data-testid="motivo-marcas-error">{errores.cancelacion}</span>
      )}
    </>
  );
}

export default function MotivosPage() {
  return (
    <CatalogoSimple<MotivoPoliza, EntradaMotivo>
      recurso="motivos"
      prefijo="motivo"
      titulo="Motivos de estado de póliza"
      subtitulo="Razones de cancelación, no renovación y creación de anexos"
      textoCrear="Crear motivo"
      tituloCrear="Crear motivo de estado"
      tituloEditar="Editar motivo de estado"
      buscarPlaceholder="Buscar motivo…"
      nombrePlaceholder="Ej. Cambio de asesor, Prórroga…"
      plural="motivos"
      entradaVacia={{ nombre: '', cancelacion: false, no_renovacion: false, anexo: false }}
      aEntrada={({ nombre, cancelacion, no_renovacion, anexo }) => ({ nombre, cancelacion, no_renovacion, anexo })}
      columnasExtra={COLUMNAS}
      CamposExtra={CamposMarcas}
    />
  );
}
