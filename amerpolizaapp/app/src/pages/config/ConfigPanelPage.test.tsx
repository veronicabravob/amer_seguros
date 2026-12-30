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
      'Plantillas de cobro',
      'WhatsApp',
      'Correos',
      'Mensajeros',
      'Plantillas',
    ]);
  });

  it('CA-5 · el Técnico ve Vendedores, los seis catálogos de pólizas y las plantillas de cobro, sin Usuarios ni Sedes', () => {
    montar('Técnico');

    expect(grupos()).toEqual(['Organización', 'Catálogos de pólizas', 'Comunicaciones']);
    expect(tarjetas()).toEqual(['Vendedores', ...CATALOGOS, 'Plantillas de cobro']);
    expect(screen.getByRole('link', { name: /Aseguradoras/ })).toHaveAttribute('href', '/configuracion/aseguradoras');
    expect(screen.queryByText('Usuarios')).toBeNull();
    expect(screen.queryByText('Sedes')).toBeNull();
  });

  it('CA-5 · Cobros sólo ve Vendedores y (HU-060) las plantillas de cobro', () => {
    montar('Cobros');

    expect(grupos()).toEqual(['Organización', 'Comunicaciones']);
    expect(tarjetas()).toEqual(['Vendedores', 'Plantillas de cobro']);
    expect(screen.getByRole('link', { name: /Plantillas de cobro/ })).toHaveAttribute(
      'href',
      '/configuracion/plantillas-cobro',
    );
  });

  it('un perfil sin acciones de Configuración no ve ninguna tarjeta', () => {
    montar('Asesor comercial');

    expect(screen.queryAllByTestId('cfg-tarjeta')).toHaveLength(0);
    expect(grupos()).toEqual([]);
  });
});
