import { useMemo, useState } from 'react';
import type { Feature, FeatureCollection, Geometry } from 'geojson';

import { Glossario } from '../components/Ajuda';
import { CLASSE_CARTAO } from '../components/Cartao';
import { FiltroPrevisao } from '../components/FiltroPrevisao';
import { MapaComCamadas } from '../components/Mapa';
import type { Camada, Cor } from '../components/MapaCamadas';
import { Cabecalho, Campo, Carga, Recado } from '../components/ui';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar } from '../hooks/useNovidades';
import { useRodada } from '../hooks/useRodada';
import { selecionar, useSelecao } from '../hooks/useSelecao';
import { EXPLICACAO_CENARIO, rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { CAMPO, NUM } from '../lib/estilos';
import { fmtDataHora, fmtFaixa, fmtInteiro, fmtMetros } from '../lib/formato';
import { caixaDe, pontos, semAcento, type Caixa } from '../lib/geo';
import { COR_ACAO } from '../lib/risco';
import { getAreasPrevisao } from '../services/api';
import { getDetalhes } from '../services/central';
import { COR_PRIORIDADE, NOME_PRIORIDADE, NOME_SITUACAO, NOME_TIPO, aberta } from '../lib/operacoes';
import { getCamadas, getFaixas, getMicrorregioesGeo, getSuscetibilidade } from '../services/monitoramento';
import { getAbrigos, getOcorrencias } from '../services/operacoes';

type Modo = 'profundidade' | 'faixa' | 'domicilios';
type Ligavel = 'abrigos' | 'ocorrencias' | 'microrregioes' | 'infraestrutura' | 'suscetibilidade' | 'prefeitura' | 'ufpel' | 'satelite';
type Selecionado = { titulo: string; linhas: [string, string][]; geometria: Geometry };

const ROTULO_MODO: Record<Modo, string> = { profundidade: 'Profundidade', faixa: 'Chance na faixa prevista', domicilios: 'Casas por região' };
const COR_2024 = { prefeitura: '#6D28D9', ufpel: '#0077A8', satelite: '#BE185D' } as const;
const CORES_ACAO: Cor = ['match', ['get', 'acao'], 'evacuar', COR_ACAO.evacuar, 'preparar_saida', COR_ACAO.preparar_saida, COR_ACAO.atencao];
const LEGENDA_PROFUNDIDADE = [
  [COR_ACAO.atencao, 'Até 0,5 m (atenção)'],
  [COR_ACAO.preparar_saida, '0,5 a 1 m (preparar saída)'],
  [COR_ACAO.evacuar, 'Mais de 1 m (evacuar)'],
];
// Um tom só, do claro (menos provável) ao escuro.
const LEGENDA_FAIXA = [
  ['p95', '#9DB9E8', 'Só se o nível chegar perto do limite alto'],
  ['p50', '#4A74B4', 'A partir do nível provável'],
  ['p05', '#0F2D52', 'Mesmo no limite baixo: alaga em quase toda a faixa'],
] as const;
const FAIXAS_DOMICILIOS = [[1, '#CFE0FA'], [10, '#9DB9E8'], [50, '#4A74B4'], [200, '#0F2D52']] as const;
const COR_ABRIGO = '#006B2C';
const circulo = (lon: number, lat: number): Geometry => ({ type: 'LineString', coordinates: Array.from({ length: 25 }, (_, k) => [lon + 0.0016 * Math.cos((k * Math.PI) / 12), lat + 0.00136 * Math.sin((k * Math.PI) / 12)]) });
const VAZIA: FeatureCollection = { type: 'FeatureCollection', features: [] };

const colecao = (...features: Feature[]): FeatureCollection => ({ type: 'FeatureCollection', features });

export function MapaRisco() {
  const carga = useRodada();
  const { horas, cenario } = useSelecao();
  const rodada = carga.dados?.rodada ?? null;
  const horizonte = rodada?.horizontes.find((h) => h.horizonte_horas === horas) ?? null;
  const resumo = horizonte?.cenarios[cenario];
  const id = cenario === 'G' ? null : (resumo?.previsao_id ?? null);

  const [modo, setModo] = useState<Modo>('profundidade');
  const [ligadas, setLigadas] = useState<Set<Ligavel>>(new Set(['microrregioes', 'infraestrutura', 'abrigos', 'ocorrencias']));
  const [base, setBase] = useState(true);
  const [busca, setBusca] = useState('');
  const [selecionado, setSelecionado] = useState<Selecionado | null>(null);
  const [foco, setFoco] = useState<{ caixa: Caixa } | null>(null);

  const areas = useCarregar(() => (id ? getAreasPrevisao(id) : Promise.resolve(null)), [id]);
  const detalhes = useCarregar(() => (id ? getDetalhes(id) : Promise.resolve(null)), [id]);
  const faixas = useCarregar(() => (id && modo === 'faixa' ? getFaixas(id) : Promise.resolve(null)), [id, modo === 'faixa']);
  const regioes = useCarregar(getMicrorregioesGeo, []);
  const fixas = useCarregar(getCamadas, []);
  const operacoes = useCarregar(() => Promise.all([getAbrigos(), getOcorrencias()]), []);
  useAtualizar(operacoes.recarregar);
  const susc = useCarregar(() => (ligadas.has('suscetibilidade') ? getSuscetibilidade() : Promise.resolve(null)), [ligadas.has('suscetibilidade')]);

  const regioesComImpacto = useMemo(() => {
    const impacto = new Map((detalhes.dados?.microrregioes ?? []).map((m) => [m.codigo, m]));
    return {
      type: 'FeatureCollection' as const,
      features: (regioes.dados?.features ?? []).map((f) => ({ ...f, properties: { ...f.properties, domicilios: impacto.get(f.properties.codigo)?.domicilios ?? 0 } })),
    };
  }, [regioes.dados, detalhes.dados]);

  const infra = useMemo(() => {
    const chance = new Map((detalhes.dados?.infraestrutura ?? []).map((i) => [`${i.nome}|${i.lon}`, i.prob]));
    return (fixas.dados?.infraestrutura ?? []).map((i) => ({ ...i, prob: chance.get(`${i.nome}|${i.lon}`) ?? 0 }));
  }, [fixas.dados, detalhes.dados]);

  const camadas = useMemo<Camada[]>(() => {
    const lista: Camada[] = [];
    if (ligadas.has('suscetibilidade') && susc.dados) {
      lista.push({ id: 'susc', tipo: 'area', dados: susc.dados, cor: ['interpolate', ['linear'], ['get', 'suscetibilidade'], 0, '#FFF7E6', 1, '#805600'], opacidade: 0.5 });
    }
    // A região sempre existe para receber o clique; a cor só aparece no modo de domicílios.
    lista.push({
      id: 'regioes', tipo: 'area', dados: regioesComImpacto, clicavel: true, opacidade: modo === 'domicilios' ? 0.7 : 0.01,
      cor: ['step', ['get', 'domicilios'], 'rgba(0,0,0,0)', ...FAIXAS_DOMICILIOS.flatMap(([v, cor]) => [v, cor])] as unknown as Cor,
    });
    if (modo === 'profundidade' && areas.dados) lista.push({ id: 'mancha', tipo: 'area', dados: areas.dados, cor: CORES_ACAO, opacidade: 0.6 });
    if (modo === 'faixa' && faixas.dados) {
      for (const [q, cor] of LEGENDA_FAIXA) lista.push({ id: `faixa-${q}`, tipo: 'area', dados: faixas.dados[q].areas, cor, opacidade: 0.8 });
    }
    for (const k of ['prefeitura', 'ufpel', 'satelite'] as const) {
      const o = fixas.dados?.observado_2024[k];
      if (ligadas.has(k) && o) {
        lista.push({ id: `2024-${k}`, tipo: 'contorno', cor: COR_2024[k], tamanho: 2, dados: colecao({ type: 'Feature', geometry: o.geometry, properties: {} }) });
      }
    }
    if (ligadas.has('microrregioes')) lista.push({ id: 'limites', tipo: 'contorno', dados: regioesComImpacto, cor: '#4F525A', tamanho: 1, opacidade: 0.6 });
    if (ligadas.has('infraestrutura')) {
      lista.push({ id: 'infra', tipo: 'ponto', dados: pontos(infra.filter((i) => i.prob < 0.5)), cor: '#4F525A', tamanho: 4, clicavel: true });
      lista.push({ id: 'infra-atingida', tipo: 'ponto', dados: pontos(infra.filter((i) => i.prob >= 0.5)), cor: COR_ACAO.evacuar, tamanho: 7, clicavel: true });
    }
    const [abrigos, ocorrencias] = operacoes.dados ?? [[], []];
    const comPonto = <T extends { lat: number | null; lon: number | null }>(x: T): x is T & { lat: number; lon: number } => x.lat !== null && x.lon !== null;
    if (ligadas.has('abrigos')) {
      lista.push({ id: 'abrigos', tipo: 'ponto', cor: COR_ABRIGO, tamanho: 8, clicavel: true, dados: pontos(abrigos.filter(comPonto).map(({ id: n, lon, lat }) => ({ id: n, lon, lat }))) });
    }
    if (ligadas.has('ocorrencias')) {
      lista.push({
        id: 'ocorrencias', tipo: 'ponto', tamanho: 6, clicavel: true,
        cor: ['match', ['get', 'prioridade'], 'critica', COR_PRIORIDADE.critica, 'alta', COR_PRIORIDADE.alta, 'media', COR_PRIORIDADE.media, COR_PRIORIDADE.baixa],
        dados: pontos(ocorrencias.filter(aberta).filter(comPonto).map(({ id: n, lon, lat, prioridade }) => ({ id: n, lon, lat, prioridade }))),
      });
    }
    lista.push({ id: 'selecao', tipo: 'contorno', cor: '#001835', tamanho: 4, dados: selecionado ? colecao({ type: 'Feature', geometry: selecionado.geometria, properties: {} }) : VAZIA });
    return lista;
  }, [ligadas, modo, areas.dados, faixas.dados, susc.dados, regioesComImpacto, fixas.dados, infra, selecionado, operacoes.dados]);

  const verRegiao = (codigo: string, enquadrar: boolean) => {
    const f = regioes.dados?.features.find((x) => x.properties.codigo === codigo);
    if (!f) return;
    const m = detalhes.dados?.microrregioes.find((x) => x.codigo === codigo);
    setSelecionado({
      titulo: f.properties.nome,
      geometria: f.geometry,
      linhas: [
        ['Região', f.properties.macrorregiao],
        ['Casas em risco (média)', id ? fmtInteiro(m?.domicilios ?? 0) : 'cenário sem mapa'],
        ['Chance média por domicílio, se este cenário valer', m?.prob_media == null ? '—' : `${fmtInteiro(m.prob_media * 100)}%`],
        ...(m?.prof_media_m == null ? [] : [['Profundidade média nas casas atingidas', fmtMetros(m.prof_media_m)] as [string, string]]),
      ],
    });
    const caixa = caixaDe([f.geometry]);
    if (enquadrar && caixa) setFoco({ caixa });
  };
  const verPonto = (nome: string, lon: number, enquadrar: boolean) => {
    const i = infra.find((x) => x.nome === nome && x.lon === lon);
    if (!i) return;
    setSelecionado({
      titulo: i.nome,
      geometria: circulo(i.lon, i.lat),
      linhas: [['Tipo', i.tipo], ['Chance de alagar, se este cenário valer', i.prob >= 0.5 ? `${fmtInteiro(i.prob * 100)}%` : 'menos de 50%'], ['Fonte', i.fonte]],
    });
    if (enquadrar) setFoco({ caixa: [i.lon - 0.004, i.lat - 0.004, i.lon + 0.004, i.lat + 0.004] });
  };

  const verOperacao = (camada: string, n: number) => {
    const [abrigos, ocorrencias] = operacoes.dados ?? [[], []];
    const a = camada === 'abrigos' ? abrigos.find((x) => x.id === n) : undefined;
    const o = camada === 'ocorrencias' ? ocorrencias.find((x) => x.id === n) : undefined;
    if (a) setSelecionado({ titulo: a.nome + (a.ficticio ? ' (fictício)' : ''), geometria: circulo(a.lon!, a.lat!), linhas: [['Vagas', `${a.vagas} de ${a.capacidade}`], ['Situação', a.situacao], ['Atualizado', fmtDataHora(a.atualizado_em)]] });
    if (o) setSelecionado({ titulo: `#${o.id} ${NOME_TIPO[o.tipo]}${o.ficticia ? ' (fictícia)' : ''}`, geometria: circulo(o.lon!, o.lat!), linhas: [['Prioridade', NOME_PRIORIDADE[o.prioridade]], ['Situação', NOME_SITUACAO[o.situacao]], ['Criada', fmtDataHora(o.criada_em)]] });
  };

  const achados = useMemo(() => {
    const q = semAcento(busca.trim());
    if (q.length < 2) return [];
    return [
      ...(regioes.dados?.features ?? []).filter((f) => semAcento(f.properties.nome).includes(q))
        .map((f) => ({ chave: f.properties.codigo, nome: f.properties.nome, tipo: 'microrregião', codigo: f.properties.codigo, lon: 0 })),
      ...infra.filter((i) => semAcento(`${i.nome} ${i.tipo}`).includes(q)).map((i) => ({ chave: `${i.nome}${i.lon}`, nome: i.nome, tipo: i.tipo, codigo: '', lon: i.lon })),
    ].slice(0, 8);
  }, [busca, regioes.dados, infra]);

  const alternar = (c: Ligavel) => setLigadas((s) => {
    const n = new Set(s);
    if (!n.delete(c)) n.add(c);
    return n;
  });
  const opcao = (c: Ligavel, rotulo: string, cor?: string) => (
    <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md">
      <input type="checkbox" checked={ligadas.has(c)} onChange={() => alternar(c)} className="w-4 h-4" />
      {cor && <span className="w-5 border-t-2 shrink-0" style={{ borderColor: cor }} aria-hidden="true" />}
      {rotulo}
    </label>
  );

  return (
    <>
      <Cabecalho titulo="Mapa de risco" texto="O que alaga em cada prazo, se o cenário escolhido acontecer. Uso interno: previsões ainda sem revisão também aparecem aqui.">
        <Glossario />
        {carga.dados && <FiltroPrevisao rodadas={carga.dados.rodadas} rodada={rodada} />}
      </Cabecalho>
      <Carga carga={carga} altura="h-[70vh]">
        <div role="group" aria-label="Linha do tempo da previsão" className="flex gap-gutter-xs overflow-x-auto pb-gutter-xs">
          {(rodada?.horizontes ?? []).map((h) => (
            <button
              key={h.horizonte_horas}
              type="button"
              aria-pressed={h.horizonte_horas === horas}
              onClick={() => selecionar({ horas: h.horizonte_horas })}
              className={`min-h-14 flex-1 min-w-28 rounded border px-gutter-sm py-gutter-xs text-left focus-visible:outline-2 focus-visible:outline-light-primary ${
                h.horizonte_horas === horas ? 'bg-light-primary text-light-on-primary border-light-primary' : 'bg-light-surface-container-lowest border-light-outline-variant hover:bg-light-surface-container-low'
              }`}
            >
              <span className="block font-headline text-label-md">{rotuloHoras(h.horizonte_horas)}</span>
              <span className={`block ${NUM}`}>{fmtMetros(h.nivel.p50)}</span>
            </button>
          ))}
        </div>

        <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
          <div className="lg:col-span-8 xl:col-span-9 flex flex-col gap-gutter-sm min-w-0">
            <div className="h-[68vh] min-h-96 rounded-md overflow-hidden border border-light-outline-variant">
              <MapaComCamadas
                rotulo={`Mapa de ${rotuloHoras(horas)}, ${rotuloCenario(cenario)}`}
                camadas={camadas}
                foco={foco}
                base={base}
                onClicar={(camada, p) => {
                  if (camada === 'regioes') verRegiao(String(p.codigo), false);
                  else if (camada.startsWith('infra')) verPonto(String(p.nome), Number(p.lon), false);
                  else verOperacao(camada, Number(p.id));
                }}
              />
            </div>
            <p className="font-body text-label-md text-light-on-surface-variant">
              {horizonte && `Para ${fmtDataHora(horizonte.alvo_em)}. `}
              {EXPLICACAO_CENARIO[cenario]}
              {areas.dados?.features.length === 0 && ' Nenhuma área alagada neste prazo e cenário.'}
            </p>
            {cenario === 'G' && <Recado>G não tem mapa próprio. Escolha A ou D para ver os dois extremos.</Recado>}
            {areas.erro && <Recado tom="erro">Mapa: {areas.erro.message}</Recado>}
            {modo === 'faixa' && faixas.carregando && <Recado>Calculando a mancha nos três níveis da faixa…</Recado>}
            {modo === 'faixa' && faixas.erro && <Recado tom="erro">{faixas.erro.message}</Recado>}
          </div>

          <aside className="lg:col-span-4 xl:col-span-3 flex flex-col gap-gutter-lg">
            <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
              <Campo rotulo="Buscar região ou prédio público">
                <input type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Ex.: Doquinhas, hospital" className={CAMPO} />
              </Campo>
              {busca.trim().length >= 2 && (
                <ul className="divide-y divide-light-surface-variant">
                  {achados.length === 0 && <li className="font-body text-body-md py-gutter-sm">Nada encontrado.</li>}
                  {achados.map((a) => (
                    <li key={a.chave}>
                      <button
                        type="button"
                        onClick={() => (a.codigo ? verRegiao(a.codigo, true) : verPonto(a.nome, a.lon, true))}
                        className="w-full min-h-11 text-left font-body text-body-md hover:bg-light-surface-container-low"
                      >
                        {a.nome} <span className="text-label-sm text-light-on-surface-variant">{a.tipo}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
              {selecionado && (
                <div role="status" className="border-t border-light-surface-variant pt-gutter-sm flex flex-col gap-gutter-xs">
                  <h2 className="font-headline text-title-md">{selecionado.titulo}</h2>
                  <dl className="flex flex-col gap-gutter-xs">
                    {selecionado.linhas.map(([r, v]) => (
                      <div key={r} className="flex justify-between gap-gutter-sm font-body text-label-md">
                        <dt className="text-light-on-surface-variant">{r}</dt>
                        <dd className="text-right">{v}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
            </section>

            <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
              <h2 className="font-headline text-title-md">O que colorir</h2>
              <div role="radiogroup" aria-label="O que colorir" className="flex flex-col">
                {(Object.keys(ROTULO_MODO) as Modo[]).map((m) => (
                  <label key={m} className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md">
                    <input type="radio" name="modo" checked={modo === m} onChange={() => setModo(m)} className="w-4 h-4" />
                    {ROTULO_MODO[m]}
                  </label>
                ))}
              </div>
              <ul className="flex flex-col gap-gutter-xs border-t border-light-surface-variant pt-gutter-sm">
                {(modo === 'profundidade' ? LEGENDA_PROFUNDIDADE : modo === 'faixa' ? LEGENDA_FAIXA.map(([, cor, r]) => [cor, r]) : FAIXAS_DOMICILIOS.map(([v, cor], i) => [cor, i === 3 ? '200 ou mais domicílios' : `${v} a ${FAIXAS_DOMICILIOS[i + 1][0] - 1} domicílios`])).map(([cor, r]) => (
                  <li key={r} className="flex items-center gap-gutter-sm font-body text-label-md">
                    <span className="w-4 h-4 rounded-sm shrink-0" style={{ background: cor }} aria-hidden="true" />{r}
                  </li>
                ))}
              </ul>
              {resumo && (
                <p className="font-body text-label-md text-light-on-surface-variant">
                  Casas, 9 em cada 10 vezes: {fmtFaixa(resumo.domicilios.p05, resumo.domicilios.p95)}
                </p>
              )}
            </section>

            <section className={`${CLASSE_CARTAO} flex flex-col`}>
              <h2 className="font-headline text-title-md pb-gutter-xs">Camadas</h2>
              {opcao('microrregioes', 'Limites das microrregiões')}
              {opcao('infraestrutura', 'Prédios públicos (vermelho: 50% ou mais)')}
              {opcao('abrigos', 'Abrigos (verde)')}
              {opcao('ocorrencias', 'Ocorrências abertas (cor da prioridade)')}
              {opcao('suscetibilidade', 'Suscetibilidade por bloco (MARÉ v1)')}
              <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md">
                <input type="checkbox" checked={base} onChange={(e) => setBase(e.target.checked)} className="w-4 h-4" />
                Mapa de ruas (internet)
              </label>
              <h3 className="font-headline text-label-md pt-gutter-sm">Observado em maio de 2024</h3>
              {opcao('prefeitura', 'Prefeitura', COR_2024.prefeitura)}
              {opcao('ufpel', 'UFPel', COR_2024.ufpel)}
              {opcao('satelite', 'Satélite, 26/05', COR_2024.satelite)}
              <p className="font-body text-label-sm text-light-on-surface-variant">
                Para comparar com o pico de 2024, simule 3,12 m na régua Porto em <a href="#simulacoes" className="underline">Simulações</a>. O satélite inclui rios e lagoas.
              </p>
            </section>
          </aside>
        </div>
      </Carga>
    </>
  );
}
