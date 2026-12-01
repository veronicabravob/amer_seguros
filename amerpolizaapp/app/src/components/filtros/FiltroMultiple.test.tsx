/** HU-047 — el filtro de selección múltiple común. */

import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import Chips from '../ui/Chips';
import FiltroMultiple from './FiltroMultiple';
import LimpiarFiltros from './LimpiarFiltros';
import { alternarChip, todos, type Opcion, type Seleccion } from './seleccion';

const RAMOS: Opcion[] = [
  { valor: 1, etiqueta: 'Autos', conteo: 4 },
  { valor: 2, etiqueta: 'Vida Grupo', conteo: 2 },
  { valor: 3, etiqueta: 'Hogar' },
  { valor: 4, etiqueta: 'Árboles frutales' },
];

function Prueba({ inicial = todos<number>(), onChange = vi.fn() }: { inicial?: Seleccion; onChange?: (s: Seleccion) => void }) {
  const [valor, setValor] = useState<Seleccion>(inicial);
  return (
    <>
      <FiltroMultiple
        etiqueta="Ramo"
        todos="Todos los ramos"
        plural="ramos"
        opciones={RAMOS}
        valor={valor}
        onChange={(s) => {
          onChange(s);
          setValor(s);
        }}
        testId="filtro-ramo"
      />
      <button type="button">Fuera</button>
    </>
  );
}

const opcion = (nombre: string) => screen.getByRole('option', { name: new RegExp(nombre) });

describe('FiltroMultiple', () => {
  it('muestra el resumen y abre un panel con búsqueda y lista accesible', async () => {
    render(<Prueba />);
    const boton = screen.getByTestId('filtro-ramo');
    expect(boton).toHaveTextContent('Todos los ramos');
    expect(boton).toHaveAttribute('aria-expanded', 'false');

    await userEvent.click(boton);

    expect(boton).toHaveAttribute('aria-expanded', 'true');
    const lista = screen.getByRole('listbox', { name: 'Ramo' });
    expect(lista).toHaveAttribute('aria-multiselectable', 'true');
    expect(within(lista).getAllByRole('option')).toHaveLength(4);
    expect(screen.getByTestId('filtro-ramo-buscar')).toHaveFocus();
    expect(opcion('Autos')).toHaveTextContent('4');
  });

  it('marca varios y los aplica en una sola vez al cerrar', async () => {
    const onChange = vi.fn();
    render(<Prueba onChange={onChange} />);
    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(opcion('Autos'));
    await userEvent.click(opcion('Hogar'));
    expect(opcion('Autos')).toHaveAttribute('aria-selected', 'true');
    expect(onChange).not.toHaveBeenCalled();

    await userEvent.click(screen.getByTestId('filtro-ramo-aplicar'));

    expect(onChange).toHaveBeenCalledTimes(1);
    expect(onChange).toHaveBeenCalledWith({ valores: [1, 3], excluir: false });
    expect(screen.getByTestId('filtro-ramo')).toHaveTextContent('2 ramos');
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument();
  });

  it('busca sin tildes ni mayúsculas y «Seleccionar todo» marca sólo lo filtrado', async () => {
    const onChange = vi.fn();
    render(<Prueba onChange={onChange} />);
    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.type(screen.getByTestId('filtro-ramo-buscar'), 'ARBOL');
    expect(screen.getAllByRole('option')).toHaveLength(1);

    await userEvent.click(screen.getByTestId('filtro-ramo-todo'));
    await userEvent.clear(screen.getByTestId('filtro-ramo-buscar'));
    await userEvent.type(screen.getByTestId('filtro-ramo-buscar'), 'Sin nada');
    expect(screen.getByText('Sin coincidencias')).toBeInTheDocument();
    await userEvent.keyboard('{Escape}');

    expect(onChange).toHaveBeenCalledWith({ valores: [4], excluir: false });
    expect(screen.getByTestId('filtro-ramo')).toHaveFocus();
    expect(screen.getByTestId('filtro-ramo')).toHaveTextContent('Árboles frutales');
  });

  it('«Seleccionar todo» sin búsqueda equivale a «Todos»; «Ninguno» desmarca', async () => {
    const onChange = vi.fn();
    render(<Prueba inicial={{ valores: [2], excluir: false }} onChange={onChange} />);
    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(screen.getByTestId('filtro-ramo-todo'));
    await userEvent.click(screen.getByTestId('filtro-ramo-aplicar'));
    expect(onChange).toHaveBeenLastCalledWith(todos());

    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(opcion('Hogar'));
    await userEvent.click(screen.getByTestId('filtro-ramo-ninguno'));
    expect(screen.getAllByRole('option').every((o) => o.getAttribute('aria-selected') === 'false')).toBe(true);
  });

  it('modo Excluir: «Todos menos…»', async () => {
    const onChange = vi.fn();
    render(<Prueba onChange={onChange} />);
    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(screen.getByTestId('filtro-ramo-excluir'));
    expect(screen.getByTestId('filtro-ramo-excluir')).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(opcion('Vida Grupo'));
    await userEvent.click(screen.getByTestId('filtro-ramo-aplicar'));

    expect(onChange).toHaveBeenCalledWith({ valores: [2], excluir: true });
    expect(screen.getByTestId('filtro-ramo')).toHaveTextContent('Todos menos Vida Grupo');
  });

  it('se maneja con teclado: flechas, Espacio, Esc y foco atrapado', async () => {
    const onChange = vi.fn();
    render(<Prueba onChange={onChange} />);
    screen.getByTestId('filtro-ramo').focus();
    await userEvent.keyboard('{ArrowDown}');
    expect(screen.getByTestId('filtro-ramo-buscar')).toHaveFocus();

    await userEvent.keyboard('{ArrowDown}');
    const lista = screen.getByRole('listbox');
    expect(lista).toHaveFocus();
    await userEvent.keyboard('{ArrowDown}{ }');
    expect(opcion('Vida Grupo')).toHaveAttribute('aria-selected', 'true');
    await userEvent.keyboard('{End}{Enter}');
    expect(opcion('Árboles')).toHaveAttribute('aria-selected', 'true');

    // Tab desde el último botón vuelve al primero del panel.
    screen.getByTestId('filtro-ramo-aplicar').focus();
    await userEvent.tab();
    expect(screen.getByTestId('filtro-ramo').closest('.fm')?.querySelector('.fm-panel')?.contains(document.activeElement)).toBe(true);

    await userEvent.keyboard('{Escape}');
    expect(onChange).toHaveBeenCalledWith({ valores: [2, 4], excluir: false });
  });

  it('«Limpiar» deja todos y cierra; clic fuera aplica', async () => {
    const onChange = vi.fn();
    render(<Prueba inicial={{ valores: [1], excluir: true }} onChange={onChange} />);
    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(screen.getByTestId('filtro-ramo-limpiar'));
    expect(onChange).toHaveBeenLastCalledWith(todos());

    await userEvent.click(screen.getByTestId('filtro-ramo'));
    await userEvent.click(opcion('Autos'));
    await userEvent.click(screen.getByText('Fuera'));
    expect(onChange).toHaveBeenLastCalledWith({ valores: [1], excluir: false });
  });
});

describe('Chips de selección múltiple', () => {
  function ChipsPrueba() {
    const [activos, setActivos] = useState<string[]>([]);
    return (
      <Chips
        label="Estado"
        todos="todas"
        active={activos}
        onChange={(k) => setActivos((a) => alternarChip(a, k, 'todas'))}
        chips={[
          { key: 'todas', label: 'Todas', count: 9 },
          { key: 'vigente', label: 'Vigentes', count: 5 },
          { key: 'vencida', label: 'Vencidas', count: 2 },
        ]}
      />
    );
  }

  it('enciende varios a la vez y «Todas» los apaga', async () => {
    render(<ChipsPrueba />);
    const chip = (n: string) => screen.getByRole('button', { name: new RegExp(n) });
    expect(chip('Todas')).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(chip('Vigentes'));
    await userEvent.click(chip('Vencidas'));
    expect(chip('Vigentes')).toHaveAttribute('aria-pressed', 'true');
    expect(chip('Vencidas')).toHaveAttribute('aria-pressed', 'true');
    expect(chip('Todas')).toHaveAttribute('aria-pressed', 'false');

    chip('Todas').focus();
    await userEvent.keyboard('{Enter}');
    expect(chip('Todas')).toHaveAttribute('aria-pressed', 'true');
    expect(chip('Vigentes')).toHaveAttribute('aria-pressed', 'false');
  });
});

describe('LimpiarFiltros', () => {
  it('sólo aparece con filtros activos', async () => {
    const onLimpiar = vi.fn();
    const { rerender } = render(<LimpiarFiltros activos={0} onLimpiar={onLimpiar} />);
    expect(screen.queryByTestId('filtros-limpiar')).not.toBeInTheDocument();
    rerender(<LimpiarFiltros activos={2} onLimpiar={onLimpiar} />);
    expect(screen.getByTestId('filtros-activos')).toHaveTextContent('2 filtros activos');
    await userEvent.click(screen.getByTestId('filtros-limpiar'));
    expect(onLimpiar).toHaveBeenCalled();
  });
});
