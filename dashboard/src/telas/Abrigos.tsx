import { useCallback, useMemo, useState, type FormEvent, type ReactNode } from 'react';

import { Abas } from '../components/Abas';
import { CLASSE_CARTAO } from '../components/Cartao';
import { Historico } from '../components/Historico';
import { Cabecalho, Campo, Carga, Recado, Selo, Vazio } from '../components/ui';
import { useAcao } from '../hooks/useAcao';
import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar } from '../hooks/useNovidades';
import { rotuloHoras } from '../lib/cenarios';
import { baixarCsv } from '../lib/csv';
import { BOTAO, CAMPO, NUM, TD, TH } from '../lib/estilos';
import { fmtDataHora } from '../lib/formato';
import { NOME_TRANSPORTE, aberta, separar } from '../lib/operacoes';
import { NOME_ACAO } from '../lib/risco';
import { pode, useAgente } from '../lib/sessao';
import {
  criarItem, getAbrigos, getConfiguracoes, getEstoque, getMovimentos, getOcorrencias, getTransportes, getVoluntarios, movimentar, mudarTransporte, pedirTransporte,
  registrarOcupacao, salvarAbrigo, salvarVoluntario,
  type Abrigo, type AbrigoEntrada, type ItemEstoque, type Movimento, type Transporte, type Voluntario,
} from '../services/operacoes';

const ABAS = { abrigos: 'Abrigos', estoque: 'Estoque e doações', voluntarios: 'Voluntários', transportes: 'Transportes' };
const NOME_SITUACAO = { aberto: 'Aberto', preparando: 'Em preparação', fechado: 'Fechado' };
const CLASSE_SITUACAO = { aberto: 'bg-risk-normal text-on-risk-normal', preparando: 'bg-risk-attention-container text-on-risk-attention-container', fechado: 'bg-light-surface-container text-light-on-surface' };
const FICTICIO = <Selo className="bg-risk-attention-container text-on-risk-attention-container">Fictício</Selo>;
const qtd = (n: number) => n.toLocaleString('pt-BR', { maximumFractionDigits: 2 });
const campos = (e: FormEvent<HTMLFormElement>) => Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;

export function Abrigos({ onMudou }: { onMudou: () => void }) {
  const [aba, setAba] = useState<keyof typeof ABAS>('abrigos');
  const carga = useCarregar(() => Promise.all([getAbrigos(), getEstoque(), getVoluntarios(), getTransportes()]), []);
  const { recarregar } = carga;
  useAtualizar(recarregar);
  const atualizar = useCallback(() => {
    recarregar();
    onMudou();
  }, [recarregar, onMudou]);
  const [abrigos, estoque, voluntarios, transportes] = carga.dados ?? [[], [], [], []];
  return (
    <>
      <Cabecalho titulo="Abrigos" texto="Vagas, estoque, pessoas voluntárias e transporte. Só os abrigos abertos aparecem no app, com a hora da última atualização." />
      <Abas abas={ABAS} atual={aba} onMudar={setAba} rotulo="Seções de abrigos" />
      <Carga carga={carga} altura="h-96">
        {aba === 'abrigos' && <ListaAbrigos abrigos={abrigos} onMudou={atualizar} />}
        {aba === 'estoque' && <Estoque abrigos={abrigos} itens={estoque} onMudou={atualizar} />}
        {aba === 'voluntarios' && <Voluntarios abrigos={abrigos} voluntarios={voluntarios} onMudou={atualizar} />}
        {aba === 'transportes' && <Transportes abrigos={abrigos} voluntarios={voluntarios} transportes={transportes} onMudou={atualizar} />}
      </Carga>
    </>
  );
}

function Resultado({ erro, feito }: { erro: string | null; feito: string | null }) {
  return erro ? <Recado tom="erro">{erro}</Recado> : feito ? <Recado tom="ok">{feito}</Recado> : null;
}

// ---- Abrigos

function ListaAbrigos({ abrigos, onMudou }: { abrigos: Abrigo[]; onMudou: () => void }) {
  const editor = pode(useAgente(), 'revisao');
  const config = useCarregar(getConfiguracoes, []);
  const limite = config.dados?.find((c) => c.chave === 'abrigo_desatualizado_h')?.valor ?? 12;
  const [novo, setNovo] = useState(false);
  return (
    <>
      <div className="flex flex-wrap gap-gutter-sm">
        {editor && <button type="button" className={BOTAO.primario} onClick={() => setNovo((n) => !n)}>{novo ? 'Fechar cadastro' : 'Cadastrar abrigo'}</button>}
        <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('abrigos',
          ['id', 'ficticio', 'nome', 'endereco', 'situacao', 'capacidade', 'ocupacao', 'vagas', 'acessivel', 'aceita_animais', 'recursos', 'necessidades', 'lat', 'lon', 'atualizado_em'],
          abrigos.map((a) => [a.id, a.ficticio, a.nome, a.endereco, NOME_SITUACAO[a.situacao], a.capacidade, a.ocupacao, a.vagas, a.acessivel, a.aceita_animais, a.recursos.join(', '), a.necessidades.join(', '), a.lat, a.lon, a.atualizado_em]))}>Baixar CSV</button>
      </div>
      {novo && <FormAbrigo onPronto={onMudou} />}
      {abrigos.length === 0 && <Vazio icone="night_shelter" titulo="Nenhum abrigo cadastrado" />}
      <div className="grid lg:grid-cols-2 gap-gutter-lg items-start">
        {abrigos.map((a) => <CartaoAbrigo key={a.id} a={a} editor={editor} limite={limite} onMudou={onMudou} />)}
      </div>
    </>
  );
}

function CartaoAbrigo({ a, editor, limite, onMudou }: { a: Abrigo; editor: boolean; limite: number; onMudou: () => void }) {
  const agora = useAgora();
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const [editando, setEditando] = useState(false);
  const pct = Math.round((a.ocupacao / a.capacidade) * 100);
  const velho = agora.getTime() - Date.parse(a.atualizado_em) > limite * 3_600_000;
  const mover = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const d = campos(e);
    const form = e.currentTarget;
    const sinal = (e.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'saida' ? -1 : 1;
    void executar(() => registrarOcupacao(a.id, sinal * Number(d.pessoas), d.motivo), sinal > 0 ? 'Entrada registrada.' : 'Saída registrada.').then((ok) => ok && form.reset());
  };
  return (
    <article className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <header className="flex flex-wrap items-center gap-gutter-sm">
        <h2 className="font-headline text-title-lg">{a.nome}</h2>
        <Selo className={CLASSE_SITUACAO[a.situacao]}>{NOME_SITUACAO[a.situacao]}</Selo>
        {a.ficticio && FICTICIO}
      </header>
      <div>
        <p className="flex justify-between gap-gutter-sm font-body text-body-md"><span>{a.vagas} vagas livres</span><span className={NUM}>{a.ocupacao} de {a.capacidade}</span></p>
        <div role="meter" aria-label="Ocupação" aria-valuenow={a.ocupacao} aria-valuemin={0} aria-valuemax={a.capacidade} className="h-3 rounded-full bg-light-surface-container overflow-hidden">
          <div className="h-full rounded-full bg-light-primary" style={{ width: `${pct}%` }} />
        </div>
      </div>
      <dl className="font-body text-body-md flex flex-col gap-gutter-xs">
        {([
          ['Endereço', a.endereco],
          ['Acesso', [a.acessivel ? 'acessível' : 'sem acessibilidade', a.aceita_animais ? 'aceita animais' : 'não aceita animais'].join(', ')],
          ['Recursos', a.recursos.join(', ') || 'não informados'],
          ['Precisa de', a.necessidades.join(', ') || 'nada informado'],
          ['Contato', a.contato ?? 'não informado'],
        ] as const).map(([r, v]) => <div key={r} className="flex gap-gutter-sm"><dt className="w-28 shrink-0 text-light-on-surface-variant">{r}</dt><dd className="min-w-0">{v}</dd></div>)}
      </dl>
      {a.exposicao === null ? (
        <Recado>Sem coordenadas: não dá para saber se alaga nem mostrar a distância no app.</Recado>
      ) : a.exposicao.length > 0 ? (
        <Recado tom="atencao">
          Dentro da mancha prevista: {a.exposicao.map((x) => `${rotuloHoras(x.horizonte_horas)} no cenário ${x.cenario} (${NOME_ACAO[x.acao].toLowerCase()})`).join('; ')}.
        </Recado>
      ) : (
        <p className="font-body text-label-md">Fora das manchas A e D da última rodada. As ruas de acesso não são avaliadas.</p>
      )}
      <p className={`font-body text-label-md ${velho ? 'font-bold' : 'text-light-on-surface-variant'}`}>Atualizado em {fmtDataHora(a.atualizado_em)}{velho && `, há mais de ${limite} h: confira por telefone`}</p>
      {editor && (
        <>
          <form onSubmit={mover} className="grid sm:grid-cols-[6rem_1fr_auto_auto] gap-gutter-sm items-end border-t border-light-surface-variant pt-gutter-md">
            <Campo rotulo="Pessoas"><input name="pessoas" type="number" min="1" max="5000" required className={CAMPO} /></Campo>
            <Campo rotulo="Motivo"><input name="motivo" required minLength={3} maxLength={200} className={CAMPO} /></Campo>
            <button type="submit" value="entrada" disabled={ocupado} className={BOTAO.primario}>Entrada</button>
            <button type="submit" value="saida" disabled={ocupado} className={BOTAO.secundario}>Saída</button>
          </form>
          <Resultado erro={erro} feito={feito} />
          <button type="button" className={`${BOTAO.secundario} self-start`} onClick={() => setEditando((x) => !x)}>{editando ? 'Fechar edição' : 'Editar dados'}</button>
          {editando && <FormAbrigo abrigo={a} onPronto={onMudou} />}
        </>
      )}
      <details>
        <summary className="font-headline text-label-md min-h-11 flex items-center cursor-pointer underline">Histórico</summary>
        <Historico entidade="abrigo" id={a.id} versao={a.atualizado_em} />
      </details>
    </article>
  );
}

function FormAbrigo({ abrigo: a, onPronto }: { abrigo?: Abrigo; onPronto: () => void }) {
  const { ocupado, erro, feito, executar } = useAcao(onPronto);
  const enviar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = campos(e);
    const [lat, lon] = d.posicao.trim() ? d.posicao.split(/[,;\s]+/).map(Number) : [null, null];
    const entrada: AbrigoEntrada = {
      nome: d.nome, endereco: d.endereco, lat, lon, situacao: d.situacao as AbrigoEntrada['situacao'], capacidade: Number(d.capacidade),
      acessivel: 'acessivel' in d, aceita_animais: 'aceita_animais' in d, recursos: separar(d.recursos), necessidades: separar(d.necessidades),
      contato: d.contato || null, observacoes: d.observacoes || null,
    };
    void executar(() => salvarAbrigo(entrada, a?.id, a?.atualizado_em), 'Abrigo salvo.').then((ok) => ok && !a && form.reset());
  };
  const caixa = (nome: string, rotulo: string, marcado?: boolean) => (
    <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md"><input type="checkbox" name={nome} defaultChecked={marcado} className="w-4 h-4" />{rotulo}</label>
  );
  return (
    <form onSubmit={enviar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
      <div className="grid sm:grid-cols-2 gap-gutter-md">
        <Campo rotulo="Nome"><input name="nome" required minLength={3} maxLength={160} defaultValue={a?.nome} className={CAMPO} /></Campo>
        <Campo rotulo="Endereço"><input name="endereco" required minLength={3} maxLength={300} defaultValue={a?.endereco} className={CAMPO} /></Campo>
        <Campo rotulo="Latitude, longitude"><input name="posicao" defaultValue={a && a.lat !== null ? `${a.lat}, ${a.lon}` : ''} placeholder="-31.77, -52.34" pattern="\s*-?\d+(\.\d+)?[,;\s]+-?\d+(\.\d+)?\s*" title="Use ponto nos decimais e vírgula entre os dois números" className={CAMPO} /></Campo>
        <Campo rotulo="Capacidade"><input name="capacidade" type="number" required min="1" max="20000" defaultValue={a?.capacidade} className={CAMPO} /></Campo>
        <Campo rotulo="Situação"><select name="situacao" defaultValue={a?.situacao ?? 'preparando'} className={CAMPO}>{Object.entries(NOME_SITUACAO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></Campo>
        <Campo rotulo="Contato (só para a equipe)"><input name="contato" maxLength={120} defaultValue={a?.contato ?? ''} className={CAMPO} /></Campo>
        <Campo rotulo="Recursos, separados por vírgula"><input name="recursos" defaultValue={a?.recursos.join(', ')} className={CAMPO} /></Campo>
        <Campo rotulo="Necessidades, separadas por vírgula"><input name="necessidades" defaultValue={a?.necessidades.join(', ')} className={CAMPO} /></Campo>
      </div>
      <Campo rotulo="Observações (só para a equipe)"><textarea name="observacoes" rows={2} maxLength={2000} defaultValue={a?.observacoes ?? ''} className={CAMPO} /></Campo>
      <div className="flex flex-wrap gap-gutter-lg">{caixa('acessivel', 'Acessível', a?.acessivel)}{caixa('aceita_animais', 'Aceita animais', a?.aceita_animais)}</div>
      <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>{ocupado ? 'Salvando…' : 'Salvar'}</button>
      <Resultado erro={erro} feito={feito} />
    </form>
  );
}

// ---- Estoque

const NOME_MOVIMENTO: Record<Movimento['tipo'], string> = { doacao: 'Doação recebida', saida: 'Saída para uso', transferencia: 'Transferência' };

function Estoque({ abrigos, itens, onMudou }: { abrigos: Abrigo[]; itens: ItemEstoque[]; onMudou: () => void }) {
  const editor = pode(useAgente(), 'revisao');
  const movimentos = useCarregar(getMovimentos, [JSON.stringify(itens.map((i) => i.quantidade))]);
  const nomeAbrigo = useMemo(() => new Map(abrigos.map((a) => [a.id, a.nome])), [abrigos]);
  const item = (id: number) => itens.find((i) => i.id === id);
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const [tipo, setTipo] = useState<Movimento['tipo']>('doacao');

  const mover = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = campos(e);
    void executar(() => movimentar(Number(d.item), {
      tipo, quantidade: Number(d.quantidade), ...(tipo === 'transferencia' ? { destino_abrigo_id: Number(d.destino) } : { origem_destino: d.detalhe || undefined }),
    }), 'Movimento registrado.').then((ok) => ok && form.reset());
  };
  const criar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = campos(e);
    void executar(() => criarItem({ abrigo_id: Number(d.abrigo), nome: d.nome, unidade: d.unidade, minimo: Number(d.minimo) || 0 }), 'Item criado com estoque zero.').then((ok) => ok && form.reset());
  };
  return (
    <>
      <Resultado erro={erro} feito={feito} />
      <div className="grid lg:grid-cols-12 gap-gutter-lg items-start">
        <section className={`${CLASSE_CARTAO} lg:col-span-7 overflow-x-auto`}>
          <h2 className="font-headline text-title-lg">Em estoque</h2>
          <table className="w-full border-collapse">
            <thead><tr className="border-b border-light-outline-variant">{['Abrigo', 'Item', 'Quantidade', 'Mínimo'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {itens.map((i) => (
                <tr key={i.id}>
                  <td className={TD}>{nomeAbrigo.get(i.abrigo_id)}</td>
                  <td className={TD}>{i.nome}</td>
                  <td className={TD}><span className={NUM}>{qtd(i.quantidade)} {i.unidade}</span> {i.quantidade < i.minimo && <Selo className="bg-risk-prepare text-on-risk-prepare">Abaixo do mínimo</Selo>}</td>
                  <td className={`${TD} ${NUM}`}>{qtd(i.minimo)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {itens.length === 0 && <p className="font-body text-body-md py-gutter-md">Nenhum item cadastrado.</p>}
        </section>
        {editor && (
          <div className="lg:col-span-5 flex flex-col gap-gutter-lg">
            <form onSubmit={mover} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
              <h2 className="font-headline text-title-lg">Registrar movimento</h2>
              <Campo rotulo="Movimento"><select value={tipo} onChange={(e) => setTipo(e.target.value as Movimento['tipo'])} className={CAMPO}>{Object.entries(NOME_MOVIMENTO).map(([v, r]) => <option key={v} value={v}>{r}</option>)}</select></Campo>
              <Campo rotulo="Item"><select name="item" required className={CAMPO}>{itens.map((i) => <option key={i.id} value={i.id}>{i.nome}, {nomeAbrigo.get(i.abrigo_id)} ({qtd(i.quantidade)} {i.unidade})</option>)}</select></Campo>
              <Campo rotulo="Quantidade"><input name="quantidade" type="number" required min="0.01" step="0.01" className={CAMPO} /></Campo>
              {tipo === 'transferencia' ? (
                <Campo rotulo="Para"><select name="destino" required className={CAMPO}>{abrigos.map((a) => <option key={a.id} value={a.id}>{a.nome}</option>)}</select></Campo>
              ) : (
                <Campo rotulo={tipo === 'doacao' ? 'Origem' : 'Destino'} ajuda="Não escreva nome ou telefone de quem doou ou recebeu."><input name="detalhe" maxLength={200} className={CAMPO} /></Campo>
              )}
              <button type="submit" disabled={ocupado || itens.length === 0} className={`${BOTAO.primario} self-start`}>Registrar</button>
            </form>
            <form onSubmit={criar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
              <h2 className="font-headline text-title-lg">Novo item</h2>
              <Campo rotulo="Abrigo"><select name="abrigo" required className={CAMPO}>{abrigos.map((a) => <option key={a.id} value={a.id}>{a.nome}</option>)}</select></Campo>
              <div className="grid grid-cols-3 gap-gutter-sm">
                <Campo rotulo="Nome"><input name="nome" required minLength={2} maxLength={120} className={CAMPO} /></Campo>
                <Campo rotulo="Unidade"><input name="unidade" required maxLength={20} placeholder="un, kg, L" className={CAMPO} /></Campo>
                <Campo rotulo="Mínimo"><input name="minimo" type="number" min="0" step="0.01" className={CAMPO} /></Campo>
              </div>
              <button type="submit" disabled={ocupado} className={`${BOTAO.secundario} self-start`}>Criar item</button>
            </form>
          </div>
        )}
      </div>
      <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
        <div className="flex items-center justify-between gap-gutter-sm">
          <h2 className="font-headline text-title-lg">Movimentos</h2>
          <button type="button" className={BOTAO.secundario} onClick={() => baixarCsv('estoque-movimentos', ['quando', 'abrigo', 'item', 'movimento', 'quantidade', 'saldo', 'unidade', 'origem_destino', 'registrado_por'],
            (movimentos.dados ?? []).map((m) => { const i = item(m.item_id); return [m.quando, i && nomeAbrigo.get(i.abrigo_id), i?.nome, NOME_MOVIMENTO[m.tipo], m.quantidade, m.saldo, i?.unidade, m.origem_destino, m.agente_nome]; }))}>Baixar CSV</button>
        </div>
        <table className="w-full border-collapse min-w-[720px]">
          <thead><tr className="border-b border-light-outline-variant">{['Quando', 'Item', 'Movimento', 'Quantidade', 'Saldo', 'Por'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-surface-variant">
            {(movimentos.dados ?? []).slice(0, 100).map((m) => {
              const i = item(m.item_id);
              return (
                <tr key={m.id}>
                  <td className={`${TD} whitespace-nowrap`}>{fmtDataHora(m.quando)}</td>
                  <td className={TD}>{i?.nome}<span className="block text-label-md text-light-on-surface-variant">{i && nomeAbrigo.get(i.abrigo_id)}</span></td>
                  <td className={TD}>{NOME_MOVIMENTO[m.tipo]}{m.origem_destino && <span className="block text-label-md text-light-on-surface-variant">{m.origem_destino}</span>}</td>
                  <td className={`${TD} ${NUM}`}>{m.quantidade > 0 ? '+' : ''}{qtd(m.quantidade)}</td>
                  <td className={`${TD} ${NUM}`}>{qtd(m.saldo)}</td>
                  <td className={TD}>{m.agente_nome}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </section>
    </>
  );
}

// ---- Voluntários

function Voluntarios({ abrigos, voluntarios, onMudou }: { abrigos: Abrigo[]; voluntarios: Voluntario[]; onMudou: () => void }) {
  const editor = pode(useAgente(), 'revisao');
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const enviar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = campos(e);
    void executar(() => salvarVoluntario({ nome: d.nome, contato: d.contato || null, habilidades: separar(d.habilidades), dirige: 'dirige' in d, disponivel: true, abrigo_id: Number(d.abrigo) || null }), 'Cadastro salvo.').then((ok) => ok && form.reset());
  };
  const mudar = (v: Voluntario, troca: Partial<Voluntario>) => {
    const { id, ficticio: _, ...dados } = { ...v, ...troca };
    void executar(() => salvarVoluntario(dados, id), 'Cadastro salvo.');
  };
  const opcoes = <><option value="">Nenhum</option>{abrigos.map((a) => <option key={a.id} value={a.id}>{a.nome}</option>)}</>;
  return (
    <>
      <Resultado erro={erro} feito={feito} />
      <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
        <table className="w-full border-collapse min-w-[720px]">
          <thead><tr className="border-b border-light-outline-variant">{['Nome', 'Contato', 'Habilidades', 'Abrigo', 'Disponível'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-surface-variant">
            {voluntarios.map((v) => (
              <tr key={v.id}>
                <td className={TD}>{v.nome}</td>
                <td className={TD}>{v.contato ?? '—'}</td>
                <td className={TD}>{[...v.habilidades, ...(v.dirige ? ['dirige'] : [])].join(', ') || '—'}</td>
                <td className={TD}><select aria-label={`Abrigo de ${v.nome}`} disabled={!editor || ocupado} value={v.abrigo_id ?? ''} onChange={(e) => mudar(v, { abrigo_id: Number(e.target.value) || null })} className={CAMPO}>{opcoes}</select></td>
                <td className={TD}><input type="checkbox" aria-label={`${v.nome} disponível`} disabled={!editor || ocupado} checked={v.disponivel} onChange={(e) => mudar(v, { disponivel: e.target.checked })} className="w-5 h-5 mt-gutter-sm" /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {voluntarios.length === 0 && <p className="font-body text-body-md py-gutter-md">Nenhuma pessoa cadastrada.</p>}
      </section>
      {editor && (
        <form onSubmit={enviar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
          <h2 className="font-headline text-title-lg">Cadastrar pessoa voluntária</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
            <Campo rotulo="Nome"><input name="nome" required minLength={2} maxLength={120} className={CAMPO} /></Campo>
            <Campo rotulo="Contato" ajuda="Só perfis de revisão em diante veem."><input name="contato" maxLength={120} className={CAMPO} /></Campo>
            <Campo rotulo="Habilidades, separadas por vírgula"><input name="habilidades" className={CAMPO} /></Campo>
            <Campo rotulo="Abrigo"><select name="abrigo" className={CAMPO}>{opcoes}</select></Campo>
          </div>
          <label className="inline-flex items-center gap-gutter-sm min-h-11 font-body text-body-md"><input type="checkbox" name="dirige" className="w-4 h-4" />Dirige e pode fazer transporte</label>
          <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>Cadastrar</button>
        </form>
      )}
    </>
  );
}

// ---- Transportes

function Transportes({ abrigos, voluntarios, transportes, onMudou }: { abrigos: Abrigo[]; voluntarios: Voluntario[]; transportes: Transporte[]; onMudou: () => void }) {
  const editor = pode(useAgente(), 'revisao');
  const ocorrencias = useCarregar(getOcorrencias, []);
  const { ocupado, erro, feito, executar } = useAcao(onMudou);
  const ocupados = new Set(transportes.filter((t) => t.situacao === 'designado' || t.situacao === 'em_rota').map((t) => t.voluntario_id));
  const motoristas = voluntarios.filter((v) => v.dirige && v.disponivel && !ocupados.has(v.id));
  const nome = (id: number) => abrigos.find((a) => a.id === id)?.nome;
  const enviar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = campos(e);
    void executar(() => pedirTransporte({ origem: d.origem, abrigo_id: Number(d.abrigo), ocorrencia_id: Number(d.ocorrencia) || undefined, pessoas: Number(d.pessoas), precisa_acessivel: 'acessivel' in d, com_animais: 'animais' in d }), 'Transporte pedido.').then((ok) => ok && form.reset());
  };
  const passo = (t: Transporte, situacao: Transporte['situacao'], rotulo: string, tipo: ReactNode = null) => (
    <button type="button" disabled={ocupado} className={tipo ? BOTAO.primario : BOTAO.secundario} onClick={() => void executar(() => mudarTransporte(t.id, situacao), `Transporte #${t.id}: ${NOME_TRANSPORTE[situacao].toLowerCase()}.`)}>{rotulo}</button>
  );
  return (
    <>
      <Resultado erro={erro} feito={feito} />
      {editor && (
        <form onSubmit={enviar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
          <h2 className="font-headline text-title-lg">Pedir transporte</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
            <Campo rotulo="Buscar em"><input name="origem" required minLength={3} maxLength={300} className={CAMPO} /></Campo>
            <Campo rotulo="Levar para"><select name="abrigo" required className={CAMPO}>{abrigos.filter((a) => a.situacao === 'aberto').map((a) => <option key={a.id} value={a.id}>{a.nome} ({a.vagas} vagas)</option>)}</select></Campo>
            <Campo rotulo="Pessoas"><input name="pessoas" type="number" required min="1" max="200" className={CAMPO} /></Campo>
            <Campo rotulo="Ocorrência"><select name="ocorrencia" className={CAMPO}><option value="">Nenhuma</option>{(ocorrencias.dados ?? []).filter(aberta).map((o) => <option key={o.id} value={o.id}>#{o.id} {o.descricao?.slice(0, 40)}</option>)}</select></Campo>
          </div>
          <div className="flex flex-wrap gap-gutter-lg font-body text-body-md">
            <label className="inline-flex items-center gap-gutter-sm min-h-11"><input type="checkbox" name="acessivel" className="w-4 h-4" />Precisa de acessibilidade</label>
            <label className="inline-flex items-center gap-gutter-sm min-h-11"><input type="checkbox" name="animais" className="w-4 h-4" />Leva animais</label>
          </div>
          <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>Pedir</button>
        </form>
      )}
      {transportes.length === 0 ? <Vazio icone="airport_shuttle" titulo="Nenhum transporte pedido" /> : (
        <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
          <table className="w-full border-collapse min-w-[820px]">
            <thead><tr className="border-b border-light-outline-variant">{['Pedido', 'De', 'Para', 'Pessoas', 'Situação', 'Próximo passo'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
            <tbody className="divide-y divide-light-surface-variant">
              {transportes.map((t) => (
                <tr key={t.id}>
                  <td className={TD}>#{t.id}<span className="block text-label-md text-light-on-surface-variant">{fmtDataHora(t.criado_em)}</span></td>
                  <td className={TD}>{t.origem}{t.ocorrencia_id && ` (ocorrência #${t.ocorrencia_id})`}</td>
                  <td className={TD}>{nome(t.abrigo_id)}</td>
                  <td className={TD}>{t.pessoas}{t.precisa_acessivel && ', acessível'}{t.com_animais && ', com animais'}</td>
                  <td className={TD}>{NOME_TRANSPORTE[t.situacao]}<span className="block text-label-md text-light-on-surface-variant">{voluntarios.find((v) => v.id === t.voluntario_id)?.nome}</span></td>
                  <td className={TD}>
                    {editor && (
                      <div className="flex flex-wrap gap-gutter-xs">
                        {t.situacao === 'pedido' && (
                          <select aria-label={`Motorista do transporte ${t.id}`} disabled={ocupado} value="" onChange={(e) => void executar(() => mudarTransporte(t.id, 'designado', Number(e.target.value)), 'Motorista definido.')} className={CAMPO}>
                            <option value="" disabled>{motoristas.length ? 'Escolher motorista' : 'Nenhum motorista livre'}</option>
                            {motoristas.map((v) => <option key={v.id} value={v.id}>{v.nome}</option>)}
                          </select>
                        )}
                        {t.situacao === 'designado' && passo(t, 'em_rota', 'Saiu', true)}
                        {t.situacao === 'em_rota' && passo(t, 'concluido', 'Chegou ao abrigo', true)}
                        {['pedido', 'designado', 'em_rota'].includes(t.situacao) && passo(t, 'cancelado', 'Cancelar')}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
    </>
  );
}
