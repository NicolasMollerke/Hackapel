/** Formatação em pt-BR, sempre no horário de Brasília. */

export const FUSO = 'America/Sao_Paulo';

const inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
const metros = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const hora = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, hour: '2-digit', minute: '2-digit' });
const diaMes = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit' });
const diaIso = new Intl.DateTimeFormat('en-CA', { timeZone: FUSO, year: 'numeric', month: '2-digit', day: '2-digit' });
const semana = new Intl.DateTimeFormat('pt-BR', { timeZone: 'UTC', weekday: 'short' });

export function numero(valor: number | string | null | undefined): number | null {
  if (valor === null || valor === undefined || valor === '') return null;
  const n = typeof valor === 'number' ? valor : Number(valor);
  return Number.isFinite(n) ? n : null;
}

/** 6890 -> "6.890" */
export function fmtInteiro(valor: number | string | null | undefined): string {
  const n = numero(valor);
  return n === null ? '—' : inteiro.format(n);
}

/** 2.6 -> "2,60" (sem unidade) */
export function fmtNivel(valor: number | string | null | undefined): string {
  const n = numero(valor);
  return n === null ? '—' : metros.format(n);
}

/** 2.6 -> "2,60 m" */
export function fmtMetros(valor: number | string | null | undefined): string {
  const n = numero(valor);
  return n === null ? '—' : `${metros.format(n)} m`;
}

/** Faixa de domicílios: "1.058–2.261" (ou um número só, se mín = máx). */
export function fmtFaixa(min: number | null, max: number | null): string {
  if (min === null && max === null) return '—';
  if (min === null || max === null || min === max) return fmtInteiro(min ?? max);
  return `${fmtInteiro(min)}–${fmtInteiro(max)}`;
}

/** Data ISO -> "YYYY-MM-DD" no fuso de Brasília. */
export function diaDe(data: Date | string): string {
  return diaIso.format(typeof data === 'string' ? new Date(data) : data);
}

export const hojeIso = () => diaDe(new Date());

/** "08:12" se for hoje; "11/12 08:12" se não. */
export function fmtHora(iso: string | null | undefined): string {
  if (!iso) return '—';
  const data = new Date(iso);
  return diaDe(data) === hojeIso() ? hora.format(data) : `${diaMes.format(data)} ${hora.format(data)}`;
}

export function fmtDataHora(iso: string | null | undefined): string {
  if (!iso) return '—';
  const data = new Date(iso);
  return `${diaMes.format(data)} ${hora.format(data)}`;
}

/** "2026-12-14" -> "Hoje" ou "Seg" */
export function fmtDiaSemana(dia: string): string {
  if (dia === hojeIso()) return 'Hoje';
  const texto = semana.format(new Date(`${dia}T12:00:00Z`)).replace('.', '');
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export function rotuloHorizonte(dias: number): string {
  if (dias === 0) return 'Hoje';
  return dias === 1 ? '+1 dia' : `+${dias} dias`;
}

/** "MARÉ modelo 1.2" -> "1.2" */
export function numeroVersao(versao: string | null | undefined): string | null {
  return versao?.match(/\d+(?:\.\d+)*/)?.[0] ?? null;
}

/** Troca o ponto decimal por vírgula em números dentro de um texto ("2.0 m" -> "2,0 m"). */
export function virgulaDecimal(texto: string): string {
  return texto.replace(/(\d)\.(\d)/g, '$1,$2');
}

export function primeiraMaiuscula(texto: string): string {
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}
