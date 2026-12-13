// Regras do mapa publicado e do seu cache. Sem React e sem imports de execução: testado com
// `node --test "testes/*.test.ts"` (o Node roda TypeScript direto).
import type { AreasGeoJSON, MapaPublico, PublicacaoMapa } from '@/services/api';

/** v3: guarda a PUBLICAÇÃO da Defesa Civil. Os caches antigos (previsão pendente ou do v1) não são lidos. */
export const CHAVE_CACHE = 'mapa:publicacao:v3';
export const CHAVES_ANTIGAS = ['mapa:ultima-previsao', 'mapa:ultima-previsao:v2'];
const ESQUEMA = 3;
const HORIZONTES = [0, 1, 3, 6, 12, 24, 48, 72, 168];

export type MapaSalvo = {
  esquema: number;
  publicacao: PublicacaoMapa;
  areas: AreasGeoJSON;
  salvoEm: string; // ISO
};

/** Por que não foi possível atualizar. São situações diferentes para quem lê. */
export type Falha = 'sem-conexao' | 'servidor' | 'geometria';

export type EstadoMapa =
  | { tipo: 'carregando' }
  | { tipo: 'erro'; causa: Falha }
  | { tipo: 'sem-publicacao'; motivo: 'nenhuma' | 'expirada' | 'retirada'; atualizadoEm: Date }
  | {
      tipo: 'pronto';
      publicacao: PublicacaoMapa;
      areas: AreasGeoJSON;
      /** null: veio agora do servidor. Senão, é o mapa salvo no aparelho e este é o motivo. */
      offline: Falha | null;
      atualizadoEm: Date;
    };

export function geometriaValida(areas: unknown): areas is AreasGeoJSON {
  const fc = areas as AreasGeoJSON | null | undefined;
  if (fc?.type !== 'FeatureCollection' || !Array.isArray(fc.features)) return false;
  return fc.features.every((f) => {
    const g = f?.geometry;
    if (!['evacuar', 'preparar_saida', 'atencao'].includes(f?.properties?.acao)) return false;
    const poligonos = g?.type === 'Polygon' ? [g.coordinates] : g?.type === 'MultiPolygon' ? g.coordinates : null;
    return !!poligonos?.length && poligonos.every(
      (aneis) => aneis?.length > 0 && aneis.every(
        (anel) => anel?.length >= 4 && anel.every((p) => Number.isFinite(p?.[0]) && Number.isFinite(p?.[1])),
      ),
    );
  });
}

/** Publicação completa, do modelo aceito, com cenário e prazo conhecidos e ainda na validade. */
export function publicacaoVigente(p: PublicacaoMapa | null | undefined, agora: Date, modelo: string): boolean {
  return (
    !!p &&
    Number.isInteger(p.id) &&
    Number.isInteger(p.previsao_id) &&
    !!p.versao_modelo?.startsWith(modelo) &&
    /^[A-F]$/.test(p.cenario) &&
    HORIZONTES.includes(p.horizonte_horas) &&
    Date.parse(p.publicada_em) <= agora.getTime() + 10 * 60_000 &&
    Date.parse(p.valida_ate) > agora.getTime()
  );
}

/** Lê o texto salvo. Cache de outro formato, outro modelo, vencido ou com geometria ruim devolve null. */
export function lerSalvo(texto: string | null, agora: Date, modelo: string): MapaSalvo | null {
  if (!texto) return null;
  try {
    const salvo = JSON.parse(texto) as MapaSalvo;
    const ok =
      salvo.esquema === ESQUEMA &&
      Number.isFinite(Date.parse(salvo.salvoEm)) &&
      publicacaoVigente(salvo.publicacao, agora, modelo) &&
      geometriaValida(salvo.areas);
    return ok ? salvo : null;
  } catch {
    return null;
  }
}

/**
 * O que mostrar e o que fazer com o cache depois de uma tentativa.
 * - O servidor confirmou que não há publicação: apaga o cache (o mapa salvo pode ter sido retirado).
 * - Falhou: usa o mapa salvo só se ainda valer, dizendo por quê.
 */
export function resolver(
  resposta: MapaPublico | Falha,
  salvo: MapaSalvo | null,
  agora: Date,
): { estado: EstadoMapa; cache: 'manter' | 'apagar' | MapaSalvo } {
  const doAparelho = (causa: Falha) => ({
    estado: salvo
      ? ({ tipo: 'pronto', publicacao: salvo.publicacao, areas: salvo.areas, offline: causa, atualizadoEm: new Date(salvo.salvoEm) } as const)
      : ({ tipo: 'erro', causa } as const),
    cache: 'manter' as const,
  });
  if (typeof resposta === 'string') return doAparelho(resposta);
  if (resposta.estado === 'sem_publicacao') {
    return {
      estado: { tipo: 'sem-publicacao', motivo: resposta.motivo ?? 'nenhuma', atualizadoEm: agora },
      cache: 'apagar',
    };
  }
  const { publicacao, areas } = resposta;
  if (!publicacao || !geometriaValida(areas)) {
    // Só serve o mapa salvo da MESMA publicação: de outra, seria mostrar um mapa já substituído.
    if (salvo && salvo.publicacao.id === publicacao?.id) return doAparelho('geometria');
    return { estado: { tipo: 'erro', causa: 'geometria' }, cache: 'apagar' };
  }
  return {
    estado: { tipo: 'pronto', publicacao, areas, offline: null, atualizadoEm: agora },
    cache: { esquema: ESQUEMA, publicacao, areas, salvoEm: agora.toISOString() },
  };
}

/** Sem publicação, o motivo em palavras. */
export const TEXTO_SEM_PUBLICACAO: Record<'nenhuma' | 'expirada' | 'retirada', string> = {
  nenhuma: 'Quando a Defesa Civil publicar um mapa, as áreas de risco aparecem aqui.',
  expirada: 'O último mapa publicado perdeu a validade. Aguarde a próxima publicação da Defesa Civil.',
  retirada: 'A Defesa Civil retirou o último mapa publicado. Acompanhe a aba Alertas.',
};

export const TEXTO_FALHA: Record<Falha, { titulo: string; texto: string }> = {
  'sem-conexao': {
    titulo: 'Sem conexão',
    texto: 'Não foi possível baixar o mapa e não há mapa válido salvo neste aparelho. Isto não quer dizer que não há risco.',
  },
  servidor: {
    titulo: 'O servidor respondeu com erro',
    texto: 'O mapa não está disponível agora e não há mapa válido salvo neste aparelho. Isto não quer dizer que não há risco.',
  },
  geometria: {
    titulo: 'O mapa chegou incompleto',
    texto: 'Existe um mapa publicado, mas as áreas não puderam ser lidas. Tente de novo.',
  },
};

type ComPrazo = { id: number; encerrado: boolean; expira_em: string | null };

/** Avisos salvos no aparelho: os que já venceram não continuam "em vigor". */
export function avisosEmVigor<T extends ComPrazo>(avisos: T[], agora: Date): T[] {
  return avisos.filter((a) => !a.encerrado && (!a.expira_em || Date.parse(a.expira_em) > agora.getTime()));
}
