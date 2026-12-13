import { useState, type FormEvent } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { Cabecalho, Campo, Carga, Recado, Vazio } from '../components/ui';
import { useAcao } from '../hooks/useAcao';
import { useCarregar } from '../hooks/useCarregar';
import { BOTAO, CAMPO, TD, TH } from '../lib/estilos';
import { fmtDataHora } from '../lib/formato';
import { NOME_PERFIL, pode, useAgente, type Perfil } from '../lib/sessao';
import { getSistema } from '../services/central';
import { criarAgente, getAgentes, getConfiguracoes, mudarAgente, mudarConfiguracao, type AgenteLista, type Configuracao } from '../services/operacoes';

const PERFIS = Object.keys(NOME_PERFIL) as Perfil[];
const O_QUE_FAZ: Record<Perfil, string> = {
  consulta: 'Vê tudo, menos contatos. Não muda nada.',
  revisao: 'Revisa previsões, prepara avisos, atende ocorrências e cuida dos abrigos.',
  publicacao: 'Também publica e retira mapa e avisos.',
  administracao: 'Também cuida de agentes, configurações e do modelo.',
};
const opcoes = PERFIS.map((p) => <option key={p} value={p}>{NOME_PERFIL[p]}</option>);

export function Agentes() {
  const eu = useAgente();
  return (
    <>
      <Cabecalho titulo="Agentes" texto="Quem entra na central e o que pode fazer. A permissão é conferida pela API em cada pedido." />
      <dl className="grid sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md">
        {PERFIS.map((p) => <div key={p} className={CLASSE_CARTAO}><dt className="font-headline text-title-md">{NOME_PERFIL[p]}</dt><dd className="font-body text-body-md">{O_QUE_FAZ[p]}</dd></div>)}
      </dl>
      {pode(eu, 'administracao') ? <ListaAgentes eu={eu.id} /> : <Vazio icone="lock" titulo="Só a administração vê a lista">Seu perfil é {NOME_PERFIL[eu.perfil]}.</Vazio>}
    </>
  );
}

function ListaAgentes({ eu }: { eu: number }) {
  const carga = useCarregar(getAgentes, []);
  const { ocupado, erro, feito, executar } = useAcao(carga.recarregar);
  const [trocando, setTrocando] = useState<number | null>(null);
  const criar = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const form = e.currentTarget;
    const d = Object.fromEntries(new FormData(form)) as { usuario: string; nome: string; perfil: Perfil; senha: string };
    void executar(() => criarAgente(d), 'Agente criado.').then((ok) => ok && form.reset());
  };
  const trocarSenha = (e: FormEvent<HTMLFormElement>, a: AgenteLista) => {
    e.preventDefault();
    const senha = String(new FormData(e.currentTarget).get('senha'));
    void executar(() => mudarAgente(a.id, { senha }), `Senha de ${a.nome} trocada. As sessões abertas foram encerradas.`).then((ok) => ok && setTrocando(null));
  };
  return (
    <Carga carga={carga}>
      {erro && <Recado tom="erro">{erro}</Recado>}
      {feito && <Recado tom="ok">{feito}</Recado>}
      <section className={`${CLASSE_CARTAO} overflow-x-auto`}>
        <table className="w-full border-collapse min-w-[760px]">
          <thead><tr className="border-b border-light-outline-variant">{['Nome', 'Usuário', 'Perfil', 'Ativo', 'Senha'].map((c) => <th key={c} className={TH}>{c}</th>)}</tr></thead>
          <tbody className="divide-y divide-light-surface-variant">
            {(carga.dados ?? []).map((a) => (
              <tr key={a.id}>
                <td className={TD}>{a.nome}{a.id === eu && ' (você)'}</td>
                <td className={`${TD} font-mono`}>{a.usuario}</td>
                <td className={TD}><select aria-label={`Perfil de ${a.nome}`} disabled={ocupado || a.id === eu} value={a.perfil} onChange={(e) => void executar(() => mudarAgente(a.id, { perfil: e.target.value as Perfil }), 'Perfil mudado.')} className={CAMPO}>{opcoes}</select></td>
                <td className={TD}><input type="checkbox" aria-label={`${a.nome} ativo`} disabled={ocupado || a.id === eu} checked={a.ativo} onChange={(e) => void executar(() => mudarAgente(a.id, { ativo: e.target.checked }), e.target.checked ? 'Agente ativado.' : 'Agente desativado e sessões encerradas.')} className="w-5 h-5 mt-gutter-sm" /></td>
                <td className={TD}>
                  {trocando === a.id ? (
                    <form onSubmit={(e) => trocarSenha(e, a)} className="flex gap-gutter-xs">
                      <input name="senha" type="password" autoComplete="new-password" required minLength={8} autoFocus aria-label="Senha nova" placeholder="8 letras ou mais" className={CAMPO} />
                      <button type="submit" disabled={ocupado} className={BOTAO.primario}>Trocar</button>
                    </form>
                  ) : <button type="button" className={BOTAO.secundario} onClick={() => setTrocando(a.id)}>Trocar senha</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <form onSubmit={criar} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-md`}>
        <h2 className="font-headline text-title-lg">Novo agente</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
          <Campo rotulo="Nome"><input name="nome" required minLength={2} maxLength={120} className={CAMPO} /></Campo>
          <Campo rotulo="Usuário" ajuda="Letras minúsculas, números, ponto e hífen."><input name="usuario" required minLength={3} maxLength={60} pattern="[a-z0-9._\-]+" autoComplete="off" className={CAMPO} /></Campo>
          <Campo rotulo="Perfil"><select name="perfil" className={CAMPO}>{opcoes}</select></Campo>
          <Campo rotulo="Senha inicial" ajuda="8 letras ou mais."><input name="senha" type="password" autoComplete="new-password" required minLength={8} className={CAMPO} /></Campo>
        </div>
        <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>Criar agente</button>
      </form>
    </Carga>
  );
}

export function Configuracoes({ onMudou }: { onMudou: () => void }) {
  const eu = useAgente();
  const admin = pode(eu, 'administracao');
  const carga = useCarregar(() => Promise.all([getConfiguracoes(), getSistema()]), []);
  const [lista, sistema] = carga.dados ?? [[], null];
  return (
    <>
      <Cabecalho titulo="Configurações" texto={admin ? 'Ajustes do painel. Cada mudança fica no histórico.' : 'Só a administração muda estes valores.'} />
      <Carga carga={carga}>
        <section className="grid lg:grid-cols-3 gap-gutter-lg items-start">
          {lista.map((c) => <Ajuste key={`${c.chave}-${c.valor}`} c={c} editavel={admin} onMudou={() => { carga.recarregar(); onMudou(); }} />)}
        </section>
        <section className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
          <h2 className="font-headline text-title-lg">Definido no servidor</h2>
          <dl className="font-body text-body-md grid sm:grid-cols-[16rem_1fr] gap-gutter-xs">
            <dt>Modo</dt><dd>{sistema?.demo ? 'Demonstração local (SQLite)' : 'Servidor'}</dd>
            <dt>Modelo mostrado</dt><dd>{sistema?.versao_exibida}</dd>
            <dt>Envio de avisos</dt><dd>Simulado: aparece no app local, sem notificação, SMS ou ligação</dd>
            <dt>Limpeza dos mapas antigos</dt><dd>Depois de 30 dias, sem tocar em revisões, histórico e pares do aprendizado</dd>
          </dl>
        </section>
      </Carga>
    </>
  );
}

function Ajuste({ c, editavel, onMudou }: { c: Configuracao; editavel: boolean; onMudou: () => void }) {
  const { ocupado, erro, executar } = useAcao(onMudou);
  const [valor, setValor] = useState(String(c.valor));
  return (
    <form onSubmit={(e) => { e.preventDefault(); void executar(() => mudarConfiguracao(c.chave, Number(valor)), 'Salvo'); }} className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
      <Campo rotulo={c.rotulo} ajuda={`De ${c.minimo} a ${c.maximo} ${c.unidade}. Padrão: ${c.padrao}.`}>
        <input type="number" required min={c.minimo} max={c.maximo} disabled={!editavel} value={valor} onChange={(e) => setValor(e.target.value)} className={CAMPO} />
      </Campo>
      {c.alterada_por && <p className="font-body text-label-md">Mudado por {c.alterada_por} em {fmtDataHora(c.alterada_em)}</p>}
      {erro && <Recado tom="erro">{erro}</Recado>}
      {editavel && Number(valor) !== c.valor && <button type="submit" disabled={ocupado} className={`${BOTAO.primario} self-start`}>Salvar</button>}
    </form>
  );
}
