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

/** 120 horas -> "5 dias"; 24 -> "1 dia"; 36 -> "1,5 dias" */
export function diasDoHorizonte(horas: number): string {
  const dias = horas / 24;
  return `${decimalBR(dias)} ${dias === 1 ? 'dia' : 'dias'}`;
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
