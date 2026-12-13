"""Espécies míticas: cada uma com atributos e vantagens próprias."""
from dataclasses import dataclass

# pref = afinidade por bioma base, na ordem [Água, Planície, Floresta, Deserto, Montanha]
# (0 = não consegue ocupar esse bioma)


@dataclass(frozen=True)
class Species:
    name: str
    color: tuple
    growth: float        # taxa de crescimento anual
    cap_mult: float      # multiplicador de capacidade de sustento
    combat: float        # força de combate por habitante
    aggression: float    # tendência a guerrear (0..1)
    diplomacy: float     # tendência a alianças/comércio (0..1)
    expansion: float     # ímpeto de expansão territorial
    tech: float          # velocidade de avanço tecnológico
    pref: tuple
    start_weight: float
    prefixes: tuple
    suffixes: tuple
    blurb: str


SPECIES = {
    "Humano": Species(
        "Humano", (200, 200, 200), 0.035, 1.0, 1.0, 0.40, 0.60, 0.90, 1.2,
        (0, 1.0, 0.8, 0.35, 0.25), 1.0,
        ("Al", "Bre", "Cor", "Dun", "Eld", "Fen", "Gar", "Hal", "Isen", "Kar",
         "Lor", "Mar", "Nor", "Ors", "Ral", "Sol", "Tar", "Val"),
        ("dor", "wick", "gard", "mere", "heim", "ia", "ona", "ath", "burg", "stan"),
        "Adaptáveis e numerosos; crescem rápido e comerciam bem."),
    "Vampiro": Species(
        "Vampiro", (150, 0, 0), 0.020, 0.82, 1.5, 0.55, 0.35, 0.55, 1.0,
        (0, 0.6, 0.8, 0.5, 0.8), 0.8,
        ("Vlad", "Mor", "Sang", "Noc", "Cry", "Drak", "Vor", "Lil", "Nox", "Ash"),
        ("ovia", "ethra", "ia", "oria", "avar", "ul", "esca"),
        "Poucos e letais; ganham população drenando inimigos em guerra."),
    "Lobisomem": Species(
        "Lobisomem", (110, 110, 110), 0.025, 0.8, 1.4, 0.60, 0.30, 0.60, 0.6,
        (0, 0.5, 1.2, 0.1, 0.6), 1.0,
        ("Gru", "Fen", "Lun", "Rak", "Skol", "Vur", "Hrol", "Gar", "Mok"),
        ("ak", "ung", "ar", "gar", "fang", "moor", "run"),
        "Tribais; muito mais fortes lutando em suas florestas."),
    "Fada": Species(
        "Fada", (100, 150, 250), 0.020, 0.5, 0.6, 0.10, 0.80, 0.40, 0.9,
        (0, 0.6, 1.5, 0.0, 0.1), 0.9,
        ("Lys", "Ael", "Sil", "Wyn", "Fae", "Iri", "Eli", "Nim", "Thal"),
        ("riel", "wen", "ia", "anthe", "ael", "ithil", "lora"),
        "Pacíficas; fazem florestas e solo se regenerarem mais rápido."),
    "Dragão": Species(
        "Dragão", (255, 140, 0), 0.014, 0.55, 5.0, 0.45, 0.25, 0.50, 0.65,
        (0, 0.4, 0.2, 0.8, 1.6), 0.6,
        ("Ign", "Drak", "Pyr", "Zor", "Kha", "Ba", "Vyr", "Tor", "Ska"),
        ("athar", "ion", "ax", "orn", "aroth", "yx", "gor"),
        "Raros e colossais; acumulam minério nas montanhas."),
    "Demônio": Species(
        "Demônio", (180, 0, 80), 0.030, 0.9, 1.6, 0.80, 0.20, 0.80, 1.1,
        (0, 0.5, 0.2, 1.3, 1.0), 0.8,
        ("Baal", "Az", "Mal", "Zul", "Abad", "Ner", "Kra", "Xar"),
        ("goth", "ezer", "ak", "oloth", "phis", "zul", "oth"),
        "Belicosos; arrasam cidades conquistadas e dominam desertos."),
    "Anjo": Species(
        "Anjo", (220, 220, 255), 0.020, 0.7, 1.5, 0.30, 0.80, 0.50, 1.3,
        (0, 1.2, 0.7, 0.2, 0.8), 0.8,
        ("Ser", "Ual", "Raph", "Gab", "Eli", "Cass", "Mich", "Aur", "Zad"),
        ("iel", "ael", "ion", "ia", "iah", "eon"),
        "Diplomatas avançados; prosperam em paz e odeiam demônios."),
    "Deus": Species(
        "Deus", (255, 215, 0), 0.0, 0.08, 10.0, 0.0, 0.70, 0.10, 2.0,
        (0, 1.0, 1.0, 1.0, 1.0), 0.0,
        ("Pan", "Aeon", "Omni", "Zen", "Theo", "Kosm"),
        ("teon", "os", "arch", "is", "ion"),
        "Surgem quando uma civilização ascende; abençoam e punem."),
}

SPECIES_ORDER = [k for k in SPECIES if k != "Deus"]

# afinidades entre espécies: -1 (ódio) .. +1 (amizade)
_AFF = {
    ("Anjo", "Demônio"): -1.0, ("Anjo", "Vampiro"): -0.8,
    ("Lobisomem", "Vampiro"): -0.9, ("Fada", "Demônio"): -0.7,
    ("Humano", "Lobisomem"): -0.3, ("Humano", "Vampiro"): -0.4,
    ("Dragão", "Humano"): -0.3, ("Anjo", "Humano"): 0.5,
    ("Fada", "Humano"): 0.4, ("Anjo", "Fada"): 0.6,
    ("Fada", "Lobisomem"): 0.3, ("Demônio", "Vampiro"): 0.4,
    ("Dragão", "Demônio"): 0.2,
}


def affinity(a: str, b: str) -> float:
    if a == b:
        return 0.25
    if "Deus" in (a, b):
        return 0.3
    return _AFF.get((a, b), _AFF.get((b, a), 0.0))


def make_name(sp: Species, rng, used: set) -> str:
    for _ in range(60):
        name = rng.choice(sp.prefixes) + rng.choice(sp.suffixes)
        if sp.name == "Deus":
            name = "Panteão " + name
        if name not in used:
            used.add(name)
            return name
    n = 2
    while True:
        name = f"{rng.choice(sp.prefixes)}{rng.choice(sp.suffixes)} {n}"
        if name not in used:
            used.add(name)
            return name
        n += 1
