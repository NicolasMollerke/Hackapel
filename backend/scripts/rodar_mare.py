"""Roda o modelo MARÉ e importa a saída para o banco.

Por padrão roda o v2 (backend/ML/v2). O v1 (backend/ML/modelo.py) continua disponível com --modelo v1.

Uso (na pasta backend, com o .venv ativo):
    python -m scripts.rodar_mare --regua 2.35                       # v2, régua do Porto
    python -m scripts.rodar_mare --regua 2.20 --referencia eclusa   # v2, régua da Eclusa
    python -m scripts.rodar_mare --regua 2.35 --dry-run             # roda, mas não grava
    python -m scripts.rodar_mare                                    # usa a leitura mais recente do banco
    python -m scripts.rodar_mare --telemetria                       # v2, nível da telemetria da ANA (Eclusa)
    python -m scripts.rodar_mare --modelo v1 --regua 2.35 --sem-download

Nos dois modelos:
- Sem --regua: usa a leitura mais recente de leituras_nivel (estação canal_sao_goncalo).
  Sem nenhuma leitura, para com mensagem clara.
- Se a previsão ou a importação falharem: grava a execução com status erro e a mensagem
  (fora do --dry-run) e sai com código 1.
- --dry-run: roda o modelo e mostra o resumo da importação, sem gravar nada.

--telemetria (só v2, usado pelo workflow diário):
- O v2 busca sozinho o nível na telemetria da ANA (Eclusa, estação 88690050), na régua da Eclusa.
- Se a telemetria falhar, cai na leitura mais recente do banco (régua de --referencia); sem
  nenhuma leitura, para com erro.
- Cria antes as pastas de cache do v1 que ficam fora do git (ML/dados/real e
  ML/ml_chuva/cache_chuva): o v1 precisa delas, e o v2 usa o v1 para tempo severo e bairros.

v2 (padrão):
- Roda ML/v2/src/prever.py e ML/v2/src/exportar_app.py com o Python do ML/v2/.venv
  (ou o de MARE_V2_PYTHON, ou o atual) e importa ML/v2/resultados/app.
  O ambiente do v2 é separado: veja ML/v2/README.md.
- --referencia diz em qual régua está o nível (porto, eclusa ou laranjal). Cada uma tem
  seu zero: não troque uma pela outra. O padrão é porto, a régua usada pelo v1.
- Sempre baixa a previsão do tempo.

v1 (--modelo v1):
- Chama modelo.prever() (não altera o modelo) e importa ML/saida.
- --sem-download: usa a última previsão do tempo salva em ML/dados/real.
"""

import argparse
import os
import subprocess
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
PASTA_V2 = PASTA_ML / "v2"
SAIDA_V2 = PASTA_V2 / "resultados" / "app"
REFERENCIAS_V2 = ("porto", "eclusa", "laranjal")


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


def python_v2() -> str:
    """Python que roda o v2: MARE_V2_PYTHON, senão o do ML/v2/.venv, senão o atual."""
    if os.environ.get("MARE_V2_PYTHON"):
        return os.environ["MARE_V2_PYTHON"]
    for nome in ("bin/python", "Scripts/python.exe"):
        venv = PASTA_V2 / ".venv" / nome
        if venv.exists():
            return str(venv)
    return sys.executable


def comandos_v2(regua: float | None, referencia: str, fonte: str | None, python: str) -> list[list[str]]:
    """Os dois passos do v2, na ordem: prever e exportar no formato do importar_motor.

    Sem régua (None), o prever.py usa a telemetria da ANA na régua da Eclusa.
    """
    prever = [python, "src/prever.py"]
    if regua is not None:
        prever += ["--nivel", f"{regua:.3f}", "--regua", referencia, "--fonte", fonte]
    return [prever, [python, "src/exportar_app.py"]]


def rodar_modelo_v2(regua: float | None, referencia: str, fonte: str | None) -> None:
    for pasta in PASTAS_CACHE:  # o exportar_app usa o v1 para tempo severo e bairros
        pasta.mkdir(parents=True, exist_ok=True)
    python = python_v2()
    for cmd in comandos_v2(regua, referencia, fonte, python):
        r = subprocess.run(cmd, cwd=PASTA_V2)
        if r.returncode != 0:
            raise RuntimeError(f"{cmd[1]} saiu com código {r.returncode} (Python: {python}).")


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Roda o modelo MARÉ e importa a saída para o banco.")
    ap.add_argument("--modelo", choices=("v2", "v1"), default="v2", help="Versão do modelo (padrão: v2).")
    ap.add_argument("--regua", type=float, help="Nível da régua do Canal São Gonçalo em metros (ex.: 2.35).")
    ap.add_argument("--referencia", choices=REFERENCIAS_V2, default="porto",
                    help="v2: em qual régua está o nível (padrão: porto).")
    ap.add_argument("--fonte", help=f"Quem informou a régua (padrão: '{FONTE_PADRAO}').")
    ap.add_argument("--telemetria", action="store_true",
                    help="Só v2: nível da telemetria da ANA (Eclusa); se falhar, a leitura mais recente do banco.")
    ap.add_argument("--sem-download", action="store_true",
                    help="Só v1: não baixa a previsão do tempo; usa a última salva em ML/dados/real.")
    ap.add_argument("--dry-run", action="store_true", help="Roda o modelo, mas não grava nada no banco.")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    iniciada_em = datetime.now(timezone.utc)
    if args.modelo == "v2" and args.sem_download:
        print("ERRO: --sem-download só vale para o v1 (o v2 sempre baixa a previsão do tempo). "
              "Use --modelo v1 ou tire --sem-download.", file=sys.stderr)
        return 1

    if args.telemetria and (args.modelo != "v2" or args.regua is not None):
        print("ERRO: --telemetria só vale para o v2 e sem --regua.", file=sys.stderr)
        return 1
    if args.telemetria:
        print("Rodando o MARÉ v2 com o nível da telemetria da ANA (Eclusa)...", flush=True)
        t0 = time.time()
        try:
            rodar_modelo_v2(None, "eclusa", None)
        except Exception as erro:
            print(f"Telemetria/modelo falhou ({type(erro).__name__}: {erro}). "
                  "Tentando com a leitura mais recente do banco.", file=sys.stderr, flush=True)
        else:
            print(f"Modelo pronto em {time.time() - t0:.0f} s.\n", flush=True)
            return importar(args, iniciada_em, regua=None, fonte="ANA, telemetria 88690050")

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

    ref = f", régua {args.referencia}" if args.modelo == "v2" else ""
    print(f"Rodando o MARÉ {args.modelo} com a régua em {regua:.2f} m{ref} ({fonte})...", flush=True)
    t0 = time.time()
    try:
        if args.modelo == "v2":
            rodar_modelo_v2(regua, args.referencia, fonte)
        else:
            rodar_modelo(regua, fonte, baixar=not args.sem_download)
    except Exception as erro:
        traceback.print_exc()
        mensagem = f"{args.modelo}: prever falhou: {type(erro).__name__}: {erro}"
        if not args.dry_run:
            registrar_erro(regua, fonte, iniciada_em, mensagem)
            print("Execução registrada com status erro.", file=sys.stderr)
        return 1
    print(f"Modelo pronto em {time.time() - t0:.0f} s.\n", flush=True)
    return importar(args, iniciada_em, regua, fonte)


def importar(args, iniciada_em: datetime, regua: float | None, fonte: str) -> int:
    """Importa a saída do modelo. Sem régua (telemetria), o erro não é gravado: a execução
    precisa do nível, que só o modelo conhecia."""
    try:
        pasta = SAIDA_V2 if args.modelo == "v2" else importar_motor.SAIDA_PADRAO
        importar_motor.importar(pasta, dry_run=args.dry_run, iniciada_em=iniciada_em)
    except Exception as erro:
        traceback.print_exc()
        if not args.dry_run and regua is not None:
            registrar_erro(regua, fonte, iniciada_em, f"importação falhou: {type(erro).__name__}: {erro}")
            print("Execução registrada com status erro.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
