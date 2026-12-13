"""Constantes globais do Universo Mitológico."""

# --- Mundo ---------------------------------------------------------------
WORLD_W, WORLD_H = 192, 120        # tamanho do mapa em tiles

# --- Janela --------------------------------------------------------------
SCREEN_W, SCREEN_H = 1280, 800
SIDEBAR_W = 300
FPS = 60
BASE_TILE = 8                      # pixels por tile com zoom 1.0

# --- Tempo ---------------------------------------------------------------
DAYS_PER_YEAR = 365
TICK_DAYS = 5                      # a simulação avança em passos de 5 dias
TICKS_PER_YEAR = DAYS_PER_YEAR // TICK_DAYS   # 73
YEAR_SECONDS = 15.0                # 1 ano = 15 s reais na velocidade 1x
ERA_YEARS = 500

# --- Biomas (ids numéricos usados nos arrays) -----------------------------
AGUA, PLANICIE, FLORESTA, DESERTO, MONTANHA, CIDADE, RUINA = range(7)
BIOME_NAMES = ["Água", "Planície", "Floresta", "Deserto",
               "Montanha", "Cidade", "Ruína"]

# --- Civilizações / economia ---------------------------------------------
INITIAL_CIVS = 8
MAX_CIVS = 28
CAP_PER_FERT = 45.0                # habitantes por tile de fertilidade 1.0
CITY_CAP = 60.0                    # capacidade de um tile de cidade
CITY_COST = 30.0                   # madeira para fundar uma cidade
GROWTH_SCALE = 1.6                 # multiplicador global de crescimento
DECISION_PERIOD = 6                # a cada 6 ticks (30 dias) a IA decide
