"""Aprendizado contínuo do nível (v2), ao lado do sistema diário já existente (mare_aprender.py cuida de tempo severo; aqui só enchente).
Regras: previsão é gravada ANTES do evento e nunca muda; previsão nunca vira observação; candidato só roda em sombra; promoção é sempre humana.
Uso: python src/aprender.py diario | status | candidato | promover --por NOME --motivo TEXTO | reverter --por NOME --motivo TEXTO
     python src/aprender.py avaliacao --fonte "Defesa Civil" --arquivo mapa.geojson --nota "..." """
import argparse, fcntl, hashlib, json, shutil, sqlite3, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[1]; DB = V2 / "dados_processados/mare_v2.sqlite3"; VERS = V2 / "modelos/versoes"; ATIVO = V2 / "modelos/ativo.json"; TZ = timezone(timedelta(hours=-3))
MIN_PARES, GANHO, ALTO = 60, .97, 1.5
SQL = """
CREATE TABLE IF NOT EXISTS observado(estacao TEXT, t TEXT, nivel REAL, fonte TEXT, recebido TEXT, PRIMARY KEY(estacao,t));
CREATE TABLE IF NOT EXISTS modelo(id TEXT PRIMARY KEY, criado TEXT, treinado_ate TEXT, arquivo TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS estado(papel TEXT PRIMARY KEY CHECK(papel IN ('ativo','candidato')), modelo TEXT, desde TEXT);
CREATE TABLE IF NOT EXISTS previsao(emitida TEXT, t0 TEXT, alvo TEXT, h INTEGER, modelo TEXT, nivel0 REAL, prev REAL, lo REAL, hi REAL, fora_treino REAL, PRIMARY KEY(t0,h,modelo), CHECK(alvo>t0));
CREATE TABLE IF NOT EXISTS decisao(instante TEXT, acao TEXT, de TEXT, para TEXT, por TEXT, motivo TEXT, metricas TEXT);
CREATE TABLE IF NOT EXISTS avaliacao(instante TEXT, fonte TEXT, arquivo TEXT, sha256 TEXT, nota TEXT);
CREATE TABLE IF NOT EXISTS execucao(instante TEXT, status TEXT, mensagem TEXT);
""" + "".join(f"CREATE TRIGGER IF NOT EXISTS {t}_{o} BEFORE {o.upper()} ON {t} BEGIN SELECT RAISE(ABORT,'registro imutavel'); END;\n" for t in ("observado", "previsao", "modelo", "decisao", "avaliacao") for o in ("update", "delete"))


def abrir(p=DB): db = sqlite3.connect(p, timeout=20); db.executescript(SQL); return db
def agora_(): return datetime.now(TZ).replace(microsecond=0)


def registrar_modelo(db, arq, nota, vers=VERS):
    import joblib
    id = hashlib.sha256(Path(arq).read_bytes()).hexdigest()[:12]; vers.mkdir(parents=True, exist_ok=True); d = vers / f"nivel_{id}.joblib"
    if not d.exists(): shutil.copy2(arq, d)
    db.execute("INSERT OR IGNORE INTO modelo VALUES(?,?,?,?,?)", (id, agora_().isoformat(), joblib.load(d)["treinado_ate"], d.name, nota)); return id


def papel(db, p): r = db.execute("SELECT modelo FROM estado WHERE papel=?", (p,)).fetchone(); return r[0] if r else None
def definir(db, p, m): db.execute("DELETE FROM estado WHERE papel=?", (p,)) if m is None else db.execute("INSERT OR REPLACE INTO estado VALUES(?,?,?)", (p, m, agora_().isoformat()))


def emitir(db, modelo, t0, n0, nv, fora, agora):
    """Só grava horizontes cujo alvo ainda não aconteceu."""
    k = 0
    for h, q in nv.items():
        alvo = t0 + pd.Timedelta(hours=h)
        if alvo <= pd.Timestamp(agora.replace(tzinfo=None)): continue
        k += db.execute("INSERT OR IGNORE INTO previsao VALUES(?,?,?,?,?,?,?,?,?,?)", (agora.isoformat(), str(t0), str(alvo), h, modelo, n0, n0 + q["centro"], n0 + q["lo"], n0 + q["hi"], fora)).rowcount
    return k


def pares(db, modelo=None):
    q = "SELECT p.*, o.nivel AS obs FROM previsao p JOIN observado o ON o.t=p.alvo AND o.estacao='88690050'"; return pd.read_sql_query(q + (" WHERE modelo=?" if modelo else ""), db, params=[modelo] if modelo else None)


def desempenho(d, ref):
    """Erro por horizonte, ganho sobre persistência, cobertura e alarme de degradação (erro recente > 1,5x o da validação, com 20+ pares)."""
    o = {}
    for h, g in d.groupby("h"): e = (g.prev - g.obs).abs(); r = ref.get(str(h)); u = e.tail(30); o[int(h)] = dict(pares=len(g), MAE_cm=round(100 * e.mean(), 2), persistencia_cm=round(100 * (g.nivel0 - g.obs).abs().mean(), 2), cobertura90=round(float(((g.obs >= g.lo) & (g.obs <= g.hi)).mean()), 3), degradado=bool(r and len(g) >= 20 and 100 * u.mean() > 1.5 * r))
    return o


def comparar(db, a, c):
    """Mesmas emissões e horizontes, alvos já observados. Nunca promove: só recomenda."""
    x = pares(db, a).merge(pares(db, c)[["t0", "h", "prev"]], on=["t0", "h"], suffixes=("", "_c")); x["dia"] = x.t0.str[:10]
    if x.dia.nunique() < MIN_PARES: return dict(situacao="coletando", dias=int(x.dia.nunique()), minimo=MIN_PARES)
    ea, ec = (x.prev - x.obs).abs(), (x.prev_c - x.obs).abs(); r = (ec.groupby(x.h).mean() / ea.groupby(x.h).mean()).mean(); al = x.obs >= ALTO; ra = float(ec[al].mean() / ea[al].mean()) if al.sum() >= 30 else None
    return dict(situacao="recomendar promoção (decisão humana)" if r < GANHO and (ra is None or ra <= 1) else "manter ativo", dias=int(x.dia.nunique()), razao_erro=round(float(r), 3), razao_erro_nivel_alto=ra)


def gravar_ativo(db): m = papel(db, "ativo"); ATIVO.write_text(json.dumps(dict(modelo=m, arquivo=f"versoes/nivel_{m}.joblib", desde=agora_().isoformat()), indent=1))


def iniciar(db):
    if papel(db, "ativo") is None: definir(db, "ativo", registrar_modelo(db, V2 / "modelos/nivel_canal_v2.joblib", "versão inicial v2")); gravar_ativo(db)


def diario():
    import joblib; from prever import clima_vivo, eclusa_viva, prever_nivel
    with (V2 / "dados_processados/mare_v2.lock").open("w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB); db = abrir(); agora = agora_(); erros = []
        with db: iniciar(db)
        try:
            s = eclusa_viva()
            with db: db.executemany("INSERT OR IGNORE INTO observado VALUES('88690050',?,?,?,?)", [(str(t), float(v), "ANA telemetria (bruto, não consistido)", agora.isoformat()) for t, v in s.dropna().items() if t <= pd.Timestamp(agora.replace(tzinfo=None))])
            met, av = clima_vivo(); erros += av
            with db:
                for p in ("ativo", "candidato"):
                    m = papel(db, p)
                    if not m: continue
                    M = joblib.load(VERS / f"nivel_{m}.joblib"); t0, n0, nv, F = prever_nivel(s, met, M); fx = M.get("faixas"); from nivel_dados import tabela
                    fora = float("nan")
                    if fx is not None: x = tabela(s[:t0], met.loc[:t0]).iloc[-1].reindex(fx.index); fora = float(((x < fx.lo) | (x > fx.hi)).mean())
                    print(p, m, "previsões novas:", emitir(db, m, t0, n0, nv, None if np.isnan(fora) else fora, agora))
        except Exception as e: erros.append(f"{type(e).__name__}: {e}")
        with db: db.execute("INSERT INTO execucao VALUES(?,?,?)", (agora.isoformat(), "parcial" if erros else "ok", json.dumps(erros, ensure_ascii=False)))
        status(db); print("\n".join(erros)); return int(bool(erros))


def status(db):
    f = V2 / "config/horizontes.json"; ref = json.loads(f.read_text()).get("mae_validacao_cm", {}) if f.exists() else {}; a, c = papel(db, "ativo"), papel(db, "candidato"); d = pares(db, a) if a else pd.DataFrame()
    o = dict(gerado_em=agora_().isoformat(), ativo=a, candidato=c, previsoes_gravadas=db.execute("SELECT count(*) FROM previsao").fetchone()[0], pares=len(d), desempenho=desempenho(d, ref) if len(d) else {}, entradas_fora_da_faixa_de_treino=db.execute("SELECT fora_treino FROM previsao ORDER BY emitida DESC LIMIT 1").fetchone(), comparacao=comparar(db, a, c) if a and c else None)
    (V2 / "resultados").mkdir(exist_ok=True); (V2 / "resultados/aprendizado.json").write_text(json.dumps(o, ensure_ascii=False, indent=1)); print(json.dumps(o, ensure_ascii=False, indent=1)); return o


def candidato(db):
    """Atualiza os dados do ano corrente, retreina e registra como candidato em sombra. Não altera o ativo."""
    import baixar_ana, baixar_meteo, treinar_producao
    baixar_ana.TELE = ["88690050", "88810100"]; baixar_ana.telemetria(agora_().year)
    ano = agora_().year
    for pasta, pre, fn in ((baixar_meteo.M, "era5", lambda: baixar_meteo.era5(ano)), (baixar_meteo.G, "prev", baixar_meteo.previstas)):
        velhos = list(pasta.glob(f"{pre}_*_{ano}.csv.gz")); guard = [v.rename(v.with_name("antigo_" + v.name)) for v in velhos]
        try: fn()
        except Exception:
            for g in guard: g.replace(g.with_name(g.name[7:]))
            raise
        for g in guard: g.unlink() if g.with_name(g.name[7:]).exists() else g.rename(g.with_name(g.name[7:]))
    (V2 / "dados_processados/era5.parquet").unlink(missing_ok=True); arq = V2 / "dados_processados/candidato.joblib"; treinar_producao.treinar(arq)
    with db: m = registrar_modelo(db, arq, "candidato"); definir(db, "candidato", m); db.execute("INSERT INTO decisao VALUES(?,?,?,?,?,?,?)", (agora_().isoformat(), "novo candidato", papel(db, "ativo"), m, "sistema", "treino com dados novos", "{}"))


def trocar(db, por, motivo, acao):
    if not (por or "").strip() or not (motivo or "").strip(): raise SystemExit("Informe --por e --motivo: a troca é uma decisão humana registrada.")
    a = papel(db, "ativo"); met = {}
    if acao == "promover":
        n = papel(db, "candidato")
        if not n: raise SystemExit("Não há candidato.")
        met = comparar(db, a, n)
        if not met["situacao"].startswith("recomendar"): raise SystemExit(f"Promoção recusada: {met}")
    else:
        r = db.execute("SELECT de FROM decisao WHERE acao='promover' AND para=? ORDER BY instante DESC LIMIT 1", (a,)).fetchone()
        if not r: raise SystemExit("Não há versão anterior para voltar.")
        n = r[0]
    with db: definir(db, "ativo", n); definir(db, "candidato", None if acao == "promover" else a); db.execute("INSERT INTO decisao VALUES(?,?,?,?,?,?,?)", (agora_().isoformat(), acao, a, n, por, motivo, json.dumps(met)))
    gravar_ativo(db); print(acao, a, "->", n)


def main():
    a = argparse.ArgumentParser(); a.add_argument("acao", choices=["diario", "status", "candidato", "promover", "reverter", "avaliacao"]); [a.add_argument(x) for x in ("--por", "--motivo", "--fonte", "--arquivo", "--nota")]; a = a.parse_args()
    if a.acao == "diario": return diario()
    db = abrir()
    with db: iniciar(db)
    if a.acao == "status": status(db)
    elif a.acao == "candidato": candidato(db)
    elif a.acao == "avaliacao":
        if not a.fonte or not a.arquivo: raise SystemExit("Informe --fonte e --arquivo.")
        b = Path(a.arquivo).read_bytes(); h = hashlib.sha256(b).hexdigest(); d = V2 / "dados_brutos/avaliacoes"; d.mkdir(parents=True, exist_ok=True); (d / f"{h[:12]}_{Path(a.arquivo).name}").write_bytes(b)
        with db: db.execute("INSERT INTO avaliacao VALUES(?,?,?,?,?)", (agora_().isoformat(), a.fonte, f"{h[:12]}_{Path(a.arquivo).name}", h, a.nota))
    else: trocar(db, a.por, a.motivo, a.acao)
    return 0
if __name__ == "__main__": sys.exit(main())
