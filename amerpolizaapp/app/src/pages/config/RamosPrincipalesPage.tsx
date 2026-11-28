/**
 * HU-005 D13 — Ramos principales (líneas de negocio de los ramos).
 *
 * Mismo patrón que los catálogos simples de HU-006 (`CatalogoSimple`): nombre único, activo, y
 * su marca propia "Admite beneficiario oneroso", que decide si las pólizas de sus ramos piden
 * beneficiario oneroso (HU-013 CA-4). Una línea con ramos no se elimina: se inactiva, y entonces
 * el formulario de ramo deja de ofrecerla.
 */

import type { EntradaRamoPrincipal, RamoPrincipal } from '../../api/parametros';
import Switch from '../../components/ui/Switch';
import { agFlag } from '../../data/helpers';
import CatalogoSimple, { type CamposExtraProps, type ColumnaExtra } from './CatalogoSimple';

const COLUMNAS: ColumnaExtra<RamoPrincipal>[] = [
  {
    encabezado: 'Beneficiario oneroso',
    centrada: true,
    celda: (r) => (
      <span
        className={agFlag(r.admite_beneficiario_oneroso)}
        data-testid="ramo-principal-oneroso"
        data-activa={r.admite_beneficiario_oneroso}
        aria-label={r.admite_beneficiario_oneroso ? 'Sí' : 'No'}
      >
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
          <path d="M20 6L9 17l-5-5" />
        </svg>
      </span>
    ),
  },
  {
    encabezado: 'Ramos',
    centrada: true,
    celda: (r) => <span data-testid="ramo-principal-ramos">{r.ramos}</span>,
  },
];

function CampoOneroso({ entrada, cambiar }: CamposExtraProps<EntradaRamoPrincipal>) {
  return (
    <>
      <div className="trow">
        <span className="trow-l">Admite beneficiario oneroso</span>
        <span data-testid="ramo-principal-switch-oneroso">
          <Switch
            on={entrada.admite_beneficiario_oneroso}
            onToggle={() => cambiar({ admite_beneficiario_oneroso: !entrada.admite_beneficiario_oneroso })}
          />
        </span>
      </div>
      <div className="hint" style={{ marginTop: -4, marginBottom: 6 }}>
        Las pólizas de sus ramos piden el beneficiario oneroso (acreedor o entidad que financia).
      </div>
    </>
  );
}

/** Al inactivar una línea con ramos: siguen funcionando, pero no se ofrece en ramos nuevos. */
function avisoInactivar(r: RamoPrincipal): string | null {
  if (r.ramos === 0) return null;
  const ramos = r.ramos === 1 ? '1 ramo la usa' : `${r.ramos} ramos la usan`;
  return `${ramos}: seguirán funcionando, pero no podrás elegir esta línea en ramos nuevos.`;
}

export default function RamosPrincipalesPage() {
  return (
    <CatalogoSimple<RamoPrincipal, EntradaRamoPrincipal>
      recurso="ramos-principales"
      prefijo="ramo-principal"
      titulo="Ramos principales"
      subtitulo="Líneas de negocio en las que se agrupan los ramos"
      textoCrear="Crear ramo principal"
      tituloCrear="Crear ramo principal"
      tituloEditar="Editar ramo principal"
      buscarPlaceholder="Buscar ramo principal…"
      nombrePlaceholder="Ej. Hogar, Arrendamiento, Vida Grupo…"
      plural="ramos principales"
      entradaVacia={{ nombre: '', admite_beneficiario_oneroso: false }}
      aEntrada={({ nombre, admite_beneficiario_oneroso }) => ({ nombre, admite_beneficiario_oneroso })}
      columnasExtra={COLUMNAS}
      CamposExtra={CampoOneroso}
      avisoInactivar={avisoInactivar}
    />
  );
}
