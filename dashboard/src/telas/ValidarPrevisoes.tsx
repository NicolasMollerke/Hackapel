import { useState } from 'react';

import { Abas } from '../components/Abas';
import { Glossario } from '../components/Ajuda';
import { CartaoPrazo, type Bairros } from '../components/CartaoPrazo';
import { PainelPrevisao } from '../components/PainelPrevisao';
import { SeletorRodada } from '../components/SeletorRodada';
import { Situacao } from '../components/Situacao';
import { TabelaTecnica } from '../components/TabelaTecnica';
import { Cabecalho, Campo, Carga, Recado, Vazio } from '../components/ui';
import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { useRodada } from '../hooks/useRodada';
import { selecionar } from '../hooks/useSelecao';
import { formatoAntigo } from '../lib/ajuste';
import { NOME_REFERENCIA, rotuloCenario } from '../lib/cenarios';
import { CAMPO } from '../lib/estilos';
import { fmtDataHora, fmtMetros } from '../lib/formato';
import { NOME_STATUS } from '../lib/risco';
import { aguardandoDecisao, nomeBairro, PRAZOS_PRINCIPAIS } from '../lib/situacao';
import { getImpactosBairro, type CodigoCenario, type StatusPrevisao } from '../services/api';
import { getPublicacoes, type Rodada } from '../services/central';
import { getDiques } from '../services/monitoramento';

const STATUS: StatusPrevisao[] = ['pendente', 'aprovada', 'ajustada', 'rejeitada'];
const MODOS = { simples: 'Resumo por prazo', tecnico: 'Modo técnico' };

/** Bairros das previsões dos cartões principais. Prazos quebrados (1 a 12 h) não têm divisão por bairro. */
async function carregarBairros(rodada: Rodada, cenarios: CodigoCenario[]): Promise<Bairros> {
  const ids = rodada.horizontes.filter((h) => PRAZOS_PRINCIPAIS.includes(h.horizonte_horas)).flatMap((h) => cenarios.flatMap((c) => h.cenarios[c]?.previsao_id ?? []));
  const listas = await Promise.all(ids.map((id) => getImpactosBairro(id).catch(() => null)));
  return Object.fromEntries(ids.map((id, i) => [id, listas[i]?.filter((b) => b.domicilios >= 1).map((b) => nomeBairro(b.bairro)) ?? null]));
}

export function ValidarPrevisoes({ onRevisada }: { onRevisada: () => void }) {
  const agora = useAgora();
  const [versao, setVersao] = useState(0);
  const [modo, setModo] = useState<keyof typeof MODOS>('simples');
  const carga = useRodada(versao);
  const [filtro, setFiltro] = useState<StatusPrevisao | ''>('');
  const [aberta, setAberta] = useState<{ id: number; horas: number } | null>(null);
  const rodada = carga.dados?.rodada ?? null;
  const emRevisao = rodada?.horizontes.find((h) => h.horizonte_horas === aberta?.horas);

  const diques = useCarregar(getDiques, []);
  const publicacoes = useCarregar(getPublicacoes, [versao]);
  const publicada = publicacoes.dados?.find((p) => p.estado === 'publicada' && Date.parse(p.valida_ate) > agora.getTime())?.previsao_id ?? null;

  // O estado informado em "Diques e bombas" decide o destaque. G é justamente "ninguém informou".
  const vigente = diques.dados?.vigente.cenario;
  const informado = vigente && vigente !== 'G' ? vigente : null;
  const cenarios: CodigoCenario[] = informado && informado !== 'A' && informado !== 'D' ? [informado, 'A', 'D'] : ['A', 'D'];
  const { dados: bairros } = useCarregar(() => (rodada ? carregarBairros(rodada, cenarios) : Promise.resolve({})), [rodada?.execucao.id ?? null, cenarios.join('')]);

  const abrir = (id: number, horas: number) => setAberta({ id, horas });
  const cartoes = (principais: boolean) =>
    rodada?.horizontes
      .filter((h) => PRAZOS_PRINCIPAIS.includes(h.horizonte_horas) === principais)
      .map((h) => (
        <CartaoPrazo
          key={h.horizonte_horas} horizonte={h} cenarios={cenarios} destaque={informado} bairros={bairros ?? {}} publicada={publicada}
          onAbrir={(id, c) => {
            selecionar({ horas: h.horizonte_horas, cenario: c });
            abrir(id, h.horizonte_horas);
          }}
        />
      ));
  const outros = cartoes(false) ?? [];
  const aguardando = rodada ? aguardandoDecisao(rodada) : 0;

  return (
    <>
      <Cabecalho titulo="Validar previsões" texto="Cada previsão é decidida sozinha. Aprovar ainda não publica: mostrar o mapa ou um aviso à população é outro passo.">
        <Glossario />
        {carga.dados && <SeletorRodada rodadas={carga.dados.rodadas} />}
      </Cabecalho>

      <Carga carga={carga} altura="h-96">
        {!rodada ? (
          <Vazio titulo="Nenhuma rodada com sucesso ainda" />
        ) : (
          <>
            <Situacao rodada={rodada} informado={informado} bairros={bairros ?? {}} />
            {formatoAntigo(rodada.execucao) && <Recado tom="atencao">Rodada em formato antigo: tem só os cenários A e D, em 4 prazos, e não pode ser ajustada. Rode o modelo de novo para ter a previsão completa.</Recado>}
            {!informado && diques.dados && (
              <Recado>
                <a href="#diques" className="underline font-bold">Informe o estado dos diques</a> para reduzir a incerteza. Sem isso, a tela mostra os dois casos: com a proteção e sem ela.
              </Recado>
            )}
            {informado && <p className="font-body text-body-md">Em destaque, o estado informado em <a className="underline" href="#diques">Diques e bombas</a>: {rotuloCenario(informado)}.</p>}
            <p className="font-body text-body-md text-light-on-surface">
              <strong className="text-body-lg font-bold">{aguardando === 0 ? 'Nenhuma previsão aguardando decisão' : `${aguardando} ${aguardando === 1 ? 'previsão aguardando' : 'previsões aguardando'} decisão`}.</strong>{' '}
              Rodada de {fmtDataHora(rodada.execucao.iniciada_em)}, com o canal em {fmtMetros(rodada.execucao.regua_m)}
              {rodada.execucao.referencia && ` na régua ${NOME_REFERENCIA[rodada.execucao.referencia]}`}
              {rodada.execucao.regua_medida_em ? `, medido em ${fmtDataHora(rodada.execucao.regua_medida_em)}` : '; horário da medição não informado pela fonte'}. Origem: {rodada.execucao.fonte_regua ?? 'não informada'}.
            </p>
            {rodada.avisos.length > 0 && <Recado tom="atencao">{rodada.avisos.join(' ')}</Recado>}

            <Abas abas={MODOS} atual={modo} onMudar={setModo} rotulo="Como ver as previsões" />
            {modo === 'simples' ? (
              <>
                <div className="grid xl:grid-cols-2 gap-gutter-lg">{cartoes(true)}</div>
                {outros.length > 0 && (
                  <details>
                    <summary className="font-headline text-title-md cursor-pointer min-h-11 flex items-center gap-gutter-sm text-light-primary">
                      <span className="material-symbols-outlined" aria-hidden="true">expand_more</span>Mais prazos (próximas horas e 7 dias)
                    </summary>
                    <div className="grid xl:grid-cols-2 gap-gutter-lg pt-gutter-sm">{outros}</div>
                  </details>
                )}
              </>
            ) : (
              <>
                <div className="max-w-xs">
                  <Campo rotulo="Mostrar">
                    <select value={filtro} onChange={(e) => setFiltro(e.target.value as StatusPrevisao | '')} className={CAMPO}>
                      <option value="">Todas</option>
                      {STATUS.map((s) => <option key={s} value={s}>{NOME_STATUS[s]}</option>)}
                    </select>
                  </Campo>
                </div>
                <TabelaTecnica rodada={rodada} filtro={filtro} onAbrir={abrir} />
              </>
            )}
          </>
        )}
      </Carga>

      {aberta && emRevisao && (
        <PainelPrevisao
          key={aberta.id}
          previsaoId={aberta.id}
          horizonte={emRevisao}
          onFechar={() => setAberta(null)}
          onRevisada={() => {
            setVersao((v) => v + 1);
            onRevisada();
          }}
        />
      )}
    </>
  );
}
