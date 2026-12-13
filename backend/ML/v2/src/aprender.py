"""Aprendizado contínuo do nível (v2), ao lado do sistema diário já existente (mare_aprender.py cuida de tempo severo; aqui só enchente).
Regras: previsão é gravada ANTES do evento e nunca muda; previsão nunca vira observação; candidato só roda em sombra; promoção é sempre humana.
Uso: python src/aprender.py diario | status | candidato | promover --por NOME --motivo TEXTO | reverter --por NOME --motivo TEXTO
     python src/aprender.py avaliacao --fonte "Defesa Civil" --arquivo mapa.geojson --nota "..." """
import argparse, fcntl, hashlib, json, shutil, signal, sqlite3, sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np, pandas as pd
V2 = Path(__file__).resolve().parents[1]; DB = V2 / "dados_processados/mare_v2.sqlite3"; VERS = V2 / "modelos/versoes"; ATIVO = V2 / "modelos/ativo.json"; TZ = timezone(timedelta(hours=-3))
MIN_PARES, GANHO, ALTO = 60, .97, 1.5
MIN_NOVOS, MIN_COBERTURA, SEPARA_EVENTO_H = 30, .8, 72  # dias novos para treinar; cobertura mínima do P05–P95; intervalo que separa duas cheias
RECUSADO, OCUPADO = 20, 75  # códigos de saída: regra não atendida; outra execução em curso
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
def sair(codigo, msg): print(msg, file=sys.stderr); raise SystemExit(codigo)


@contextmanager
def trava():
    """Uma execução por vez neste computador: rodada diária, treino e troca de versão mexem nos mesmos arquivos."""
    DB.parent.mkdir(parents=True, exist_ok=True)
    with (V2 / "dados_processados/mare_v2.lock").open("w") as lk:
        try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: sair(OCUPADO, "Já há uma execução do aprendizado em curso.")
        yield


def registrar_modelo(db, arq, nota, vers=VERS):
    import joblib
    id = hashlib.sha256(Path(arq).read_bytes()).hexdigest()[:12]; vers.mkdir(parents=True, exist_ok=True); d = vers / f"nivel_{id}.joblib"
    if not d.exists(): shutil.copy2(arq, d)
    db.execute("INSERT OR IGNORE INTO modelo VALUES(?,?,?,?,?)", (id, agora_().isoformat(), joblib.load(d)["treinado_ate"], d.name, nota)); return id


def papel(db, p): r = db.execute("SELECT modelo FROM estado WHERE papel=?", (p,)).fetchone(); return r[0] if r else None
def definir(db, p, m): db.execute("DELETE FROM estado WHERE papel=?", (p,)) if m is None else db.execute("INSERT OR REPLACE INTO estado VALUES(?,?,?)", (p, m, agora_().isoformat()))


def emitir(db, modelo, t0, n0, nv, fora, agora, treinado_ate=None):
    """Só grava horizontes cujo alvo ainda não aconteceu. Um modelo treinado com dados depois de t0 já viu a resposta: não emite."""
    k = 0
    if treinado_ate and pd.Timestamp(treinado_ate) > pd.Timestamp(t0): print(f"{modelo}: treinado até {treinado_ate}, depois da leitura de {t0}; nada gravado."); return k
    for h, q in nv.items():
        alvo = t0 + pd.Timedelta(hours=h)
        if alvo <= pd.Timestamp(agora.replace(tzinfo=None)): continue
        k += db.execute("INSERT OR IGNORE INTO previsao VALUES(?,?,?,?,?,?,?,?,?,?)", (agora.isoformat(), str(t0), str(alvo), h, modelo, n0, n0 + q["centro"], n0 + q["lo"], n0 + q["hi"], fora)).rowcount
    return k


def pares(db, modelo=None):
    """Previsão e medição da MESMA régua (Eclusa), no horário alvo, em ordem de tempo."""
    q = "SELECT p.*, o.nivel AS obs FROM previsao p JOIN observado o ON o.t=p.alvo AND o.estacao='88690050'"; return pd.read_sql_query(q + (" WHERE modelo=?" if modelo else "") + " ORDER BY p.alvo, p.t0", db, params=[modelo] if modelo else None)


def desempenho(d, ref):
    """Por horizonte: erro, viés, ganho sobre a persistência, cobertura, nível alto e degradação.
    Degradado (com 20+ pares): erro recente > 1,5x o da validação, ou a faixa recente cobre menos que MIN_COBERTURA."""
    o = {}
    for h, g in d.groupby("h"):
        e = (g.prev - g.obs).abs(); r = ref.get(str(h)); dentro = (g.obs >= g.lo) & (g.obs <= g.hi); al = g.obs >= ALTO; motivos = []
        if len(g) >= 20:
            if r and 100 * e.tail(30).mean() > 1.5 * r: motivos.append("erro recente acima de 1,5 vez o da validação")
            if dentro.tail(30).mean() < MIN_COBERTURA: motivos.append("a faixa recente cobre menos que o prometido")
        o[int(h)] = dict(pares=len(g), MAE_cm=round(100 * e.mean(), 2), vies_cm=round(100 * (g.prev - g.obs).mean(), 2), persistencia_cm=round(100 * (g.nivel0 - g.obs).abs().mean(), 2), cobertura90=round(float(dentro.mean()), 3), validacao_cm=round(r, 2) if r else None, degradado=bool(motivos), motivos=motivos,
                         nivel_alto=dict(pares=int(al.sum()), MAE_cm=round(100 * e[al].mean(), 2) if al.any() else None, cobertura90=round(float(dentro[al].mean()), 3) if al.any() else None, nao_previstos=int((al & (g.prev < ALTO)).sum()), fora_ate_da_faixa=int((al & (g.hi < ALTO)).sum()), alarmes_falsos=int((~al & (g.prev >= ALTO)).sum())))
    return o


def por_evento(x):
    """Cada cheia observada é um bloco: pontos altos separados por mais de SEPARA_EVENTO_H são cheias diferentes."""
    a = x[x.obs >= ALTO].copy()
    if a.empty: return []
    a["t"] = pd.to_datetime(a.alvo); a = a.sort_values("t"); a["ev"] = (a.t.diff() > pd.Timedelta(hours=SEPARA_EVENTO_H)).cumsum()
    return [dict(inicio=str(g.t.min()), fim=str(g.t.max()), pares=len(g), pico=round(float(g.obs.max()), 2), ativo_cm=round(100 * (g.prev - g.obs).abs().mean(), 2), candidato_cm=round(100 * (g.prev_c - g.obs).abs().mean(), 2), nao_previstos_ativo=int((g.prev < ALTO).sum()), nao_previstos_candidato=int((g.prev_c < ALTO).sum())) for _, g in a.groupby("ev")]


def comparar(db, a, c):
    """Mesmas emissões e horizontes, alvos já observados (todos depois do treino dos dois). Nunca promove: só recomenda."""
    x = pares(db, a).merge(pares(db, c)[["t0", "h", "prev", "lo", "hi"]], on=["t0", "h"], suffixes=("", "_c")); x["dia"] = x.t0.str[:10]
    if x.dia.nunique() < MIN_PARES: return dict(situacao="coletando", dias=int(x.dia.nunique()), minimo=MIN_PARES)
    ea, ec = (x.prev - x.obs).abs(), (x.prev_c - x.obs).abs(); r = (ec.groupby(x.h).mean() / ea.groupby(x.h).mean()).mean(); al = x.obs >= ALTO; ra = float(ec[al].mean() / ea[al].mean()) if al.sum() >= 30 else None
    ev = por_evento(x); cob = float(((x.obs >= x.lo_c) & (x.obs <= x.hi_c)).mean()); fa, fc = int((al & (x.prev < ALTO)).sum()), int((al & (x.prev_c < ALTO)).sum()); contra = []
    if not r < GANHO: contra.append(f"o erro não caiu pelo menos {100 * (1 - GANHO):.0f}%")
    if ra is not None and ra > 1: contra.append("erra mais com o nível alto")
    if fc > fa: contra.append(f"deixou de prever nível alto {fc} vezes, contra {fa} do ativo")
    if cob < MIN_COBERTURA: contra.append(f"a faixa acertou só {100 * cob:.0f}% das vezes")
    contra += [f"pior na cheia de {e['inicio'][:10]}" for e in ev if e["pares"] >= 10 and e["candidato_cm"] > 1.1 * e["ativo_cm"]]
    return dict(situacao="manter ativo" if contra else "recomendar promoção (decisão humana)", dias=int(x.dia.nunique()), minimo=MIN_PARES, razao_erro=round(float(r), 3), razao_erro_nivel_alto=ra, cobertura90=round(cob, 3), nao_previstos=dict(ativo=fa, candidato=fc), eventos=ev, contra=contra, aviso=None if ev else "Nenhuma cheia no período: a comparação só vale para nível normal.")


def gravar_ativo(db): m = papel(db, "ativo"); ATIVO.write_text(json.dumps(dict(modelo=m, arquivo=f"versoes/nivel_{m}.joblib", desde=agora_().isoformat()), indent=1))


def iniciar(db):
    if papel(db, "ativo") is None: definir(db, "ativo", registrar_modelo(db, V2 / "modelos/nivel_canal_v2.joblib", "versão inicial v2")); gravar_ativo(db)


def diario():
    import joblib; from prever import clima_vivo, eclusa_viva, prever_nivel
    with trava():
        db = abrir(); agora = agora_(); erros = []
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
                    print(p, m, "previsões novas:", emitir(db, m, t0, n0, nv, None if np.isnan(fora) else fora, agora, M["treinado_ate"]))
        except Exception as e: erros.append(f"{type(e).__name__}: {e}")
        with db: db.execute("INSERT INTO execucao VALUES(?,?,?)", (agora.isoformat(), "parcial" if erros else "ok", json.dumps(erros, ensure_ascii=False)))
        status(db); print("\n".join(erros)); return int(bool(erros))


def dias_novos(db, m):
    """Dias com 20+ medições horárias depois do fim do treino do modelo."""
    r = db.execute("SELECT treinado_ate FROM modelo WHERE id=?", (m,)).fetchone()
    return 0 if not r else db.execute("SELECT count(*) FROM (SELECT 1 FROM observado WHERE estacao='88690050' AND t>? GROUP BY substr(t,1,10) HAVING count(*)>=20)", (r[0],)).fetchone()[0]


def status(db):
    f = V2 / "config/horizontes.json"; ref = json.loads(f.read_text()).get("mae_validacao_cm", {}) if f.exists() else {}; a, c = papel(db, "ativo"), papel(db, "candidato"); ds = {m: pares(db, m) for m in (a, c) if m}; d = ds.get(a, pd.DataFrame()); um = lambda q, *p: db.execute(q, p).fetchone()
    def modelo(m):
        if not m: return None
        criado, ate = um("SELECT criado, treinado_ate FROM modelo WHERE id=?", m) or (None, None); n, i, u = um("SELECT count(*), min(emitida), max(emitida) FROM previsao WHERE modelo=?", m)
        return dict(id=m, criado=criado, treinado_ate=ate, desde=um("SELECT desde FROM estado WHERE modelo=?", m)[0], previsoes=n, primeira_emissao=i, ultima_emissao=u, pares=len(ds[m]), desempenho=desempenho(ds[m], ref) if len(ds[m]) else {})
    nt = um("SELECT count(*), min(t), max(t) FROM observado WHERE estacao='88690050'"); px = um("SELECT min(alvo) FROM previsao WHERE alvo>?", nt[2] or "")[0]
    o = dict(gerado_em=agora_().isoformat(), ativo=a, candidato=c, previsoes_gravadas=um("SELECT count(*) FROM previsao")[0], pares=len(d), desempenho=desempenho(d, ref) if len(d) else {}, entradas_fora_da_faixa_de_treino=um("SELECT fora_treino FROM previsao ORDER BY emitida DESC LIMIT 1"), comparacao=comparar(db, a, c) if a and c else None,
             modelos=dict(ativo=modelo(a), candidato=modelo(c)), observacoes=dict(total=nt[0], de=nt[1], ate=nt[2], proximo_alvo=px), treino=dict(dias_novos=dias_novos(db, a), minimo=MIN_NOVOS), promocao=promocao(db), nivel_alto_m=ALTO, regua="eclusa")
    (V2 / "resultados").mkdir(exist_ok=True); (V2 / "resultados/aprendizado.json").write_text(json.dumps(o, ensure_ascii=False, indent=1)); print(json.dumps(o, ensure_ascii=False, indent=1)); return o


def etapa_(n, texto): print(f"ETAPA {n}/5 {texto}", flush=True)  # a central lê esta linha para mostrar o andamento


def atualizar_dados():
    """Baixa o ano corrente. Sem internet, treina com o que já está neste computador e avisa."""
    import baixar_ana, baixar_meteo
    ano = agora_().year; marca = V2 / "dados_processados/retroativa/baixado_em.txt"
    if marca.exists() and agora_() - datetime.fromisoformat(marca.read_text()) < timedelta(days=1): return print("dados de hoje já baixados", flush=True)
    baixar_ana.TELE = ["88690050", "88810100"]; baixar_ana.telemetria(ano)
    for pasta in (baixar_meteo.M, baixar_meteo.G):  # um treino interrompido no meio do download: o arquivo de antes vale
        for g in pasta.glob("antigo_*"): g.replace(g.with_name(g.name[7:]))
    for pasta, pre, fn in ((baixar_meteo.M, "era5", lambda: baixar_meteo.era5(ano)), (baixar_meteo.G, "prev", baixar_meteo.previstas)):
        velhos = list(pasta.glob(f"{pre}_*_{ano}.csv.gz")); guard = [v.rename(v.with_name("antigo_" + v.name)) for v in velhos]
        try: fn()
        finally:  # o que não baixou volta a ser o arquivo de antes
            for g in guard: g.unlink() if g.with_name(g.name[7:]).exists() else g.rename(g.with_name(g.name[7:]))
    (V2 / "dados_processados/era5.parquet").unlink(missing_ok=True); marca.parent.mkdir(parents=True, exist_ok=True); marca.write_text(agora_().isoformat())


def candidato(db, por=None):
    """Aprende com 2024 a 2026 (retroativa.py), compara nas duas cheias e registra um candidato em sombra. Nunca altera o ativo."""
    import retroativa as R
    if falta := R.falta_de_dados(): sair(RECUSADO, f"Dados insuficientes para treinar. {falta}")
    etapa_(1, "Buscando medições e previsões do tempo novas")
    try: atualizar_dados()
    except Exception as e: print(f"dados novos indisponíveis, sigo com os que já existem: {type(e).__name__}", flush=True)
    etapa_(2, "Refazendo as previsões de 2024 a 2026 com o que se sabia em cada dia"); R.emissoes()
    etapa_(3, "Treinando em cortes do passado e prevendo o que veio depois"); [R.base(j, v) for j in R.JANELAS for v in ("eclusa", "porto")]
    etapa_(4, "Comparando com o modelo ativo e com repetir a leitura, nas cheias de 2024 e 2026"); r = R.validar()
    etapa_(5, "Treinando o candidato com todos os dados"); arq = V2 / "dados_processados/candidato.joblib"; R.treinar_candidato(arq)
    rec = r["recomendacao"]; texto = ("Pode promover: " if rec["pode_promover"] else "Não promova: ") + "; ".join(rec["motivos"]) + "."
    with db:
        m = registrar_modelo(db, arq, "candidato, receita v2.1"); definir(db, "candidato", m)
        db.execute("INSERT INTO decisao VALUES(?,?,?,?,?,?,?)", (agora_().isoformat(), "novo candidato", papel(db, "ativo"), m, por or "sistema", texto, json.dumps(dict(retroativa=rec, lote=r["lote"]), ensure_ascii=False)))
    return texto


def validacao_retroativa(db, m):
    """A recomendação gravada quando o candidato foi treinado. Nenhuma, para candidato de antes da validação retroativa."""
    r = db.execute("SELECT metricas FROM decisao WHERE acao='novo candidato' AND para=? ORDER BY instante DESC LIMIT 1", (m,)).fetchone()
    return json.loads(r[0] or "{}").get("retroativa") if r else None


def promocao(db):
    """Se o candidato PODE ser promovido por uma pessoa, e por quê. A operação, quando já tem dias bastantes, vale mais que a validação retroativa."""
    a, c = papel(db, "ativo"), papel(db, "candidato")
    if not c: return dict(pode=False, base=None, motivos=["Não há candidato para promover"], operacao=None)
    op = comparar(db, a, c); rt = validacao_retroativa(db, c)
    if op["situacao"] != "coletando": return dict(pode=op["situacao"].startswith("recomendar"), base="operacao", motivos=op["contra"], operacao=op)
    if rt: return dict(pode=rt["pode_promover"], base="retroativa", motivos=rt["motivos"], operacao=op)
    return dict(pode=False, base="operacao", motivos=[f"{op['dias']} de {MIN_PARES} dias de comparação"], operacao=op)


def trocar(db, por, motivo, acao):
    if not (por or "").strip() or not (motivo or "").strip(): sair(RECUSADO, "Informe --por e --motivo: a troca é uma decisão humana registrada.")
    a = papel(db, "ativo"); met = {}
    if acao == "promover":
        n = papel(db, "candidato"); met = promocao(db)
        if not met["pode"]: sair(RECUSADO, "Promoção recusada: " + "; ".join(met["motivos"]) + ".")
    else:
        r = db.execute("SELECT de FROM decisao WHERE acao='promover' AND para=? ORDER BY instante DESC LIMIT 1", (a,)).fetchone()
        if not r: sair(RECUSADO, "Não há versão anterior para voltar.")
        n = r[0]
    with db: definir(db, "ativo", n); definir(db, "candidato", None if acao == "promover" else a); db.execute("INSERT INTO decisao VALUES(?,?,?,?,?,?,?)", (agora_().isoformat(), acao, a, n, por, motivo, json.dumps(met)))
    gravar_ativo(db); print(acao, a, "->", n)


def parar_limpo(*_): raise SystemExit(143)  # cancelado pela central: passa pelos "finally" antes de sair


def main():
    signal.signal(signal.SIGTERM, parar_limpo)
    a = argparse.ArgumentParser(); a.add_argument("acao", choices=["diario", "status", "candidato", "promover", "reverter", "avaliacao"]); [a.add_argument(x) for x in ("--por", "--motivo", "--fonte", "--arquivo", "--nota")]; a = a.parse_args()
    if a.acao == "diario": return diario()
    if a.acao == "status": db = abrir(); status(db); return 0
    with trava():
        db = abrir()
        with db: iniciar(db)
        mensagem = mudar(db, a); status(db)
    if mensagem: print("RESULTADO " + mensagem)  # última linha: a central mostra no fim da tarefa
    return 0


def mudar(db, a):
    mensagem = None
    if a.acao == "candidato": mensagem = candidato(db, a.por)
    elif a.acao == "avaliacao":
        if not a.fonte or not a.arquivo: raise SystemExit("Informe --fonte e --arquivo.")
        b = Path(a.arquivo).read_bytes(); h = hashlib.sha256(b).hexdigest(); d = V2 / "dados_brutos/avaliacoes"; d.mkdir(parents=True, exist_ok=True); (d / f"{h[:12]}_{Path(a.arquivo).name}").write_bytes(b)
        with db: db.execute("INSERT INTO avaliacao VALUES(?,?,?,?,?)", (agora_().isoformat(), a.fonte, f"{h[:12]}_{Path(a.arquivo).name}", h, a.nota))
    else: trocar(db, a.por, a.motivo, a.acao)
    return mensagem


if __name__ == "__main__": sys.exit(main())
