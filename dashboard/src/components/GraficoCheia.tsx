import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';

import { FUSO, fmtDataHora, fmtMetros, fmtNivel } from '../lib/formato';
import type { PontoCheia } from '../lib/retroativa';

const H = 3_600_000;
const TINTA = '#001835';
const PREVISTO = '#2A5CA8';
const FAIXA = '#ADC8F5';
const APOIO = '#4F525A';
const M = { topo: 18, dir: 14, baixo: 28, esq: 46 };
const dia = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit' });

type Props = { pontos: PontoCheia[]; nivelAlto: number; titulo: string; antecedencia: string; altura?: number };

/** Nível medido e nível que teria sido previsto com a mesma antecedência, com a faixa. */
export function GraficoCheia({ pontos, nivelAlto, titulo, antecedencia, altura = 300 }: Props) {
  const caixaRef = useRef<HTMLDivElement>(null);
  const [largura, setLargura] = useState(640);
  const [ativo, setAtivo] = useState<number | null>(null);
  useEffect(() => {
    if (!caixaRef.current) return;
    const obs = new ResizeObserver(([e]) => setLargura(Math.max(260, Math.round(e.contentRect.width))));
    obs.observe(caixaRef.current);
    return () => obs.disconnect();
  }, []);
  if (pontos.length < 2) return <p className="font-body text-body-md">Sem previsões retroativas para esta cheia.</p>;

  const [t0, t1] = [pontos[0].t, pontos[pontos.length - 1].t];
  const valores = [nivelAlto, ...pontos.flatMap((p) => [p.medido, p.previsto, p.baixo, p.alto])];
  const [min, max] = [Math.min(...valores), Math.max(...valores)];
  const folga = Math.max(0.05, (max - min) * 0.06);
  const [lo, hi] = [min - folga, max + folga];
  const x = (t: number) => M.esq + ((t - t0) / (t1 - t0)) * (largura - M.esq - M.dir);
  const y = (v: number) => M.topo + ((hi - v) / (hi - lo)) * (altura - M.topo - M.baixo);

  const passo = [0.1, 0.2, 0.25, 0.5, 1].find((p) => (hi - lo) / p <= 6) ?? 2;
  const grade: number[] = [];
  for (let v = Math.ceil(lo / passo) * passo; v <= hi; v += passo) grade.push(Math.round(v * 100) / 100);
  const salto = Math.max(1, Math.ceil((t1 - t0) / (24 * H) / Math.max(2, Math.floor(largura / 80))));
  const marcas: number[] = [];
  for (let t = Math.ceil((t0 - 3 * H) / (24 * H)) * 24 * H + 3 * H; t <= t1; t += salto * 24 * H) marcas.push(t);

  // Falha da régua não vira linha reta: cada trecho sem buraco é desenhado separado.
  const trechos: PontoCheia[][] = [];
  pontos.forEach((p, i) => {
    if (i === 0 || p.t - pontos[i - 1].t > 12 * H) trechos.push([]);
    trechos[trechos.length - 1].push(p);
  });
  const linha = (lista: [number, number][]) => lista.map(([t, v], i) => `${i ? 'L' : 'M'}${x(t).toFixed(1)} ${y(v).toFixed(1)}`).join(' ');
  const curva = (campo: 'medido' | 'previsto') => trechos.map((s) => linha(s.map((p) => [p.t, p[campo]]))).join(' ');
  const area = trechos.map((s) => `${linha([...s.map((p): [number, number] => [p.t, p.alto]), ...[...s].reverse().map((p): [number, number] => [p.t, p.baixo])])} Z`).join(' ');

  const apontar = (e: PointerEvent<SVGSVGElement>) => {
    const px = e.clientX - e.currentTarget.getBoundingClientRect().left;
    let melhor = 0;
    pontos.forEach((p, i) => { if (Math.abs(x(p.t) - px) < Math.abs(x(pontos[melhor].t) - px)) melhor = i; });
    setAtivo(melhor);
  };
  const tecla = (e: KeyboardEvent) => {
    const d = { ArrowLeft: -1, ArrowRight: 1, PageUp: -8, PageDown: 8 }[e.key];
    if (!d) return;
    e.preventDefault();
    setAtivo((i) => Math.min(pontos.length - 1, Math.max(0, (i ?? 0) + d)));
  };
  const p = ativo === null ? null : pontos[ativo];
  const pico = pontos.reduce((a, b) => (b.medido > a.medido ? b : a));

  return (
    <div className="flex flex-col gap-gutter-sm min-w-0">
      <div ref={caixaRef} className="relative w-full min-w-0">
        <svg
          width={largura}
          height={altura}
          role="img"
          tabIndex={0}
          aria-label={`${titulo}. Pico medido de ${fmtMetros(pico.medido)} em ${fmtDataHora(new Date(pico.t).toISOString())}; a previsão feita ${antecedencia} antes dizia ${fmtMetros(pico.previsto)}. Use as setas para percorrer.`}
          className="block max-w-full touch-pan-y focus-visible:outline-2 focus-visible:outline-light-primary"
          onPointerMove={apontar}
          onPointerDown={apontar}
          onPointerLeave={() => setAtivo(null)}
          onBlur={() => setAtivo(null)}
          onKeyDown={tecla}
        >
          {grade.map((v) => (
            <g key={v}>
              <line x1={M.esq} x2={largura - M.dir} y1={y(v)} y2={y(v)} stroke="#E1E2E9" />
              <text x={M.esq - 6} y={y(v) + 4} textAnchor="end" fontSize="12" fill={APOIO}>{fmtNivel(v)}</text>
            </g>
          ))}
          <text x={4} y={12} fontSize="12" fill={APOIO}>metros</text>
          {marcas.map((t) => <text key={t} x={x(t)} y={altura - 8} textAnchor="middle" fontSize="12" fill={APOIO}>{dia.format(t)}</text>)}
          <path d={area} fill={FAIXA} fillOpacity={0.7} />
          <line x1={M.esq} x2={largura - M.dir} y1={y(nivelAlto)} y2={y(nivelAlto)} stroke={APOIO} strokeDasharray="2 4" />
          <text x={M.esq + 4} y={y(nivelAlto) - 5} fontSize="12" fill={APOIO}>nível alto: {fmtMetros(nivelAlto)}</text>
          <path d={curva('previsto')} fill="none" stroke={PREVISTO} strokeWidth={2} strokeDasharray="6 3" />
          <path d={curva('medido')} fill="none" stroke={TINTA} strokeWidth={2} />
          {p && (
            <g>
              <line x1={x(p.t)} x2={x(p.t)} y1={M.topo} y2={altura - M.baixo} stroke={APOIO} />
              <circle cx={x(p.t)} cy={y(p.previsto)} r={4} fill={PREVISTO} stroke="#fff" strokeWidth={2} />
              <circle cx={x(p.t)} cy={y(p.medido)} r={4} fill={TINTA} stroke="#fff" strokeWidth={2} />
            </g>
          )}
        </svg>
        {p && (
          <div
            role="status"
            className="pointer-events-none absolute top-0 rounded border border-light-outline-variant bg-light-surface-container-lowest px-gutter-sm py-gutter-xs shadow-sm font-body text-label-md whitespace-nowrap"
            style={x(p.t) > largura / 2 ? { right: largura - x(p.t) + 10 } : { left: x(p.t) + 10 }}
          >
            <span className="block">{fmtDataHora(new Date(p.t).toISOString())}</span>
            <strong className="block">Medido: {fmtMetros(p.medido)}</strong>
            <span className="block">Previsto {antecedencia} antes: {fmtMetros(p.previsto)}</span>
            <span className="block">Faixa: {fmtNivel(p.baixo)} a {fmtNivel(p.alto)} m</span>
          </div>
        )}
      </div>
      <div className="flex flex-wrap gap-gutter-md font-headline text-label-md">
        <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 border-t-2" style={{ borderColor: TINTA }} aria-hidden="true" />Medido na régua</span>
        <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 border-t-2 border-dashed" style={{ borderColor: PREVISTO }} aria-hidden="true" />O que o modelo teria previsto {antecedencia} antes</span>
        <span className="inline-flex items-center gap-gutter-xs"><span className="w-5 h-3" style={{ background: FAIXA }} aria-hidden="true" />Faixa prevista (meta: 9 em cada 10 vezes)</span>
      </div>
      {trechos.length > 1 && <p className="font-body text-label-md text-light-on-surface-variant">Trechos em branco: a régua não mediu, ou a medição foi descartada por defeito.</p>}
    </div>
  );
}
