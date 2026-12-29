/** HU-033 D1 — la periodicidad del pago en el asistente de emisión y en la renovación. */

import { describe, expect, it } from 'vitest';
import {
  cuerpoDeEmision,
  formularioDeBorrador,
  formularioDeRenovacion,
  formularioVacio,
  PASO_DE_CAMPO,
  validarPaso,
  type PropuestaRenovacion,
} from './emision';

describe('HU-033 · periodicidad en la emisión', () => {
  it('por omisión es Única (contado) y viaja en el cuerpo', () => {
    const f = formularioVacio();
    expect(f.periodicidad).toBe('Unica');
    expect(cuerpoDeEmision({ ...f, periodicidad: 'Mensual' }).periodicidad).toBe('Mensual');
  });

  it('un error de periodicidad lleva al paso de la prima', () => {
    expect(PASO_DE_CAMPO.periodicidad).toBe(3);
  });

  it('la renovación precarga la periodicidad de la póliza de origen', () => {
    const propuesta: PropuestaRenovacion = {
      poliza_id: 7,
      numero: 'AUT-2026',
      disponible: true,
      motivo: '',
      datos: {
        tipo: 'Individual',
        cliente_id: 4,
        cliente_nombre: 'Andina Construcciones SAS',
        aseguradora_id: 1,
        ramo_id: 10,
        riesgo: 'Placa ABC-123',
        tipo_colectivo: '',
        numero_asegurados: null,
        criterio_agrupacion: '',
        polizas_a_agrupar: null,
        fecha_inicio: '2027-01-01',
        fecha_fin: '2028-01-01',
        renovable: true,
        prima_neta: '1000000.00',
        valor_asegurado: '0',
        vendedor_id: 3,
        periodicidad: 'Semestral',
      },
    };
    expect(formularioDeRenovacion(propuesta).periodicidad).toBe('Semestral');
    // HU-059: sin plan en la propuesta, la forma sale de la periodicidad.
    expect(formularioDeRenovacion(propuesta).forma_pago).toBe('Financiado');
    const conPlan = { ...propuesta, datos: { ...propuesta.datos, forma_pago: 'Acuerdo' as const, numero_cuotas: 4, dia_pago: 16 } };
    expect(formularioDeRenovacion(conPlan)).toMatchObject({ forma_pago: 'Acuerdo', numero_cuotas: '4', dia_pago: '16' });
  });
});

describe('HU-059 · plan de pago en la emisión', () => {
  it('por omisión es Contado y no viajan número de cuotas ni día', () => {
    const f = formularioVacio();
    expect(f.forma_pago).toBe('Contado');
    expect(cuerpoDeEmision({ ...f, numero_cuotas: '10', dia_pago: '16' })).toMatchObject({
      forma_pago: 'Contado',
      numero_cuotas: null,
      dia_pago: null,
    });
  });

  it('financiado lleva el número de cuotas y el día de pago (vacíos = null)', () => {
    const f = { ...formularioVacio(), forma_pago: 'Financiado' as const, periodicidad: 'Mensual' as const };
    expect(cuerpoDeEmision({ ...f, numero_cuotas: '10', dia_pago: '16' })).toMatchObject({
      forma_pago: 'Financiado',
      periodicidad: 'Mensual',
      numero_cuotas: 10,
      dia_pago: 16,
    });
    expect(cuerpoDeEmision(f)).toMatchObject({ numero_cuotas: null, dia_pago: null });
  });

  it('el día de pago va de 1 a 31 y su error lleva al paso de la prima', () => {
    const f = { ...formularioVacio(), prima_neta: '1000', forma_pago: 'Financiado' as const, periodicidad: 'Mensual' as const };
    expect(validarPaso(3, { ...f, dia_pago: '32' }).dia_pago).toBe('El día de pago va de 1 a 31');
    expect(validarPaso(3, { ...f, dia_pago: '0' }).dia_pago).toBe('El día de pago va de 1 a 31');
    expect(validarPaso(3, { ...f, dia_pago: '31' }).dia_pago).toBeUndefined();
    expect(validarPaso(3, { ...f, dia_pago: '' }).dia_pago).toBeUndefined();
    expect(PASO_DE_CAMPO.dia_pago).toBe(3);
    expect(PASO_DE_CAMPO.forma_pago).toBe(3);
    expect(PASO_DE_CAMPO.numero_cuotas).toBe(3);
  });

  it('un borrador anterior sin forma la deduce de la periodicidad', () => {
    expect(formularioDeBorrador({ periodicidad: 'Mensual' }).forma_pago).toBe('Financiado');
    expect(formularioDeBorrador({ periodicidad: 'Unica' }).forma_pago).toBe('Contado');
    expect(formularioDeBorrador({ periodicidad: 'Mensual', forma_pago: 'Acuerdo' }).forma_pago).toBe('Acuerdo');
  });
});
