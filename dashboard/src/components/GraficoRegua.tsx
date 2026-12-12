import { fmtMetros, fmtNivel, numero } from '../lib/formato';
import { GATILHO_SATURACAO_M } from '../lib/risco';
import type { HorizonteResumo, Leitura } from '../services/api';
import { Cartao } from './Cartao';

// Geometria do protótipo (viewBox 640 x 225).
const LARGURA = 640;
const ALTURA = 225;
const X_ESQ = 48;
const X_DIR = 620;
const X_PASSADO_INICIO = 72; // posição do tick mais antigo
const X_HOJE = 300;
const PX_POR_DIA_FUTURO = 100; // +3 dias em x = 600
const Y_TOPO = 30;
const Y_BASE = 176;
const Y_EIXO = 186;
const DIA_MS = 86_400_000;

const MONO = 'Red Hat Mono, monospace';
const TEXTO = 'Red Hat Text, sans-serif';

type Props = {
  leituras: Leitura[];
  horizontes: HorizonteResumo[];
  referencia2024: number;
  agora: Date; // momento de referência ("hoje") do eixo X
};

export function GraficoRegua({ leituras, horizontes, referencia2024, agora }: Props) {
  const futuros = [...horizontes].sort((a, b) => a.horizonte_dias - b.horizonte_dias);
  const pontos = leituras
    .map((l) => ({ t: new Date(l.medido_em).getTime(), v: numero(l.nivel_m) }))
    .filter((p): p is { t: number; v: number } => p.v !== null && p.t <= agora.getTime())
    .sort((a, b) => a.t - b.t);

  // Janela do passado: do dia da leitura mais antiga (mínimo 3 dias, máximo 30).
  const diasPassado = Math.min(
    30,
    Math.max(3, pontos.length ? Math.ceil((agora.getTime() - pontos[0].t) / DIA_MS) : 3),
  );
  const xPassado = (t: number) =>
    X_HOJE - ((agora.getTime() - t) / (diasPassado * DIA_MS)) * (X_HOJE - X_PASSADO_INICIO);
  const xFuturo = (h: number) => X_HOJE + h * PX_POR_DIA_FUTURO;

  const valores = [
    ...pontos.map((p) => p.v),
    ...futuros.flatMap((h) => [h.nivel_min_m, h.nivel_max_m]),
    GATILHO_SATURACAO_M,
    referencia2024,
  ];
  const lo = Math.min(...valores) - 0.15;
  const hi = Math.max(...valores) + 0.12;
  const y = (v: number) => Y_TOPO + ((hi - v) / (hi - lo)) * (Y_BASE - Y_TOPO);

  const hoje = futuros[0];
  const ultimo = futuros[futuros.length - 1];
  const yCentral = hoje ? y(hoje.nivel_central_m) : null;

  const passoTick = Math.ceil(diasPassado / 3);
  const ticksPassado: number[] = [];
  for (let d = passoTick; d <= diasPassado; d += passoTick) ticksPassado.push(d);

  const faixa = futuros.length
    ? [
        ...futuros.map((h) => `${xFuturo(h.horizonte_dias)} ${y(h.nivel_max_m)}`),
        ...[...futuros].reverse().map((h) => `${xFuturo(h.horizonte_dias)} ${y(h.nivel_min_m)}`),
      ]
    : [];
  const linha = (lista: string[]) => (lista.length ? `M ${lista.join(' L ')}` : '');

  const descricao = hoje
    ? `Gráfico do Canal São Gonçalo com ${pontos.length} leituras reais até hoje e faixa prevista até +3 dias ` +
      `entre ${fmtMetros(Math.min(...futuros.map((h) => h.nivel_min_m)))} e ${fmtMetros(Math.max(...futuros.map((h) => h.nivel_max_m)))}, ` +
      `com central em ${fmtMetros(hoje.nivel_central_m)}`
    : 'Gráfico do Canal São Gonçalo';

  // Rótulo à direita, como no protótipo; se a linha cruza a faixa prevista, vai para antes de "Hoje".
  const cruzaFaixa = (valor: number) =>
    futuros.some((h) => valor >= h.nivel_min_m - 0.06 && valor <= h.nivel_max_m + 0.06);
  const linhaReferencia = (valor: number, cor: string, rotulo: string) => (
    <g>
      <line x1={X_ESQ} y1={y(valor)} x2={X_DIR} y2={y(valor)} stroke={cor} strokeWidth="1.2" strokeDasharray="4 4" />
      <text x="42" y={y(valor) + 4} textAnchor="end" fill={cor} fontFamily={MONO} fontSize="10" fontWeight="600">
        {fmtNivel(valor)}
      </text>
      <text
        x={cruzaFaixa(valor) ? X_HOJE - 6 : 618}
        y={y(valor) - 6}
        textAnchor="end"
        fill={cor}
        fontFamily={TEXTO}
        fontSize="9.5"
        fontWeight="700"
      >
        {rotulo}
      </text>
    </g>
  );

  const mostrarGrade =
    yCentral !== null &&
    Math.abs(yCentral - y(GATILHO_SATURACAO_M)) > 12 &&
    Math.abs(yCentral - y(referencia2024)) > 12;

  return (
    <Cartao className="col-span-7 flex flex-col justify-between gap-gutter-md">
      <header className="flex items-start justify-between gap-gutter-md">
        <div className="flex flex-col gap-gutter-xs">
          <h2 className="font-headline text-title-lg text-light-on-surface">
            Canal São Gonçalo – leituras e faixa prevista (3 dias)
          </h2>
          <p className="font-body text-body-md text-light-on-surface-variant">
            Linha central reta no nível atual (persistência) com faixa entre mínimo e máximo.
          </p>
        </div>
        <div className="flex items-center gap-gutter-md shrink-0">
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-3 h-1 bg-light-primary inline-block" aria-hidden="true" />
            <span className="font-headline text-label-sm text-light-on-surface">Real / Central</span>
          </span>
          <span className="inline-flex items-center gap-gutter-xs">
            <span className="w-3 h-2.5 bg-light-surface-container border border-light-primary inline-block" aria-hidden="true" />
            <span className="font-headline text-label-sm text-light-on-surface">Faixa mín–máx</span>
          </span>
        </div>
      </header>

      <div className="w-full">
        <svg viewBox={`0 0 ${LARGURA} ${ALTURA}`} className="w-full h-auto block" role="img" aria-label={descricao}>
          <rect x="0" y="0" width={LARGURA} height={ALTURA} fill="#FFFFFF" />

          {linhaReferencia(referencia2024, '#B91C1C', `pico de maio/2024 (${fmtMetros(referencia2024)})`)}
          {linhaReferencia(GATILHO_SATURACAO_M, '#805600', `gatilho de saturação (${fmtNivel(GATILHO_SATURACAO_M).replace(/0$/, '')} m)`)}

          {mostrarGrade && yCentral !== null && hoje && (
            <g>
              <line x1={X_ESQ} y1={yCentral} x2={X_DIR} y2={yCentral} stroke="#E0E2EB" strokeWidth="1" />
              <text x="42" y={yCentral + 4} textAnchor="end" fill="#4F525A" fontFamily={MONO} fontSize="10" fontWeight="600">
                {fmtNivel(hoje.nivel_central_m)}
              </text>
            </g>
          )}

          {/* Eixo X */}
          <line x1={X_ESQ} y1={Y_EIXO} x2={X_DIR} y2={Y_EIXO} stroke="#4F525A" strokeWidth="1.5" />
          {ticksPassado.map((d) => (
            <text key={d} x={X_HOJE - (d / diasPassado) * (X_HOJE - X_PASSADO_INICIO)} y="205" textAnchor="middle" fill="#33363D" fontFamily={MONO} fontSize="10">
              -{d}d
            </text>
          ))}
          <text x={X_HOJE} y="205" textAnchor="middle" fill="#001835" fontFamily={MONO} fontSize="10" fontWeight="700">
            Hoje
          </text>
          {[1, 2, 3].map((h) => (
            <text key={h} x={xFuturo(h)} y="205" textAnchor="middle" fill="#33363D" fontFamily={MONO} fontSize="10">
              {h === 1 ? '+1 dia' : `+${h} dias`}
            </text>
          ))}

          <line x1={X_HOJE} y1="22" x2={X_HOJE} y2={Y_EIXO} stroke="#001835" strokeWidth="1" strokeDasharray="2 3" />

          {/* Faixa mín–máx até +3 dias */}
          {faixa.length > 0 && (
            <>
              <path d={`${linha(faixa)} Z`} fill="#ADC8F5" fillOpacity="0.45" />
              <path d={linha(futuros.map((h) => `${xFuturo(h.horizonte_dias)} ${y(h.nivel_max_m)}`))} fill="none" stroke="#455F87" strokeWidth="1.5" strokeDasharray="3 3" />
              <path d={linha(futuros.map((h) => `${xFuturo(h.horizonte_dias)} ${y(h.nivel_min_m)}`))} fill="none" stroke="#455F87" strokeWidth="1.5" strokeDasharray="3 3" />
            </>
          )}

          {/* Leituras reais até hoje */}
          {pontos.length >= 2 && (
            <path
              d={linha(pontos.map((p) => `${xPassado(p.t)} ${y(p.v)}`))}
              fill="none"
              stroke="#001835"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
          {pontos.map((p) => (
            <circle key={p.t} cx={xPassado(p.t)} cy={y(p.v)} r="2.5" fill="#001835" />
          ))}
          {pontos.length < 2 && (
            <text x={(X_ESQ + X_HOJE) / 2 + 12} y="118" textAnchor="middle" fill="#33363D" fontFamily={TEXTO} fontSize="10" fontWeight="700">
              Registre a régua diariamente para formar o histórico
            </text>
          )}

          {/* Linha central reta (persistência) */}
          {hoje && ultimo && yCentral !== null && (
            <>
              <path
                d={linha(futuros.map((h) => `${xFuturo(h.horizonte_dias)} ${y(h.nivel_central_m)}`))}
                fill="none"
                stroke="#001835"
                strokeWidth="2.5"
                strokeDasharray="6 4"
              />
              <circle cx={X_HOJE} cy={yCentral} r="4.5" fill="#001835" stroke="#FFFFFF" strokeWidth="2" />
              <text x={xFuturo(ultimo.horizonte_dias)} y={y(ultimo.nivel_max_m) - 8} textAnchor="end" fill="#0F2D52" fontFamily={MONO} fontSize="9.5" fontWeight="700">
                máx {fmtMetros(ultimo.nivel_max_m)}
              </text>
              <text x={xFuturo(ultimo.horizonte_dias)} y={y(ultimo.nivel_min_m) + 14} textAnchor="end" fill="#0F2D52" fontFamily={MONO} fontSize="9.5" fontWeight="700">
                mín {fmtMetros(ultimo.nivel_min_m)}
              </text>
            </>
          )}
        </svg>
      </div>
    </Cartao>
  );
}
