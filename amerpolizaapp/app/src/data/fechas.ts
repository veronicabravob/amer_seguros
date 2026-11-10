const MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

/**
 * Fecha corta del prototipo ("02 Sep 2025") a partir de una fecha ISO del API, en la hora local
 * del navegador. Devuelve "" si la fecha no es válida.
 */
export function fechaCorta(iso: string): string {
  const fecha = new Date(iso);
  if (Number.isNaN(fecha.getTime())) return '';
  const dia = String(fecha.getDate()).padStart(2, '0');
  return `${dia} ${MESES[fecha.getMonth()]} ${fecha.getFullYear()}`;
}
