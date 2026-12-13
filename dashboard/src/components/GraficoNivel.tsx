import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';

import { rotuloHoras } from '../lib/cenarios';
import { FUSO, fmtDataHora, fmtMetros, fmtNivel, numero } from '../lib/formato';
import type { Leitura } from '../services/api';
import type { HorizonteRodada } from '../services/central';

const H = 3_600_000;
const TINTA = '#001835';
const FAIXA = '#ADC8F5';
const APOIO = '#4F525A';
const MARGEM = { topo: 18, dir: 14, baixo: 28, esq: 46 };
const dia = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit' });

type Ponto = { t: number; v: number; p05?: number; p95?: number; h?: number };
type Linha = { valor: number; rotulo: string };
type Props = {
  leituras: Leitura[];
  horizontes?: HorizonteRodada[];
  /** Só níveis da mesma régua das leituras. */
  linhas?: Linha[];
  marcado?: number; // horizonte em destaque, em horas
  altura?: number;
};

/** Nível medido (linha cheia), mediana prevista (tracejada) e faixa P05–P95, em escala de tempo real. */
export function GraficoNivel({ leituras, horizontes = [], linhas = [], marcado, altura = 280 }: Props) {
  const caixaRef = useRef<HTMLDivElement>(null);
  const [largura, setLargura] = useState(640);
  const [ativo, setAtivo] = useState<number | null>(null);

  useEffect(() => {
    if (!caixaRef.current) return;
    const obs = new ResizeObserver(([e]) => setLargura(Math.max(280, Math.round(e.contentRect.width))));
    obs.observe(caixaRef.current);
    return () => obs.disconnect();
  }, []);

  const medidos: Ponto[] = leituras
    .filter((l) => l.qualidade !== 'suspeita')
    .map((l) => ({ t: Date.parse(l.medido_em), v: numero(l.nivel_m) ?? NaN }))
    .filter((p) => Number.isFinite(p.v))
    .sort((a, b) => a.t - b.t);
  const previstos: Ponto[] = horizontes
    .filter((h) => h.alvo_em && h.nivel.p50 !== null)
    .map((h) => ({ t: Date.parse(h.alvo_em!), v: h.nivel.p50!, p05: h.nivel.p05 ?? undefined, p95: h.nivel.p95 ?? undefined, h: h.horizonte_horas }));
  const todos = [...medidos, ...previstos.filter((p) => p.h !== 0)].sort((a, b) => a.t - b.t);
  if (todos.length === 0) {
    return <p className="font-body text-body-md text-light-on-surface-variant py-gutter-xl">Nenhuma medição neste período.</p>;
  }

  const t0 = todos[0].t;
  const t1 = Math.max(todos[todos.length - 1].t, t0 + H);
  const valores = [...todos.flatMap((p) => [p.v, p.p05 ?? p.v, p.p95 ?? p.v]), ...linhas.map((l) => l.valor)];
  const [min, max] = [Math.min(...valores), Math.max(...valores)];
  const folga = Math.max(0.05, (max - min) * 0.08);
  const [lo, hi] = [min - folga, max + folga];
  const x = (t: number) => MARGEM.esq + ((t - t0) / (t1 - t0)) * (largura - MARGEM.esq - MARGEM.dir);
  const y = (v: number) => MARGEM.topo + ((hi - v) / (hi - lo)) * (altura - MARGEM.topo - MARGEM.baixo);

  const passo = [0.1, 0.2, 0.25, 0.5, 1].find((p) => (hi - lo) / p <= 5) ?? 2;
  const grade: number[] = [];
  for (let v = Math.ceil(lo / passo) * passo; v <= hi; v += passo) grade.push(Math.round(v * 100) / 100);
  const dias = Math.max(1, Math.ceil((t1 - t0) / (24 * H) / Math.max(2, Math.floor(largura / 90))));
  const marcas: number[] = [];
  const meiaNoite = new Date(t0);
  meiaNoite.setHours(24, 0, 0, 0);
  for (let t = meiaNoite.getTime(); t <= t1; t += dias * 24 * H) marcas.push(t);

  // Intervalo grande sem medição não vira linha: a curva quebra.
  let caminho = '';
  medidos.forEach((p, i) => {
    caminho += `${i === 0 || p.t - medidos[i - 1].t > 6 * H ? 'M' : 'L'}${x(p.t)} ${y(p.v)} `;
  });
  const seq = (lista: [number, number][]) => lista.map(([t, v], i) => `${i ? 'L' : 'M'}${x(t)} ${y(v)}`).join(' ');
  const comFaixa = previstos.filter((p) => p.p05 !== undefined && p.p95 !== undefined);
  const area = comFaixa.length > 1
    ? `${seq([...comFaixa.map((p): [number, number] => [p.t, p.p95!]), ...[...comFaixa].reverse().map((p): [number, number] => [p.t, p.p05!])])} Z`
    : '';

  const apontar = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = e.clientX - r.left;
    let melhor = 0;
    todos.forEach((p, i) => {
      if (Math.abs(x(p.t) - px) < Math.abs(x(todos[melhor].t) - px)) melhor = i;
    });
    setAtivo(melhor);
  };
  const tecla = (e: KeyboardEvent) => {
    const passoTecla = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!passoTecla) return;
    e.preventDefault();
    setAtivo((i) => Math.min(todos.length - 1, Math.max(0, (i ?? todos.length - 1) + passoTecla)));
  };
  const p = ativo === null ? null : (todos[ativo] ?? null);
  const destaque = previstos.find((h) => h.h === marcado && h.h !== 0);
  const emissao = previstos.length ? previstos[0].t : null;

  return (
    <div className="flex flex-col gap-gutter-sm min-w-0">
      <div ref={caixaRef} className="relative w-full min-w-0">
        <svg
          width={largura}
          height={altura}
          className="block max-w-full focus-visible:outline-2 focus-visible:outline-light-primary"
          role="img"
          tabIndex={0}
          aria-label={`Nível do canal: ${medidos.length} medições${previstos.length ? ` e previsão até ${fmtDataHora(new Date(t1).toISOString())}` : ''}. Use as setas para ler cada ponto.`}
          onPointerMove={apontar}
          onPointerLeave={() => setAtivo(null)}
          onKeyDown={tecla}
          onBlur={() => setAtivo(null)}
        >
          {grade.map((v) => (
            <g key={v}>
              <line x1={MARGEM.esq} x2={largura - MARGEM.dir} y1={y(v)} y2={y(v)} stroke="#E0E2EB" />
              <text x={MARGEM.esq - 8} y={y(v) + 4} textAnchor="end" fill={APOIO} fontSize="11" className="font-mono">{fmtNivel(v)}</text>
            </g>
          ))}
          {marcas.map((t) => (
            <text key={t} x={x(t)} y={altura - 8} textAnchor="middle" fill={APOIO} fontSize="11" className="font-mono">{dia.format(t)}</text>
          ))}
          {linhas.map((l) => (
            <g key={l.rotulo}>
              <line x1={MARGEM.esq} x2={largura - MARGEM.dir} y1={y(l.valor)} y2={y(l.valor)} stroke="#805600" strokeDasharray="4 4" />
              <text x={MARGEM.esq + 4} y={y(l.valor) - 6} fill="#33363D" fontSize="11" className="font-headline">{l.rotulo}</text>
            </g>
          ))}
          {area && <path d={area} fill={FAIXA} fillOpacity="0.55" />}
          {emissao !== null && medidos.length > 0 && (
            <line x1={x(emissao)} x2={x(emissao)} y1={MARGEM.topo} y2={altura - MARGEM.baixo} stroke={APOIO} strokeDasharray="2 3" />
          )}
          <path d={caminho} fill="none" stroke={TINTA} strokeWidth="2" strokeLinejoin="round" />
          {previstos.length > 1 && (
            <path d={seq(previstos.map((q): [number, number] => [q.t, q.v]))} fill="none" stroke={TINTA} strokeWidth="2" strokeDasharray="5 4" />
          )}
          {previstos.filter((q) => q.h !== 0).map((q) => <circle key={q.t} cx={x(q.t)} cy={y(q.v)} r="3" fill={TINTA} />)}
          {destaque && <circle cx={x(destaque.t)} cy={y(destaque.v)} r="6" fill={TINTA} stroke="#fff" strokeWidth="2" />}
          {p && (
            <>
              <line x1={x(p.t)} x2={x(p.t)} y1={MARGEM.topo} y2={altura - MARGEM.baixo} stroke={TINTA} />
              <circle cx={x(p.t)} cy={y(p.v)} r="5" fill={TINTA} stroke="#fff" strokeWidth="2" />
            </>
          )}
        </svg>
        {p && (
          <div
            role="status"
            className="pointer-events-none absolute top-0 rounded border border-light-outline-variant bg-light-surface-container-lowest px-gutter-sm py-gutter-xs shadow-sm font-body text-label-sm whitespace-nowrap"
            style={x(p.t) > largura / 2 ? { right: largura - x(p.t) + 10 } : { left: x(p.t) + 10 }}
          >
            <strong className="block font-mono text-mono-md">{fmtMetros(p.v)}</strong>
            {p.h === undefined ? 'Medido' : `Mediana prevista, ${rotuloHoras(p.h)}`}
            {p.p05 !== undefined && p.p95 !== undefined && <span className="block">P05–P95: {fmtNivel(p.p05)}–{fmtNivel(p.p95)} m</span>}
            <span className="block text-light-on-surface-variant">{fmtDataHora(new Date(p.t).toISOString())}</span>
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-gutter-md font-headline text-label-sm text-light-on-surface">
        <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 border-t-2 border-light-primary" aria-hidden="true" />Medido</span>
        {previstos.length > 1 && (
          <>
            <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 border-t-2 border-dashed border-light-primary" aria-hidden="true" />Mediana prevista (P50)</span>
            <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 h-3" style={{ background: FAIXA }} aria-hidden="true" />Faixa de 90% (P05–P95)</span>
          </>
        )}
      </div>
    </div>
  );
}
