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
- Sem --regua: usa a leitura mais recente de leituras_nivel (estação canal_sao_goncalo), na régua
  em que ela foi registrada. Leitura sem régua conhecida, suspeita ou com mais de
  MARE_IDADE_MAX_LEITURA_H horas (padrão 12) não serve.
- Toda tentativa que falha fica registrada (fora do --dry-run) com a versão, a etapa do erro
  (aquisicao, meteorologia, inferencia, exportacao ou importacao) e a fonte. Sem nível conhecido,
  a régua fica nula. A última rodada com sucesso continua no painel, identificada como anterior.
- --dry-run: roda o modelo e mostra o resumo da importação, sem gravar nada.

--telemetria (só v2, usado pelo workflow diário):
- O v2 busca sozinho o nível na telemetria da ANA (Eclusa, estação 88690050), na régua da Eclusa.
- Só quando a AQUISIÇÃO falha (ANA fora do ar, sem leituras ou leitura velha) tenta a leitura mais
  recente do banco. Erro de meteorologia, inferência ou exportação não troca a régua: para ali.
- Cria antes as pastas de cache do v1 que ficam fora do git (ML/dados/real e
  ML/ml_chuva/cache_chuva): o v1 precisa delas, e o v2 usa o v1 para tempo severo e bairros.

v2 (padrão):
- Roda ML/v2/src/prever.py e ML/v2/src/exportar_app.py com o Python do ML/v2/.venv
  (ou o de MARE_V2_PYTHON, ou o atual) e importa ML/v2/resultados/app.
  O ambiente do v2 é separado: veja ML/v2/README.md.
- --referencia diz em qual régua está o nível (porto, eclusa ou laranjal). Cada uma tem
  seu zero: não troque uma pela outra. Com --regua, o padrão é porto, a régua usada pelo v1; com a
  leitura do banco, vale a régua registrada nela.
- Sempre baixa a previsão do tempo.

v1 (--modelo v1):
- Chama modelo.prever() (não altera o modelo) e importa ML/saida.
- --sem-download: usa a última previsão do tempo salva em ML/dados/real.
"""

import argparse
import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from scripts import importar_motor

PASTA_ML = Path(__file__).resolve().parents[1] / "ML"
# Pastas onde o prever() grava ou lê cache e que ficam fora do git (ML/.gitignore).
PASTAS_CACHE = [PASTA_ML / "dados" / "real", PASTA_ML / "ml_chuva" / "cache_chuva"]
FONTE_PADRAO = "informada pela Defesa Civil"
FONTE_ANA = "ANA, telemetria 88690050"
PASTA_V2 = PASTA_ML / "v2"
SAIDA_V2 = PASTA_V2 / "resultados" / "app"
REFERENCIAS_V2 = ("porto", "eclusa", "laranjal")


IDADE_MAX_LEITURA_H = float(os.environ.get("MARE_IDADE_MAX_LEITURA_H", "12"))
VERSOES = {"v1": "MARÉ modelo 1", "v2": "MARÉ v2.0 (experimental)"}
# Códigos de saída de ML/v2/src/etapas.py.
ETAPA_POR_CODIGO = {10: "aquisicao", 11: "meteorologia", 12: "inferencia", 13: "exportacao"}


OCUPADO = 75  # código de saída quando outra rodada já está em curso neste computador


@contextlib.contextmanager
def uma_por_vez():
    """As rodadas gravam nos mesmos arquivos (resultados/app): a segunda sai sem rodar. Devolve se pode seguir."""
    try:
        import fcntl
    except ImportError:  # Windows: sem esta trava
        yield True
        return
    pasta = PASTA_V2 / "dados_processados"
    pasta.mkdir(parents=True, exist_ok=True)
    with (pasta / "rodada.lock").open("w") as arquivo:
        try:
            fcntl.flock(arquivo, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        yield True


class ErroEtapa(RuntimeError):
    def __init__(self, etapa: str, mensagem: str):
        super().__init__(mensagem)
        self.etapa = etapa


class LeituraInvalida(Exception):
    """A leitura do banco existe, mas não pode alimentar o modelo."""


@dataclass
class Leitura:
    nivel_m: float
    fonte: str
    referencia: str
    medido_em: datetime


def validar_leitura(leitura, agora: datetime, referencia: str | None = None) -> Leitura:
    """Confere régua, qualidade e idade de uma LeituraNivel. Não presume que seja a do Porto."""
    quando = leitura.medido_em.astimezone().strftime("%d/%m/%Y %H:%M")
    registrada = leitura.referencia or referencia
    if registrada is None:
        raise LeituraInvalida(f"a leitura de {quando} não diz em qual régua foi feita; informe --referencia")
    if leitura.referencia and referencia and leitura.referencia != referencia:
        raise LeituraInvalida(f"a leitura de {quando} é da régua {leitura.referencia}, não de {referencia}")
    if leitura.qualidade == "suspeita":
        raise LeituraInvalida(f"a leitura de {quando} está marcada como suspeita")
    idade = agora - leitura.medido_em
    if idade > timedelta(hours=IDADE_MAX_LEITURA_H):
        raise LeituraInvalida(f"a leitura de {quando} está vencida ({idade.total_seconds() / 3600:.0f} h; "
                              f"limite {IDADE_MAX_LEITURA_H:g} h)")
    if idade < -timedelta(minutes=10):
        raise LeituraInvalida(f"a leitura de {quando} tem horário no futuro")
    return Leitura(float(leitura.nivel_m), f"{leitura.fonte} (leitura de {quando})", registrada, leitura.medido_em)


def regua_mais_recente(referencia: str | None = None) -> Leitura | None:
    """Leitura mais recente do Canal São Gonçalo que pode ser usada, ou None se não há nenhuma."""
    from sqlalchemy import select

    from app.config.database import SessionLocal
    from app.models.leitura import EstacaoNivel, LeituraNivel

    consulta = select(LeituraNivel).where(LeituraNivel.estacao == EstacaoNivel.canal_sao_goncalo)
    if referencia:
        consulta = consulta.where((LeituraNivel.referencia == referencia) | LeituraNivel.referencia.is_(None))
    with SessionLocal() as db:
        leitura = db.scalars(
            consulta.order_by(LeituraNivel.medido_em.desc(), LeituraNivel.id.desc()).limit(1)
        ).first()
        return None if leitura is None else validar_leitura(leitura, datetime.now(timezone.utc), referencia)


def registrar_erro(versao: str, iniciada_em: datetime, etapa: str, mensagem: str,
                   leitura: Leitura | None = None, fonte: str | None = None) -> None:
    """Grava a tentativa que falhou. Sem nível conhecido, regua_m fica nula (nunca zero)."""
    from app.config.database import SessionLocal
    from app.models.agente import EventoAuditoria
    from app.models.execucao import ExecucaoModelo, StatusExecucao

    with SessionLocal() as db:
        execucao = ExecucaoModelo(
            iniciada_em=iniciada_em,
            finalizada_em=datetime.now(timezone.utc),
            versao_modelo=versao,
            regua_m=Decimal(str(round(leitura.nivel_m, 3))) if leitura else None,
            referencia=leitura.referencia if leitura else None,
            regua_medida_em=leitura.medido_em if leitura else None,
            fonte_regua=leitura.fonte if leitura else fonte,
            etapa_erro=etapa,
            status=StatusExecucao.erro,
            mensagem=mensagem[:4000],
        )
        db.add(execucao)
        db.flush()
        db.add(EventoAuditoria(agente_nome="sistema", acao="rodada_falhou", entidade="execucao",
                               entidade_id=str(execucao.id), detalhes={"etapa": etapa, "mensagem": mensagem[:500]}))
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


def comandos_v2(leitura: Leitura | None, python: str) -> list[list[str]]:
    """Os dois passos do v2, na ordem: prever e exportar no formato do importar_motor.

    Sem leitura (None), o prever.py usa a telemetria da ANA na régua da Eclusa.
    """
    prever = [python, "src/prever.py"]
    if leitura is not None:
        prever += ["--nivel", f"{leitura.nivel_m:.3f}", "--regua", leitura.referencia, "--fonte", leitura.fonte,
                   "--medido-em", leitura.medido_em.isoformat(timespec="seconds")]
    return [prever, [python, "src/exportar_app.py"]]


# O que prever.py e exportar_app.py importam de fora (requirements-ml.txt ou ML/v2/requirements.txt).
PACOTES_V2 = ("numpy", "pandas", "requests", "joblib", "sklearn", "torch", "scipy", "geopandas", "rasterio", "shapely",
             "pyarrow")


def conferir_ambiente_v2(python: str) -> None:
    """Sem os pacotes do modelo, o prever.py morre no import e a tentativa ficava gravada só como "código 1"."""
    codigo = ("import importlib.util as u, sys; "
              f"print(','.join(m for m in {PACOTES_V2!r} if u.find_spec(m) is None))")
    try:
        r = subprocess.run([python, "-c", codigo], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as erro:
        raise ErroEtapa("ambiente", f"o Python do modelo não abriu ({type(erro).__name__})") from erro
    faltam = r.stdout.strip() if r.returncode == 0 else "não foi possível conferir"
    if faltam:
        raise ErroEtapa("ambiente", f"faltam pacotes do MARÉ v2 no Python usado: {faltam}. Rode no ambiente do modelo "
                                    "(ML/v2/.venv ou MARE_V2_PYTHON) ou instale requirements-ml.txt")


def _rodar_etapa(cmd: list[str]) -> tuple[int, str]:
    """Mostra a saída normalmente e guarda a última linha de erro, para a tentativa dizer o motivo."""
    processo = subprocess.Popen(cmd, cwd=PASTA_V2, stderr=subprocess.PIPE, text=True, errors="replace")
    ultima = ""
    for linha in processo.stderr:
        sys.stderr.write(linha)
        ultima = linha.strip() or ultima
    return processo.wait(), ultima[:500]


def estado_protecao_do_banco() -> dict | None:
    """Diques e bombas informados na central; None (vale config/estado_protecao.json) se não há registro ou banco."""
    try:
        from app.config.database import SessionLocal
        from app.services.protecao import para_modelo, ultimo_real

        with SessionLocal() as db:
            registro = ultimo_real(db)
            return para_modelo(registro) if registro else None
    except Exception as erro:
        print(f"Estado dos diques não lido do banco ({type(erro).__name__}); uso o arquivo do modelo.", file=sys.stderr)
        return None


def rodar_modelo_v2(leitura: Leitura | None) -> None:
    """Roda prever e exportar. Erro: ErroEtapa, com a etapa que falhou e o motivo."""
    for pasta in PASTAS_CACHE:  # o exportar_app usa o v1 para tempo severo e bairros
        pasta.mkdir(parents=True, exist_ok=True)
    python = python_v2()
    conferir_ambiente_v2(python)
    with tempfile.TemporaryDirectory() as tmp:
        aviso = Path(tmp) / "erro.txt"
        os.environ["MARE_ERRO"] = str(aviso)
        if (estado := estado_protecao_do_banco()) is not None:
            arquivo = Path(tmp) / "estado_protecao.json"
            arquivo.write_text(json.dumps(estado, ensure_ascii=False), encoding="utf-8")
            os.environ["MARE_ESTADO_PROTECAO"] = str(arquivo)
        try:
            for cmd, padrao in zip(comandos_v2(leitura, python), ("inferencia", "exportacao")):
                codigo, ultima = _rodar_etapa(cmd)
                if codigo != 0:
                    motivo = (aviso.read_text(encoding="utf-8") if aviso.exists()
                              else f"saiu com código {codigo}" + (f": {ultima}" if ultima else ""))
                    raise ErroEtapa(ETAPA_POR_CODIGO.get(codigo, padrao), f"{cmd[1]}: {motivo}")
        finally:
            os.environ.pop("MARE_ERRO", None)
            os.environ.pop("MARE_ESTADO_PROTECAO", None)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Roda o modelo MARÉ e importa a saída para o banco.")
    ap.add_argument("--modelo", choices=("v2", "v1"), default="v2", help="Versão do modelo (padrão: v2).")
    ap.add_argument("--regua", type=float, help="Nível da régua do Canal São Gonçalo em metros (ex.: 2.35).")
    ap.add_argument("--referencia", choices=REFERENCIAS_V2,
                    help="v2: em qual régua está o nível (padrão: porto com --regua; senão, a da leitura do banco).")
    ap.add_argument("--medido-em", type=datetime.fromisoformat,
                    help="Horário da medição informada em --regua, com fuso (padrão: agora).")
    ap.add_argument("--fonte", help=f"Quem informou a régua (padrão: '{FONTE_PADRAO}').")
    ap.add_argument("--telemetria", action="store_true",
                    help="Só v2: nível da telemetria da ANA (Eclusa); se falhar, a leitura mais recente do banco.")
    ap.add_argument("--sem-download", action="store_true",
                    help="Só v1: não baixa a previsão do tempo; usa a última salva em ML/dados/real.")
    ap.add_argument("--dry-run", action="store_true", help="Roda o modelo, mas não grava nada no banco.")
    args = ap.parse_args(argv)
    if args.medido_em and args.medido_em.tzinfo is None:
        ap.error("--medido-em precisa do fuso (ex.: 2026-12-12T21:00-03:00)")
    if args.regua is not None and args.referencia is None:
        args.referencia = "porto"
    return args


def main(argv=None) -> int:
    args = parse_args(argv)
    with uma_por_vez() as livre:
        if not livre:
            print("ERRO: outra rodada do modelo já está em curso neste computador.", file=sys.stderr)
            return OCUPADO
        return executar(args)


def executar(args) -> int:
    iniciada_em = datetime.now(timezone.utc)
    if args.modelo == "v2" and args.sem_download:
        print("ERRO: --sem-download só vale para o v1 (o v2 sempre baixa a previsão do tempo). "
              "Use --modelo v1 ou tire --sem-download.", file=sys.stderr)
        return 1

    if args.telemetria and (args.modelo != "v2" or args.regua is not None):
        print("ERRO: --telemetria só vale para o v2 e sem --regua.", file=sys.stderr)
        return 1

    def falhar(etapa: str, mensagem: str, leitura: Leitura | None = None, fonte: str | None = None) -> int:
        print(f"ERRO ({etapa}): {mensagem}", file=sys.stderr, flush=True)
        if not args.dry_run:
            try:
                registrar_erro(VERSOES[args.modelo], iniciada_em, etapa, mensagem, leitura, fonte)
                print("Tentativa registrada com status erro.", file=sys.stderr)
            except Exception as erro:  # sem banco, o erro original continua sendo o que importa
                print(f"Não consegui registrar a tentativa: {type(erro).__name__}", file=sys.stderr)
        return 1

    motivo_telemetria = None
    if args.telemetria:
        print("Rodando o MARÉ v2 com o nível da telemetria da ANA (Eclusa)...", flush=True)
        t0 = time.time()
        try:
            rodar_modelo_v2(None)
        except ErroEtapa as erro:
            if erro.etapa != "aquisicao":
                return falhar(erro.etapa, str(erro), fonte=FONTE_ANA)
            motivo_telemetria = str(erro)
            print(f"Telemetria indisponível ({erro}). Tentando a leitura mais recente do banco.",
                  file=sys.stderr, flush=True)
        else:
            print(f"Modelo pronto em {time.time() - t0:.0f} s.\n", flush=True)
            return importar(args, iniciada_em, falhar, None)

    if args.regua is not None:
        leitura = Leitura(args.regua, args.fonte or FONTE_PADRAO, args.referencia,
                          args.medido_em or iniciada_em)
    else:
        antes = f"telemetria: {motivo_telemetria}; " if motivo_telemetria else ""
        try:
            leitura = regua_mais_recente(args.referencia)
        except LeituraInvalida as erro:
            return falhar("aquisicao", f"{antes}banco: {erro}")
        except Exception as erro:
            return falhar("aquisicao", f"{antes}não consegui ler a régua no banco ({type(erro).__name__}: "
                                       f"{str(erro).splitlines()[0][:200]})")
        if leitura is not None and args.modelo == "v1" and leitura.referencia != "porto":
            return falhar("aquisicao", f"{antes}o v1 usa a régua do Porto e a leitura é da régua {leitura.referencia}")
        if leitura is None:
            return falhar("aquisicao", f"{antes}nenhuma leitura da régua do Canal São Gonçalo no banco; "
                                       "informe --regua ou cadastre uma leitura (POST /regua)")
        if args.fonte:
            leitura.fonte = args.fonte
        if motivo_telemetria:
            leitura.fonte = f"{leitura.fonte}, no lugar da telemetria da ANA"[:200]
    if not 0 < leitura.nivel_m < 10:
        return falhar("aquisicao", f"régua fora da faixa plausível: {leitura.nivel_m} m", None, leitura.fonte)

    ref = f", régua {leitura.referencia}" if args.modelo == "v2" else ""
    print(f"Rodando o MARÉ {args.modelo} com a régua em {leitura.nivel_m:.2f} m{ref} ({leitura.fonte})...", flush=True)
    t0 = time.time()
    try:
        if args.modelo == "v2":
            rodar_modelo_v2(leitura)
        else:
            rodar_modelo(leitura.nivel_m, leitura.fonte, baixar=not args.sem_download)
    except ErroEtapa as erro:
        return falhar(erro.etapa, str(erro), leitura)
    except Exception as erro:
        traceback.print_exc()
        return falhar("inferencia", f"prever falhou: {type(erro).__name__}: {erro}", leitura)
    print(f"Modelo pronto em {time.time() - t0:.0f} s.\n", flush=True)
    return importar(args, iniciada_em, falhar, leitura)


def importar(args, iniciada_em: datetime, falhar, leitura: Leitura | None) -> int:
    """Importa a saída do modelo. Na telemetria (leitura None), a tentativa que falha fica sem nível."""
    pasta = SAIDA_V2 if args.modelo == "v2" else importar_motor.SAIDA_PADRAO
    try:
        importar_motor.importar(pasta, dry_run=args.dry_run, iniciada_em=iniciada_em)
    except Exception as erro:
        traceback.print_exc()
        return falhar("importacao", f"importação falhou: {type(erro).__name__}: {erro}", leitura,
                      FONTE_ANA if leitura is None else None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
