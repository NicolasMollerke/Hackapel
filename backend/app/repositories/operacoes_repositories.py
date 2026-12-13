"""Regras de ocorrências, abrigos, estoque e transportes. Cada mudança grava o evento na mesma transação."""

import os
import threading
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.agente import Agente, Perfil
from app.models.mare import Mancha, previsoes_manchas
from app.models.operacoes import (
    Abrigo, ItemEstoque, MovimentoEstoque, Ocorrencia, OcorrenciaChave, Transporte, Voluntario,
)
from app.models.previsao import Previsao
from app.repositories import mare_repositories, microrregioes_repositories
from app.schemas import operacoes as s
from app.services import triagem
from app.services.acesso import auditar

ABERTAS = ("recebida", "em_atendimento")


class Recusado(Exception):
    """A regra não permite (vira 409)."""


def _agora() -> datetime:
    return datetime.now(timezone.utc)


# ---- Ocorrências


# Caixa da região atendida (sul, oeste, norte, leste), com folga em volta de Pelotas. REGIAO_CAIXA troca.
REGIAO_PADRAO = (-32.2, -52.8, -31.2, -51.9)
JANELA_AGRUPAR = timedelta(hours=6)  # toques do mesmo aparelho num SOS aberto há menos que isso: mesmo registro
GUARDAR_HISTORICO = 50
RELOGIO_ATRASADO = timedelta(days=1)
_recepcao = threading.Lock()  # agrupar é ler e depois gravar: dois toques ao mesmo tempo não abrem dois pedidos


def regiao() -> tuple[float, float, float, float]:
    try:
        caixa = tuple(float(x) for x in os.environ["REGIAO_CAIXA"].split(","))
        return caixa if len(caixa) == 4 else REGIAO_PADRAO
    except (KeyError, ValueError):
        return REGIAO_PADRAO


def na_regiao(lat: float | None, lon: float | None) -> bool:
    if lat is None or lon is None:
        return True
    sul, oeste, norte, leste = regiao()
    return sul <= lat <= norte and oeste <= lon <= leste


class ForaDaRegiao(Recusado):
    pass


class VersaoAntiga(Recusado):
    """O registro mudou depois que a pessoa abriu (vira 412)."""


def _marcar(o: Ocorrencia, *marcas: str) -> None:
    novas = [m for m in marcas if m and m not in (o.marcas or [])]
    if novas:
        o.marcas = [*(o.marcas or []), *novas]  # lista nova: o JSON só é regravado se o objeto mudar


def _ponto(e: s.OcorrenciaEntrada, agora: datetime, toques: int) -> dict:
    return {"em": agora.isoformat(), "lat": e.lat, "lon": e.lon, "toques": toques}


def _tocar(db: Session, o: Ocorrencia, e: s.OcorrenciaEntrada, novos: int, agora: datetime) -> None:
    """Mais toques no mesmo pedido: soma, guarda a posição nova e o horário. O que a central decidiu não muda."""
    o.toques = (o.toques or 1) + novos
    o.ultima_em = agora
    if e.lat is not None:
        o.lat, o.lon, o.precisao_m = e.lat, e.lon, e.precisao_m
        regiao_ = microrregioes_repositories.na_posicao(db, e.lat, e.lon)
        o.microrregiao_id = regiao_.id if regiao_ else None
        _marcar(o, None if na_regiao(e.lat, e.lon) else "fora_da_regiao")
    o.historico = [*(o.historico or []), _ponto(e, agora, o.toques)][-GUARDAR_HISTORICO:]


def por_chave(db: Session, chave: str) -> tuple[Ocorrencia, OcorrenciaChave | None] | None:
    registro = db.get(OcorrenciaChave, chave)
    if registro is not None:
        return db.get(Ocorrencia, registro.ocorrencia_id), registro
    # Pedidos anteriores à fase 9 só têm a chave na própria ocorrência.
    o = db.scalars(select(Ocorrencia).where(Ocorrencia.chave_cliente == chave)).first()
    return (o, None) if o else None


def receber(db: Session, e: s.OcorrenciaEntrada, origem: str, agente: Agente | None = None,
            ficticia: bool = False, acima_do_limite: bool = False) -> tuple[Ocorrencia, bool]:
    """Devolve (registro, é novo?). Nunca descarta um SOS: repetição vira toque no mesmo registro, e o que passou
    do limite entra marcado. Relato fora da região é recusado (ForaDaRegiao); SOS fora dela entra marcado."""
    sos = e.tipo in triagem.URGENTES
    if not sos and origem == "app" and not na_regiao(e.lat, e.lon):
        raise ForaDaRegiao("A posição está fora da região atendida")
    with _recepcao:
        return _receber(db, e, origem, agente, ficticia, acima_do_limite, sos)


def _receber(db, e, origem, agente, ficticia, acima_do_limite, sos) -> tuple[Ocorrencia, bool]:
    agora = _agora()
    marca_limite = "acima_do_limite" if acima_do_limite else None
    if achado := por_chave(db, e.chave_cliente):
        o, registro = achado
        anteriores = registro.toques if registro else 1
        if sos and e.toques > anteriores:  # "Ainda preciso de ajuda"
            if registro is None:
                registro = OcorrenciaChave(chave=e.chave_cliente, ocorrencia_id=o.id)
                db.add(registro)
            registro.toques = e.toques
            _tocar(db, o, e, e.toques - anteriores, agora)
            _marcar(o, marca_limite)
            auditar(db, agente, "ocorrencia_toque", "ocorrencia", o.id, toques=o.toques)
            db.commit()
        elif marca_limite and marca_limite not in (o.marcas or []):
            _marcar(o, marca_limite)
            db.commit()
        return o, False

    if sos and e.aparelho:
        aberta = db.scalars(
            select(Ocorrencia).where(
                Ocorrencia.aparelho == e.aparelho, Ocorrencia.tipo_original.in_(triagem.URGENTES),
                Ocorrencia.situacao.in_(ABERTAS),
                func.coalesce(Ocorrencia.ultima_em, Ocorrencia.recebida_em) >= agora - JANELA_AGRUPAR,
            ).order_by(Ocorrencia.id.desc()).limit(1)
        ).first()
        if aberta is not None:
            db.add(OcorrenciaChave(chave=e.chave_cliente, ocorrencia_id=aberta.id, toques=e.toques))
            _tocar(db, aberta, e, e.toques, agora)
            _marcar(aberta, "agrupado", marca_limite)
            try:
                db.flush()
            except IntegrityError:  # a mesma chave chegou duas vezes ao mesmo tempo
                db.rollback()
                return por_chave(db, e.chave_cliente)[0], False
            auditar(db, agente, "ocorrencia_toque", "ocorrencia", aberta.id, toques=aberta.toques, chave_nova=True)
            db.commit()
            return aberta, False

    sugestao = triagem.sugerir(e.tipo, e.descricao, e.pessoas)
    regiao_ = microrregioes_repositories.na_posicao(db, e.lat, e.lon) if e.lat is not None else None
    dados = e.model_dump(exclude={"tipo", "toques", "atualizada_em"})
    # Relógio do aparelho adiantado: vale a hora de chegada. Muito atrasado também (bateria trocada, 1970).
    atrasado = e.criada_em < agora - RELOGIO_ATRASADO
    dados["criada_em"] = agora if atrasado else min(e.criada_em, agora)
    o = Ocorrencia(**dados, origem=origem, tipo_original=e.tipo, tipo=e.tipo, prioridade=sugestao["prioridade"],
                   triagem=sugestao, situacao="recebida", microrregiao_id=regiao_.id if regiao_ else None,
                   recebida_em=agora, ultima_em=agora, ficticia=ficticia, toques=e.toques,
                   historico=[_ponto(e, agora, e.toques)] if origem == "app" else None, marcas=[])
    _marcar(o, marca_limite, None if na_regiao(e.lat, e.lon) else "fora_da_regiao",
            "relogio_do_aparelho" if atrasado and origem == "app" else None)
    db.add(o)
    try:
        db.flush()
        db.add(OcorrenciaChave(chave=e.chave_cliente, ocorrencia_id=o.id, toques=e.toques))
        db.flush()
    except IntegrityError:  # a mesma chave chegou duas vezes ao mesmo tempo
        db.rollback()
        return por_chave(db, e.chave_cliente)[0], False
    auditar(db, agente, "ocorrencia_recebida", "ocorrencia", o.id, tipo=e.tipo, prioridade=o.prioridade, origem=origem)
    db.commit()
    return o, True


def listar_ocorrencias(db: Session, abertas: bool | None, limite: int) -> list[Ocorrencia]:
    q = select(Ocorrencia)
    if abertas is not None:
        q = q.where(Ocorrencia.situacao.in_(ABERTAS) if abertas else Ocorrencia.situacao.not_in(ABERTAS))
    linhas = list(db.scalars(q.order_by(Ocorrencia.id.desc()).limit(limite)))
    return sorted(linhas, key=lambda o: (o.situacao not in ABERTAS, triagem.PRIORIDADES.index(o.prioridade), o.criada_em))


def proximas(o: Ocorrencia, todas: list[Ocorrencia], raio_m=200, horas=3) -> list[int]:
    """Possíveis repetições, só para a pessoa conferir. Nada é unido sozinho."""
    if o.lat is None:
        return []
    return [x.id for x in todas if x.id != o.id and x.lat is not None and x.situacao in ABERTAS
            and abs(x.criada_em - o.criada_em) <= timedelta(hours=horas)
            and triagem.distancia_m((o.lat, o.lon), (x.lat, x.lon)) <= raio_m]


def mudar_ocorrencia(db: Session, o: Ocorrencia, m: s.OcorrenciaMudanca, agente: Agente) -> Ocorrencia:
    valores: dict = {}
    urgente = o.tipo_original in triagem.URGENTES or o.tipo in triagem.URGENTES
    pedidos = m.model_dump(exclude_unset=True, exclude={"versao", "motivo", "confirmar_triagem"})
    antes = {k: getattr(o, k) for k in pedidos}
    if m.tipo and m.tipo != o.tipo:
        valores["tipo"] = m.tipo
    if m.prioridade and m.prioridade != o.prioridade:
        valores["prioridade"] = m.prioridade
    if "responsavel_id" in pedidos:
        resp = db.get(Agente, m.responsavel_id) if m.responsavel_id else None
        if m.responsavel_id and (resp is None or not resp.ativo or resp.perfil == Perfil.consulta):
            raise Recusado("Escolha um agente ativo com perfil de revisão ou maior")
        valores |= {"responsavel_id": resp.id if resp else None, "responsavel_nome": resp.nome if resp else None}
    if m.duplicada_de_id:
        outra = db.get(Ocorrencia, m.duplicada_de_id)
        if outra is None or outra.id == o.id or outra.situacao not in ABERTAS or outra.duplicada_de_id:
            raise Recusado("A ocorrência principal precisa existir, ser outra e estar aberta")
        valores |= {"duplicada_de_id": outra.id, "situacao": "encerrada"}
    if m.situacao and m.situacao != o.situacao:
        valores["situacao"] = m.situacao
    final = valores.get("situacao", o.situacao)
    fechando = final not in ABERTAS and o.situacao in ABERTAS
    rebaixando = urgente and ("tipo" in valores or "prioridade" in valores)
    if (fechando or rebaixando) and not m.motivo:
        raise Recusado("Escreva o motivo desta mudança")
    if fechando and urgente and not m.duplicada_de_id and o.situacao == "recebida":
        raise Recusado("Um pedido de SOS não pode ser fechado sem atendimento. Inicie o atendimento antes")
    if final == "em_atendimento" and not valores.get("responsavel_id", o.responsavel_id):
        valores |= {"responsavel_id": agente.id, "responsavel_nome": agente.nome}
    if fechando:
        valores |= {"desfecho": m.motivo, "encerrada_em": _agora()}
    elif final in ABERTAS and o.situacao not in ABERTAS:
        valores |= {"encerrada_em": None, "duplicada_de_id": None}  # reaberta
    if m.confirmar_triagem or {"tipo", "prioridade"} & valores.keys():
        valores["triagem_revisada"] = True
    if not valores:
        return o
    mudou = db.execute(
        update(Ocorrencia).where(Ocorrencia.id == o.id, Ocorrencia.versao == m.versao)
        .values(**valores, versao=m.versao + 1).execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        raise Recusado("Outra pessoa mudou esta ocorrência agora há pouco. Confira e tente de novo")
    mudancas = {k: {"de": antes.get(k, getattr(o, k)), "para": v} for k, v in valores.items()
                if k in ("tipo", "prioridade", "situacao", "responsavel_nome", "duplicada_de_id", "triagem_revisada")}
    auditar(db, agente, "ocorrencia_mudou", "ocorrencia", o.id, motivo=m.motivo, mudancas=mudancas)
    db.commit()
    db.refresh(o)
    return o


# ---- Abrigos


def exposicoes(db: Session, abrigos: list[Abrigo]) -> dict[int, list[dict]]:
    """Em quais previsões da rodada mais recente o ponto de cada abrigo fica dentro da mancha."""
    execucao = mare_repositories.ultima_execucao(db, so_sucesso=True)
    com_ponto = [a for a in abrigos if a.lat is not None]
    saida: dict[int, list[dict]] = {a.id: [] for a in com_ponto}
    if execucao is None:
        return {}
    for a in com_ponto:
        ponto = func.ST_SetSRID(func.ST_MakePoint(a.lon, a.lat), 4326)
        linhas = db.execute(
            select(Previsao.cenario, Previsao.horizonte_horas, Mancha.acao)
            .join(previsoes_manchas, previsoes_manchas.c.previsao_id == Previsao.id)
            .join(Mancha, Mancha.id == previsoes_manchas.c.mancha_id)
            .where(Previsao.execucao_id == execucao.id, Previsao.cenario.in_(("A", "D")),
                   Previsao.previsao_origem_id.is_(None), func.ST_Covers(Mancha.geom, ponto))
            .order_by(Previsao.horizonte_horas, Previsao.cenario)
        ).all()
        saida[a.id] = [{"cenario": c, "horizonte_horas": h, "acao": acao.value} for c, h, acao in linhas]
    return saida


def salvar_abrigo(db: Session, abrigo: Abrigo | None, e: s.AbrigoEntrada, agente: Agente | None,
                  ficticio: bool = False, versao: datetime | None = None) -> Abrigo:
    """`versao`: o `atualizado_em` que a pessoa estava vendo. Se o abrigo mudou depois disso, recusa (VersaoAntiga)."""
    novo = abrigo is None
    if not na_regiao(e.lat, e.lon):
        raise ForaDaRegiao("A posição do abrigo está fora da região atendida")
    if versao is not None and not novo:
        # Marca a edição na mesma condição: duas pessoas com a mesma versão, só a primeira passa.
        mudou = db.execute(
            update(Abrigo).where(Abrigo.id == abrigo.id, Abrigo.atualizado_em == versao)
            .values(atualizado_em=_agora()).execution_options(synchronize_session=False)
        ).rowcount
        if mudou != 1:
            db.rollback()
            raise VersaoAntiga("Outra pessoa mudou este abrigo (cadastro ou ocupação) depois que você abriu. "
                               "Confira como está agora e grave de novo")
        db.refresh(abrigo)
    if novo:
        abrigo = Abrigo(ficticio=ficticio, ocupacao=0)
        db.add(abrigo)
    elif e.capacidade < abrigo.ocupacao:
        raise Recusado(f"Há {abrigo.ocupacao} pessoas no abrigo: a capacidade não pode ser menor")
    if e.situacao == "fechado" and not novo and abrigo.ocupacao:
        raise Recusado(f"Ainda há {abrigo.ocupacao} pessoas no abrigo. Registre a saída antes de fechar")
    for campo, valor in e.model_dump().items():
        setattr(abrigo, campo, valor)
    abrigo.atualizado_em = _agora()
    try:
        db.flush()
    except IntegrityError as erro:
        db.rollback()
        raise Recusado("Já existe um abrigo com este nome, ou a ocupação mudou agora há pouco") from erro
    auditar(db, agente, "abrigo_criado" if novo else "abrigo_editado", "abrigo", abrigo.id, nome=e.nome,
            situacao=e.situacao, capacidade=e.capacidade)
    db.commit()
    return abrigo


def mover_pessoas(db: Session, abrigo_id: int, variacao: int) -> None:
    """Soma na ocupação só se couber. A condição vai no próprio UPDATE, então dois registros ao mesmo
    tempo não passam da capacidade. Sem commit."""
    regras = [Abrigo.ocupacao + variacao >= 0, Abrigo.ocupacao + variacao <= Abrigo.capacidade]
    if variacao > 0:
        regras.append(Abrigo.situacao == "aberto")
    mudou = db.execute(
        update(Abrigo).where(Abrigo.id == abrigo_id, *regras)
        .values(ocupacao=Abrigo.ocupacao + variacao, atualizado_em=_agora())
        .execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        a = db.get(Abrigo, abrigo_id)
        if variacao > 0 and a.situacao != "aberto":
            raise Recusado("O abrigo não está aberto")
        raise Recusado(f"Só há {a.capacidade - a.ocupacao} vagas" if variacao > 0 else f"Só há {a.ocupacao} pessoas no abrigo")


def ocupacao(db: Session, abrigo: Abrigo, e: s.OcupacaoEntrada, agente: Agente) -> Abrigo:
    if e.variacao == 0:
        raise Recusado("Informe quantas pessoas entraram ou saíram")
    mover_pessoas(db, abrigo.id, e.variacao)
    auditar(db, agente, "abrigo_ocupacao", "abrigo", abrigo.id, variacao=e.variacao, motivo=e.motivo)
    db.commit()
    db.refresh(abrigo)
    return abrigo


# ---- Estoque


def criar_item(db: Session, e: s.ItemEntrada, agente: Agente | None) -> ItemEstoque:
    if db.get(Abrigo, e.abrigo_id) is None:
        raise Recusado("Abrigo não encontrado")
    item = ItemEstoque(**e.model_dump(), quantidade=0)
    db.add(item)
    try:
        db.flush()
    except IntegrityError as erro:
        db.rollback()
        raise Recusado("Este abrigo já tem um item com este nome") from erro
    auditar(db, agente, "estoque_item_criado", "item_estoque", item.id, nome=e.nome, abrigo_id=e.abrigo_id)
    db.commit()
    return item


def _lancar(db: Session, item_id: int, tipo: str, quantidade: Decimal, detalhe: str | None, agente: Agente | None) -> MovimentoEstoque:
    mudou = db.execute(
        update(ItemEstoque).where(ItemEstoque.id == item_id, ItemEstoque.quantidade + quantidade >= 0)
        .values(quantidade=ItemEstoque.quantidade + quantidade).execution_options(synchronize_session=False)
    ).rowcount
    if mudou != 1:
        db.rollback()
        item = db.get(ItemEstoque, item_id)
        raise Recusado(f"Estoque insuficiente: há {float(item.quantidade):g} {item.unidade} de {item.nome}")
    saldo = db.scalar(select(ItemEstoque.quantidade).where(ItemEstoque.id == item_id))
    m = MovimentoEstoque(item_id=item_id, tipo=tipo, quantidade=quantidade, saldo=saldo, origem_destino=detalhe,
                         agente_id=agente.id if agente else None, agente_nome=agente.nome if agente else "sistema")
    db.add(m)
    db.flush()
    return m


def movimentar(db: Session, item: ItemEstoque, e: s.MovimentoEntrada, agente: Agente | None) -> MovimentoEstoque:
    quantidade = Decimal(str(e.quantidade)).quantize(Decimal("0.01"))
    if quantidade <= 0:
        raise Recusado("A quantidade mínima é 0,01")
    if (e.tipo == "transferencia") != (e.destino_abrigo_id is not None):
        raise Recusado("Transferência precisa do abrigo de destino, e só ela")
    if e.tipo == "transferencia":
        destino = db.get(Abrigo, e.destino_abrigo_id)
        if destino is None or destino.id == item.abrigo_id:
            raise Recusado("Escolha outro abrigo como destino")
        origem, nome, unidade = db.get(Abrigo, item.abrigo_id), item.nome, item.unidade
        la = db.scalars(select(ItemEstoque).where(ItemEstoque.abrigo_id == destino.id, ItemEstoque.nome == nome)).first()
        if la is None:
            la = ItemEstoque(abrigo_id=destino.id, nome=nome, unidade=unidade, quantidade=0, minimo=0)
            db.add(la)
            db.flush()
        elif la.unidade != unidade:
            raise Recusado(f"No destino, {nome} é contado em {la.unidade}")
        m = _lancar(db, item.id, e.tipo, -quantidade, f"para {destino.nome}", agente)
        _lancar(db, la.id, e.tipo, quantidade, f"de {origem.nome}", agente)
    else:
        m = _lancar(db, item.id, e.tipo, quantidade if e.tipo == "doacao" else -quantidade, e.origem_destino, agente)
    auditar(db, agente, f"estoque_{e.tipo}", "item_estoque", item.id, quantidade=float(quantidade),
            destino_abrigo_id=e.destino_abrigo_id)
    db.commit()
    return m


# ---- Transportes

PASSOS = {"pedido": ("designado", "cancelado"), "designado": ("em_rota", "designado", "cancelado"),
          "em_rota": ("concluido", "cancelado")}


def _conferir_destino(db: Session, abrigo: Abrigo | None, t) -> None:
    if abrigo is None or abrigo.situacao != "aberto":
        raise Recusado("O abrigo de destino não está aberto")
    if t.precisa_acessivel and not abrigo.acessivel:
        raise Recusado("O abrigo de destino não é acessível")
    if t.com_animais and not abrigo.aceita_animais:
        raise Recusado("O abrigo de destino não aceita animais")
    a_caminho = db.scalar(select(func.coalesce(func.sum(Transporte.pessoas), 0)).where(
        Transporte.abrigo_id == abrigo.id, Transporte.situacao.in_(("pedido", "designado", "em_rota")),
        Transporte.id != (getattr(t, "id", None) or 0)))
    livres = abrigo.capacidade - abrigo.ocupacao - a_caminho
    if t.pessoas > livres:
        raise Recusado(f"O abrigo tem {max(livres, 0)} vagas livres, já contando quem está a caminho")


def pedir_transporte(db: Session, e: s.TransporteEntrada, agente: Agente | None, ficticio: bool = False) -> Transporte:
    _conferir_destino(db, db.get(Abrigo, e.abrigo_id), e)
    if e.ocorrencia_id and db.get(Ocorrencia, e.ocorrencia_id) is None:
        raise Recusado("Ocorrência não encontrada")
    t = Transporte(**e.model_dump(), situacao="pedido", ficticio=ficticio)
    db.add(t)
    db.flush()
    auditar(db, agente, "transporte_pedido", "transporte", t.id, pessoas=e.pessoas, abrigo_id=e.abrigo_id)
    db.commit()
    return t


def mudar_transporte(db: Session, t: Transporte, m: s.TransporteMudanca, agente: Agente) -> Transporte:
    if m.situacao not in PASSOS.get(t.situacao, ()):
        raise Recusado(f"Um transporte {t.situacao.replace('_', ' ')} não pode passar a {m.situacao.replace('_', ' ')}")
    tid, anterior, valores = t.id, t.situacao, {"situacao": m.situacao, "atualizado_em": _agora()}
    if m.situacao == "designado":
        v = db.get(Voluntario, m.voluntario_id) if m.voluntario_id else None
        if v is None or not v.dirige or not v.disponivel:
            raise Recusado("Escolha uma pessoa voluntária disponível que dirija")
        valores["voluntario_id"] = v.id
    elif m.voluntario_id is not None:
        raise Recusado("A pessoa voluntária só muda ao designar")
    abrigo_id, pessoas = t.abrigo_id, t.pessoas
    try:
        mudou = db.execute(
            update(Transporte).where(Transporte.id == tid, Transporte.situacao == anterior).values(**valores)
            .execution_options(synchronize_session=False)
        ).rowcount
    except IntegrityError as erro:
        db.rollback()
        raise Recusado("Esta pessoa já está em outro transporte") from erro
    if mudou != 1:
        db.rollback()
        raise Recusado("Outra pessoa mudou este transporte agora há pouco")
    if m.situacao == "concluido":
        mover_pessoas(db, abrigo_id, pessoas)
    auditar(db, agente, f"transporte_{m.situacao}", "transporte", tid, de=anterior, voluntario_id=m.voluntario_id)
    db.commit()
    db.refresh(t)
    return t


def resumo(db: Session) -> dict:
    # Um relato comum que as regras marcaram como crítico também conta: pode ser um SOS mal classificado.
    sos = (Ocorrencia.tipo.in_(triagem.URGENTES) | Ocorrencia.tipo_original.in_(triagem.URGENTES)
           | (Ocorrencia.prioridade == "critica"))
    conta = lambda modelo, *regras: db.scalar(select(func.count()).select_from(modelo).where(*regras))  # noqa: E731
    abertos, vagas, capacidade = db.execute(select(
        func.count(), func.coalesce(func.sum(Abrigo.capacidade - Abrigo.ocupacao), 0),
        func.coalesce(func.sum(Abrigo.capacidade), 0)).where(Abrigo.situacao == "aberto")).one()
    return {
        "sos_abertos": conta(Ocorrencia, Ocorrencia.situacao.in_(ABERTAS), sos),
        "sos_sem_responsavel": conta(Ocorrencia, Ocorrencia.situacao.in_(ABERTAS), sos, Ocorrencia.responsavel_id.is_(None)),
        "ocorrencias_abertas": conta(Ocorrencia, Ocorrencia.situacao.in_(ABERTAS)),
        "abrigos_abertos": abertos, "vagas": vagas, "capacidade": capacidade,
        "transportes_ativos": conta(Transporte, Transporte.situacao.in_(("pedido", "designado", "em_rota"))),
        "itens_abaixo_do_minimo": conta(ItemEstoque, ItemEstoque.quantidade < ItemEstoque.minimo),
    }
