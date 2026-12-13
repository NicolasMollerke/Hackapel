"""Módulo C2: por que o compartimento principal não encheu em 2024? Balanço entrada (vertedor de soleira espessa) x bombeamento, só em escala agregada.
Não identifica nem publica a localização da passagem."""
from modulo_c import *
import json
import series as S
COTA = 2.64


def dados():
    E, z = entrada(2); z = z.astype("float32"); comp = (np.abs(E - COTA) <= .012) & (z < COTA)
    rot, _ = ndi.label(comp, np.ones((3, 3))); n = np.bincount(rot.ravel()); n[0] = 0; return E, z, rot == n.argmax()


def largura(z, comp, L):
    """Gargalo: no melhor caminho entre a água externa e o compartimento, a menor largura molhada com a água na cota L."""
    m = np.nan_to_num(z, nan=-9) < L; d = ndi.distance_transform_edt(m & np.isfinite(z)).astype("float32") * 2
    f = minimax(np.where(m & np.isfinite(z), 1000 - np.minimum(d, 999), 5000).astype("float32"), externas(z, 2), np.float32(4000)); k = f[comp & m]; return float(2 * (1000 - np.percentile(k, 5)))


def main():
    E, z, comp = dados(); zc = np.sort(z[comp]); A = len(zc) * 4; print("compartimento km2", A / 1e6)
    nv = np.arange(zc[0], 3.6, .01); V = np.array([np.clip(h - zc, 0, None).sum() * 4 for h in nv]); Vmax = np.interp(COTA, nv, V); print("volume até a passagem (Mm3)", round(Vmax / 1e6, 2))
    W = {L: largura(z, comp, L) for L in (2.68, 2.75, 2.86, 2.95)}; print("largura do gargalo (m)", W)
    # vazão pela passagem em função da água externa; acima de 2,95 m a largura medida é mantida (extrapolação)
    ag = np.round(np.arange(COTA, 4.01, .01), 2); q = 1.7 * np.interp(ag, list(W), list(W.values())) * (ag - COTA)**1.5
    (COMP / "enchimento_passagem.json").write_text(json.dumps(dict(compartimento=1, cota=COTA, extrapolado_acima_de=2.95, agua=ag.tolist(), q=q.round(4).tolist())))
    p, _ = S.telemetria("88810100"); p = p["2024-05-10":"2024-06-30"].interpolate(limit=12); R = []
    for des in (-.17, -.26):              # dois caminhos independentes de referência vertical: calibração no Porto e zero ortométrico do Laranjal
        ext = (p + des).dropna(); H = np.clip(ext - COTA, 0, None); b = np.interp(ext, list(W), list(W.values())); Qe = 1.7 * b * H**1.5
        for Qb in (0, 3.75, 7.5, 16.5):   # m3/s; capacidades publicadas pela imprensa (Leste 7,5; soma das casas ~16,5), sem confirmação do SANEP
            v = vm = 0
            for q in Qe.values: v = max(0, min(v + (q - Qb) * 3600, 2 * Vmax)); vm = max(v, vm)
            hi = np.interp(vm, V, nv); R.append(dict(deslocamento=des, bombeamento_m3s=Qb, horas_acima=int((H > 0).sum()), Q_entrada_max_m3s=Qe.max(), volume_entrada_Mm3=Qe.sum() * 3600 / 1e6, cota_interna_max=hi, fracao_area_alagada=float((zc < hi).mean()) if vm > 0 else 0.))
    t = pd.DataFrame(R); t.to_csv(COMP / "balanco_compartimento_2024.csv", index=False); print(t.round(2).to_string())
if __name__ == "__main__": main()
