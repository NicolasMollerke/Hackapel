"""Roda o modelo MARÉ (backend/ML) e importa a saída para o banco.

Uso (na pasta backend, com o .venv ativo e o requirements-ml.txt instalado):
    python -m scripts.rodar_mare --regua 2.35
    python -m scripts.rodar_mare --regua 2.35 --fonte "Defesa Civil" --sem-download --dry-run
    python -m scripts.rodar_mare            # usa a leitura mais recente do Canal São Gonçalo

- Sem --regua: usa a leitura mais recente de leituras_nivel (estação canal_sao_goncalo).
  Sem nenhuma leitura, para com mensagem clara.
- Cria antes as pastas de cache do modelo que ficam fora do git (ML/dados/real e
  ML/ml_chuva/cache_chuva): numa cópia nova do repositório o prever() falha sem elas
  (veja ML/README.md, "Para quem mantém o modelo").
- Chama modelo.prever() (não altera o modelo) e depois scripts.importar_motor.
- Se o prever() ou a importação falharem: grava a execução com status erro e a mensagem
  (fora do --dry-run) e sai com código 1.
- --sem-download: usa a última previsão do tempo salva em ML/dados/real.
- --dry-run: roda o modelo e mostra o resumo da importação, sem gravar nada.
"""

import argparse
import sys
import time
import traceback
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from scripts import importar_motor

PASTA_ML = Path(__file__).resolve().parents[1] / "ML"
# Pastas onde o prever() grava ou lê cache e que ficam fora do git (ML/.gitignore).
PASTAS_CACHE = [PASTA_ML / "dados" / "real", PASTA_ML / "ml_chuva" / "cache_chuva"]
FONTE_PADRAO = "informada pela Defesa Civil"


def regua_mais_recente():
    """(nivel_m, fonte) da leitura mais recente do Canal São Gonçalo, ou None."""
    from sqlalchemy import select

    from app.config.database import SessionLocal
    from app.models.leitura import EstacaoNivel, LeituraNivel

    with SessionLocal() as db:
        leitura = db.scalars(
            select(LeituraNivel)
            .where(LeituraNivel.estacao == EstacaoNivel.canal_sao_goncalo)
            .order_by(LeituraNivel.medido_em.desc(), LeituraNivel.id.desc())
            .limit(1)
        ).first()
    if leitura is None:
        return None
    quando = leitura.medido_em.astimezone().strftime("%d/%m/%Y %H:%M")
    return float(leitura.nivel_m), f"{leitura.fonte} (leitura de {quando})"


def registrar_erro(regua: float, fonte: str, iniciada_em: datetime, mensagem: str) -> None:
    from app.config.database import SessionLocal
    from app.models.execucao import ExecucaoModelo, StatusExecucao

    with SessionLocal() as db:
        db.add(
            ExecucaoModelo(
                iniciada_em=iniciada_em,
                finalizada_em=datetime.now(timezone.utc),
                regua_m=Decimal(str(round(regua, 2))),
                fonte_regua=fonte,
                status=StatusExecucao.erro,
                mensagem=mensagem[:4000],
            )
        )
        db.commit()


def rodar_modelo(regua: float, fonte: str, baixar: bool) -> None:
    for pasta in PASTAS_CACHE:
        pasta.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(PASTA_ML))
    import modelo  # noqa: E402  (pesado: só importado aqui, nunca pela API)

    # A chave das manchas usa o passo da régua do modelo: os dois lados precisam bater.
    if (modelo.K0, modelo.STEP) != (importar_motor.K0, importar_motor.STEP):
        raise RuntimeError(f"Passo da régua do modelo ({modelo.K0}, {modelo.STEP}) diferente do "
                           f"importar_motor ({importar_motor.K0}, {importar_motor.STEP}).")
    modelo.prever(regua_atual=regua, fonte_regua=fonte, atualizar_previsao=baixar)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Roda o modelo MARÉ e importa a saída para o banco.")
    ap.add_argument("--regua", type=float, help="Nível da régua do Canal São Gonçalo em metros (ex.: 2.35).")
    ap.add_argument("--fonte", help=f"Quem informou a régua (padrão: '{FONTE_PADRAO}').")
    ap.add_argument("--sem-download", action="store_true",
                    help="Não baixa a previsão do tempo; usa a última salva em ML/dados/real.")
    ap.add_argument("--dry-run", action="store_true", help="Roda o modelo, mas não grava nada no banco.")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    iniciada_em = datetime.now(timezone.utc)

    if args.regua is not None:
        regua, fonte = args.regua, args.fonte or FONTE_PADRAO
    else:
        try:
            encontrada = regua_mais_recente()
        except Exception as erro:
            print(f"ERRO: não consegui ler a régua mais recente no banco ({type(erro).__name__}: "
                  f"{str(erro).splitlines()[0][:200]}). Informe --regua.", file=sys.stderr)
            return 1
        if encontrada is None:
            print("ERRO: nenhuma leitura da régua do Canal São Gonçalo em leituras_nivel. "
                  "Informe --regua ou cadastre uma leitura (POST /regua).", file=sys.stderr)
            return 1
        regua, fonte = encontrada
        fonte = args.fonte or fonte
    if not 0 < regua < 10:
        print(f"ERRO: régua fora da faixa plausível: {regua} m.", file=sys.stderr)
        return 1

    print(f"Rodando o modelo MARÉ com a régua em {regua:.2f} m ({fonte})...", flush=True)
    t0 = time.time()
    try:
        rodar_modelo(regua, fonte, baixar=not args.sem_download)
    except Exception as erro:
        traceback.print_exc()
        mensagem = f"prever() falhou: {type(erro).__name__}: {erro}"
        if not args.dry_run:
            registrar_erro(regua, fonte, iniciada_em, mensagem)
            print("Execução registrada com status erro.", file=sys.stderr)
        return 1
    print(f"Modelo pronto em {time.time() - t0:.0f} s.\n", flush=True)

    try:
        importar_motor.importar(importar_motor.SAIDA_PADRAO, dry_run=args.dry_run, iniciada_em=iniciada_em)
    except Exception as erro:
        traceback.print_exc()
        if not args.dry_run:
            registrar_erro(regua, fonte, iniciada_em, f"importação falhou: {type(erro).__name__}: {erro}")
            print("Execução registrada com status erro.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
