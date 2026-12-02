/**
 * HU-027 — pestaña "Anexos" del detalle de la póliza.
 * HU-054 — la prima del anexo es adicional (o una devolución) y lleva fecha de expedición e inicio.
 */

import { useState } from 'react';
import {
  fechaIso,
  hoyIso,
  erroresDe,
  listarAnexos,
  montoDeEntrada,
  motivosDeAnexo,
  pesosConSigno,
  previsualizarAnexo,
  SIN_ERRORES,
  registrarAnexo,
  type Anexo,
  type Disponibilidad,
  type EntradaAnexo,
  type ErroresFormulario,
  type TipoMovimiento,
  type ValoresAnexo,
} from '../../../api/expediente';
import { useConsulta } from '../../../api/useConsulta';
import Modal from '../../../components/ui/Modal';
import { pesos } from '../../../data/helpers';
import { AvisoError, EncabezadoPestana, ErrorCampo, PieModal } from './comun';

type Props = {
  polizaId: number;
  /** HU-020: sólo quien puede editar la póliza registra anexos. */
  puedeEditar: boolean;
  /** HU-027 CA-4: el backend dice si la póliza admite anexos y por qué no. */
  disponibilidad: Disponibilidad;
  /** HU-054: % de IVA congelado en la póliza, para la vista previa del anexo. */
  pctIva?: string;
  /** Tras registrar: recargar el detalle (contador y valores). */
  alCambiar: () => void;
  /** HU-050 CA-9: abrir el diálogo al entrar (desde «Registrar anexo» de la pestaña Riesgos). */
  abrirAlEntrar?: boolean;
};

const TIPOS: { valor: TipoMovimiento; texto: string }[] = [
  { valor: 'cobro', texto: 'Cobro adicional' },
  { valor: 'devolucion', texto: 'Devolución' },
];

const entradaVacia = (): EntradaAnexo => ({
  motivo_id: null,
  fecha_expedicion: hoyIso(),
  fecha_inicio: hoyIso(),
  descripcion: '',
  tipo_movimiento: 'cobro',
  prima_neta: null,
  valor_asegurado: null,
});

export default function AnexosTab({ polizaId, puedeEditar, disponibilidad, pctIva = '0', alCambiar, abrirAlEntrar = false }: Props) {
  const anexos = useConsulta((signal) => listarAnexos(polizaId, signal), [polizaId]);
  const [abierto, setAbierto] = useState(abrirAlEntrar && puedeEditar && disponibilidad.disponible);

  return (
    <div className="card" data-testid="anexos">
      <EncabezadoPestana titulo="Anexos de la póliza">
        {puedeEditar && (
          <button
            className="btn btn-pri btn-sm"
            type="button"
            data-testid="btn-crear-anexo"
            disabled={!disponibilidad.disponible}
            title={disponibilidad.disponible ? undefined : disponibilidad.motivo}
            aria-describedby={disponibilidad.disponible ? undefined : 'anexos-no-disponible'}
            onClick={() => setAbierto(true)}
          >
            Registrar anexo
          </button>
        )}
      </EncabezadoPestana>
      {puedeEditar && !disponibilidad.disponible && (
        <p className="hint" id="anexos-no-disponible" data-testid="anexos-no-disponible" style={{ margin: '10px 18px 0' }}>
          No se pueden registrar anexos: {disponibilidad.motivo}
        </p>
      )}
      {anexos.error !== null ? (
        <div className="empty">{anexos.error.message}</div>
      ) : anexos.datos === null ? (
        <div className="empty">Cargando anexos…</div>
      ) : anexos.datos.length === 0 ? (
        <div className="empty" data-testid="anexos-vacio">Esta póliza no tiene anexos</div>
      ) : (
        <TablaAnexos anexos={anexos.datos} />
      )}
      {abierto && (
        <ModalAnexo
          polizaId={polizaId}
          pctIva={pctIva}
          onCerrar={() => setAbierto(false)}
          onRegistrado={() => {
            setAbierto(false);
            anexos.recargar();
            alCambiar();
          }}
        />
      )}
    </div>
  );
}

function TablaAnexos({ anexos }: { anexos: Anexo[] }) {
  return (
    <div className="tblwrap">
      <table className="tbl">
        <thead>
          <tr>
            <th>N.º</th>
            <th>Expedición</th>
            <th>Inicio</th>
            <th>Motivo</th>
            <th>Descripción</th>
            <th>Prima del anexo</th>
            <th>Valores de la póliza</th>
            <th>Registró</th>
          </tr>
        </thead>
        <tbody>
          {anexos.map((a) => (
            <tr key={a.id} className="prow" data-testid="anexo-fila">
              <td className="mono" data-testid="anexo-numero">{a.numero}</td>
              <td data-testid="anexo-expedicion">{a.fecha_expedicion ? fechaIso(a.fecha_expedicion) : '—'}</td>
              <td data-testid="anexo-inicio">{fechaIso(a.fecha_inicio)}</td>
              <td data-testid="anexo-motivo">{a.motivo}</td>
              <td>{a.descripcion}</td>
              <td data-testid="anexo-prima-fila" style={{ whiteSpace: 'nowrap' }}>
                {a.prima_neta !== null && a.tipo_movimiento !== null ? (
                  <>
                    <div className="hint">{a.tipo_movimiento === 'devolucion' ? 'Devolución' : 'Cobro adicional'}</div>
                    <b className="money">{pesosConSigno(a.prima_neta)}</b>
                    <div className="hint">
                      Con IVA: <span className="money">{pesosConSigno(a.prima_total)}</span>
                    </div>
                  </>
                ) : (
                  <span className="hint">Sin prima</span>
                )}
              </td>
              <td data-testid="anexo-valores">
                {a.anterior !== null && a.nueva !== null ? (
                  <CambioDeValores anterior={a.anterior} nueva={a.nueva} />
                ) : (
                  <span className="hint">Sin cambio de valores</span>
                )}
              </td>
              <td>{a.creado_por ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CambioDeValores({ anterior, nueva }: { anterior: ValoresAnexo; nueva: ValoresAnexo }) {
  const filas: [string, string, string][] = [
    ['Prima anual', anterior.prima_total, nueva.prima_total],
    ['Valor asegurado', anterior.valor_asegurado, nueva.valor_asegurado],
  ];
  return (
    <>
      {filas
        .filter(([, antes, despues]) => Number(antes) !== Number(despues))
        .map(([etiqueta, antes, despues]) => (
          <div key={etiqueta} style={{ whiteSpace: 'nowrap' }}>
            <span className="hint">{etiqueta}: </span>
            <span className="money">{pesos(antes)}</span> → <b className="money">{pesos(despues)}</b>
          </div>
        ))}
    </>
  );
}

function CampoFecha({
  id,
  etiqueta,
  valor,
  error,
  onCambiar,
}: {
  id: string;
  etiqueta: string;
  valor: string;
  error: string | undefined;
  onCambiar: (valor: string) => void;
}) {
  return (
    <div className="field">
      <label className="lbl" htmlFor={id}>
        {etiqueta} <span className="req">*</span>
      </label>
      <input
        id={id}
        className="inp"
        type="date"
        min="1900-01-01"
        max="2100-12-31"
        value={valor}
        onChange={(ev) => onCambiar(ev.target.value)}
        aria-invalid={error !== undefined}
        aria-describedby={error !== undefined ? `${id}-error` : undefined}
        data-testid={id}
      />
      <ErrorCampo id={id} mensaje={error} />
    </div>
  );
}

function ModalAnexo({
  polizaId,
  pctIva,
  onCerrar,
  onRegistrado,
}: {
  polizaId: number;
  pctIva: string;
  onCerrar: () => void;
  onRegistrado: () => void;
}) {
  const motivos = useConsulta((signal) => motivosDeAnexo(signal), []);
  const [entrada, setEntrada] = useState<EntradaAnexo>(entradaVacia);
  const [prima, setPrima] = useState('');
  const [valor, setValor] = useState('');
  const [errores, setErrores] = useState<ErroresFormulario>(SIN_ERRORES);
  const [guardando, setGuardando] = useState(false);

  const cambiar = (parcial: Partial<EntradaAnexo>) => setEntrada((e) => ({ ...e, ...parcial }));
  const devolucion = entrada.tipo_movimiento === 'devolucion';
  const vista = previsualizarAnexo(montoDeEntrada(prima), pctIva);
  const signo = devolucion ? -1 : 1;

  async function guardar() {
    setGuardando(true);
    setErrores(SIN_ERRORES);
    try {
      await registrarAnexo(polizaId, {
        ...entrada,
        prima_neta: montoDeEntrada(prima),
        valor_asegurado: montoDeEntrada(valor),
      });
      onRegistrado();
    } catch (fallo) {
      setErrores(erroresDe(fallo));
    } finally {
      setGuardando(false);
    }
  }

  const e = errores.campos;
  return (
    <Modal title="Registrar anexo" onClose={onCerrar}>
      {errores.general !== null && <AvisoError mensaje={errores.general} testid="anexo-error" />}
      <div className="fgrid">
        <div className="field">
          <label className="lbl" htmlFor="anexo-motivo">
            Motivo <span className="req">*</span>
          </label>
          <select
            id="anexo-motivo"
            className="sel"
            value={entrada.motivo_id ?? ''}
            onChange={(ev) => cambiar({ motivo_id: ev.target.value === '' ? null : Number(ev.target.value) })}
            aria-invalid={e.motivo_id !== undefined}
            aria-describedby={e.motivo_id !== undefined ? 'anexo-motivo-error' : undefined}
            data-testid="anexo-motivo"
          >
            <option value="">Selecciona un motivo</option>
            {(motivos.datos ?? []).map((m) => (
              <option key={m.id} value={m.id}>{m.nombre}</option>
            ))}
          </select>
          <ErrorCampo id="anexo-motivo" mensaje={e.motivo_id} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="anexo-tipo">
            Tipo de movimiento <span className="req">*</span>
          </label>
          <select
            id="anexo-tipo"
            className="sel"
            value={entrada.tipo_movimiento}
            onChange={(ev) => cambiar({ tipo_movimiento: ev.target.value as TipoMovimiento })}
            aria-invalid={e.tipo_movimiento !== undefined}
            aria-describedby={e.tipo_movimiento !== undefined ? 'anexo-tipo-error' : undefined}
            data-testid="anexo-tipo"
          >
            {TIPOS.map((t) => (
              <option key={t.valor} value={t.valor}>{t.texto}</option>
            ))}
          </select>
          <ErrorCampo id="anexo-tipo" mensaje={e.tipo_movimiento} />
        </div>
        <CampoFecha
          id="anexo-fecha-expedicion"
          etiqueta="Fecha de expedición"
          valor={entrada.fecha_expedicion}
          error={e.fecha_expedicion}
          onCambiar={(v) => cambiar({ fecha_expedicion: v })}
        />
        <CampoFecha
          id="anexo-fecha-inicio"
          etiqueta="Fecha de inicio"
          valor={entrada.fecha_inicio}
          error={e.fecha_inicio}
          onCambiar={(v) => cambiar({ fecha_inicio: v })}
        />
        <div className="field full">
          <label className="lbl" htmlFor="anexo-descripcion">
            Descripción <span className="req">*</span>
          </label>
          <textarea
            id="anexo-descripcion"
            className="inp"
            rows={3}
            maxLength={500}
            value={entrada.descripcion}
            onChange={(ev) => cambiar({ descripcion: ev.target.value })}
            aria-invalid={e.descripcion !== undefined}
            aria-describedby={e.descripcion !== undefined ? 'anexo-descripcion-error' : undefined}
            data-testid="anexo-descripcion"
          />
          <ErrorCampo id="anexo-descripcion" mensaje={e.descripcion} />
        </div>
        <div className="field">
          <label className="lbl" htmlFor="anexo-prima">
            {devolucion ? 'Prima neta que se devuelve' : 'Prima neta del anexo'}
            {devolucion && <span className="req"> *</span>}
          </label>
          <input
            id="anexo-prima"
            className="inp money"
            inputMode="decimal"
            placeholder={devolucion ? '' : 'Sin prima'}
            value={prima}
            onChange={(ev) => setPrima(ev.target.value)}
            aria-invalid={e.prima_neta !== undefined}
            aria-describedby={e.prima_neta !== undefined ? 'anexo-prima-error' : 'anexo-prima-ayuda'}
            data-testid="anexo-prima"
          />
          <ErrorCampo id="anexo-prima" mensaje={e.prima_neta} />
          {vista !== null && (
            <span className="hint" data-testid="anexo-vista-previa">
              IVA {pesosConSigno(signo * vista.iva)} · Total {pesosConSigno(signo * vista.total)}
            </span>
          )}
        </div>
        <div className="field">
          <label className="lbl" htmlFor="anexo-valor-asegurado">Nuevo valor asegurado</label>
          <input
            id="anexo-valor-asegurado"
            className="inp money"
            inputMode="decimal"
            placeholder="Sin cambio"
            value={valor}
            onChange={(ev) => setValor(ev.target.value)}
            aria-invalid={e.valor_asegurado !== undefined}
            aria-describedby={e.valor_asegurado !== undefined ? 'anexo-valor-asegurado-error' : undefined}
            data-testid="anexo-valor-asegurado"
          />
          <ErrorCampo id="anexo-valor-asegurado" mensaje={e.valor_asegurado} />
        </div>
      </div>
      <p className="hint" id="anexo-prima-ayuda" style={{ marginTop: 10 }}>
        La prima neta del anexo es un valor adicional a la póliza: se liquida con su mismo IVA y
        comisión (sin gastos de expedición), se suma a la prima de la póliza —o se resta, si es una
        devolución— y cuenta en la producción del mes de su fecha de expedición. El nuevo valor
        asegurado reemplaza al actual. Los valores anteriores quedan en el historial.
      </p>
      <PieModal
        onCancelar={onCerrar}
        onGuardar={guardar}
        guardando={guardando}
        texto="Registrar anexo"
        testId="btn-guardar-anexo"
      />
    </Modal>
  );
}
