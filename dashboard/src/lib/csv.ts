type Valor = string | number | boolean | null | undefined;

/** Texto que a planilha leria como fórmula ganha um apóstrofo. Números negativos ficam como estão. */
function celula(v: Valor): string {
  if (v === null || v === undefined) return '';
  if (typeof v === 'number') return String(v).replace('.', ',');
  const texto = typeof v === 'boolean' ? (v ? 'sim' : 'não') : /^[=+\-@\t\r]/.test(v) ? `'${v}` : v;
  return /[";\n\r]/.test(texto) ? `"${texto.replaceAll('"', '""')}"` : texto;
}

/** CSV em português: separado por ponto e vírgula, decimal com vírgula e UTF-8 com BOM (abre direto no Excel). */
export function montarCsv(colunas: string[], linhas: Valor[][]): string {
  return '﻿' + [colunas, ...linhas].map((l) => l.map(celula).join(';')).join('\r\n');
}

export function baixarCsv(nome: string, colunas: string[], linhas: Valor[][]) {
  const url = URL.createObjectURL(new Blob([montarCsv(colunas, linhas)], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = `${nome}-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
