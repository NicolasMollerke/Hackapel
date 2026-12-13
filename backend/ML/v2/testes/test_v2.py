import json, sqlite3, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np, pandas as pd, pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import aprender as ap, estado, nucleo as nu
from pacote import Pacote
P = Pacote(); CA = P.casas(); AG = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)


@pytest.mark.parametrize("c", "ABCD")
def test_mais_agua_nunca_reduz_risco(c):
    v = [(P.casa_n * nu.prob(CA, P.cal, t, c)).sum() for t in np.arange(.5, 4, .25)]; assert np.all(np.diff(v) >= -1e-6)


def test_protecao_pior_nunca_reduz_risco():
    for t in (1., 2., 2.95):
        a, b, d = (nu.prob(CA, P.cal, t, k) for k in "ABD"); assert (a <= b + 1e-6).all() and (b <= d + 1e-6).all()


def test_bomba_a_menos_nunca_reduz_risco():
    v = [(P.casa_n * nu.prob(CA, P.cal, 1., "A", 120, k)).sum() for k in (1, .5, 1e-9)]; assert v[0] <= v[1] <= v[2]


def test_sem_pesos_com_fonte_nao_ha_probabilidade_total():
    with pytest.raises(ValueError): nu.combinar(dict(A=.1, D=.9), dict(A=.5, D=.5), None)
    with pytest.raises(ValueError): nu.combinar(dict(A=.1, D=.9), dict(A=.5, D=.6), "laudo")
    assert nu.combinar(dict(A=.1, D=.9), dict(A=.5, D=.5), "laudo") == pytest.approx(.5)


def arq(tmp, **k): f = tmp / "e.json"; f.write_text(json.dumps(k)); return f


def test_estado_so_com_fonte_e_horario(tmp_path):
    ok = dict(diques="falha_informada", fonte="Defesa Civil", registrado_em=(AG - timedelta(hours=1)).isoformat()); assert estado.ler(arq(tmp_path, **ok), AG)["cenario"] == "D"
    for x in (dict(fonte=""), dict(registrado_em=None), dict(registrado_em="2026-12-12T10:00:00"), dict(registrado_em=(AG - timedelta(hours=30)).isoformat()), dict(registrado_em=(AG + timedelta(hours=3)).isoformat())):
        r = estado.ler(arq(tmp_path, **{**ok, **x}), AG); assert r["cenario"] == "G" and r["avisos"]


def banco(tmp): return ap.abrir(tmp / "t.sqlite3")
NV = {1: dict(centro=.1, lo=0, hi=.2), 24: dict(centro=.1, lo=0, hi=.2)}


def test_previsao_so_antes_do_evento_e_imutavel(tmp_path):
    db = banco(tmp_path); t0 = pd.Timestamp("2026-12-12 06:00"); ag = datetime(2026, 12, 12, 9, tzinfo=ap.TZ); assert ap.emitir(db, "m", t0, 1., NV, None, ag) == 1; assert ap.emitir(db, "m", t0, 2., NV, None, ag) == 0
    for q in ("UPDATE previsao SET prev=0", "DELETE FROM previsao"):
        with pytest.raises(sqlite3.IntegrityError): db.execute(q)


def test_candidato_so_com_60_dias_e_troca_e_humana(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "ATIVO", tmp_path / "a.json"); db = banco(tmp_path); ap.definir(db, "ativo", "velho"); ap.definir(db, "candidato", "novo")
    def dias(a, b):
        for d in range(a, b):
            t = pd.Timestamp("2026-01-01") + pd.Timedelta(days=d); al = str(t + pd.Timedelta(hours=24)); db.execute("INSERT INTO observado VALUES('88690050',?,1.0,'ANA','x')", (al,))
            for m, p in (("velho", 1.10), ("novo", 1.05)): db.execute("INSERT INTO previsao VALUES('x',?,?,24,?,1,?,.8,1.2,NULL)", (str(t), al, m, p))
    dias(0, 30); assert ap.comparar(db, "velho", "novo")["situacao"] == "coletando"
    with pytest.raises(SystemExit): ap.trocar(db, "Fulano", "teste", "promover")
    dias(30, 61); assert ap.comparar(db, "velho", "novo")["situacao"].startswith("recomendar"); assert ap.papel(db, "ativo") == "velho"
    with pytest.raises(SystemExit): ap.trocar(db, "", "teste", "promover")
    ap.trocar(db, "Fulano", "teste", "promover"); assert ap.papel(db, "ativo") == "novo"
    ap.trocar(db, "Fulano", "piorou", "reverter"); assert ap.papel(db, "ativo") == "velho"


def semear(db, dias, niveis=lambda d: 1., erro=lambda m, d: dict(velho=.10, novo=.05)[m], meia=.2):
    for d in range(dias):
        t = pd.Timestamp("2026-01-01") + pd.Timedelta(days=d); al = str(t + pd.Timedelta(hours=24)); n = niveis(d); db.execute("INSERT INTO observado VALUES('88690050',?,?,'ANA','x')", (al, n))
        for m in ("velho", "novo"): p = n + erro(m, d); db.execute("INSERT INTO previsao VALUES('x',?,?,24,?,1,?,?,?,NULL)", (str(t), al, m, p, p - meia, p + meia))


def test_modelo_que_ja_viu_a_resposta_nao_emite(tmp_path):
    db = banco(tmp_path); t0 = pd.Timestamp("2026-12-12 06:00"); ag = datetime(2026, 12, 12, 9, tzinfo=ap.TZ)
    assert ap.emitir(db, "m", t0, 1., NV, None, ag, "2026-12-12 07:00:00") == 0; assert ap.emitir(db, "m", t0, 1., NV, None, ag, "2026-12-12 06:00:00") == 1


def test_pares_so_com_a_mesma_regua(tmp_path):
    db = banco(tmp_path); semear(db, 3); db.execute("INSERT INTO previsao VALUES('x','2026-05-01 00:00:00','2026-05-02 00:00:00',24,'velho',1,1,.8,1.2,NULL)")
    db.execute("INSERT INTO observado VALUES('porto','2026-05-02 00:00:00',1,'outra','x')"); assert len(ap.pares(db, "velho")) == 3


def test_desempenho_com_vies_nivel_alto_e_degradacao(tmp_path):
    db = banco(tmp_path); semear(db, 40, lambda d: 1.6 if d >= 30 else 1., lambda m, d: -.15, .1)
    r = ap.desempenho(ap.pares(db, "velho"), {"24": 5.})[24]; assert (r["pares"], r["vies_cm"], r["cobertura90"]) == (40, -15, 0)
    assert r["nivel_alto"]["pares"] == r["nivel_alto"]["nao_previstos"] == 10 and r["nivel_alto"]["fora_ate_da_faixa"] == 0; assert r["degradado"] and len(r["motivos"]) == 2
    assert not ap.desempenho(ap.pares(db, "velho").head(19), {"24": 5.})[24]["degradado"]


def test_candidato_que_perde_cheia_nao_e_recomendado(tmp_path):
    cheia = lambda d: 1.55 if d in (*range(20, 32), *range(50, 62)) else 1.; db = banco(tmp_path)
    semear(db, 70, cheia, lambda m, d: .06 if m == "velho" else (-.055 if 50 <= d < 62 else .01)); c = ap.comparar(db, "velho", "novo")
    assert c["situacao"] == "manter ativo" and c["nao_previstos"] == dict(ativo=0, candidato=12) and len(c["eventos"]) == 2 and any("deixou de prever" in x for x in c["contra"])
    ap.definir(db, "ativo", "velho"); ap.definir(db, "candidato", "novo")
    with pytest.raises(SystemExit) as e: ap.trocar(db, "Fulano", "teste", "promover")
    assert e.value.code == ap.RECUSADO and ap.papel(db, "ativo") == "velho"


def test_faixa_que_nao_cobre_impede_a_promocao(tmp_path):
    db = banco(tmp_path); semear(db, 70, meia=.04); c = ap.comparar(db, "velho", "novo"); assert c["situacao"] == "manter ativo" and "faixa" in c["contra"][0] and c["aviso"]


def test_treino_so_com_dados_novos_suficientes(tmp_path):
    db = banco(tmp_path); db.execute("INSERT INTO modelo VALUES('m','x','2026-01-01 00:00:00','a','n')"); ap.definir(db, "ativo", "m")
    db.executemany("INSERT INTO observado VALUES('88690050',?,1,'ANA','x')", [(str(pd.Timestamp("2025-12-01") + pd.Timedelta(hours=h)),) for h in range(24 * 50)]); assert 18 <= ap.dias_novos(db, "m") <= 20
    with pytest.raises(SystemExit) as e: ap.candidato(db)
    assert e.value.code == ap.RECUSADO


def test_uma_execucao_por_vez(tmp_path, monkeypatch):
    monkeypatch.setattr(ap, "V2", tmp_path); monkeypatch.setattr(ap, "DB", tmp_path / "dados_processados/x.sqlite3")
    with ap.trava():
        with pytest.raises(SystemExit) as e:
            with ap.trava(): pass
    assert e.value.code == ap.OCUPADO
    with ap.trava(): pass


def test_sem_vazamento_temporal():
    from modulo_a import mascaras
    t = pd.date_range("2026-01-01", periods=2000, freq="h"); tr, va = mascaras(t, 168, "2026-02-01", "2026-03-01"); assert (t[tr] + pd.Timedelta(hours=168)).max() < pd.Timestamp("2026-02-01") <= t[va].min()


def test_comparacao_2024_usa_os_numeros_gravados():
    import mapa
    d, a = (pd.read_csv(mapa.V2 / f"comparacoes/cenarios_2024_{x}.csv") for x in ("domicilios", "area"))
    for r, desl in mapa.DESLOC.items():
        o = mapa.comparacao_2024(r); ag = mapa.REGUA_PICO[r][1]; assert list(o["dom"]) == list("ABCDE")
        assert o["nivel"] + sum(desl) / 2 == pytest.approx(2.86 if r == "laranjal" else 2.95, abs=.01)      # mesma água em qualquer régua
        for c, v in o["dom"].items():
            x = d[(d.agua == ag) & (d.cenario == c)].iloc[0]; assert (v["previstos"], v["corretos"], v["falsos_alarmes"]) == (x.previstos, x.corretos, x.falsos_alarmes); assert v["F1"] == pytest.approx(x.F1)
        assert o["area"][2]["iou"]["A"] == pytest.approx(a[(a.agua == ag) & (a.cenario == "A") & (a.mapa == "UFPel")].IoU.iloc[0])
        for p in o["previsto"]: assert p["lo"] <= p["prev"] <= p["hi"]


def test_enchimento_fica_entre_nada_e_o_cenario_D():
    enc = json.loads((Path(nu.__file__).parents[1] / "comparacoes/enchimento_passagem.json").read_text()); D = nu.prob(CA, P.cal, 2.95, "D"); k = CA["comp"] == enc["compartimento"]
    v = [nu.prob_enchimento(CA, P.cal, 2.95, h, enc) for h in (1, 24, 168, 1e6)]
    for a, b in zip(v, v[1:]): assert (a <= b + 1e-6).all()                       # mais horas nunca reduz
    assert np.allclose(v[-1], D, atol=1e-5) and np.allclose(v[0][~k], D[~k], atol=1e-5)   # tempo infinito = D; fora do pôlder nada muda
    assert nu.agua_enchimento(CA, 2.60, 400, enc) == -9.                           # abaixo da passagem não entra


def test_mapa_abre_a_comparacao_no_A_e_avisa_em_C_e_D():
    h = (Path(nu.__file__).parent / "mapa_modelo.html").read_text(); assert "pico('A')" in h and "'CD'.includes(cen)" in h
    assert "limite alto: supõe que a área protegida enche por inteiro e na hora; em 2024 o satélite viu 0,9% do pôlder central alagado" in h


def test_chave_da_mancha_separa_niveis_vizinhos():
    """1,02 e 1,03 m (e 1,04 e 1,05 m) caíam na mesma chave da grade de 2,5 cm do v1."""
    import manchas
    k = lambda n, r="eclusa", c="D", ch=0, b=None: manchas.chave(manchas.parametros(n, r, c, ch, b))
    assert len({k(n) for n in (1.02, 1.021, 1.03, 1.04, 1.05)}) == 5
    assert len({k(1.04), k(1.04, "porto"), k(1.04, c="B"), k(1.04, ch=50, b=.5), k(1.04, ch=50, b=.2), k(1.04, ch=60, b=.5), k(1.04, c="F", ch=50)}) == 7
    assert k(1.04) == k(1.04, ch=50)                     # sem capacidade informada, a chuva não entra em D
    with pytest.raises(ValueError): manchas.parametros(1.04, "eclusa", "G")


def test_mancha_muda_com_o_nivel_e_com_o_cenario():
    import manchas
    area = lambda n, c, ch=0: sum(m["area_km2"] for m in manchas.calcular(P, n, "eclusa", c, ch, _mapa=MAPA)["mancha"]); MAPA = P.mapa()
    v = [area(n, "D") for n in (1.02, 1.03, 1.04, 1.05)]; assert v == sorted(v) and len(set(v)) == 4
    assert area(1.04, "A") <= area(1.04, "B") <= area(1.04, "D") and area(1.04, "E", 60) > area(1.04, "A")


def test_manchas_bate_com_prever():
    import manchas, prever
    pk = P.mapa(); a = prever.poligonos(P, pk, 3.12 + np.mean(prever.DESLOC["porto"]), "D", {}); b = manchas.calcular(P, 3.12, "porto", "D", _mapa=pk)["mancha"]
    assert sum(x["area_km2"] for x in a) == pytest.approx(sum(x["area_km2"] for x in b), rel=1e-3)


def test_etapa_diz_onde_falhou(tmp_path, monkeypatch):
    from etapas import CODIGOS, etapa
    monkeypatch.setenv("MARE_ERRO", str(tmp_path / "e"))
    with pytest.raises(SystemExit) as e:
        with etapa("exportacao"): raise RuntimeError("disco cheio")
    assert e.value.code == CODIGOS["exportacao"] and "disco cheio" in (tmp_path / "e").read_text()
