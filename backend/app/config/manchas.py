"""Regras de gravação das manchas. Sem imports: o importador usa no --dry-run, sem banco."""

# Simplificação das manchas, em metros (EPSG:31982). 10 m = tamanho do pixel do MDT do modelo:
# a mancha já vem em degraus de 10 m, então isso não muda a forma (área +0,04% no teste).
TOLERANCIA_M = 10.0
CRS_METRICO = 31982  # SIRGAS 2000 / UTM 22S
# Precisão das coordenadas em 4326: 0,00001° ≈ 1,1 m (latitude) e 0,95 m (longitude) em Pelotas.
GRADE_GRAUS = 0.00001

# Faixa de profundidade do modelo -> ação no app.
PROFUNDIDADE_PARA_ACAO = {
    "mais de 2 m": "evacuar",
    "1 a 2 m": "evacuar",
    "0,5 a 1 m": "preparar_saida",
    "ate 0,5 m": "atencao",
}
ORDEM_ACOES = ["evacuar", "preparar_saida", "atencao"]
