// Formatação para pt-BR sem depender de Intl.

/** "2.60" -> "2,6"; 2.65 -> "2,65"; 5 -> "5" (até `casas` casas, sem zeros à direita) */
export function decimalBR(valor: string | number, casas = 2): string {
  const n = Number(valor);
  if (!Number.isFinite(n)) return String(valor);
  let texto = n.toFixed(casas);
  if (texto.includes('.')) {
    texto = texto.replace(/0+$/, '').replace(/\.$/, '');
  }
  return texto.replace('.', ',');
}

function doisDigitos(n: number) {
  return String(n).padStart(2, '0');
}

/** "14:32" */
export function horaMinuto(data: Date): string {
  return `${doisDigitos(data.getHours())}:${doisDigitos(data.getMinutes())}`;
}

/** "14h32" */
export function horaComH(data: Date): string {
  return `${doisDigitos(data.getHours())}h${doisDigitos(data.getMinutes())}`;
}

/** "às 14h32" se for o mesmo dia; "em 11/12 às 14h32" se não for. */
export function diaEHora(data: Date, agora = new Date()): string {
  const hora = `às ${horaComH(data)}`;
  if (data.toDateString() === agora.toDateString()) return hora;
  return `em ${doisDigitos(data.getDate())}/${doisDigitos(data.getMonth() + 1)} ${hora}`;
}

/** "eclusa" -> " (Eclusa)". Cada régua tem seu zero, então o nível sempre diz de qual é. */
export function nomeDaRegua(referencia: string | null): string {
  return referencia ? ` (${referencia.charAt(0).toUpperCase()}${referencia.slice(1)})` : '';
}
