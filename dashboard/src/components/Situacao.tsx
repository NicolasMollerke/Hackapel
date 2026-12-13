import { NOME_REFERENCIA, rotuloCenario } from '../lib/cenarios';
import { fmtMetros } from '../lib/formato';
import { casas, classificar, COTA_ATENCAO, emBairros, NOME_CLASSE, PICO_2024, pior, piorQueD, type Classe } from '../lib/situacao';
import type { CodigoCenario } from '../services/api';
import type { Rodada } from '../services/central';
import { Ajuda } from './Ajuda';
import type { Bairros } from './CartaoPrazo';

const VISUAL: Record<Classe, { icone: string; classe: string }> = {
  normal: { icone: 'check_circle', classe: 'bg-risk-normal-container text-on-risk-normal-container border-risk-normal' },
  atencao: { icone: 'warning', classe: 'bg-risk-attention-container text-on-risk-attention-container border-risk-attention' },
  alerta: { icone: 'error', classe: 'bg-risk-prepare-container text-on-risk-prepare-container border-risk-prepare' },
  emergencia: { icone: 'emergency', classe: 'bg-risk-evacuate text-on-risk-evacuate border-risk-evacuate' },
};

/** A situação em uma frase: nível, classificação e o que acontece com e sem a proteção nos próximos 3 dias. */
export function Situacao({ rodada, informado, bairros }: { rodada: Rodada; informado: CodigoCenario | null; bairros: Bairros }) {
  const medido = rodada.execucao.regua_m === null ? null : Number(rodada.execucao.regua_m);
  const referencia = rodada.execucao.referencia;
  const cota = rodada.cota_atencao_m ?? COTA_ATENCAO;
  const classe = classificar(medido, rodada.horizontes, referencia, cota);
  const { icone, classe: cor } = VISUAL[classe];
  const com = pior(rodada.horizontes, 'A');
  const sem = pior(rodada.horizontes, 'D');
  const agora = informado && informado !== 'A' && informado !== 'D' ? pior(rodada.horizontes, informado) : null;
  const semBombas = Math.max(0, ...rodada.horizontes.filter((h) => h.horizonte_horas <= 72).map((h) => piorQueD(h) ?? 0));
  const nBairros = (p: typeof com, c: CodigoCenario) => (p ? (bairros[p.h.cenarios[c]!.previsao_id]?.length ?? null) : null);
  return (
    <section aria-label="Situação" className={`rounded-md border-2 p-gutter-lg flex items-start gap-gutter-md ${cor}`}>
      <span className="material-symbols-outlined text-display-lg-mobile shrink-0" aria-hidden="true">{icone}</span>
      <div className="flex flex-col gap-gutter-sm min-w-0">
        <p className="font-headline text-headline-md">{NOME_CLASSE[classe]}</p>
        <p className="font-body text-body-lg">
          Canal em {fmtMetros(medido)}{classe === 'normal' ? ', normal' : ''}.{' '}
          {agora && `No estado informado agora (${rotuloCenario(informado)}), ${casas(agora.casas)}${emBairros(nBairros(agora, informado!))}. `}
          {com && (com.casas < 1 ? 'Nenhuma área em risco se a proteção funcionar. ' : `Se a proteção funcionar, ${casas(com.casas)}${emBairros(nBairros(com, 'A'))}. `)}
          {sem && (sem.casas < 1 ? 'Mesmo se um dique falhar, nenhuma casa em risco.' : `Se um dique falhar, até ${casas(sem.casas)}${emBairros(nBairros(sem, 'D'))}.`)}
          {semBombas > 0 && ` Se as bombas também pararem, até ${casas(semBombas)}.`}
        </p>
        <p className="font-body text-body-md flex flex-wrap items-center gap-gutter-sm">
          Agora e próximos 3 dias.
          <Ajuda sobre="a classificação">
            Normal: o nível e a faixa prevista ficam abaixo de {fmtMetros(cota)}, a cota de atenção do modelo. Atenção: o limite alto da faixa passa dela. Alerta: o nível medido ou provável passa dela. Emergência: chega a {fmtMetros(PICO_2024[referencia ?? 'porto'])}, o pico de maio de 2024{referencia && referencia !== 'porto' ? ` equivalente na régua ${NOME_REFERENCIA[referencia]}` : ' na régua do Porto'}.
          </Ajuda>
        </p>
      </div>
    </section>
  );
}
