"""Estado das proteções: só entra o que alguém identificado informou, com horário. O modelo não deduz falha."""
import json
from datetime import datetime, timezone
from pathlib import Path
ARQ = Path(__file__).resolve().parents[1] / "config/estado_protecao.json"
CEN = dict(operando="A", parcial="B", excedida="C", falha_informada="D", desconhecido="G")


def ler(arq=ARQ, agora=None):
    agora = agora or datetime.now(timezone.utc); d = json.loads(Path(arq).read_text()); s, av = d.get("diques", "desconhecido"), []
    if s not in CEN: raise ValueError(f"Estado de dique inválido: {s}")
    b = d.get("bombas_fracao_disponivel")
    if b is not None and not 0 <= b <= 1: raise ValueError("bombas_fracao_disponivel deve ficar entre 0 e 1")
    if s != "desconhecido" or b is not None:
        try: t = datetime.fromisoformat(d["registrado_em"])
        except (TypeError, ValueError, KeyError): t = None
        idade = (agora - t).total_seconds() / 3600 if t is not None and t.tzinfo else None
        if not (d.get("fonte") or "").strip(): av.append("informação sem fonte: ignorada")
        elif idade is None: av.append("informação sem horário com fuso: ignorada")
        elif idade < -.1: av.append("horário no futuro: ignorada")
        elif idade > d.get("validade_h", 12): av.append(f"informação vencida ({idade:.0f} h): ignorada")
        if av: s, b = "desconhecido", None
    return dict(diques=s, cenario=CEN[s], bombas_fracao_disponivel=b, fonte=d.get("fonte") if not av else None, registrado_em=d.get("registrado_em") if not av else None, avisos=av)
