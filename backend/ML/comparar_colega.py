"""
MARÉ · comparação com o modelo do colega (pelotas-resiliente) NA MESMA BASE do modelo.

O pacote do colega traz uma U-Net (PyTorch) e camadas de hidrografia, mas NÃO traz pesos treinados
(data/models está vazio e o model card dele confirma). Para comparar, este módulo:
  1. deriva, dos rasters e vetores dele, os canais que existem de fato (sem inventar os que faltam);
  2. treina a U-Net dele (classe e loss originais) com os mesmos rótulos, blocos e divisões do modelo;
  3. guarda as previsões fora da amostra em modelo_treinado/colega_unet_oof.npz.

Nada em modelo_colega/ é alterado. Se a pasta não existir, o modelo usa o que ficou salvo
em modelo_treinado/ (colega_hidrografia.npz e colega_unet_oof.npz).

Uso direto (demora; treina a U-Net):  python comparar_colega.py
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent
COLEGA = BASE / "modelo_colega" / "pelotas-resiliente"
EVENTOS = {"risco_0705": "n_risco_0705", "pico_2505": "n_alagado_pico"}
NAO_AVALIADO = "não avaliado por tempo"
N_DOBRAS, LADO_DOBRA_M = 5, 1500          # validação espacial: quadras de 1,5 km sorteadas em 5 dobras

# Canais de config/channels.json do colega que dá para montar com dados reais. Os outros 14 (impermeabilização,
# banhado, chuva, solo, níveis, vento, horizonte) não existem no pacote ou são constantes dentro de um evento.
CANAIS = ["dem", "slope", "hand", "distance_sao_goncalo", "distance_arroio_pelotas", "drainage_density", "levee_condition"]
HIDRO = ["hand_p10", "dist_sao_goncalo_m", "dist_arroio_pelotas_m", "dist_hidrografia_m", "densidade_drenagem", "log_acumulacao"]


# ------------------------------------------------------------------ camadas
def _hand_5m():
    """HAND (altura acima da drenagem mais próxima pelo fluxo), que o colega previu mas não calculou.
    Usa o ponteiro D8 dele (convenção Whitebox) e a rede de 2000 células + hidrografia mapeada."""
    import rasterio
    h = COLEGA / "data/processed/hydrology"
    with rasterio.open(h / "d8_pointer_diagnostic.tif") as s:
        ptr = s.read(1)
    with rasterio.open(COLEGA / "data/processed/dem_5m_epsg31982.tif") as s:
        z = s.read(1, masked=True).astype("float32").filled(np.nan); tr, crs = s.transform, s.crs
    with rasterio.open(h / "streams_d8_threshold_2000_cells.tif") as s:
        rio = s.read(1) == 1
    with rasterio.open(h / "hidrografia_mapeada_ana_sema_mask.tif") as s:
        rio |= s.read(1) == 1
    H, W = z.shape
    idx = np.arange(H * W, dtype="int32").reshape(H, W)
    destino = idx.copy()
    linha, col = np.indices((H, W), dtype="int32")
    for cod, (dr, dc) in {1: (-1, 1), 2: (0, 1), 4: (1, 1), 8: (1, 0), 16: (1, -1), 32: (0, -1), 64: (-1, -1), 128: (-1, 0)}.items():
        m = (ptr == cod) & ~rio
        r2, c2 = linha[m] + dr, col[m] + dc
        ok = (r2 >= 0) & (r2 < H) & (c2 >= 0) & (c2 < W)
        ok[ok] &= np.isfinite(z[r2[ok], c2[ok]])
        destino[m] = np.where(ok, np.clip(r2, 0, H - 1) * W + np.clip(c2, 0, W - 1), idx[m])
    del linha, col
    d = destino.ravel()
    for _ in range(16):                       # salta o caminho em potências de 2 até a drenagem (ou fim do fluxo)
        n = d[d]
        if np.array_equal(n, d):
            break
        d = n
    return np.maximum(z - z.ravel()[d].reshape(H, W), 0), tr, crs


def camadas(shape, tr, crs):
    """Rasters do colega alinhados à grade do motor da régua."""
    import geopandas as gpd
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.features import rasterize
    from rasterio.warp import reproject
    from scipy import ndimage as ndi

    def alinhar(arr, t, c, como=Resampling.average):
        out = np.full(shape, np.nan, "float32")
        reproject(arr.astype("float32"), out, src_transform=t, src_crs=c, dst_transform=tr, dst_crs=crs,
                  src_nodata=np.nan, dst_nodata=np.nan, resampling=como)
        return out

    def ler(p):
        with rasterio.open(COLEGA / "data/processed" / p) as s:
            return s.read(1, masked=True).astype("float32").filled(np.nan), s.transform, s.crs
    hand, t5, c5 = _hand_5m()
    acum = ler("hydrology/d8_accumulation_cells.tif")[0]
    with rasterio.open(COLEGA / "data/processed/hydrology/streams_d8_threshold_2000_cells.tif") as s:
        rio = (s.read(1) == 1).astype("float32")
    ana = gpd.read_file(COLEGA / "data/raw/hidrografia_ana_pelotas.gpkg").to_crs(crs)
    sema = gpd.read_file(COLEGA / "data/raw/hidrografia_sema_bcrs25_pelotas.gpkg").to_crs(crs)
    px = abs(tr.a)

    def dist(geos):
        m = rasterize([(g, 1) for g in geos], out_shape=shape, transform=tr, all_touched=True).astype(bool)
        return (ndi.distance_transform_edt(~m) * px).astype("float32")
    k = max(3, int(round(500 / px)) | 1)      # fração de pixels de drenagem numa janela de 500 m
    return dict(
        slope=alinhar(*ler("slope.tif")), hand=alinhar(hand, t5, c5),
        log_acum=np.log1p(alinhar(acum, t5, c5, Resampling.max)),
        dist_sg=dist(pd.concat([ana[ana.NORIOCOMP == "Canal de São Gonçalo"].geometry, sema[sema.nome == "Canal de São Gonçalo"].geometry])),
        dist_arroio=dist(pd.concat([ana[ana.NORIOCOMP == "Arroio Pelotas"].geometry, sema[sema.nome == "Arroio Pelotas"].geometry])),
        dist_hidro=dist(pd.concat([ana.geometry, sema.geometry])),
        densidade=ndi.uniform_filter(np.nan_to_num(alinhar(rio, t5, c5)), k).astype("float32"))


def hidro_por_bloco(cam, por_bloco):
    """Resume as camadas do colega nos blocos de 128 m (mesma função de agregação do modelo)."""
    f = lambda fn: (lambda a: fn(a[np.isfinite(a)]) if np.isfinite(a).any() else np.nan)
    return pd.DataFrame(dict(
        hand_p10=por_bloco(cam["hand"], f(lambda a: np.percentile(a, 10))),
        dist_sao_goncalo_m=por_bloco(cam["dist_sg"], f(np.mean)), dist_arroio_pelotas_m=por_bloco(cam["dist_arroio"], f(np.mean)),
        dist_hidrografia_m=por_bloco(cam["dist_hidro"], f(np.mean)), densidade_drenagem=por_bloco(cam["densidade"], f(np.mean)),
        log_acumulacao=por_bloco(cam["log_acum"], f(np.max))))


# ------------------------------------------------------------------ divisões e métricas
def dobras(x, y, seed=7):
    """Dobra espacial (0..N-1) de cada ponto: quadras inteiras de 1,5 km ficam juntas."""
    q = np.floor(np.asarray(x) / LADO_DOBRA_M).astype("int64") * 100003 + np.floor(np.asarray(y) / LADO_DOBRA_M).astype("int64")
    u, inv = np.unique(q, return_inverse=True)
    d = np.arange(len(u)) % N_DOBRAS
    np.random.default_rng(seed).shuffle(d)
    return d[inv], inv


def melhor_corte(y, p):
    """Corte que maximiza o F1 (usado só no evento de TREINO, fora da amostra)."""
    from sklearn.metrics import precision_recall_curve
    pr, rc, t = precision_recall_curve(y, p)
    f = 2 * pr * rc / np.maximum(pr + rc, 1e-9)
    return float(t[min(int(np.argmax(f[:-1])), len(t) - 1)])


def f1_iou(y, m):
    tp = int((m & y).sum()); fp = int((m & ~y).sum()); fn = int((~m & y).sum())
    return 2 * tp / max(2 * tp + fp + fn, 1), tp / max(tp + fp + fn, 1)


def bootstrap_delta(y, pa, pb, grupo, n=400, seed=7):
    """IC 90% de AP(a) - AP(b), reamostrando quadras de 1,5 km inteiras."""
    from sklearn.metrics import average_precision_score as ap
    rng = np.random.default_rng(seed)
    ids = [np.flatnonzero(grupo == g) for g in np.unique(grupo)]
    v = []
    for _ in range(n):
        i = np.concatenate([ids[k] for k in rng.integers(0, len(ids), len(ids))])
        if 0 < y[i].sum() < len(i):
            v.append(ap(y[i], pa[i]) - ap(y[i], pb[i]))
    return [round(float(q), 3) for q in np.quantile(v, [.05, .95])]


# ------------------------------------------------------------------ U-Net do colega
def canais_unet(z, cam, protegido):
    x = np.stack([z, cam["slope"], cam["hand"], cam["dist_sg"], cam["dist_arroio"], cam["densidade"],
                  protegido.astype("float32")]).astype("float32")
    x[:, ~np.isfinite(x).all(0)] = np.nan       # mesma regra de prepare_patches.py: pixel sem algum canal não entra
    return x


def treinar_unet(x, alvo, valido, epocas=50, seed=7, lado=256, passo=192):
    """Classe FloodUNet e flood_multitask_loss do colega, com os hiperparâmetros dele (AdamW 1e-4, lote 4, 50 épocas).
    Sem profundidade medida, valid_depth = 0. O train() dele exige 21 canais e profundidade válida, por isso
    o laço de treino foi refeito aqui. Devolve a probabilidade por pixel."""
    import torch
    sys.dont_write_bytecode = True              # não criar __pycache__ na pasta do colega
    if str(COLEGA / "src") not in sys.path:
        sys.path.insert(0, str(COLEGA / "src"))
    from pelotas_resiliente.models.losses import flood_multitask_loss
    from pelotas_resiliente.models.unet import FloodUNet
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu")
    _, H, W = x.shape
    ini = lambda n: sorted(set(list(range(0, n - lado + 1, passo)) + [n - lado]))
    cantos = [(r, c) for r in ini(H) for c in ini(W) if valido[r:r + lado, c:c + lado].any()]
    usado = np.zeros((H, W), bool)
    for r, c in cantos:
        usado[r:r + lado, c:c + lado] = True
    fin = np.isfinite(x[0]) & usado
    m = x[:, fin].mean(1, dtype="float64"); s = x[:, fin].std(1, dtype="float64"); s[s < 1e-6] = 1
    xn = np.nan_to_num((x - m[:, None, None]) / s[:, None, None]).astype("float32")
    net = FloodUNet(input_channels=len(x)).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-4, weight_decay=1e-4)
    rec = lambda a, lote: torch.from_numpy(np.stack([a[..., r:r + lado, c:c + lado] for r, c in lote]).astype("float32")).to(dev)
    for _ in range(epocas):
        net.train()
        ordem = rng.permutation(len(cantos))
        for i in range(0, len(ordem), 4):
            lote = [cantos[k] for k in ordem[i:i + 4]]
            if len(lote) < 2:
                continue
            y, v = rec(alvo, lote)[:, None], rec(valido, lote)[:, None]
            perda, _ = flood_multitask_loss(net(rec(xn, lote)), torch.zeros_like(y), y, torch.zeros_like(v), v)
            opt.zero_grad(set_to_none=True); perda.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step()
    net.eval()
    soma, n = np.zeros((H, W), "float32"), np.zeros((H, W), "float32")
    todos = [(r, c) for r in ini(H) for c in ini(W) if np.isfinite(x[0, r:r + lado, c:c + lado]).any()]
    with torch.no_grad():
        for i in range(0, len(todos), 8):
            lote = todos[i:i + 8]
            p = torch.sigmoid(net(rec(xn, lote))["flood_logits"]).cpu().numpy()[:, 0]
            for (r, c), q in zip(lote, p):
                soma[r:r + lado, c:c + lado] += q; n[r:r + lado, c:c + lado] += 1
    return np.where(np.isfinite(x[0]), soma / np.maximum(n, 1), np.nan), len(cantos)


def unet_fora_da_amostra(x, tr, urb, mapa24, epocas=50, log=print, pronto=None, salvar=lambda s: None):
    """Todas as rodadas da U-Net. urb = blocos urbanos com colunas dobra/conjunto/rótulos.
    Saídas por bloco: cruz_<treino> (evento cruzado), esp_<treino> (treina no evento em 4 dobras, prevê a 5ª),
    conj_<treino> (blocos de treino -> validação do colega do ml_chuva). E pix = mancha de 2024 por dobra espacial."""
    from rasterio.features import rasterize
    H, W = x.shape[1:]
    inv = ~tr
    c, r = inv * (urb.x.values - 64, urb.y.values + 64); c2, r2 = inv * (urb.x.values + 64, urb.y.values - 64)
    jan = [(max(int(a), 0), min(int(b), H), max(int(d), 0), min(int(e), W)) for a, b, d, e in zip(r, r2, c, c2)]

    def pintar(v, quais):
        a = np.zeros((H, W), "float32")
        for i in np.flatnonzero(quais):
            r0, r1, c0, c1 = jan[i]; a[r0:r1, c0:c1] = v[i]
        return a

    def ler(p):
        out = np.zeros(len(urb))
        for i, (r0, r1, c0, c1) in enumerate(jan):
            a = p[r0:r1, c0:c1]
            out[i] = a[np.isfinite(a)].mean() if np.isfinite(a).any() else 0
        return out
    fin = np.isfinite(x[0])
    dob = urb.dobra.values
    saida = dict(pronto or {})                  # etapas já feitas não são refeitas

    def rodar(nome, y, quais):
        t = time.time()
        p, n = treinar_unet(x, pintar(y, quais), pintar(np.ones(len(urb)), quais) * fin, epocas)
        log(f"  U-Net {nome}: {n} recortes, {time.time() - t:.0f} s")
        return ler(p)
    for ev, col in EVENTOS.items():
        y = (urb[col] > 0).values.astype("float32")
        if "cruz_" + ev not in saida:
            saida["cruz_" + ev] = rodar("todos os blocos, " + ev, y, np.ones(len(urb), bool)); salvar(saida)
        if "esp_" + ev not in saida:
            esp = np.zeros(len(urb))
            for k in range(N_DOBRAS):
                esp[dob == k] = rodar(f"dobra {k}, {ev}", y, dob != k)[dob == k]
            saida["esp_" + ev] = esp; salvar(saida)
        if "conj_" + ev not in saida:
            saida["conj_" + ev] = rodar("blocos de treino, " + ev, y, (urb.conjunto == "treino").values); salvar(saida)
    if "pix" in saida:
        return saida
    alvo = rasterize([(g, 1) for g in mapa24[mapa24.bairro != "Tres_Vendas"].geometry], out_shape=(H, W), transform=tr).astype("float32")
    dp = dobras_pixel((H, W), tr)
    pix = np.full((H, W), np.nan, "float32")
    for k in range(N_DOBRAS):
        t = time.time()
        p, n = treinar_unet(x, alvo, (fin & (dp != k)).astype("float32"), epocas)
        pix[dp == k] = p[dp == k]
        log(f"  U-Net mancha 2024, dobra {k}: {n} recortes, {time.time() - t:.0f} s")
    saida["pix"] = np.where(np.isfinite(pix), np.round(np.nan_to_num(pix) * 250), 255).astype("uint8"); salvar(saida)
    return saida


def dobras_pixel(shape, tr):
    r, c = np.indices(shape)
    x, y = tr * (c.ravel() + .5, r.ravel() + .5)
    return dobras(x, y)[0].reshape(shape)


# ------------------------------------------------------------------ MDT condicionado -> limiar por pixel
def sementes_externas(z, tr, min_km2=1.0):
    """Entrada de água só pelos grandes vazios do MDT (canal, lagoa) e pela borda. As sementes do motor
    incluem também buracos de poucos pixels sem dado dentro do dique, que viram "nascentes" na cidade."""
    from scipy import ndimage as ndi
    v = np.isfinite(z)
    lab, _ = ndi.label(~v, structure=np.ones((3, 3)))
    km2 = np.bincount(lab.ravel()) * abs(tr.a * tr.e) / 1e6
    borda = np.zeros_like(v); borda[[0, -1], :] = True; borda[:, [0, -1]] = True
    return v & (ndi.binary_dilation(np.isin(lab, np.flatnonzero(km2 >= min_km2)) & ~v) | borda)


def derivados(z, tr, crs, blocos, por_bloco, limiar, art, log=print):
    """Limiar por pixel no MDT condicionado do colega + resumo hidrográfico por bloco, com cache em modelo_treinado/.
    Devolve (limiar uint8 ou None, DataFrame ou None). Sem a pasta do colega e sem cache, devolve (None, None)."""
    arq = Path(art) / "colega_derivados.npz"
    zc = mdt_condicionado(z, tr, crs)
    if zc is not None:
        lim = limiar(zc)
        hid = hidro_por_bloco(camadas(z.shape, tr, crs), por_bloco)
        np.savez_compressed(arq, lim_cond=lim, hidro=hid.values.astype("float32"), block_id=blocos.block_id.values)
        return lim, hid
    if arq.exists():
        g = np.load(arq)
        if g["lim_cond"].shape == z.shape and np.array_equal(g["block_id"], blocos.block_id.values):
            log("  pasta do colega ausente: usando modelo_treinado/colega_derivados.npz")
            return g["lim_cond"], pd.DataFrame(g["hidro"], columns=HIDRO)
    log("  sem os dados do colega: a suscetibilidade usa o limiar do nosso MDT com as sementes corrigidas")
    return None, None


# ------------------------------------------------------------------ buracos sem dado no MDT: mancha e casas em 3 versões
NIVEIS_BURACOS = (2.0, 2.5, 2.95, 3.12)     # régua (m)


def mdt_condicionado(z, tr, crs):
    """MDT condicionado do colega na grade do motor; None se a pasta dele não existir."""
    arq = COLEGA / "data/processed/hydrology/dem_breached_diagnostic.tif"
    if not arq.exists():
        return None
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.warp import reproject
    with rasterio.open(arq) as s:
        a = s.read(1, masked=True).astype("float32").filled(np.nan)
        zc = np.full(z.shape, np.nan, "float32")
        reproject(a, zc, src_transform=s.transform, src_crs=s.crs, dst_transform=tr, dst_crs=crs,
                  src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.average)
    zc[(zc <= 0) | ~np.isfinite(z)] = np.nan
    return zc


def _nativo_5m(mdt):
    """MDT de 50 cm agregado para 5 m por média e por máximo (o máximo preserva a crista do dique)."""
    import warnings
    import rasterio
    from rasterio.transform import Affine
    from rasterio.windows import Window
    with rasterio.open(mdt) as s:
        q = int(round(5 / abs(s.transform.a)))
        H, W = s.height // q, s.width // q
        out = {k: np.full((H, W), np.nan, "float32") for k in ("média", "máximo (crista preservada)")}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            for r in range(0, H, 150):
                h = min(150, H - r)
                a = s.read(1, window=Window(0, r * q, W * q, h * q)).astype("float32")
                a[(a <= 0) | (a > 1e3)] = np.nan
                a = a.reshape(h, q, W, q)
                for k, f in zip(out, (np.nanmean, np.nanmax)):
                    out[k][r:r + h] = f(a, (1, 3))
        return out, s.transform * Affine.scale(q, q)


def _transbordo(z, sem, rc, mancha, lo=1.0, hi=6.0):
    """Menor cota (m, precisão de 1 cm) em que a água vinda de `sem` chega ao pixel rc."""
    while hi - lo > .01:
        k = (lo + hi) / 2
        lo, hi = (lo, k) if mancha(z, k, sem)[rc] else (k, hi)
    return round(hi, 2)


def analise_buracos(z, tr, crs, sem, prot, alvo, casas, cadastro_kml, mdt, art, refazer=False, log=print):
    """Cenários com e sem dique em três versões do motor, contra a mancha e o cadastro de 2024, e a origem do salto
    de domicílios. Cache em modelo_treinado/analise_buracos.json (apague para refazer)."""
    import json
    import xml.etree.ElementTree as ET
    import rasterio
    from rasterio.windows import from_bounds
    from scipy import ndimage as ndi
    from pelotas_motor import mancha
    arq = Path(art) / "analise_buracos.json"
    if arq.exists() and not refazer:
        return json.loads(arq.read_text())
    log("    Buracos sem dado no MDT: cenários em três versões")
    ok = np.isfinite(z)
    ext = sementes_externas(z, tr)
    cad = set()
    for _, p in ET.iterparse(cadastro_kml):
        if p.tag.endswith("}Placemark"):
            d = {q.get("name"): q.text for q in p.findall(".//{*}SimpleData")}
            if str(d.get("COD_ESPECI")).strip().casefold() == "domicílio particular":
                cad.add(str(d.get("COD_UNICO_")).strip())
            p.clear()
    cod = casas.COD_UNICO_.astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    c, r = (~tr) * (casas.geometry.x.values, casas.geometry.y.values)
    c, r = np.floor(c).astype(int), np.floor(r).astype(int)
    den = (r >= 0) & (r < z.shape[0]) & (c >= 0) & (c < z.shape[1])
    r, c, real = r[den], c[den], cod.isin(cad).values[den]
    cotas = np.round(np.arange(1.5, 4.51, .05), 2)
    versoes = {"motor atual": (z, sem), "buracos corrigidos": (z, ext)}
    zc = mdt_condicionado(z, tr, crs)
    if zc is not None:
        versoes["MDT do colega"] = (zc, sem)
    tabela, curva, desloc = [], {}, {}
    for n, (zz, s) in versoes.items():
        melhor = max(cotas, key=lambda k: f1_iou(alvo[ok], mancha(zz, k, s)[ok])[0])
        desloc[n] = round(float(melhor) - 3.12, 2)
        curva[n] = {f"{k:.2f}": int(mancha(zz, k, s)[r, c].sum()) for k in np.round(np.arange(2.0, 3.31, .05), 2)}
        for modo, bloq in (("dique funcionando", prot), ("sem dique", None)):
            for rot, off in (("-0,17 m (atual)", -.17), ("calibrado para a versão", desloc[n])):
                if n == "motor atual" and off == desloc[n] and rot != "-0,17 m (atual)":
                    continue
                for nivel in NIVEIS_BURACOS:
                    m = mancha(zz, nivel + off, s, bloq)
                    f1, iou = f1_iou(alvo[ok], m[ok])
                    h = m[r, c]
                    tabela.append(dict(dique=modo, versao=n, deslocamento=rot, nivel_regua_m=nivel, cota_mdt_m=round(nivel + off, 2),
                                       domicilios=int(h.sum()), domicilios_do_cadastro_2024=int((h & real).sum()),
                                       F1=round(f1, 3), IoU=round(iou, 3), pct_dique_alagado=round(100 * float(m[prot & ok].mean()), 1)))
    # origem do salto: maior grupo de casas que entra num passo de 1 cm, com as sementes corrigidas
    passos = np.round(np.arange(2.0, 3.0, .01), 2)
    ant, salto = mancha(z, passos[0], ext), None
    for k in passos[1:]:
        m = mancha(z, k, ext)
        g = int(m[r, c].sum() - ant[r, c].sum())
        if salto is None or g > salto["casas"]:
            lab, _ = ndi.label(m & ~ant, np.ones((3, 3)))
            q = lab == np.bincount(lab.ravel())[1:].argmax() + 1
            salto = dict(cota=float(k), casas=g, q=q)
        ant = m
    q = salto.pop("q")
    ry, cx = np.nonzero(q)
    i = np.argmin((ry - ry.mean()) ** 2 + (cx - cx.mean()) ** 2)
    rc = (int(ry[i]), int(cx[i]))
    nivel_10 = _transbordo(z, ext, rc, mancha)
    # pixel por onde a água entra no pôlder em 10 m, e a altura da crista ali no MDT original
    baixo = nivel_10 - .03
    rio = mancha(z, baixo, ext)
    lab, _ = ndi.label(ok & (z < baixo), np.ones((3, 3)))
    viz = lambda m: ndi.binary_dilation(m, np.ones((3, 3)))
    passa = ok & (z >= baixo) & (z < nivel_10) & viz(lab == lab[rc]) & (viz(rio) | ext)   # encosta no pôlder e na água
    pr, pc = np.nonzero(passa)
    porta = tr * (pc[0] + .5, pr[0] + .5) if len(pr) else None
    crista = None
    if porta and Path(mdt).exists():
        with rasterio.open(mdt) as s:
            a = s.read(1, window=from_bounds(porta[0] - 40, porta[1] - 40, porta[0] + 40, porta[1] + 40, s.transform)).astype("float32")
        a[(a <= 0) | (a > 1e3)] = np.nan
        v = np.isfinite(a)
        fora = v & ndi.binary_dilation(~v, np.ones((3, 3)))
        if fora.any():                       # menor cota que liga o terreno baixo protegido ao lado de fora, em 50 cm
            for k in np.round(np.arange(1.5, 6, .02), 2):
                lab, _ = ndi.label(v & (a < k), np.ones((3, 3)))
                dentro_ = lab[v & (a < 1.0)]
                if set(np.unique(dentro_)) & set(np.unique(lab[fora])) - {0}:
                    crista = float(k)
                    break
    em5 = {}
    if Path(mdt).exists():
        Z, t5 = _nativo_5m(mdt)
        x, y = tr * (rc[1] + .5, rc[0] + .5)
        c5, r5 = (~t5) * (x, y)
        for n, zz in Z.items():
            em5[n] = _transbordo(zz, sementes_externas(zz, t5), (int(r5), int(c5)), mancha)
    nasc = sem & ~ext
    res = dict(
        real_2024=dict(pct_dique_alagado=round(100 * float(alvo[prot & ok].mean()), 1), cadastro_domicilios=len(cad)),
        deslocamento_calibrado_m=desloc, tabela=tabela, domicilios_sem_dique_por_cota=curva,
        salto=dict(cota_10m=salto["cota"], casas_num_passo_de_1cm=salto["casas"], area_km2=round(float(q.sum()) * abs(tr.a * tr.e) / 1e6, 2),
                   pct_da_area_alagada_de_fato_em_2024=round(100 * float(alvo[q].mean()), 1), casas_do_cadastro_2024_nela=int((q[r, c] & real).sum()),
                   ponto_de_entrada_xy=None if porta is None else [round(v) for v in porta], crista_no_MDT_50cm_m=crista,
                   transbordo_em_5m=em5),
        nascentes=dict(pixels=int(nasc.sum()), dentro_do_dique=int((nasc & prot).sum())))
    arq.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    pd.DataFrame(tabela).to_csv(Path(art) / "cenarios_tres_versoes.csv", index=False)
    return res


# ------------------------------------------------------------------ comparação na mesma base
def comparar(urb, modelos, limiares, alvo_px, valido_px, tr, k0, step, art):
    """Modelo antigo x colega x modelo novo, nos mesmos blocos, eventos e dobras.

    modelos: {nome: f(treino, teste, rótulo) -> escore nos blocos de teste}; limiares: {nome: raster uint8 de limiar}.
    Protocolos: "evento cruzado" (treina num evento, testa no outro), "evento cruzado + espacial" (além disso, a
    quadra de 1,5 km testada fica fora do treino) e "mesmo evento, blocos de validação" (divisão do ml_chuva).
    O corte do F1/IoU é escolhido no evento de TREINO fora da amostra; o rótulo do teste nunca é usado."""
    from sklearn.metrics import average_precision_score as ap
    dob, quadra = urb.dobra.values, dobras(urb.x, urb.y)[1]
    todos = np.ones(len(urb), bool)
    trn = (urb.conjunto == "treino").values
    y = {e: (urb[c] > 0).values for e, c in EVENTOS.items()}
    arq = Path(art) / "colega_unet_oof.npz"
    un = np.load(arq) if arq.exists() else None
    if un is not None and not np.array_equal(un["block_id"], urb.block_id.values):
        un = None
    r3 = lambda v: None if v is None else round(float(v), 3)

    def espacial(f, yy):
        p = np.zeros(len(urb))
        for k in range(N_DOBRAS):
            p[dob == k] = f(dob != k, dob == k, yy)
        return p
    linhas, brutos = [], {}
    for treino, teste in [("risco_0705", "pico_2505"), ("pico_2505", "risco_0705")]:
        esc = {n: dict(cruz=f(todos, todos, y[treino]), esp=espacial(f, y[treino]),
                       conj=f(trn, ~trn, y[teste])) for n, f in modelos.items()}
        if un is not None:
            tem = lambda k: un[k] if k in un.files else None
            cj = tem("conj_" + teste)
            esc["colega_unet"] = dict(cruz=tem("cruz_" + treino), esp=tem("esp_" + treino), conj=None if cj is None else cj[~trn])
        brutos[teste] = esc
        for chave, rot in [("cruz", "evento cruzado"), ("esp", "evento cruzado + espacial"), ("conj", "mesmo evento, blocos de validação")]:
            m = ~trn if chave == "conj" else todos
            for n, e in esc.items():
                if e[chave] is None or (chave != "conj" and e["esp"] is None):
                    linhas.append(dict(protocolo=rot, teste=teste, modelo=n, AP=None, situacao=NAO_AVALIADO))
                    continue
                d = dict(protocolo=rot, teste=teste, modelo=n, AP=r3(ap(y[teste][m], e[chave])))
                if chave != "conj":
                    f1, iou = f1_iou(y[teste], e[chave] >= melhor_corte(y[treino], e["esp"]))
                    d.update(F1=r3(f1), IoU=r3(iou))
                if n not in ("modelo_antigo",):
                    d["IC90_delta_AP_vs_antigo"] = bootstrap_delta(y[teste][m], e[chave], esc["modelo_antigo"][chave], quadra[m])
                linhas.append(d)
    # mancha por pixel contra o mapa de 2024: cota calibrada em 4 dobras, medida na 5ª
    dp = dobras_pixel(valido_px.shape, tr)
    cotas = np.arange(int(round((1.5 - k0) / step)), 141, 2)
    mancha = []
    for n, lim in limiares.items():
        pred, ks = np.zeros(valido_px.shape, bool), []
        for k in range(N_DOBRAS):
            t = valido_px & (dp != k)
            la, al = lim[t], alvo_px[t]
            ks.append(max(cotas, key=lambda c: f1_iou(al, la <= c)[0]))
            pred[dp == k] = lim[dp == k] <= ks[-1]
        f1, iou = f1_iou(alvo_px[valido_px], pred[valido_px])
        mancha.append(dict(modelo=n, F1=r3(f1), IoU=r3(iou), nivel_calibrado_por_dobra_m=[round(float(k0 + c * step), 2) for c in ks]))
    if un is not None and "pix" not in un.files:
        mancha.append(dict(modelo="colega_unet", F1=None, IoU=None, situacao=NAO_AVALIADO))
    elif un is not None:
        pix = un["pix"].astype("float32") / 250
        ok = valido_px & (un["pix"] < 255)
        f1, iou = f1_iou(alvo_px[valido_px], ((pix >= .5) & ok)[valido_px])
        mancha.append(dict(modelo="colega_unet", F1=r3(f1), IoU=r3(iou), AP=r3(ap(alvo_px[ok], pix[ok])), corte=0.5))
    return linhas, mancha


def f1_por_sorteio(urb, modelos, n=10):
    """O F1 por bloco depende do corte, e o corte depende do sorteio das dobras. Repete o evento cruzado com n sorteios
    (o modelo testado é sempre o mesmo; só muda o corte, escolhido fora da amostra no evento de treino)."""
    todos = np.ones(len(urb), bool)
    y = {e: (urb[c] > 0).values for e, c in EVENTOS.items()}
    out = []
    for treino, teste in [("risco_0705", "pico_2505"), ("pico_2505", "risco_0705")]:
        for nome, f in modelos.items():
            final, v = f(todos, todos, y[treino]), []
            for s in range(n):
                d = dobras(urb.x, urb.y, seed=100 + s)[0]
                p = np.zeros(len(urb))
                for k in range(N_DOBRAS):
                    p[d == k] = f(d != k, d == k, y[treino])
                v.append(f1_iou(y[teste], final >= melhor_corte(y[treino], p)))
            f1, iou = np.array(v).T
            out.append(dict(teste=teste, modelo=nome, sorteios=n, F1_medio=round(float(f1.mean()), 3), F1_min=round(float(f1.min()), 3),
                            F1_max=round(float(f1.max()), 3), IoU_medio=round(float(iou.mean()), 3)))
    return out


def mae_nivel(nivel):
    """MAE da previsão de nível do modelo (persistência) em dias corridos da série da ANA de 2024."""
    d = nivel.asfreq("D")
    return [dict(horizonte_dias=h, dias=int(x.notna().sum()), MAE_m=round(float(x.abs().mean()), 3), erro_max_m=round(float(x.abs().max()), 2))
            for h in (1, 2, 3) for x in [d.shift(-h) - d]]


def salvar_oof(oof, block_id, art):
    np.savez_compressed(Path(art) / "colega_unet_oof.npz", block_id=block_id,
                        **{k: v if k == "pix" else np.asarray(v, "float32") for k, v in oof.items()})


def main(epocas=50):
    """Treina a U-Net do colega na nossa base (cerca de 1h30 num Mac M-series) e refaz o relatório do modelo."""
    import joblib
    import pelotas_motor as pm
    import modelo as sm
    if not (sm.ART / "suscetibilidade_blocos.joblib").exists():
        sm.treinar()
    P = sm._caminhos()
    z, tr, crs = pm.ler_mdt(P["mdt"], 10, P["terreno30"])
    bl = joblib.load(sm.ART / "suscetibilidade_blocos.joblib")["blocos"]
    urb = bl[bl.dominio].reset_index(drop=True)
    prot = pm.mascara_dique(pm.ler_diques(P["diques"], crs), z.shape, tr)
    x = canais_unet(z, camadas(z.shape, tr, crs), prot)
    arq = sm.ART / "colega_unet_oof.npz"
    pronto = {}
    if arq.exists():                            # continua de onde parou
        g = np.load(arq)
        if np.array_equal(g["block_id"], urb.block_id.values):
            pronto = {k: g[k] for k in g.files if k != "block_id"}
    unet_fora_da_amostra(x, tr, urb, pm.ler_mapa_2024(P["mapa2024"], crs), epocas, pronto=pronto,
                         salvar=lambda o: salvar_oof(o, urb.block_id.values, sm.ART))
    sm.treinar()


if __name__ == "__main__":
    main()
