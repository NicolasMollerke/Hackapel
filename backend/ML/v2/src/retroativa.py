"""Previsões RETROATIVAS: o que o modelo teria previsto em cada dia de 2024 a 2026, para aprender com o que já foi medido.

Regra única: em t0 só entra o que existia em t0.
- Nível: leituras até t0, com a limpeza refeita só com elas (a limpeza normal olha horas seguintes).
- Tempo passado: ERA5 até 6 dias antes (é quando ele sai); os 6 dias finais vêm da previsão arquivada de 1 dia antes.
- Tempo futuro: previsão arquivada do GFS (previous runs) emitida pelo menos MARGEM_H antes de t0. Nunca o ERA5.
- Modelo: treinado só com alvos anteriores ao corte da janela, e o corte é anterior a t0.
- Calibração (mistura, encolhimento, viés e faixa): só com erros cujo alvo é anterior ao corte.

Duas receitas são comparadas, com as mesmas emissões:
- "v2": a do modelo ativo, treinada só na Eclusa.
- "v2.1": também aprende com o Porto em 2024, encolhe para a leitura atual, corrige o viés e alarga a faixa.

Nada aqui se mistura com a operação: tabelas próprias no SQLite e origem "retroativa" em cada linha.
Uso: python src/retroativa.py bases [--corte 2026-07-01 --variante porto]   # pesado, com cache
     python src/retroativa.py validar                                     # leve: calibra, compara e grava
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from itertools import combinations

import joblib
import numpy as np
import pandas as pd

import series as S
from comum import BRUTO, EXP, PROC, RES
from nivel_dados import FUT, H, era5, niveis, previsto, tabela

PASTA = PROC / "retroativa"
MARGEM_H = 6  # a rodada do GFS só fica pronta horas depois do horário dela
ATRASO_ERA5 = pd.Timedelta(days=6)
PASSO_H = 6  # uma emissão a cada 6 horas
NIVEL_ALTO = 1.8
FIM_DO_TREINO_ORIGINAL = "2022-03-15"
TZ = timezone(timedelta(hours=-3))

# corte do treino, início da validação interna e o que cada modelo prevê (sempre depois do corte)
JANELAS = [
    dict(corte="2022-03-20", valida="2021-07-01", alvos=[("porto", "2024-05-10", "2024-12-31"), ("eclusa", "2025-04-01", "2025-10-01")]),
    dict(corte="2025-10-01", valida="2025-04-01", alvos=[("eclusa", "2025-10-01", "2026-01-01")]),
    dict(corte="2026-01-01", valida="2025-07-01", alvos=[("eclusa", "2026-01-01", "2026-07-01")]),
    dict(corte="2026-07-01", valida="2025-10-01", alvos=[("eclusa", "2026-07-01", "2100-01-01")]),
]
CHEIAS = {"2024": ("porto", "2024-05-10", "2024-12-31"), "2026": ("eclusa", "2026-01-01", "2026-12-31")}
NOME_CHEIA = {"2024": "Cheia de 2024, régua do Porto", "2026": "Cheia de 2026, régua da Eclusa"}


# ---- O que existia em t0 -----------------------------------------------------------------------------------


def niveis_brutos():
    """As réguas sem a limpeza (que usa horas seguintes). Os períodos com defeito continuam fora."""
    original = S.limpar
    S.limpar = lambda s, *a, **k: (s, 0)
    try:
        return niveis()
    finally:
        S.limpar = original


def antecedencia(l):
    """Dias de antecedência da previsão arquivada usada para t0+l: emitida pelo menos MARGEM_H antes de t0."""
    d = -(-(l + MARGEM_H) // 24)
    return next((n for n in (1, 2, 3, 5, 7) if n >= d), None)


def futuro_em(t0, prev):
    """168 h de previsão arquivada. As últimas horas sem rodada antiga o bastante repetem a última conhecida."""
    out = np.full((168, len(FUT)), np.nan, "float32")
    for l in range(1, 169):
        n = antecedencia(l)
        hora = t0 + pd.Timedelta(hours=l)
        if n is not None and hora in prev[n].index:
            out[l - 1] = prev[n].loc[hora, FUT].values
    return pd.DataFrame(out).ffill(limit=MARGEM_H).values.astype("float32")


def passado_em(t0, met, prev):
    """Tempo até t0: ERA5 já publicado e, depois dele, o que a rodada do dia anterior previa para cada hora."""
    ini, fim_era5 = t0 - pd.Timedelta(days=46), t0 - ATRASO_ERA5
    m = met.loc[ini:fim_era5].reindex(pd.date_range(ini, t0, freq="h"))
    recente = prev[1].reindex(m.index)
    for c in recente.columns:
        m[c] = m[c].fillna(recente[c])
    solo = [c for c in m if c.startswith("solo_")]
    m[solo] = m[solo].ffill(limit=24 * 10)
    return m


def emissao(bruto, t0, met, prev):
    """Entradas do modelo em t0, ou None se não há leitura recente ou previsão arquivada."""
    from modulo_a_redes import sequencias

    s = S.limpar(bruto.loc[t0 - pd.Timedelta(days=9):t0], .25, 7)[0]
    if s.empty or s.index[-1] != t0 or not np.isfinite(s.ffill(limit=3).iloc[-1]):
        return None
    F = futuro_em(t0, prev)
    if not np.isfinite(F).all():
        return None
    m = passado_em(t0, met, prev)
    X = tabela(s, m).iloc[[-1]]
    P, Fr = sequencias(dict(s=s, t=X.index, X=X, F=F[None]), m)
    return X, F, P[0], Fr[0]


def emissoes(log=print):
    """Todas as emissões de 2024 em diante, por régua. Guardadas em disco: dependem só dos dados baixados."""
    arq, marca = PASTA / "emissoes.joblib", PASTA / "emissoes.txt"
    if arq.exists() and marca.exists() and marca.read_text() == impressao_dos_dados():
        return joblib.load(arq)
    PASTA.mkdir(parents=True, exist_ok=True)
    met, prev, brutos, limpos = era5(), previsto(), niveis_brutos(), niveis()
    saida = {}
    for nome, bruto in brutos.items():
        lote = []
        datas = bruto.loc["2024-01-01":].dropna().index
        for t0 in datas[datas.hour % PASSO_H == 0]:
            e = emissao(bruto, t0, met, prev)
            if e is not None:
                lote.append((t0, *e))
        t = pd.DatetimeIndex([e[0] for e in lote])
        s = limpos[nome]
        n0 = np.array([e[1].n0.iloc[0] for e in lote])
        saida[nome] = dict(
            t=t, X=pd.concat([e[1] for e in lote]), F=np.stack([e[2] for e in lote]), P=np.stack([e[3] for e in lote]),
            Fr=np.stack([e[4] for e in lote]), n0=n0,
            obs=pd.DataFrame({h: s.reindex(t + pd.Timedelta(hours=h)).values for h in H}, index=t))
        log(nome, len(t), "emissões", t.min(), "a", t.max(), flush=True)
    joblib.dump(saida, arq, compress=3)
    marca.write_text(impressao_dos_dados())
    return saida


def impressao_dos_dados():
    """Muda quando um arquivo baixado muda."""
    fs = sorted([*(BRUTO / "ana/telemetria").glob("*.xml"), *(BRUTO / "gfs").glob("prev_*.csv.gz"), *(BRUTO / "meteo").glob("era5_*.csv.gz")])
    return hashlib.sha256("\n".join(f"{f.name} {f.stat().st_size}" for f in fs).encode()).hexdigest()


def falta_de_dados():
    """O que impede o treino neste computador, em palavras, ou None."""
    if not (PROC / "a_oof.parquet").exists() and not list((BRUTO / "meteo").glob("era5_pelotas_*.csv.gz")):
        return "Faltam as séries históricas (ANA e ERA5) neste computador. Elas não ficam no repositório: rode src/baixar_ana.py e src/baixar_meteo.py."
    for ano, regua, cod in (("2024", "Porto", "88810100"), ("2026", "Eclusa", "88690050")):
        if not list((BRUTO / "ana/telemetria").glob(f"{cod}_{ano}-*.xml")):
            return f"Falta a telemetria da régua {regua} em {ano}, usada para conferir a cheia. Rode src/baixar_ana.py."
        if not list((BRUTO / "gfs").glob(f"prev_*_{ano}.csv.gz")):
            return f"Faltam as previsões do tempo arquivadas de {ano}. Rode src/baixar_meteo.py."
    if not (EXP / "a_melhor_rede.json").exists():
        return "Falta a configuração da rede escolhida nos experimentos (a_melhor_rede.json)."
    return None


# ---- Modelos por corte ----------------------------------------------------------------------------------------


def componentes(base, X, F, P, Fr):
    """Previsão de cada peça do modelo (mudança de nível, em metros), sem calibração nenhuma."""
    from modulo_a import xh
    from modulo_a_final import prev_tab
    from modulo_a_redes import HN
    from treinar_producao import prever_redes

    rede = prever_redes(base, P, Fr, X[base["colunas_rede"]].values.astype("float32"))
    out = {}
    for h in H:
        p = prev_tab(base["modelos"][h], xh(dict(X=X, F=F), h))
        out[h] = pd.DataFrame({**p, **({"rede": rede[:, HN.index(h)]} if h in HN else {})}, index=X.index)
    return out


def dados_de_treino(variante):
    """Eclusa, ou Porto + Eclusa. A mudança de nível é o alvo, então o zero de cada régua não importa."""
    from modulo_a import montar
    from modulo_a_redes import HN, sequencias

    B, met, _ = montar()
    nomes = ["porto", "eclusa"] if variante == "porto" else ["eclusa"]
    partes = [(B[n], *sequencias(B[n], met)) for n in nomes]
    X = pd.concat([b["X"] for b, _, _ in partes])
    Y = pd.concat([b["Y"] for b, _, _ in partes])
    return dict(t=X.index, X=X, Y=Y, Yn=Y[HN].values, F=np.concatenate([b["F"] for b, _, _ in partes]),
                P=np.concatenate([p for _, p, _ in partes]), Fr=np.concatenate([f for _, _, f in partes]),
                porto=np.concatenate([np.full(len(b["t"]), n == "porto") for n, (b, _, _) in zip(nomes, partes)]))


def ajustar(d, corte, sementes, log=print):
    """Treina com todo alvo ANTERIOR ao corte. Devolve no formato do arquivo do modelo (prever_redes lê igual)."""
    from modulo_a import colunas, xh
    from modulo_a_final import ajusta_tab
    from modulo_a_redes import HN, interna, treinar_rede

    c, t = pd.Timestamp(corte), d["t"]
    tabs = {h: ajusta_tab(xh(d, h), d["Y"][h].values, np.asarray(t + pd.Timedelta(hours=h) < c)) for h in H}
    log("  tabulares prontos", corte, flush=True)
    tr = np.column_stack([t + pd.Timedelta(hours=h) < c for h in HN]) & np.isfinite(d["Yn"])
    ti, vi = interna(t, tr)
    cE = colunas(d["X"], "tudo_sem_previsao")
    hp = json.loads((EXP / "a_melhor_rede.json").read_text())["hp"]
    redes = []
    for s in sementes:
        e = treinar_rede(d["P"], d["Fr"], d["X"][cE].values.astype("float32"), d["Yn"], ti, vi, hp, s)[1]["estado"]
        redes.append({**e, "pesos": {k: v.cpu().numpy() for k, v in e["pesos"].items()}})
        log("  rede", s, flush=True)
    return dict(modelos=tabs, redes=redes, colunas_rede=cE, horizontes=H,
                treinado_ate=str(max(t[np.asarray(t + pd.Timedelta(hours=1) < c)])))


def variante_da_janela(variante, corte):
    """Antes de o Porto ter dados, as duas receitas treinam igual: não precisa repetir a conta."""
    return "eclusa" if pd.Timestamp(corte) <= pd.Timestamp("2024-05-10") else variante


def em_dia(pronta, janela, log=print):
    """Só a última janela envelhece: refaz quando já há uma semana de emissões que ela não previu."""
    regua, ini, fim = janela["alvos"][-1]
    if pd.Timestamp(fim) < pd.Timestamp.now():
        return True
    t = emissoes(log)[regua]["t"]
    return t[t < fim].max() - pronta["emissoes"].t0.max() <= pd.Timedelta(days=7)


def base(janela, variante, log=print):
    """Peças previstas na validação interna e nas emissões da janela, para um corte. Com cache em disco."""
    variante = variante_da_janela(variante, janela["corte"])
    arq = PASTA / f"base_{variante}_{janela['corte']}.joblib"
    if arq.exists() and em_dia(pronta := joblib.load(arq), janela, log):
        return pronta
    t0, d = time.time(), dados_de_treino(variante)
    log("base", variante, janela["corte"], flush=True)
    # 1. Validação interna: treina até `valida` e prevê até o corte. Serve para a primeira calibração.
    m = ajustar(d, janela["valida"], (0, 1), log)
    k = np.asarray((d["t"] >= janela["valida"]) & (d["t"] < janela["corte"])) & ~d["porto"]
    val = {}
    for h, p in componentes(m, d["X"][k], d["F"][k], d["P"][k], d["Fr"][k]).items():
        p = p.assign(n0=d["X"].n0.values[k], y=d["Y"][h].values[k])
        val[h] = p[(p.index + pd.Timedelta(hours=h) < pd.Timestamp(janela["corte"])) & p.y.notna()]
    # 2. Treina até o corte e prevê as emissões retroativas, todas posteriores.
    m = ajustar(d, janela["corte"], (0, 1, 2), log)
    E, partes = emissoes(log), []
    for regua, ini, fim in janela["alvos"]:
        e = E[regua]
        k = np.asarray((e["t"] >= ini) & (e["t"] < fim))
        if not k.any():
            continue
        assert pd.Timestamp(m["treinado_ate"]) < e["t"][k].min(), "o treino alcançaria a emissão"
        for h, p in componentes(m, e["X"][k], e["F"][k], e["P"][k], e["Fr"][k]).items():
            partes.append(p.assign(regua=regua, t0=e["t"][k], h=h, n0=e["n0"][k], obs=e["obs"][h].values[k]))
    saida = dict(val=val, emissoes=pd.concat(partes, ignore_index=True), treinado_ate=m["treinado_ate"])
    joblib.dump(saida, arq, compress=3)
    log("base pronta", variante, janela["corte"], round(time.time() - t0), "s", flush=True)
    return saida


# ---- Calibração: só com erros que já tinham sido medidos no corte ---------------------------------------------

MIN_AMOSTRA = 30  # abaixo disso, a tela mostra "amostra pequena"
ALVO_FAIXA = .9
LAMBDAS = np.round(np.arange(0, 1.21, .05), 2)
PECAS = ("ridge", "hgb", "rede")


def misturas(p):
    c = [x for x in PECAS if x in p and p[x].notna().all()]
    return [list(k) for n in range(1, len(c) + 1) for k in combinations(c, n)]


def nota(erro, alto):
    """Erro médio; com amostra de nível alto, metade do peso é dela: é quando a previsão importa."""
    e = float(np.abs(erro).mean())
    return .5 * e + .5 * float(np.abs(erro[alto]).mean()) if alto.sum() >= MIN_AMOSTRA else e


def folga(p, c, vies=0.):
    """Quanto a faixa precisa crescer para cada caso caber (negativo: sobrou espaço)."""
    return np.maximum(np.minimum(p.lo + vies, c) - p.y, p.y - np.maximum(p.hi + vies, c)).values


def calibrar(p, receita):
    """p: uma linha por previsão, com as peças, lo, hi, n0 e y (mudança medida). Devolve o que aplicar() usa."""
    alto = np.asarray(p.n0 + p.y >= NIVEL_ALTO)
    if receita == "v2":  # a receita ativa: a mistura de menor erro e uma folga única
        m = min(misturas(p), key=lambda k: float((p[k].mean(axis=1) - p.y).abs().mean()))
        c = p[m].mean(axis=1)
        return dict(mistura=m, encolhe=1., vies=0., cqr=float(np.quantile(folga(p, c), ALVO_FAIXA)), n=len(p))
    m, lam = min(((k, l) for k in misturas(p) for l in LAMBDAS), key=lambda x: nota((x[1] * p[x[0]].mean(axis=1) - p.y).values, alto))
    c = lam * p[m].mean(axis=1)
    # O viés puxa para zero quando há poucos casos. A faixa cobre 90% no geral e também com o nível alto.
    b = float((p.y - c).median()) * len(p) / (len(p) + 60)
    s = folga(p, c + b, b)
    cqr = max([float(np.quantile(s, ALVO_FAIXA))] + ([float(np.quantile(s[alto], ALVO_FAIXA))] if alto.sum() >= MIN_AMOSTRA else []))
    return dict(mistura=m, encolhe=float(lam), vies=b, cqr=cqr, n=len(p))


def aplicar(p, k):
    c = k["encolhe"] * p[k["mistura"]].mean(axis=1) + k["vies"]
    return pd.DataFrame(dict(centro=c, lo=np.minimum(p.lo + k["vies"], c) - k["cqr"], hi=np.maximum(p.hi + k["vies"], c) + k["cqr"]))


def passados(anteriores, h, corte):
    """Erros das janelas anteriores já medidos no corte: o alvo tem de ser anterior a ele."""
    partes = []
    for e in anteriores:
        g = e[(e.h == h) & e.obs.notna()]
        g = g[g.t0 + pd.Timedelta(hours=h) < pd.Timestamp(corte)]
        g = g.assign(y=g.obs - g.n0)
        partes.append(g[[c for c in (*PECAS, "lo", "hi", "n0", "y") if c in g]])
    return partes


def juntar(val, partes):
    """Validação interna + pares retroativos. Cada conjunto pesa pelo número de casos a cada 6 horas."""
    v = val[val.index.hour % PASSO_H == 0]
    d = pd.concat([v, *partes], ignore_index=True)
    return d.dropna(axis=1, how="all")


# ---- Previsões retroativas das duas receitas ------------------------------------------------------------------


def dentro_do_treino(t0, treinado_ate):
    """A previsão cairia no período que o modelo já viu: fica marcada e fora das métricas principais."""
    return pd.Timestamp(t0) <= pd.Timestamp(treinado_ate)


def prever_janelas(variante, receita, log=print, bases=None):
    """Uma linha por previsão retroativa. `bases` troca as bases em teste."""
    linhas, anteriores, cal = [], [], []
    for j in JANELAS:
        b = bases[j["corte"]] if bases else base(j, variante, log)
        e = b["emissoes"]
        for h in sorted(e.h.unique()):
            v, g = b["val"][h], e[e.h == h]
            p = v if receita == "v2" else juntar(v, passados(anteriores, h, j["corte"]))
            k = calibrar(p, receita)
            cal.append(dict(corte=j["corte"], h=int(h), **k))
            q = aplicar(g, k)
            linhas.append(pd.DataFrame(dict(
                receita=receita, regua=g.regua, corte=j["corte"], t0=g.t0, alvo=g.t0 + pd.Timedelta(hours=int(h)), h=int(h), nivel0=g.n0,
                prev=g.n0 + q.centro, lo=g.n0 + q.lo, hi=g.n0 + q.hi, obs=g.obs,
                dentro_treino=[dentro_do_treino(t, b["treinado_ate"]) for t in g.t0])))
        anteriores.append(e)
    return pd.concat(linhas, ignore_index=True), cal


# ---- Métricas --------------------------------------------------------------------------------------------------


def cm(x):
    return None if x is None or not np.isfinite(x) else round(100 * float(x), 2)


def medir(g):
    """Um prazo de uma receita."""
    e, alto = g.prev - g.obs, g.obs >= NIVEL_ALTO
    dentro = (g.obs >= g.lo) & (g.obs <= g.hi)
    return dict(erro_cm=cm(e.abs().mean()), vies_cm=cm(e.mean()), cobertura=round(float(dentro.mean()), 3),
                largura_cm=cm((g.hi - g.lo).mean()), erro_alto_cm=cm(e[alto].abs().mean()) if alto.any() else None,
                cobertura_alto=round(float(dentro[alto].mean()), 3) if alto.any() else None,
                nao_previstos=int((alto & (g.prev < NIVEL_ALTO)).sum()), fora_ate_da_faixa=int((alto & (g.hi < NIVEL_ALTO)).sum()),
                alarmes_falsos=int((~alto & (g.prev >= NIVEL_ALTO)).sum()))


def por_prazo(a, c):
    """Receita ativa, candidata e repetir a leitura atual, nas MESMAS previsões."""
    out = []
    for h in H:
        x, y = a[a.h == h], c[c.h == h]
        if x.empty:
            continue
        p, alto = (x.nivel0 - x.obs).abs(), x.obs >= NIVEL_ALTO
        out.append(dict(h=h, n=len(x), dias=int(x.t0.dt.date.nunique()), n_alto=int(alto.sum()), amostra_pequena=len(x) < MIN_AMOSTRA,
                        ativo=medir(x), candidato=medir(y),
                        persistencia=dict(erro_cm=cm(p.mean()), erro_alto_cm=cm(p[alto].mean()) if alto.any() else None,
                                          nao_previstos=int((alto & (x.nivel0 < NIVEL_ALTO)).sum()))))
    return out


def razao(prazos, contra, campo):
    r = [p["candidato"][campo] / p[contra][campo] for p in prazos if p["candidato"][campo] is not None and p[contra][campo]]
    return round(float(np.mean(r)), 3) if r else None


def recomendar(periodos):
    """Só recomenda se o candidato ganhar do ativo e de repetir a leitura atual nas DUAS cheias, sem perder nada importante."""
    contra, cheias = [], {}
    for ano in CHEIAS:
        P = next((x for x in periodos if x["id"] == ano), None)
        if not P or not P["prazos"] or min(p["n_alto"] for p in P["prazos"]) < MIN_AMOSTRA:
            contra.append(f"faltam comparações com o nível alto na cheia de {ano}")
            continue
        z = P["prazos"]
        r = {f"{nome}_{q}": razao(z, q, campo) for nome, campo in (("alto", "erro_alto_cm"), ("geral", "erro_cm")) for q in ("ativo", "persistencia")}
        cheias[ano] = r
        for q, nome in (("ativo", "o modelo ativo"), ("persistencia", "repetir a leitura atual")):
            if not r[f"alto_{q}"] < 1:
                contra.append(f"na cheia de {ano}, com o nível alto, errou {_pct(r[f'alto_{q}'])} que {nome}")
            elif not r[f"geral_{q}"] < 1:
                contra.append(f"no período da cheia de {ano}, errou {_pct(r[f'geral_{q}'])} que {nome}")
        fa, fc = (sum(p[x]["nao_previstos"] for p in z) for x in ("ativo", "candidato"))
        if fc > fa:
            contra.append(f"na cheia de {ano}, deixou de prever nível alto {fc} vezes, contra {fa} do ativo")
        cob = float(np.average([p["candidato"]["cobertura"] for p in z], weights=[p["n"] for p in z]))
        r["cobertura"] = round(cob, 3)
        if cob < .85:
            contra.append(f"na cheia de {ano}, a faixa acertou só {100 * cob:.0f}% das vezes, e deveria acertar 90%")
    return dict(pode_promover=not contra, motivos=contra or ["errou menos que o modelo ativo e que repetir a leitura atual nas duas cheias, com a faixa cobrindo o prometido"], cheias=cheias)


def _pct(r):
    d = round(100 * (r - 1))
    return f"{d}% mais" if d > 0 else "praticamente o mesmo"


def serie(a, c, ano):
    """Previsto e medido na cheia, com a faixa, para o gráfico: o período com nível alto e 10 dias de cada lado."""
    regua, ini, fim = CHEIAS[ano]
    a, c = (x[(x.regua == regua) & (x.t0 >= ini) & (x.t0 <= fim)] for x in (a, c))
    alto = a[a.obs >= NIVEL_ALTO].alvo
    if alto.empty:
        return None
    lado = pd.Timedelta(days=10)
    ini, fim = alto.min() - lado, alto.max() + lado
    prazos = {}
    for h in (24, 72):
        x = a[(a.h == h) & a.alvo.between(ini, fim)].set_index("alvo")
        y = c[(c.h == h)].set_index("alvo").reindex(x.index)
        prazos[h] = [[t.replace(tzinfo=TZ).isoformat(), *(round(float(v), 3) for v in (o, p.prev, p.lo, p.hi, q.prev, q.lo, q.hi))]
                     for t, o, p, q in zip(x.index, x.obs, x.itertuples(), y.itertuples())]
    return dict(id=ano, nome=NOME_CHEIA[ano], regua=regua, colunas=["alvo", "medido", "ativo", "ativo_lo", "ativo_hi", "candidato", "candidato_lo", "candidato_hi"], prazos=prazos)


# ---- Gravação ----------------------------------------------------------------------------------------------------

SQL = """
CREATE TABLE IF NOT EXISTS observado_retro(lote TEXT, regua TEXT, t TEXT, nivel REAL, PRIMARY KEY(lote,regua,t));
CREATE TABLE IF NOT EXISTS previsao_retro(lote TEXT, origem TEXT CHECK(origem='retroativa'), receita TEXT, regua TEXT, corte TEXT, t0 TEXT, alvo TEXT, h INTEGER, nivel0 REAL,
 prev REAL, lo REAL, hi REAL, dentro_treino INTEGER, PRIMARY KEY(lote,receita,regua,t0,h), CHECK(alvo>t0), CHECK(dentro_treino=1 OR t0>=corte));
""" + "".join(f"CREATE TRIGGER IF NOT EXISTS {t}_{o} BEFORE {o.upper()} ON {t} BEGIN SELECT RAISE(ABORT,'registro imutavel'); END;\n" for t in ("observado_retro", "previsao_retro") for o in ("update", "delete"))


def gravar(db, d):
    """Tabelas próprias, só de acréscimo: nunca se misturam com as previsões da operação. O lote é a impressão digital do conteúdo."""
    db.executescript(SQL)
    d = d.assign(t0=d.t0.astype(str), alvo=d.alvo.astype(str), dentro_treino=d.dentro_treino.astype(int))
    lote = hashlib.sha256(pd.util.hash_pandas_object(d, index=False).values.tobytes()).hexdigest()[:12]
    cols = ["receita", "regua", "corte", "t0", "alvo", "h", "nivel0", "prev", "lo", "hi", "dentro_treino"]
    with db:
        db.executemany(f"INSERT OR IGNORE INTO previsao_retro(lote,origem,{','.join(cols)}) VALUES(?,'retroativa',{','.join('?' * len(cols))})", [(lote, *x) for x in d[cols].itertuples(index=False)])
        o = d[d.obs.notna()].drop_duplicates(["regua", "alvo"])
        db.executemany("INSERT OR IGNORE INTO observado_retro VALUES(?,?,?,?)", [(lote, *x) for x in o[["regua", "alvo", "obs"]].itertuples(index=False)])
    return lote


def resultado(a, c, cal, operacao=None):
    """O que a tela mostra. Só entra nas contas o que está fora do treino e já foi medido."""
    fora = [x[~x.dentro_treino & x.obs.notna()] for x in (a, c)]
    recortes = [("tudo", "2024 a 2026, todas as previsões", None)] + [(k, NOME_CHEIA[k], v) for k, v in CHEIAS.items()]
    periodos = []
    for id_, nome, r in recortes:
        x, y = (f if r is None else f[(f.regua == r[0]) & (f.t0 >= r[1]) & (f.t0 <= r[2])] for f in fora)
        if len(x):
            periodos.append(dict(id=id_, nome=nome, regua=r[0] if r else None, de=str(x.t0.min().date()), ate=str(x.alvo.max().date()), emissoes=int(x[["regua", "t0"]].drop_duplicates().shape[0]), prazos=por_prazo(x, y)))
    return dict(gerado_em=datetime.now(TZ).isoformat(timespec="seconds"), origem="retroativa", nivel_alto_m=NIVEL_ALTO, minimo_amostra=MIN_AMOSTRA,
                receitas=dict(ativo="receita do modelo ativo (v2): treina só na régua da Eclusa", candidato="receita candidata (v2.1): aprende também com o Porto em 2024, corrige o viés e alarga a faixa"),
                periodos=periodos, recomendacao=recomendar(periodos), series=[s for s in (serie(*fora, k) for k in CHEIAS) if s],
                dentro_do_treino=dict(previsoes=int(a.dentro_treino.sum()), motivo="Não há previsão do tempo arquivada antes de 2024, então não dá para refazer com honestidade o período de treino original (até mar/2022). Se alguma previsão cair no treino, ela fica marcada e fora destas contas."),
                sem_dados="A régua da Eclusa não tem dados de abril de 2022 a março de 2025.",
                ressalva="O desenho da rede foi escolhido em testes que incluíam dados até junho de 2026. Os pesos, o viés e a faixa de cada previsão usam só o passado, mas essa escolha pode deixar o resultado um pouco otimista.",
                calibracao=[x for x in cal if x["corte"] == JANELAS[-1]["corte"]], pares_da_operacao=operacao)


def validar(log=print):
    """Calibra, compara, grava no livro e escreve resultados/retroativa.json. Não toca em nenhum modelo."""
    from aprender import abrir, pares, papel

    a, _ = prever_janelas("eclusa", "v2", log)
    c, cal = prever_janelas("porto", "v2.1", log)
    # Só as previsões que as duas receitas fizeram: mesma régua, mesma emissão, mesmo prazo.
    chave = ["regua", "t0", "h"]
    iguais = a[chave].merge(c[chave])
    a, c = (x.merge(iguais, on=chave).sort_values(chave, ignore_index=True) for x in (a, c))
    db = abrir()
    n = len(pares(db, papel(db, "ativo"))) if papel(db, "ativo") else 0
    o = resultado(a, c, cal, n)
    o["lote"] = gravar(db, pd.concat([a, c], ignore_index=True))
    (RES / "retroativa.json").write_text(json.dumps(o, ensure_ascii=False, separators=(",", ":")))
    return o


def treinar_candidato(arq, log=print):
    """Modelo da receita v2.1 com tudo o que já foi medido, no mesmo formato do ativo. Só escreve `arq`."""
    agora = pd.Timestamp(datetime.now(TZ).replace(tzinfo=None))
    d = dados_de_treino("porto")
    m = ajustar(d, agora, (0, 1, 2), log)
    bases = [base(j, "porto", log) for j in JANELAS]
    esc = {}
    for h in H:
        pool = juntar(bases[-1]["val"][h], passados([b["emissoes"] for b in bases], h, agora))
        k = calibrar(pool, "v2.1")
        resto = pool.y - aplicar(pool, k).centro
        esc[h] = dict(mistura=k["mistura"], cqr=k["cqr"], encolhe=k["encolhe"], vies=k["vies"], resid=np.quantile(resto, np.linspace(.005, .995, 199)), mae=100 * float(resto.abs().mean()))
    q = d["X"].quantile([.001, .999])
    joblib.dump({**m, "receita": "v2.1", "escolhas": esc, "mistura": "; ".join(f"{h} h: {'+'.join(v['mistura'])}" for h, v in esc.items()),
                 "mae_cm": {h: v["mae"] for h, v in esc.items()}, "faixas": pd.DataFrame(dict(lo=q.iloc[0], hi=q.iloc[1]))}, arq, compress=3)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("acao", choices=["emissoes", "bases", "validar"])
    a.add_argument("--corte")
    a.add_argument("--variante", choices=["eclusa", "porto"])
    a = a.parse_args()
    if a.acao == "emissoes":
        emissoes()
    elif a.acao == "bases":
        for j in JANELAS:
            for v in ("eclusa", "porto"):
                if a.corte in (None, j["corte"]) and a.variante in (None, v):
                    base(j, v)
    else:
        o = validar()
        print(json.dumps(o["recomendacao"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
