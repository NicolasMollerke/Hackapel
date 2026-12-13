import { useState, type FormEvent } from 'react';

import { Glossario } from '../components/Ajuda';
import { CLASSE_CARTAO } from '../components/Cartao';
import { TabelaDiferencas } from '../components/Diferencas';
import { Mapa } from '../components/Mapa';
import { Cabecalho, Campo, Recado, Selo } from '../components/ui';
import { useRodada } from '../hooks/useRodada';
import { CENARIOS_CALCULAVEIS, EXPLICACAO_CENARIO, NOME_REFERENCIA, rotuloCenario, rotuloHoras } from '../lib/cenarios';
import { BOTAO, CAMPO, NUM } from '../lib/estilos';
import { fmtInteiro, fmtMetros } from '../lib/formato';
import { ErroApi, type CodigoCenario, type Referencia } from '../services/api';
import { simular, type Impacto, type SimulacaoEntrada } from '../services/central';

const SIMULACAO = 'bg-risk-attention-container text-on-risk-attention-container';

function Lado({ r }: { r: Impacto }) {
  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
      <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
        <h2 className="font-headline text-title-md">{rotuloCenario(r.parametros.cenario)}</h2>
        <Selo className={SIMULACAO}>Simulação</Selo>
      </header>
      <p className={NUM}>{fmtInteiro(r.domicilios)} domicílios · {r.infraestrutura.length} prédios públicos</p>
      <div className="h-80 rounded-md overflow-hidden border border-light-outline-variant"><Mapa areas={r.areas} /></div>
      <p className="font-body text-label-md text-light-on-surface-variant">
        {EXPLICACAO_CENARIO[r.parametros.cenario]}
        {r.areas.features.length === 0 && ' Nenhuma área alagada.'}
        {r.parametros.chuva_mm > 0 ? ` Chuva de ${fmtInteiro(r.parametros.chuva_mm)} mm, bombas em ${fmtInteiro(r.parametros.bombas * 100)}%.` : ' Sem chuva na conta.'}
      </p>
    </article>
  );
}

/** Dois cenários com o mesmo nível, horário, chuva e bombas. Nada aqui vira previsão nem pode ser publicado. */
export function Simulacoes() {
  const { dados } = useRodada();
  const [nivel, setNivel] = useState('2.10');
  const [referencia, setReferencia] = useState<Referencia>('eclusa');
  const [a, setA] = useState<CodigoCenario>('A');
  const [b, setB] = useState<CodigoCenario>('D');
  const [chuva, setChuva] = useState('0');
  const [bombas, setBombas] = useState('');
  const [origem, setOrigem] = useState('');
  const [resultado, setResultado] = useState<Awaited<ReturnType<typeof simular>> | null>(null);
  const [usada, setUsada] = useState<SimulacaoEntrada | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const partirDe = (valor: string) => {
    setOrigem(valor);
    if (valor === '2024') {
      setNivel('3.12');
      setReferencia('porto');
      return;
    }
    const [h, q] = valor.split(':');
    const horizonte = dados?.rodada?.horizontes.find((x) => String(x.horizonte_horas) === h);
    const v = horizonte?.nivel[q as 'p50' | 'p95'];
    if (v == null) return;
    setNivel(String(v));
    setReferencia(dados?.rodada?.execucao.referencia ?? 'eclusa');
    setChuva(String(Math.round(horizonte?.chuva_24h_mm ?? 0)));
  };

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    const entrada: SimulacaoEntrada = {
      nivel_m: Number(nivel.replace(',', '.')), referencia, cenario_a: a, cenario_b: b, chuva_mm: Number(chuva.replace(',', '.')) || 0,
      ...(bombas === '' ? {} : { bombas: Number(bombas) / 100 }),
    };
    setOcupado(true);
    setErro(null);
    try {
      setResultado(await simular(entrada));
      setUsada(entrada);
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setOcupado(false);
    }
  };
  const opcoes = CENARIOS_CALCULAVEIS.map((c) => <option key={c} value={c}>{rotuloCenario(c)}</option>);

  return (
    <>
      <Cabecalho titulo="Simulações" texto="Compare dois cenários no mesmo nível e com a mesma chuva. É um exercício: não entra na fila, não muda a previsão original e não pode ser publicado.">
        <Glossario />
      </Cabecalho>
      <form onSubmit={enviar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md items-start">
          <Campo rotulo="Partir de">
            <select value={origem} onChange={(e) => partirDe(e.target.value)} className={CAMPO}>
              <option value="">Valores livres</option>
              <option value="2024">Pico de maio de 2024 (3,12 m, Porto)</option>
              {(dados?.rodada?.horizontes ?? []).flatMap((h) => [
                <option key={`${h.horizonte_horas}:p50`} value={`${h.horizonte_horas}:p50`}>{rotuloHoras(h.horizonte_horas)}: nível provável {fmtMetros(h.nivel.p50)}</option>,
                <option key={`${h.horizonte_horas}:p95`} value={`${h.horizonte_horas}:p95`}>{rotuloHoras(h.horizonte_horas)}: limite alto da faixa {fmtMetros(h.nivel.p95)}</option>,
              ])}
            </select>
          </Campo>
          <Campo rotulo="Nível (m)">
            <input required type="number" step="0.001" min="-0.99" max="4.99" value={nivel} onChange={(e) => setNivel(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="Régua" ajuda="Cada régua tem seu próprio zero.">
            <select value={referencia} onChange={(e) => setReferencia(e.target.value as Referencia)} className={CAMPO}>
              {(Object.keys(NOME_REFERENCIA) as Referencia[]).map((r) => <option key={r} value={r}>{NOME_REFERENCIA[r]}</option>)}
            </select>
          </Campo>
          <Campo rotulo="Chuva em 24 h (mm)">
            <input type="number" step="0.1" min="0" max="500" value={chuva} onChange={(e) => setChuva(e.target.value)} className={CAMPO} />
          </Campo>
          <Campo rotulo="Primeiro cenário"><select value={a} onChange={(e) => setA(e.target.value as CodigoCenario)} className={CAMPO}>{opcoes}</select></Campo>
          <Campo rotulo="Segundo cenário"><select value={b} onChange={(e) => setB(e.target.value as CodigoCenario)} className={CAMPO}>{opcoes}</select></Campo>
          <Campo rotulo="Bombas funcionando (%)" ajuda="Em branco, a chuva só conta nos cenários E e F, que param as bombas.">
            <input type="number" step="1" min="0" max="100" value={bombas} placeholder="Não informado" onChange={(e) => setBombas(e.target.value)} className={CAMPO} />
          </Campo>
        </div>
        <button type="submit" disabled={ocupado || a === b} className={`${BOTAO.primario} self-start`}>{ocupado ? 'Calculando…' : 'Simular'}</button>
        {a === b && <p className="font-body text-label-md">Escolha dois cenários diferentes.</p>}
        {erro && <Recado tom="erro">{erro}</Recado>}
      </form>

      {resultado && usada && (
        <div aria-busy={ocupado} className={`flex flex-col gap-gutter-lg ${ocupado ? 'opacity-60' : ''}`}>
          <Recado tom="atencao">
            Simulação com {fmtMetros(usada.nivel_m)} na régua {NOME_REFERENCIA[usada.referencia]}. Não é previsão nem estado real dos diques.
            {(usada.cenario_a === 'E' || usada.cenario_a === 'F' || usada.cenario_b === 'E' || usada.cenario_b === 'F') && ' E e F não foram validados e tendem a superestimar.'}
          </Recado>
          <div className="grid lg:grid-cols-2 gap-gutter-lg">
            <Lado r={resultado.a} />
            <Lado r={resultado.b} />
          </div>
          <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
            <h2 className="font-headline text-title-lg">Diferenças do segundo em relação ao primeiro</h2>
            <TabelaDiferencas d={resultado.diferencas} antes={rotuloCenario(usada.cenario_a)} depois={rotuloCenario(usada.cenario_b)} />
          </section>
        </div>
      )}
    </>
  );
}
