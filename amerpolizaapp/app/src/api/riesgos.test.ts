/** HU-050 — reglas de los riesgos de la colectiva en el frontend (el backend valida igual). */

import { describe, expect, it } from 'vitest';
import { cuerpoDeEmision, formularioDeBorrador, formularioDeRenovacion, formularioVacio, pasoDeCampo, validarPaso, type PropuestaRenovacion } from './emision';
import { normalizarPlaca, riesgosDeBorrador, sumaPrimas, validarRiesgos, type RiesgoFormulario } from './riesgos';

const riesgo = (extra: Partial<RiesgoFormulario> = {}): RiesgoFormulario => ({
  fecha_ingreso: '2026-12-01',
  placa: 'TST101',
  nombre_asegurado: 'Empleado Ficticio Uno',
  numero_identificacion: '1000000001',
  prima_neta: '500000',
  ...extra,
});

describe('HU-050 · riesgos', () => {
  it('RN-2 · normaliza la placa como el backend', () => {
    expect(normalizarPlaca(' abc-12 3 ')).toBe('ABC123');
    expect(normalizarPlaca('ñandú')).toBe('NANDU');
  });

  it('CA-3 · valida cada campo con la ruta del API', () => {
    const errores = validarRiesgos(
      [
        riesgo(),
        riesgo({ placa: 'tst-101', prima_neta: '0', nombre_asegurado: ' ', numero_identificacion: '10#2' }),
        riesgo({ placa: 'AB', fecha_ingreso: '2028-01-01' }),
      ],
      { conPlaca: true, inicio: '2026-12-01', fin: '2027-12-01' },
    );
    expect(errores).toEqual({
      'riesgos[1].placa': 'La placa TST101 ya está en otro riesgo de la póliza',
      'riesgos[1].prima_neta': 'La prima debe ser mayor que cero',
      'riesgos[1].nombre_asegurado': 'Este campo es obligatorio',
      'riesgos[1].numero_identificacion': 'Usa sólo letras, números, puntos o guiones',
      'riesgos[2].placa': 'La placa debe tener de 5 a 8 letras o números (p. ej. ABC123)',
      'riesgos[2].fecha_ingreso': 'La fecha de ingreso debe estar dentro de la vigencia',
    });
  });

  it('CA-2 · vehículos exigen al menos un riesgo; vida no pide placa ni riesgos', () => {
    expect(validarRiesgos([], { conPlaca: true })).toEqual({
      riesgos: 'Agrega al menos un riesgo (vehículo) a la póliza colectiva',
    });
    expect(validarRiesgos([], { conPlaca: false })).toEqual({});
    expect(validarRiesgos([riesgo({ placa: '' })], { conPlaca: false })).toEqual({});
  });

  it('CA-4 · suma de primas', () => {
    expect(sumaPrimas([riesgo(), riesgo({ prima_neta: '700000' }), riesgo({ prima_neta: '' })])).toBe(1200000);
  });

  it('validarPaso: la colectiva de vehículos no pide asegurados y el paso 2 valida los riesgos', () => {
    const f = { ...formularioVacio(), tipo: 'Colectiva' as const, numero: 'C-1', cliente_id: 1, aseguradora_id: 1, ramo_id: 1, tipo_colectivo: 'Empresarial' };
    expect(validarPaso(1, f, { conPlaca: true })).toEqual({});
    expect(validarPaso(1, f, { conPlaca: false })).toEqual({ numero_asegurados: 'Este campo es obligatorio' });
    const conFechas = { ...f, fecha_inicio: '2026-12-01', fecha_fin: '2027-12-01' };
    expect(validarPaso(2, conFechas, { conPlaca: true })).toEqual({ riesgos: 'Agrega al menos un riesgo (vehículo) a la póliza colectiva' });
    expect(validarPaso(2, { ...conFechas, riesgos: [riesgo()] }, { conPlaca: true })).toEqual({});
    expect(pasoDeCampo('riesgos[3].placa')).toBe(2);
    expect(pasoDeCampo('riesgos')).toBe(2);
    expect(pasoDeCampo('prima_neta')).toBe(3);
  });

  it('cuerpoDeEmision envía los riesgos sólo en la colectiva', () => {
    const f = { ...formularioVacio(), tipo: 'Colectiva' as const, riesgos: [riesgo({ placa: ' tst101 ' })] };
    expect(cuerpoDeEmision(f).riesgos).toEqual([
      { fecha_ingreso: '2026-12-01', placa: 'tst101', nombre_asegurado: 'Empleado Ficticio Uno', numero_identificacion: '1000000001', prima_neta: '500000' },
    ]);
    expect(cuerpoDeEmision({ ...f, tipo: 'Individual' }).riesgos).toEqual([]);
  });

  it('CA-5 · el borrador recupera los riesgos y descarta lo que no es texto', () => {
    const f = formularioDeBorrador({ tipo: 'Colectiva', riesgos: [riesgo(), 7, { placa: 9, nombre_asegurado: 'X' }] as never });
    expect(f.riesgos).toEqual([riesgo(), { fecha_ingreso: '', placa: '', nombre_asegurado: 'X', numero_identificacion: '', prima_neta: '' }]);
    expect(riesgosDeBorrador('nada')).toEqual([]);
    expect(formularioDeBorrador({}).riesgos).toEqual([]);
  });

  it('CA-12 · la renovación precarga los riesgos con la prima en pesos enteros', () => {
    const propuesta = {
      poliza_id: 1,
      numero: 'COL-1',
      disponible: true,
      motivo: '',
      datos: {
        tipo: 'Colectiva',
        cliente_id: 1,
        cliente_nombre: 'Empresa Ficticia SAS',
        aseguradora_id: 1,
        ramo_id: 1,
        riesgo: '',
        tipo_colectivo: 'Empresarial',
        numero_asegurados: 1,
        criterio_agrupacion: '',
        polizas_a_agrupar: null,
        fecha_inicio: '2027-12-02',
        fecha_fin: '2028-12-02',
        renovable: true,
        prima_neta: '500000.00',
        valor_asegurado: '0.00',
        vendedor_id: 1,
        periodicidad: 'Unica',
        riesgos: [{ ...riesgo(), fecha_ingreso: '2027-12-02', prima_neta: '500000.00' }],
      },
    } satisfies PropuestaRenovacion;
    expect(formularioDeRenovacion(propuesta).riesgos).toEqual([{ ...riesgo(), fecha_ingreso: '2027-12-02' }]);
  });
});
