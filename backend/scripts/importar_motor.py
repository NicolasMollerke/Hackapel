"""Importa a saída do modelo MARÉ (backend/ML/saida/) para o banco, numa única transação.

Uso (na pasta backend, com o .venv ativo):
    python -m scripts.importar_motor                  # lê ML/saida/ e grava
    python -m scripts.importar_motor --dry-run        # só imprime o resumo
    python -m scripts.importar_motor --saida outra/pasta

Grava:
- uma linha em execucoes_modelo (com o painel.json inteiro e um resumo);
- para cada horizonte (0 a 3 dias) e cenário de dique, UMA previsão pendente
  (origem = modelo_mare; nunca aprovada automaticamente), ligada às manchas do seu
  nível central (previsoes_manchas) e com os domicílios por bairro (impactos_bairro);
- manchas: uma por (versão, cenário, nível no passo de 2,5 cm, ação). Só é gravada se
  ainda não existir: a mancha não depende da chuva nem do dia, então é reaproveitada;
- alertas_tempo: os alertas de tempo severo dos 7 dias;
- blocos_suscetibilidade: só quando a versão do modelo muda (não dependem de chuva nem régua).

Geometrias: unidas no PostGIS, simplificadas com TOLERANCIA_M metros em EPSG:31982 e com a
precisão reduzida a GRADE_GRAUS (~1 m) em 4326, depois ST_MakeValid e ST_Multi.

Lê os arquivos só com json e csv (sem pandas): o --dry-run roda até sem o requirements-ml
(as medidas de tamanho das manchas aparecem só com shapely e pyproj instalados).
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

PASTA_BACKEND = Path(__file__).resolve().parents[1]
SAIDA_PADRAO = PASTA_BACKEND / "ML" / "saida"

sys.path.insert(0, str(PASTA_BACKEND))

from app.config.manchas import (  # noqa: E402
    CRS_METRICO, GRADE_GRAUS, ORDEM_ACOES, PROFUNDIDADE_PARA_ACAO, TOLERANCIA_M,
)

# Cenário do modelo -> cenario_dique do banco.
CENARIO_PARA_DIQUE = {"dique funcionando": "resiste", "sem dique": "falha"}

# Passo da régua do modelo (K0 e STEP em ML/modelo.py; o rodar_mare confere que são iguais).
K0, STEP = 1.0, 0.025

ARQUIVOS = ["painel.json", "cenarios_mancha.geojson", "cenarios_por_bairro.csv",
            "alertas_7dias.csv", "suscetibilidade_blocos.geojson"]
# Rodada completa do v2 (9 horizontes x 7 cenários). Sem eles, vale o formato antigo (4 x 2).
ARQUIVOS_V2 = ["previsoes_v2.json", "manchas_v2.json"]
PREFIXO_V2 = "MARÉ v2"


class ErroImportacao(Exception):
    pass


# ----------------------------------------------------------------------------------
# Leitura e montagem (sem banco)
# ----------------------------------------------------------------------------------
def nivel_da_mancha(nivel_regua: float) -> Decimal:
    """Nível no passo de 2,5 cm, com a MESMA conta do modelo: k = round((nivel - K0) / STEP)."""
    k = int(round((nivel_regua - K0) / STEP))
    return Decimal(str(round(K0 + k * STEP, 3))).quantize(Decimal("0.001"))


def _mesmo_nivel(a, b) -> bool:
    """Igualdade em milímetros: com 2 casas, níveis diferentes do v2 se misturavam."""
    return round(float(a), 3) == round(float(b), 3)


def _data_hora(texto):
    """'2026-12-12T18:41-03:00' -> datetime; texto que não é data -> None."""
    try:
        return datetime.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def _decimal(valor, casas=3):
    if valor in (None, ""):
        return None
    numero = float(valor)
    if numero != numero:  # NaN
        return None
    return Decimal(str(round(numero, casas)))


def ler_saida(pasta: Path) -> dict:
    faltam = [nome for nome in ARQUIVOS if not (pasta / nome).exists()]
    if faltam:
        raise ErroImportacao(f"Arquivos ausentes em {pasta}: {', '.join(faltam)}. Rode o modelo antes.")

    def ler_json(nome):
        return json.loads((pasta / nome).read_text(encoding="utf-8"))

    def ler_csv(nome):
        with open(pasta / nome, encoding="utf-8", newline="") as arquivo:
            return list(csv.DictReader(arquivo))

    v2 = all((pasta / nome).exists() for nome in ARQUIVOS_V2)
    leituras = pasta.parent / "leituras_ana.json"
    return {
        "previsoes_v2": ler_json("previsoes_v2.json") if v2 else None,
        "manchas_v2": ler_json("manchas_v2.json") if v2 else None,
        "leituras": json.loads(leituras.read_text(encoding="utf-8")) if v2 and leituras.exists() else None,
        "painel": ler_json("painel.json"),
        "mancha": ler_json("cenarios_mancha.geojson")["features"],
        "bairros": ler_csv("cenarios_por_bairro.csv"),
        "alertas": ler_csv("alertas_7dias.csv"),
        "blocos": ler_json("suscetibilidade_blocos.geojson")["features"],
    }


def montar(dados: dict) -> dict:
    """Transforma a saída do modelo no que vai para o banco (listas e dicionários simples)."""
    painel = dados["painel"]
    regua = painel["regua_atual"]
    versao = painel.get("modelo") or "MARÉ (versão não informada)"
    entradas_base = {
        "regua_m": regua["valor_m"],
        "fonte_regua": regua.get("fonte"),
        "versao_modelo": versao,
        "gerado_em": painel.get("gerado_em"),
        "saturacao_chuva": painel.get("saturacao_chuva"),
    }

    # Manchas: (cenario_dique, nivel no passo de 2,5 cm) -> {acao: [geometrias GeoJSON]}
    manchas: dict[tuple[str, Decimal], dict[str, list]] = {}
    previsoes = []
    for h in painel["horizontes"]:
        central = h["nivel_central_m"]
        # A grade de 2,5 cm é do v1; no v2 o nível entra inteiro.
        nivel_mancha = _decimal(central, 3) if versao.startswith(PREFIXO_V2) else nivel_da_mancha(central)
        for cenario, dique in CENARIO_PARA_DIQUE.items():
            chave = (dique, nivel_mancha)
            if chave not in manchas:
                geometrias = defaultdict(list)
                for feat in dados["mancha"]:
                    p = feat["properties"]
                    if p["dique"] == cenario and _mesmo_nivel(p["nivel_regua_m"], central):
                        acao = PROFUNDIDADE_PARA_ACAO.get(p["profundidade"])
                        if acao is None:
                            raise ErroImportacao(f"Profundidade desconhecida na mancha: {p['profundidade']!r}")
                        geometrias[acao].append(feat["geometry"])
                manchas[chave] = {a: geometrias[a] for a in ORDEM_ACOES if geometrias[a]}
            impactos = sorted(
                (
                    {"bairro": b["bairro"], "domicilios": int(b["domicilios"]),
                     "prof_media_m": _decimal(b["prof_media_m"], 2)}
                    for b in dados["bairros"]
                    if b["dique"] == cenario and _mesmo_nivel(b["nivel_regua_m"], central)
                ),
                key=lambda i: i["domicilios"],
                reverse=True,
            )
            dom = h.get("domicilios", {})
            previsoes.append(
                {
                    "horizonte_horas": h["horizonte_dias"] * 24,
                    "horizonte_dias": h["horizonte_dias"],
                    "cenario_dique": dique,
                    "cenario": {"resiste": "A", "falha": "D"}[dique],
                    "nivel_canal_m": _decimal(central),
                    "nivel_min_m": _decimal(h["nivel_min_m"]),
                    "nivel_max_m": _decimal(h["nivel_max_m"]),
                    "nivel_mancha_m": nivel_mancha,
                    "domicilios_atingidos": dom.get(f"central_{dique}"),
                    "entradas": {
                        **entradas_base,
                        "cenario_modelo": cenario,
                        "nivel_mancha_m": float(nivel_mancha),
                        "domicilios_faixa": {"min": dom.get(f"min_{dique}"), "max": dom.get(f"max_{dique}")},
                    },
                    "impactos": impactos,
                }
            )

    alertas = [
        {"dia": date.fromisoformat(a["dia"]), "ameaca": a["ameaca"], "nivel": a["nivel"],
         "valor": _decimal(a["valor"], 2), "detalhe": a.get("detalhe") or None}
        for a in dados["alertas"]
    ]
    blocos = [
        {"suscetibilidade": _decimal(f["properties"]["suscetibilidade"], 3),
         "imoveis": int(f["properties"]["imoveis"]), "geometria": f["geometry"]}
        for f in dados["blocos"]
    ]
    plano = {
        "versao": versao,
        "execucao": {
            "versao_modelo": versao,
            "regua_m": _decimal(regua["valor_m"]),
            "fonte_regua": regua.get("fonte"),
            "referencia": regua.get("referencia"),
            "regua_medida_em": _data_hora(regua.get("medido_em")),
            "previsao_tempo_baixada_em": _data_hora(painel.get("previsao_baixada_em")),
            "painel": painel,
            "resumo": resumo_da_execucao(previsoes, alertas),
        },
        "previsoes": previsoes,
        "manchas": manchas,
        "manchas_v2": {},
        "leituras": dados.get("leituras"),
        "alertas": alertas,
        "blocos": blocos,
    }
    if dados.get("previsoes_v2"):
        from scripts.importar_v2 import completar

        completar(plano, dados["previsoes_v2"], dados["manchas_v2"], entradas_base)
    return plano


def resumo_da_execucao(previsoes: list[dict], alertas: list[dict]) -> dict:
    """Números principais (ficam na execução mesmo depois que o limpar_banco apaga os detalhes)."""
    return {
        "previsoes": [
            {"horizonte_horas": p["horizonte_horas"], "horizonte_dias": p["horizonte_dias"],
             "cenario": p["cenario"], "cenario_dique": p["cenario_dique"],
             "nivel_canal_m": float(p["nivel_canal_m"]), "nivel_min_m": float(p["nivel_min_m"]),
             "nivel_max_m": float(p["nivel_max_m"]), "domicilios_atingidos": p["domicilios_atingidos"],
             "bairros_atingidos": len(p["impactos"])}
            for p in previsoes
        ],
        "alertas_tempo_por_nivel": dict(Counter(a["nivel"] for a in alertas)),
        "alertas_tempo_nao_verdes": [
            {"dia": a["dia"].isoformat(), "ameaca": a["ameaca"], "nivel": a["nivel"]}
            for a in alertas if a["nivel"] != "verde"
        ],
    }


# ----------------------------------------------------------------------------------
# Medidas (só no resumo; espelham o SQL de gravação, com shapely e pyproj)
# ----------------------------------------------------------------------------------
def _medidor():
    try:
        import numpy as np
        import shapely
        from pyproj import Transformer
        from shapely.geometry import shape
    except ImportError:
        return None
    ida = Transformer.from_crs(4326, CRS_METRICO, always_xy=True)
    volta = Transformer.from_crs(CRS_METRICO, 4326, always_xy=True)

    def projetar(tr):
        return lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1]))

    def medir(geometrias):
        """(KB antes, KB depois, área km²) em WKB: união crua x tratamento da gravação."""
        uniao = shapely.union_all([shape(g) for g in geometrias])
        metros = shapely.transform(uniao, projetar(ida))
        tratada = shapely.make_valid(shapely.set_precision(
            shapely.transform(metros.simplify(TOLERANCIA_M, preserve_topology=True), projetar(volta)),
            GRADE_GRAUS))
        return len(shapely.to_wkb(uniao)) / 1e3, len(shapely.to_wkb(tratada)) / 1e3, metros.area / 1e6

    return medir


def imprimir_resumo(plano: dict) -> None:
    ex = plano["execucao"]
    print(f"Execução: {ex['versao_modelo']} | régua {ex['regua_m']} m ({ex['fonte_regua']}) | "
          f"previsão do tempo baixada em {ex['previsao_tempo_baixada_em']}")

    if plano["manchas_v2"]:
        print(f"\nRodada completa do v2: {len(plano['previsoes'])} previsões pendentes, "
              f"{len(plano['manchas_v2'])} manchas por chave, "
              f"{len((plano['leituras'] or {}).get('leituras', []))} leituras da ANA")
        for p in plano["previsoes"]:
            if p["cenario"] in "AD":
                print(f"  {p['horizonte_horas']:>3} h {p['cenario']} nível {p['nivel_canal_m']} "
                      f"({p['nivel_min_m']}–{p['nivel_max_m']}) | domicílios {p['domicilios_atingidos']} "
                      f"({p['domicilios_p05']}–{p['domicilios_p95']}; média {p['domicilios_esperado']})")
        return

    medir = _medidor()
    print(f"\nManchas usadas ({len(plano['manchas'])} cenário x nível; tolerância {TOLERANCIA_M:g} m, "
          f"precisão {GRADE_GRAUS:g}°):")
    total_antes = total_depois = 0.0
    for (dique, nivel), por_acao in plano["manchas"].items():
        for acao, gs in por_acao.items():
            if medir:
                antes, depois, area = medir(gs)
                total_antes += antes
                total_depois += depois
                print(f"  {dique:<7} {nivel} m {acao:<15} {len(gs)} polígono(s) | {area:6.2f} km² | "
                      f"{antes:6.1f} KB -> {depois:6.1f} KB")
            else:
                print(f"  {dique:<7} {nivel} m {acao:<15} {len(gs)} polígono(s)")
    if medir:
        print(f"  total: {total_antes:.0f} KB -> {total_depois:.0f} KB (WKB, antes dos índices)")

    print(f"\nPrevisões ({len(plano['previsoes'])}, todas pendentes):")
    for p in plano["previsoes"]:
        acoes = ", ".join(plano["manchas"][(p["cenario_dique"], p["nivel_mancha_m"])]) or "nenhuma área"
        faixa = p["entradas"]["domicilios_faixa"]
        print(f"  h{p['horizonte_dias']} ({p['horizonte_dias'] * 24:>2} h) dique {p['cenario_dique']:<7} "
              f"nível {p['nivel_canal_m']} m (faixa {p['nivel_min_m']}–{p['nivel_max_m']}; mancha "
              f"{p['nivel_mancha_m']}) | domicílios {p['domicilios_atingidos']} ({faixa['min']}–{faixa['max']}) | "
              f"{len(p['impactos'])} bairros | áreas: {acoes}")

    print(f"\nAlertas de tempo ({len(plano['alertas'])}) por nível: "
          f"{dict(Counter(a['nivel'] for a in plano['alertas']))}")
    for a in plano["alertas"]:
        if a["nivel"] != "verde":
            print(f"  {a['dia']} {a['ameaca']}: {a['nivel']} ({a['valor']}) - {a['detalhe']}")
    print(f"\nBlocos de suscetibilidade: {len(plano['blocos'])} (gravados só se a versão "
          f"'{plano['versao']}' ainda não estiver no banco)")


# ----------------------------------------------------------------------------------
# Gravação
# ----------------------------------------------------------------------------------
SQL_BLOCO_SQLITE = """
INSERT INTO blocos_suscetibilidade (versao_modelo, suscetibilidade, imoveis, geom)
VALUES (:versao, :suscetibilidade, :imoveis, GeomFromGeoJSON(:geometria))
"""

SQL_BLOCO = """
INSERT INTO blocos_suscetibilidade (versao_modelo, suscetibilidade, imoveis, geom)
VALUES (:versao, :suscetibilidade, :imoveis,
        ST_ReducePrecision(ST_SetSRID(ST_GeomFromGeoJSON(:geometria), 4326), :grade))
"""


# Campos que só a rodada completa do v2 traz (colunas de previsoes).
CAMPOS_V2 = ("referencia", "emitida_em", "alvo_em", "domicilios_p05", "domicilios_p95", "domicilios_esperado",
             "prob_atencao", "chuva_24h_mm", "confiabilidade", "detalhes")


def gravar(db, plano: dict, iniciada_em: datetime | None = None) -> dict:
    """Grava tudo na sessão (sem commit). Devolve contadores do que foi gravado."""
    from sqlalchemy import delete, func, insert, select, text

    from app.repositories import leituras_repositories, manchas_repositories
    from app.models.execucao import ExecucaoModelo, StatusExecucao
    from app.models.mare import (
        AlertaTempo, BlocoSuscetibilidade, ImpactoBairro, Mancha, NivelAlertaTempo, previsoes_manchas,
    )
    from app.models.previsao import CenarioDique, OrigemPrevisao, Previsao, StatusPrevisao

    versao = plano["versao"]
    contagem = Counter()

    execucao = ExecucaoModelo(
        **plano["execucao"],
        status=StatusExecucao.sucesso,
        finalizada_em=datetime.now(timezone.utc),
        mensagem=f"{len(plano['previsoes'])} previsões pendentes importadas.",
    )
    if iniciada_em is not None:
        execucao.iniciada_em = iniciada_em
    db.add(execucao)
    db.flush()

    # Manchas: só as que ainda não existem para (versão, cenário, nível).
    ids_manchas: dict[tuple[str, Decimal], list[int]] = {}
    for (dique, nivel), por_acao in plano["manchas"].items():
        filtro = (Mancha.versao_modelo == versao, Mancha.cenario_dique == CenarioDique(dique),
                  Mancha.nivel_regua_m == nivel, Mancha.chave.is_(None))
        if db.scalar(select(func.count()).select_from(Mancha).where(*filtro)) == 0:
            for acao, geometrias in por_acao.items():
                manchas_repositories.inserir(db, versao=versao, dique=dique, nivel=nivel, acao=acao,
                                             geometrias=geometrias)
                contagem["manchas_novas"] += 1
        else:
            contagem["manchas_reaproveitadas"] += len(por_acao)
        ids_manchas[(dique, nivel)] = list(db.scalars(select(Mancha.id).where(*filtro)))
    for chave, m in plano["manchas_v2"].items():
        ids, gravou = manchas_repositories.garantir_por_chave(
            db, versao, chave, m["parametros"], m["mancha"], m["cenario_dique"])
        ids_manchas[chave] = ids
        contagem["manchas_novas" if gravou else "manchas_reaproveitadas"] += len(ids)
    if plano["leituras"]:
        contagem["leituras_novas"] = leituras_repositories.registrar_ana(db, plano["leituras"])

    for p in plano["previsoes"]:
        previsao = Previsao(
            horizonte_horas=p["horizonte_horas"],
            horizonte_dias=p["horizonte_dias"],
            nivel_canal_m=p["nivel_canal_m"],
            nivel_min_m=p["nivel_min_m"],
            nivel_max_m=p["nivel_max_m"],
            cenario=p["cenario"],
            cenario_dique=CenarioDique(p["cenario_dique"]) if p["cenario_dique"] else None,
            **{c: p[c] for c in CAMPOS_V2 if c in p},
            domicilios_atingidos=p["domicilios_atingidos"],
            entradas=p["entradas"],
            status=StatusPrevisao.pendente,  # nunca aprovada automaticamente
            origem=OrigemPrevisao.modelo_mare,
            execucao_id=execucao.id,
            simulacao=False,
        )
        db.add(previsao)
        db.flush()
        ligacoes = [{"previsao_id": previsao.id, "mancha_id": m}
                    for m in ids_manchas.get(p.get("chave_mancha") or (p["cenario_dique"], p["nivel_mancha_m"]), [])]
        if ligacoes:
            db.execute(insert(previsoes_manchas), ligacoes)
        db.add_all(ImpactoBairro(previsao_id=previsao.id, **i) for i in p["impactos"])
        contagem["previsoes"] += 1

    db.add_all(
        AlertaTempo(execucao_id=execucao.id, **{**a, "nivel": NivelAlertaTempo(a["nivel"])})
        for a in plano["alertas"]
    )
    contagem["alertas_tempo"] = len(plano["alertas"])

    # Suscetibilidade: só quando a versão do modelo muda (os blocos de versões antigas saem).
    ja_tem = db.scalar(
        select(func.count()).select_from(BlocoSuscetibilidade).where(BlocoSuscetibilidade.versao_modelo == versao)
    )
    if not ja_tem and plano["blocos"]:
        db.execute(delete(BlocoSuscetibilidade).where(BlocoSuscetibilidade.versao_modelo != versao))
        sqlite = db.get_bind().dialect.name == "sqlite"
        db.execute(text(SQL_BLOCO_SQLITE if sqlite else SQL_BLOCO), [
            {"versao": versao, "suscetibilidade": float(b["suscetibilidade"]), "imoveis": b["imoveis"],
             "geometria": json.dumps(b["geometria"]), **({} if sqlite else {"grade": GRADE_GRAUS})}
            for b in plano["blocos"]
        ])
        contagem["blocos_novos"] = len(plano["blocos"])
    db.flush()
    contagem["execucao_id"] = execucao.id
    return dict(contagem)


def importar(pasta: Path = SAIDA_PADRAO, dry_run: bool = False, iniciada_em: datetime | None = None) -> dict | None:
    """Lê, resume e (sem dry_run) grava numa transação. Devolve os contadores (None no dry_run)."""
    plano = montar(ler_saida(pasta))
    if plano["versao"].startswith(PREFIXO_V2):
        from scripts.importar_v2 import conferir_completa

        conferir_completa(plano)
    imprimir_resumo(plano)
    if dry_run:
        print("\n--dry-run: nada foi gravado.")
        return None

    from app.config.database import SessionLocal

    with SessionLocal() as db:
        contagem = gravar(db, plano, iniciada_em)
        db.commit()
    print(f"\nGravado: {contagem}")
    return contagem


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Importa a saída do modelo MARÉ para o banco.")
    ap.add_argument("--saida", type=Path, default=SAIDA_PADRAO, help="Pasta com a saída do prever().")
    ap.add_argument("--dry-run", action="store_true", help="Só imprime o resumo, sem gravar.")
    args = ap.parse_args(argv)
    try:
        importar(args.saida, args.dry_run)
    except ErroImportacao as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
