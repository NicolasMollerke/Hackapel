// Regras da lista de abrigos. Sem React: testado com `node --test`.
import type { AbrigoPublico } from '@/services/api';

type Ponto = { latitude: number; longitude: number };
export type AbrigoNaLista = AbrigoPublico & { distanciaKm: number | null };

export function distanciaKm(a: Ponto, b: Ponto): number {
  const rad = (g: number) => (g * Math.PI) / 180;
  const h =
    Math.sin(rad(b.latitude - a.latitude) / 2) ** 2 +
    Math.cos(rad(a.latitude)) * Math.cos(rad(b.latitude)) * Math.sin(rad(b.longitude - a.longitude) / 2) ** 2;
  return 2 * 6371 * Math.asin(Math.sqrt(h));
}

/** Com vaga primeiro, depois o mais perto. Sem posição ou sem coordenadas, não há distância. */
export function ordenarAbrigos(abrigos: AbrigoPublico[], posicao: Ponto | null): AbrigoNaLista[] {
  return abrigos
    .map((a) => ({
      ...a,
      distanciaKm: posicao && a.lat !== null && a.lon !== null ? distanciaKm(posicao, { latitude: a.lat, longitude: a.lon }) : null,
    }))
    .sort((a, b) =>
      Number(b.vagas > 0) - Number(a.vagas > 0) ||
      (a.distanciaKm ?? Infinity) - (b.distanciaKm ?? Infinity) ||
      a.nome.localeCompare(b.nome),
    );
}

/** Em linha reta, e o texto diz isso. */
export function textoDistancia(km: number | null): string | null {
  if (km === null) return null;
  return km < 1 ? `${Math.max(50, Math.round((km * 1000) / 50) * 50)} m em linha reta` : `${km.toFixed(1).replace('.', ',')} km em linha reta`;
}
