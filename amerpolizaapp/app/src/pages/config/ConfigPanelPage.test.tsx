/** HU-049 CA-5 — el panel de Configuración muestra sólo las tarjetas que el perfil puede usar. */

import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { ConSesion } from '../../test/sesion';
import { usuarioDePrueba } from '../../test/usuario';
import ConfigPanelPage from './ConfigPanelPage';

function montar(rol: string) {
  return render(
    <ConSesion usuario={usuarioDePrueba(rol, ['configuracion'])}>
      <MemoryRouter>
        <ConfigPanelPage />
      </MemoryRouter>
    </ConSesion>,
  );
}

const tarjetas = () => screen.getAllByTestId('cfg-tarjeta').map((t) => t.querySelector('.cfg-t')?.textContent);
const grupos = () => screen.queryAllByTestId('cfg-grupo').map((g) => g.querySelector('.cfg-glbl')?.textContent);

const CATALOGOS = [
  'Aseguradoras',
  'Ramos',
  'Ramos principales',
  'Coberturas',
  'Motivos de estado de póliza',
  'Estados de siniestros',
];

describe('HU-049 · panel de Configuración por perfil', () => {
  it('CA-5 · el Administrador ve todas las tarjetas y los tres grupos', () => {
    montar('Administrador');

    expect(grupos()).toEqual(['Organización', 'Catálogos de pólizas', 'Comunicaciones']);
    expect(tarjetas()).toEqual([
      'Usuarios',
      'Sedes',
      'Vendedores',
      'Comisiones por vendedor',
      'Tipos de afiliación',
      ...CATALOGOS,
      'WhatsApp',
      'Correos',
      'Mensajeros',
      'Plantillas',
    ]);
  });

  it('CA-5 · el Técnico ve Vendedores y los seis catálogos de pólizas, sin Usuarios ni Sedes', () => {
    montar('Técnico');

    expect(grupos()).toEqual(['Organización', 'Catálogos de pólizas']);
    expect(tarjetas()).toEqual(['Vendedores', ...CATALOGOS]);
    expect(screen.getByRole('link', { name: /Aseguradoras/ })).toHaveAttribute('href', '/configuracion/aseguradoras');
    expect(screen.queryByText('Usuarios')).toBeNull();
    expect(screen.queryByText('Sedes')).toBeNull();
  });

  it('CA-5 · Cobros sólo ve Vendedores', () => {
    montar('Cobros');

    expect(grupos()).toEqual(['Organización']);
    expect(tarjetas()).toEqual(['Vendedores']);
  });

  it('un perfil sin acciones de Configuración no ve ninguna tarjeta', () => {
    montar('Asesor comercial');

    expect(screen.queryAllByTestId('cfg-tarjeta')).toHaveLength(0);
    expect(grupos()).toEqual([]);
  });
});
