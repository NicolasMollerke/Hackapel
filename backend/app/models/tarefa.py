from datetime import datetime

from sqlalchemy import String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.config.database import Base
from app.config.tipos import DataHora


class TarefaModelo(Base):
    """Execução pesada pedida pela central: rodada do modelo, registro do aprendizado ou treino."""

    __tablename__ = "tarefas_modelo"

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(20))
    situacao: Mapped[str] = mapped_column(String(20))  # em_andamento, concluida, falhou, interrompida, cancelada
    # Valor fixo enquanto roda e nulo depois: o banco recusa uma segunda tarefa, venha de onde vier.
    trava: Mapped[str | None] = mapped_column(String(20), unique=True)
    passo: Mapped[int] = mapped_column(default=1, server_default="1")
    passos: Mapped[int]
    descricao: Mapped[str] = mapped_column(String(200))
    tentativa: Mapped[int] = mapped_column(default=1, server_default="1")
    mensagem: Mapped[str | None] = mapped_column(Text)
    pedida_por: Mapped[str] = mapped_column(String(120))
    iniciada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    atualizada_em: Mapped[datetime] = mapped_column(DataHora, server_default=func.now())
    finalizada_em: Mapped[datetime | None] = mapped_column(DataHora)
