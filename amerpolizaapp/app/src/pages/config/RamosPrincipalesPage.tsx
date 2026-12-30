/**
 * HU-005 D13 — Ramos principales (líneas de negocio de los ramos).
 *
 * Mismo patrón que los catálogos simples de HU-006 (`CatalogoSimple`): nombre único, activo, y
 * su marca propia "Admite beneficiario oneroso", que decide si las pólizas de sus ramos piden
 * beneficiario oneroso (HU-013 CA-4). Una línea con ramos no se elimina: se inactiva, y entonces
 * el formulario de ramo deja de ofrecerla.
 *
 * HU-032: cada línea elige sus documentos obligatorios (póliza, tarjeta de propiedad, cédula), que
 * el asistente de emisión pide antes de guardar una póliza de sus ramos.
 *
 * HU-060 CA-7: «Aviso de cobro por correo» enciende el correo automático de cuota por vencer en la
 * línea (AMER lo quiere en Cumplimiento y Responsabilidad Civil).
 */

import { alternarDocumento, DOCUMENTOS_EXIGIBLES } from '../../api/documentos';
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
    encabezado: 'Aviso de cobro por correo',
    centrada: true,
    celda: (r) => (
      <span
        className={agFlag(r.aviso_cobro_por_correo)}
        data-testid="ramo-principal-aviso-cobro"
        data-activa={r.aviso_cobro_por_correo}
        aria-label={r.aviso_cobro_por_correo ? 'Sí' : 'No'}
      >
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
          <path d="M20 6L9 17l-5-5" />
        </svg>
      </span>
    ),
  },
  {
    encabezado: 'Documentos obligatorios',
    celda: (r) => (
      <span data-testid="ramo-principal-documentos" style={{ display: 'inline-flex', flexWrap: 'wrap', gap: 4 }}>
        {r.documentos_obligatorios.length === 0
          ? '—'
          : DOCUMENTOS_EXIGIBLES.filter((d) => r.documentos_obligatorios.includes(d.valor)).map((d) => (
              <span key={d.valor} className="ftag">{d.etiqueta}</span>
            ))}
      </span>
    ),
  },
  {
    encabezado: 'Ramos',
    centrada: true,
    celda: (r) => <span data-testid="ramo-principal-ramos">{r.ramos}</span>,
  },
];

function CampoOneroso({ entrada, cambiar, errores }: CamposExtraProps<EntradaRamoPrincipal>) {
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
      <div className="trow">
        <span className="trow-l">Aviso de cobro por correo</span>
        <span data-testid="ramo-principal-switch-aviso-cobro">
          <Switch
            on={entrada.aviso_cobro_por_correo}
            label="Enviar por correo el aviso de cuota por vencer"
            onToggle={() => cambiar({ aviso_cobro_por_correo: !entrada.aviso_cobro_por_correo })}
          />
        </span>
      </div>
      <div className="hint" style={{ marginTop: -4, marginBottom: 6 }}>
        El cliente recibe por correo el aviso de la cuota por vencer, con el valor y el link de pago.
      </div>
      <div className="lbl" style={{ marginTop: 10 }} id="ramo-principal-documentos-titulo">
        Documentos obligatorios al emitir
      </div>
      {DOCUMENTOS_EXIGIBLES.map((d) => (
        <div className="trow" key={d.valor}>
          <span className="trow-l">{d.etiqueta}</span>
          <span data-testid={`ramo-principal-documento-${d.valor}`}>
            <Switch
              on={entrada.documentos_obligatorios.includes(d.valor)}
              label={`Exigir ${d.etiqueta.toLowerCase()}`}
              onToggle={() =>
                cambiar({ documentos_obligatorios: alternarDocumento(entrada.documentos_obligatorios, d.valor) })
              }
            />
          </span>
        </div>
      ))}
      <div className="hint" style={{ marginTop: 6, marginBottom: 6 }}>
        La póliza no se guarda sin ellos. La cédula también vale si ya está en la ficha del cliente.
      </div>
      {errores.documentos_obligatorios !== undefined && (
        <span className="hint req" role="alert" data-testid="ramo-principal-documentos-error">
          {errores.documentos_obligatorios}
        </span>
      )}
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
      entradaVacia={{
        nombre: '',
        admite_beneficiario_oneroso: false,
        documentos_obligatorios: [],
        aviso_cobro_por_correo: false,
      }}
      aEntrada={({ nombre, admite_beneficiario_oneroso, documentos_obligatorios, aviso_cobro_por_correo }) => ({
        nombre,
        admite_beneficiario_oneroso,
        documentos_obligatorios: documentos_obligatorios ?? [],
        aviso_cobro_por_correo: aviso_cobro_por_correo ?? false,
      })}
      columnasExtra={COLUMNAS}
      CamposExtra={CampoOneroso}
      avisoInactivar={avisoInactivar}
    />
  );
}
