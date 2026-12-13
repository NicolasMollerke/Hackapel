"""Previsões retroativas: sem olhar o futuro, separadas da operação e sem trocar o modelo sozinhas."""
import json
import sqlite3
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import aprender as ap
import retroativa as R
from nivel_dados import FUT

RNG = np.random.default_rng(0)


# ---- O que existia em t0 ----


def arquivadas(valor=lambda n: float(n)):
    horas = pd.date_range("2026-01-01", "2026-03-01", freq="h")
    return {n: pd.DataFrame(valor(n), index=horas, columns=FUT) for n in (1, 2, 3, 5, 7)}


def test_previsao_do_tempo_sempre_emitida_antes_de_t0():
    for l in range(1, 169):
        n = R.antecedencia(l)
        # a rodada de n dias antes da hora t0+l saiu em t0+l-24n: pelo menos 6 h antes de t0
        assert n is None or l - 24 * n <= -R.MARGEM_H, l
    assert R.antecedencia(18) == 1 and R.antecedencia(19) == 2 and R.antecedencia(168) is None
    F = R.futuro_em(pd.Timestamp("2026-02-01"), arquivadas())
    assert F.shape == (168, len(FUT)) and np.isfinite(F).all() and F[0, 0] == 1 and F[18, 0] == 2 and F[100, 0] == 5


def test_tempo_passado_nao_usa_era5_que_ainda_nao_tinha_saido():
    horas = pd.date_range("2025-11-01", "2026-03-01", freq="h")
    met = pd.DataFrame({FUT[0]: 100., "solo_pelotas": .3}, index=horas)
    t0 = pd.Timestamp("2026-02-01")
    prev = {n: d[[FUT[0]]] for n, d in arquivadas().items()}
    m = R.passado_em(t0, met, prev)
    assert m.index.max() == t0
    assert (m.loc[:t0 - R.ATRASO_ERA5, FUT[0]] == 100).all() and (m.loc[t0 - R.ATRASO_ERA5 + pd.Timedelta(hours=1):, FUT[0]] == 1).all()


def test_mudar_o_futuro_nao_muda_a_entrada():
    pytest.importorskip("torch")
    from nivel_dados import PTS

    horas = pd.date_range("2025-12-01", "2026-03-01", freq="h")
    cols = [f"{v}_{p}" for p in PTS for v in ("chuva", "u", "v", "pr", "solo")] + ["rajada", "temp", "ur", "et0"]
    met = pd.DataFrame(RNG.random((len(horas), len(cols))), index=horas, columns=cols)
    prev = {n: met.drop(columns=[c for c in cols if c.startswith("solo")]) + n for n in (1, 2, 3, 5, 7)}
    s = pd.Series(1 + .1 * np.sin(np.arange(len(horas)) / 30), index=horas)
    t0 = pd.Timestamp("2026-02-01")
    antes = R.emissao(s, t0, met, prev)
    s2, met2 = s.copy(), met.copy()
    s2[s2.index > t0] = 9
    met2[met2.index > t0 - R.ATRASO_ERA5] = 99
    depois = R.emissao(s2, t0, met2, prev)
    for a, b in zip(antes, depois):
        np.testing.assert_allclose(np.asarray(a, float), np.asarray(b, float))


# ---- Calibração e janelas ----


def pecas(n, erro, inicio, regua="eclusa", nivel=1., h=24):
    """Emissões a cada 6 h em que cada peça erra `erro` e a mudança de verdade varia."""
    t = pd.date_range(inicio, periods=n, freq="6h")
    y = .1 * np.sin(np.arange(n) / 5)
    p = y - erro
    return pd.DataFrame(dict(ridge=p, hgb=p, rede=p, lo=p - .01, hi=p + .01, regua=regua, t0=t, h=h, n0=nivel, obs=nivel + y))


def janelas_falsas():
    """Uma base por corte, só com o prazo de 24 h."""
    out = {}
    for j in R.JANELAS:
        fim = pd.Timestamp(j["corte"])
        v = pecas(300, .02, fim - pd.Timedelta(days=80))
        val = v.assign(y=v.obs - v.n0).set_index("t0")[["ridge", "hgb", "rede", "lo", "hi", "n0", "y"]]
        e = pd.concat([pecas(200, .10, ini, r, 2.) for r, ini, _ in j["alvos"]], ignore_index=True)
        out[j["corte"]] = dict(val={24: val}, emissoes=e, treinado_ate=str(fim - pd.Timedelta(hours=1)))
    return out


def test_calibracao_so_com_erros_medidos_antes_do_corte():
    e = pecas(40, .1, "2025-09-25")
    p = R.passados([e], 24, "2025-10-01")[0]
    assert len(p) == (e.t0 + pd.Timedelta(hours=24) < pd.Timestamp("2025-10-01")).sum() < len(e)


def test_erro_de_uma_janela_nao_muda_a_propria_calibracao():
    b = janelas_falsas()
    _, antes = R.prever_janelas("porto", "v2.1", bases=b)
    ultima = R.JANELAS[-1]["corte"]
    b[ultima]["emissoes"]["obs"] += 5  # o que foi medido depois do último corte
    _, depois = R.prever_janelas("porto", "v2.1", bases=b)
    assert antes == depois


def test_todo_treino_termina_antes_da_primeira_previsao():
    for j in R.JANELAS:
        assert pd.Timestamp(j["valida"]) < pd.Timestamp(j["corte"]) <= min(pd.Timestamp(i) for _, i, _ in j["alvos"])


def test_candidata_corrige_vies_e_alarga_a_faixa():
    b = janelas_falsas()
    (a, _), (c, _) = R.prever_janelas("eclusa", "v2", bases=b), R.prever_janelas("porto", "v2.1", bases=b)
    ultima = a.corte == R.JANELAS[-1]["corte"]
    ma, mc = R.medir(a[ultima]), R.medir(c[ultima])
    assert mc["erro_cm"] < ma["erro_cm"] and abs(mc["vies_cm"]) < abs(ma["vies_cm"]) and mc["cobertura"] >= .9 > ma["cobertura"]


def test_dentro_do_treino_fica_marcado_e_fora_das_contas():
    b = janelas_falsas()
    b["2022-03-20"]["treinado_ate"] = "2024-05-20 00:00:00"  # uma janela que teria visto parte das emissões
    a, _ = R.prever_janelas("eclusa", "v2", bases=b)
    assert a.dentro_treino.sum() == (a[a.corte == "2022-03-20"].t0 <= "2024-05-20").sum() > 0
    r = R.resultado(a, a, [])
    assert r["dentro_do_treino"]["previsoes"] == a.dentro_treino.sum()
    assert r["periodos"][0]["prazos"][0]["n"] == (~a.dentro_treino).sum()


# ---- Recomendação ----


def periodo(id_, ativo, candidato, persistencia=10., n=100, cobertura=.93, perdidos=(0, 0)):
    lado = lambda e, f: dict(erro_cm=e, erro_alto_cm=e, nao_previstos=f, cobertura=cobertura)
    return dict(id=id_, prazos=[dict(h=24, n=n, n_alto=n, ativo=lado(ativo, perdidos[0]), candidato=lado(candidato, perdidos[1]), persistencia=dict(erro_cm=persistencia, erro_alto_cm=persistencia))])


def test_so_recomenda_ganhando_das_duas_referencias_nas_duas_cheias():
    assert R.recomendar([periodo("2024", 8, 6), periodo("2026", 8, 6)])["pode_promover"]
    casos = {"o modelo ativo": [periodo("2024", 8, 6), periodo("2026", 5, 6)], "repetir a leitura": [periodo("2024", 12, 11), periodo("2026", 8, 6)],
             "faltam comparações": [periodo("2024", 8, 6, n=10), periodo("2026", 8, 6)], "a faixa acertou": [periodo("2024", 8, 6, cobertura=.7), periodo("2026", 8, 6)],
             "deixou de prever": [periodo("2024", 8, 6, perdidos=(1, 4)), periodo("2026", 8, 6)]}
    for texto, p in casos.items():
        r = R.recomendar(p)
        assert not r["pode_promover"] and any(texto in m for m in r["motivos"]), texto


# ---- Gravação separada e promoção manual ----


def test_livro_separado_e_imutavel(tmp_path):
    db = ap.abrir(tmp_path / "t.sqlite3")
    a, _ = R.prever_janelas("eclusa", "v2", bases=janelas_falsas())
    lote = R.gravar(db, a)
    n = db.execute("SELECT count(*) FROM previsao_retro").fetchone()[0]
    assert n == len(a) and R.gravar(db, a) == lote and db.execute("SELECT count(*) FROM previsao_retro").fetchone()[0] == n
    assert db.execute("SELECT DISTINCT origem FROM previsao_retro").fetchall() == [("retroativa",)]
    assert db.execute("SELECT count(*) FROM previsao").fetchone()[0] == db.execute("SELECT count(*) FROM observado").fetchone()[0] == 0
    for q in ("UPDATE previsao_retro SET prev=0", "DELETE FROM observado_retro"):
        with pytest.raises(sqlite3.IntegrityError):
            db.execute(q)
    with pytest.raises(sqlite3.IntegrityError):  # fora do treino, mas emitida antes do corte: não entra
        db.execute("INSERT INTO previsao_retro VALUES('x','retroativa','v2','eclusa','2026-01-01','2025-12-31','2026-01-01',24,1,1,1,1,0)")


def preparar_candidato(db, tmp_path, monkeypatch, pode):
    monkeypatch.setattr(ap, "ATIVO", tmp_path / "ativo.json")
    monkeypatch.setattr(ap, "VERS", tmp_path / "versoes")
    monkeypatch.setattr(ap, "V2", tmp_path)
    (tmp_path / "dados_processados").mkdir(exist_ok=True)
    registrar = ap.registrar_modelo
    monkeypatch.setattr(ap, "registrar_modelo", lambda db, a, n: registrar(db, a, n, tmp_path / "versoes"))
    monkeypatch.setattr(ap, "atualizar_dados", lambda: None)
    monkeypatch.setattr(R, "falta_de_dados", lambda: None)
    monkeypatch.setattr(R, "emissoes", lambda *a: {})
    monkeypatch.setattr(R, "base", lambda *a: {})
    monkeypatch.setattr(R, "validar", lambda *a: dict(lote="abc", recomendacao=dict(pode_promover=pode, motivos=["motivo"])))
    monkeypatch.setattr(R, "treinar_candidato", lambda arq: joblib.dump(dict(treinado_ate="2026-12-01"), arq))
    ap.definir(db, "ativo", "velho")
    return ap.candidato(db, "Fulano")


def test_treino_nunca_troca_o_modelo_ativo(tmp_path, monkeypatch):
    db = ap.abrir(tmp_path / "t.sqlite3")
    texto = preparar_candidato(db, tmp_path, monkeypatch, True)
    novo = ap.papel(db, "candidato")
    assert texto.startswith("Pode promover") and ap.papel(db, "ativo") == "velho" and novo and not (tmp_path / "ativo.json").exists()
    assert db.execute("SELECT acao, por FROM decisao").fetchall() == [("novo candidato", "Fulano")]
    with pytest.raises(SystemExit):
        ap.trocar(db, "Fulano", "", "promover")  # sem justificativa, não troca
    ap.trocar(db, "Fulano", "ganhou nas duas cheias", "promover")
    assert ap.papel(db, "ativo") == novo
    assert json.loads(db.execute("SELECT metricas FROM decisao WHERE acao='promover'").fetchone()[0])["base"] == "retroativa"
    ap.trocar(db, "Fulano", "voltar", "reverter")
    assert ap.papel(db, "ativo") == "velho"


def test_candidato_reprovado_nao_pode_ser_promovido(tmp_path, monkeypatch):
    db = ap.abrir(tmp_path / "t.sqlite3")
    assert preparar_candidato(db, tmp_path, monkeypatch, False).startswith("Não promova")
    with pytest.raises(SystemExit) as e:
        ap.trocar(db, "Fulano", "quero assim mesmo", "promover")
    assert e.value.code == ap.RECUSADO and ap.papel(db, "ativo") == "velho"


def test_o_que_falta_para_treinar_em_palavras(tmp_path):
    from dados_treino import falta_de_dados, faltam_pacotes

    def arquivo(nome):
        (tmp_path / nome).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nome).touch()

    assert "ERA5" in falta_de_dados(tmp_path)
    arquivo("dados_brutos/meteo/era5_pelotas_2024.csv.gz")
    assert "Porto em 2024" in falta_de_dados(tmp_path)
    for nome in ("ana/telemetria/88810100_2024-04.xml", "gfs/prev_pelotas_2024.csv.gz", "ana/telemetria/88690050_2026-07.xml"):
        arquivo(f"dados_brutos/{nome}")
    assert "arquivadas de 2026" in falta_de_dados(tmp_path)
    arquivo("dados_brutos/gfs/prev_pelotas_2026.csv.gz")
    arquivo("experimentos/a_melhor_rede.json")
    assert falta_de_dados(tmp_path) is None and "nao_existe_x" in faltam_pacotes(("nao_existe_x",)) and faltam_pacotes(("json",)) is None
