import { useState } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { Cabecalho, Carga, Recado, Selo } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora, fmtDiaSemana, fmtInteiro, numero, virgulaDecimal } from '../lib/formato';
import { CLASSE_NIVEL_TEMPO } from '../lib/risco';
import { getAlertasTempo, getPainelResumo, getPrevisaoTempo, type AlertaTempo, type NivelTempo } from '../services/api';

/** O que cada número é de verdade. Nenhum é alerta oficial nem probabilidade calibrada. */
const AMEACAS: { nome: string; rotulo: string; unidade: string; natureza: string }[] = [
  { nome: 'Chuva forte', rotulo: 'Chuva no dia', unidade: 'mm', natureza: 'Previsão numérica (Open-Meteo)' },
  { nome: 'Acumulado de chuva (cheias)', rotulo: 'Acumulado em 7 dias', unidade: 'mm', natureza: 'Índice: compara com o histórico de períodos de 7 dias' },
  { nome: 'Ventania', rotulo: 'Rajada', unidade: 'km/h', natureza: 'Previsão numérica, com escore experimental de relato' },
  { nome: 'Tempestade / raios', rotulo: 'Trovoada', unidade: '%', natureza: 'Escore experimental de 0 a 100. Não é probabilidade calibrada' },
  { nome: 'Granizo', rotulo: 'Granizo', unidade: 'h', natureza: 'Horas em que a previsão traz código de granizo (96 ou 99)' },
  { nome: 'Calor', rotulo: 'Máxima', unidade: '°C', natureza: 'Previsão numérica (Open-Meteo)' },
  { nome: 'Frio', rotulo: 'Mínima', unidade: '°C', natureza: 'Previsão numérica (Open-Meteo)' },
];
const NOME_NIVEL: Record<NivelTempo, string> = { verde: 'Normal', amarelo: 'Atenção', laranja: 'Alto', vermelho: 'Muito alto' };

const valor = (a: AlertaTempo, unidade: string) => {
  const n = numero(a.valor);
  return n === null ? '—' : `${fmtInteiro(unidade === '%' ? n * 100 : n)} ${unidade}`;
};

export function TempoSevero() {
  const carga = useCarregar(() => Promise.all([getPrevisaoTempo(7), getAlertasTempo(7), getPainelResumo()]), []);
  const [dias, alertas, resumo] = carga.dados ?? [[], [], null];
  const [escolha, setEscolha] = useState<{ dia: string; ameaca: string } | null>(null);
  const achar = (dia: string, ameaca: string) => alertas.find((a) => a.dia === dia && a.ameaca === ameaca);
  const aberto = escolha && achar(escolha.dia, escolha.ameaca);

  return (
    <>
      <Cabecalho titulo="Tempo severo" texto="Próximos 7 dias. As cores são uma classificação interna do MARÉ v1, não um alerta oficial do INMET ou da Defesa Civil." />
      <Carga carga={carga} altura="h-96">
        <p className="font-body text-body-md">
          Previsão do tempo baixada em {fmtDataHora(resumo?.previsao_tempo_baixada_em)}. Fonte: Open-Meteo.com (CC BY 4.0).
        </p>
        {dias.length < 7 && <Recado tom="atencao">A última rodada só cobre {dias.length} dos próximos 7 dias. Rode o modelo de novo para completar.</Recado>}
        <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
          <table className="w-full border-collapse min-w-[860px]">
            <caption className="text-left font-body text-label-md text-light-on-surface-variant pb-gutter-sm">Escolha um valor para ver o motivo da classificação.</caption>
            <thead>
              <tr className="border-b border-light-outline-variant">
                <th className={TH}>Ameaça</th>
                {dias.map((d) => <th key={d.dia} className={TH}>{fmtDiaSemana(d.dia)} <span className="block font-mono text-label-sm">{d.dia.slice(8)}/{d.dia.slice(5, 7)}</span></th>)}
              </tr>
            </thead>
            <tbody className="divide-y divide-light-surface-variant">
              {AMEACAS.map((m) => (
                <tr key={m.nome}>
                  <th scope="row" className={`${TH} max-w-60`}>
                    <span className="block text-light-on-surface">{m.rotulo}</span>
                    <span className="block font-body text-label-sm font-normal">{m.natureza}</span>
                  </th>
                  {dias.map((d) => {
                    const a = achar(d.dia, m.nome);
                    if (!a) return <td key={d.dia} className={TD}>—</td>;
                    const ligado = escolha?.dia === d.dia && escolha.ameaca === m.nome;
                    return (
                      <td key={d.dia} className={TD}>
                        <button type="button" aria-pressed={ligado} onClick={() => setEscolha({ dia: d.dia, ameaca: m.nome })} className={`min-h-11 rounded px-gutter-xs text-left ${ligado ? 'bg-light-surface-container' : 'hover:bg-light-surface-container-low'}`}>
                          <span className={`${NUM} block whitespace-nowrap`}>{valor(a, m.unidade)}</span>
                          <Selo className={CLASSE_NIVEL_TEMPO[a.nivel]}>{NOME_NIVEL[a.nivel]}</Selo>
                        </button>
                      </td>
                    );
                  })}
                </tr>
              ))}
              <tr>
                <th scope="row" className={TH}><span className="block text-light-on-surface">Pico de chuva em 1 h</span><span className="block font-body text-label-sm font-normal">Previsão numérica, arredondada para mm inteiros</span></th>
                {dias.map((d) => <td key={d.dia} className={`${TD} ${NUM}`}>{d.chuva_max_1h_mm === null ? '—' : `${fmtInteiro(d.chuva_max_1h_mm)} mm`}</td>)}
              </tr>
            </tbody>
          </table>
        </section>
        {escolha && aberto && (
          <Recado>
            <strong>{escolha.ameaca}, {fmtDiaSemana(escolha.dia)}: {NOME_NIVEL[aberto.nivel]}.</strong> Motivo: {virgulaDecimal(aberto.detalhe ?? 'não informado pelo modelo')}.
          </Recado>
        )}
      </Carga>
    </>
  );
}
