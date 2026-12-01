import { describe, expect, it } from 'vitest';
import { ubicarPanel } from './ubicarPanel';

const ventana = { ancho: 1360, alto: 600 };
const panel = { ancho: 300, alto: 400 };

describe('ubicarPanel', () => {
  it('con espacio a la derecha se alinea al borde izquierdo del botón (no se mete bajo el menú)', () => {
    const p = ubicarPanel({ left: 256, right: 440, top: 152, bottom: 188 }, panel, ventana);
    expect(p.left).toBe(256);
    expect(p.top).toBe(194);
  });

  it('sin espacio a la derecha se alinea al borde derecho del botón', () => {
    const p = ubicarPanel({ left: 1200, right: 1330, top: 152, bottom: 188 }, panel, ventana);
    expect(p.left).toBe(1030);
  });

  it('nunca se sale de la ventana por la izquierda', () => {
    const p = ubicarPanel({ left: 0, right: 100, top: 10, bottom: 40 }, panel, { ancho: 320, alto: 600 });
    expect(p.left).toBe(12);
  });

  it('si no cabe abajo y arriba hay más espacio, abre hacia arriba', () => {
    const p = ubicarPanel({ left: 256, right: 440, top: 520, bottom: 556 }, panel, ventana);
    expect(p.top + 400).toBe(514);
  });

  it('limita la altura al espacio disponible abajo', () => {
    const p = ubicarPanel({ left: 256, right: 440, top: 152, bottom: 188 }, panel, ventana);
    expect(p.maxHeight).toBe(600 - 12 - 194);
  });
});
