import { useAgora } from '../hooks/useAgora';
import { useCarregar } from '../hooks/useCarregar';
import { useAtualizar } from '../hooks/useNovidades';
import { avisosAVencer } from '../lib/avisos';
import { fmtDataHora } from '../lib/formato';
import type { Aviso } from '../services/api';
import { getDiques } from '../services/monitoramento';
import type { ResumoOperacoes } from '../services/operacoes';
import { CLASSE_CARTAO } from './Cartao';

type Item = { icone: string; titulo: string; texto: string; href: string; acao: string; urgente?: boolean };
const plural = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;

/** O que espera uma pessoa agora, do mais urgente para o menos. Nada pendente: diz isso. */
export function PrecisaDeVoce({ pendentes, operacoes, avisos }: { pendentes: number; operacoes: ResumoOperacoes | null; avisos: Aviso[] | null }) {
  const agora = useAgora();
  const diques = useCarregar(getDiques, []);
  useAtualizar(diques.recarregar);
  const vencendo = avisosAVencer(avisos ?? [], agora.getTime());
  const sos = operacoes?.sos_sem_responsavel ?? 0;

  const itens: Item[] = [];
  if (sos > 0) itens.push({ icone: 'sos', titulo: plural(sos, 'pedido de socorro sem responsável', 'pedidos de socorro sem responsável'), texto: 'Alguém precisa assumir o atendimento.', href: '#ocorrencias', acao: 'Assumir', urgente: true });
  if (vencendo.length > 0) itens.push({ icone: 'schedule', titulo: plural(vencendo.length, 'aviso perto de vencer', 'avisos perto de vencer'), texto: `O primeiro sai do app em ${fmtDataHora(vencendo[0].expira_em)}. Renove se o risco continuar.`, href: '#avisos-publicados', acao: 'Ver avisos' });
  if (diques.dados?.vigente.cenario === 'G') itens.push({ icone: 'water_damage', titulo: 'Diques sem estado informado', texto: 'Sem isso, não dá para saber qual dos cenários vale.', href: '#diques', acao: 'Informar' });
  if (pendentes > 0) itens.push({ icone: 'fact_check', titulo: plural(pendentes, 'previsão aguardando decisão', 'previsões aguardando decisão'), texto: 'Aprovar ainda não publica.', href: '#validar-previsoes', acao: 'Decidir' });

  const incompleto = [operacoes === null && 'pedidos de socorro', avisos === null && 'avisos', diques.erro && !diques.dados && 'diques'].filter(Boolean);
  const carregando = diques.dados === null && !diques.erro;
  return (
    <section aria-labelledby="t-precisa" className={`${CLASSE_CARTAO} flex flex-col gap-gutter-sm`}>
      <h2 id="t-precisa" className="font-headline text-headline-md text-light-on-surface">O que precisa de você agora</h2>
      {itens.length === 0 && !carregando && incompleto.length === 0 && (
        <p className="font-body text-body-lg flex items-center gap-gutter-sm"><span className="material-symbols-outlined text-risk-normal" aria-hidden="true">check_circle</span>Nada esperando por você.</p>
      )}
      <ul className="divide-y divide-light-surface-variant">
        {itens.map((i) => (
          <li key={i.href} className="py-gutter-sm flex flex-wrap items-center gap-gutter-md">
            <span className={`material-symbols-outlined text-headline-md ${i.urgente ? 'text-risk-evacuate' : 'text-light-primary'}`} aria-hidden="true">{i.icone}</span>
            <span className="grow basis-56 min-w-0">
              <strong className="block font-headline text-title-md text-light-on-surface">{i.titulo}</strong>
              <span className="font-body text-body-md text-light-on-surface-variant">{i.texto}</span>
            </span>
            <a href={i.href} aria-label={`${i.acao}: ${i.titulo}`} className={`min-h-11 px-gutter-md rounded font-headline text-label-md inline-flex items-center focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-light-primary ${i.urgente ? 'bg-risk-evacuate text-on-risk-evacuate hover:opacity-90' : 'border border-light-primary text-light-primary hover:bg-light-surface-container'}`}>{i.acao}</a>
          </li>
        ))}
      </ul>
      {incompleto.length > 0 && <p role="status" className="font-body text-body-md text-light-on-surface-variant">Ainda sem dados de: {incompleto.join(', ')}.</p>}
    </section>
  );
}
