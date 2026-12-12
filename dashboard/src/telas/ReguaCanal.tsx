import { useState, type FormEvent } from 'react';

import { CLASSE_CARTAO } from '../components/Cartao';
import { useCarregar } from '../hooks/useCarregar';
import { fmtDataHora, fmtMetros } from '../lib/formato';
import { ErroApi, getHistoricoRegua, informarRegua, type ReguaEntrada } from '../services/api';

const CLASSE_ROTULO = 'font-headline text-label-sm text-light-on-surface-variant';
const CLASSE_CAMPO =
  'min-h-10 w-full rounded border border-light-outline bg-light-surface-container-lowest px-gutter-md py-gutter-xs font-body text-body-md text-light-on-surface';

/** "2026-12-12T08:05" no horário local do navegador (valor de <input type="datetime-local">). */
function agoraLocal(): string {
  const d = new Date();
  d.setSeconds(0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

type Props = { onRegistrada: () => void };

/** Formulário da régua do Canal São Gonçalo (POST /regua) e as últimas leituras. */
export function ReguaCanal({ onRegistrada }: Props) {
  const leituras = useCarregar(() => getHistoricoRegua(30), []);
  const [nivel, setNivel] = useState('');
  const [medidoEm, setMedidoEm] = useState(agoraLocal);
  const [fonte, setFonte] = useState('Defesa Civil');
  const [observacao, setObservacao] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setErro(null);
    setOk(null);
    const valor = Number(nivel.replace(',', '.'));
    if (!(valor > 0 && valor < 10) || Math.abs(Math.round(valor * 100) - valor * 100) > 1e-6) {
      return setErro('Nível: um número entre 0 e 10 m, com até 2 casas decimais (ex.: 2,35).');
    }
    if (!fonte.trim()) return setErro('Informe a fonte da leitura.');
    const quando = medidoEm ? new Date(medidoEm) : null;
    if (quando && Number.isNaN(quando.getTime())) return setErro('Data e hora inválidas.');
    if (quando && quando.getTime() > Date.now() + 5 * 60_000) return setErro('A data e hora não podem estar no futuro.');

    const entrada: ReguaEntrada = { nivel_m: valor, fonte: fonte.trim() };
    if (quando) entrada.medido_em = quando.toISOString();
    if (observacao.trim()) entrada.observacao = observacao.trim();
    setEnviando(true);
    try {
      const leitura = await informarRegua(entrada);
      setOk(`Leitura registrada: ${fmtMetros(leitura.nivel_m)} em ${fmtDataHora(leitura.medido_em)}.`);
      setNivel('');
      setObservacao('');
      setMedidoEm(agoraLocal());
      leituras.recarregar();
      onRegistrada();
    } catch (falha) {
      setErro(falha instanceof ErroApi ? falha.message : String(falha));
    } finally {
      setEnviando(false);
    }
  };

  const ultimas = [...(leituras.dados ?? [])].reverse();

  return (
    <>
      <div className="flex flex-col gap-gutter-xs">
        <h1 className="font-headline text-headline-lg text-light-on-surface">Régua do canal</h1>
        <p className="font-body text-body-md text-light-on-surface-variant">
          Leitura da régua do Canal São Gonçalo informada pela Defesa Civil.
        </p>
      </div>

      <div
        role="note"
        className="w-full rounded-md bg-light-surface-container-low border border-light-outline-variant px-gutter-lg py-gutter-sm flex items-center gap-gutter-sm"
      >
        <span className="material-symbols-outlined text-title-lg shrink-0 text-light-primary" aria-hidden="true">
          info
        </span>
        <span className="font-headline text-title-md text-light-on-surface">
          A nova régua entra na próxima rodada do modelo (diária às 08h23 ou manual pelo GitHub Actions).
        </span>
      </div>

      <section className="grid grid-cols-12 gap-gutter-lg items-start">
        <form onSubmit={enviar} className={`${CLASSE_CARTAO} col-span-5 flex flex-col gap-gutter-md`}>
          <h2 className="font-headline text-title-lg text-light-on-surface">Registrar leitura</h2>
          <label className="flex flex-col gap-gutter-xs">
            <span className={CLASSE_ROTULO}>Nível (metros)</span>
            <input
              required
              type="number"
              inputMode="decimal"
              step="0.01"
              min="0.01"
              max="9.99"
              value={nivel}
              onChange={(e) => setNivel(e.target.value)}
              placeholder="2,35"
              className={`${CLASSE_CAMPO} font-mono`}
            />
          </label>
          <label className="flex flex-col gap-gutter-xs">
            <span className={CLASSE_ROTULO}>Data e hora da leitura</span>
            <input
              type="datetime-local"
              value={medidoEm}
              onChange={(e) => setMedidoEm(e.target.value)}
              className={CLASSE_CAMPO}
            />
          </label>
          <label className="flex flex-col gap-gutter-xs">
            <span className={CLASSE_ROTULO}>Fonte</span>
            <input required maxLength={120} value={fonte} onChange={(e) => setFonte(e.target.value)} className={CLASSE_CAMPO} />
          </label>
          <label className="flex flex-col gap-gutter-xs">
            <span className={CLASSE_ROTULO}>Observação (opcional)</span>
            <textarea
              rows={3}
              maxLength={500}
              value={observacao}
              onChange={(e) => setObservacao(e.target.value)}
              className={`${CLASSE_CAMPO} py-gutter-sm`}
            />
          </label>
          {erro && (
            <p role="alert" className="font-body text-body-md text-light-error">
              {erro}
            </p>
          )}
          {ok && (
            <p role="status" className="rounded bg-risk-normal-container text-on-risk-normal-container px-gutter-md py-gutter-sm font-headline text-label-md">
              {ok}
            </p>
          )}
          <div>
            <button
              type="submit"
              disabled={enviando}
              className="min-h-10 px-gutter-md py-gutter-xs bg-light-primary text-light-on-primary rounded font-headline text-label-md hover:bg-light-primary-container disabled:opacity-60"
            >
              {enviando ? 'Enviando…' : 'Registrar régua'}
            </button>
          </div>
        </form>

        <article className={`${CLASSE_CARTAO} col-span-7 flex flex-col gap-gutter-md`}>
          <h2 className="font-headline text-title-lg text-light-on-surface">Últimas leituras (30 dias)</h2>
          {leituras.carregando && !leituras.dados && <div className="h-40 rounded bg-light-surface-container-low animate-pulse" />}
          {leituras.erro && (
            <p className="font-body text-body-md text-light-on-surface-variant">
              Não foi possível carregar as leituras: {leituras.erro.message}
            </p>
          )}
          {leituras.dados && ultimas.length === 0 && (
            <p className="font-body text-body-md text-light-on-surface-variant">Nenhuma leitura nos últimos 30 dias.</p>
          )}
          {ultimas.length > 0 && (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-light-outline-variant text-light-on-surface-variant">
                  <th className="py-gutter-sm pr-gutter-md font-headline text-label-md">Data e hora</th>
                  <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Nível</th>
                  <th className="py-gutter-sm px-gutter-md font-headline text-label-md">Fonte</th>
                  <th className="py-gutter-sm pl-gutter-md font-headline text-label-md">Observação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-light-surface-variant">
                {ultimas.map((l) => (
                  <tr key={l.id}>
                    <td className="py-gutter-sm pr-gutter-md font-mono text-mono-md tabular-nums">{fmtDataHora(l.medido_em)}</td>
                    <td className="py-gutter-sm px-gutter-md font-mono text-mono-md tabular-nums">{fmtMetros(l.nivel_m)}</td>
                    <td className="py-gutter-sm px-gutter-md font-body text-body-md">{l.fonte}</td>
                    <td className="py-gutter-sm pl-gutter-md font-body text-body-md text-light-on-surface-variant">
                      {l.observacao ?? '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </article>
      </section>
    </>
  );
}
