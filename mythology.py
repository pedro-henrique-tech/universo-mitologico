"""Camada mitológica: personagens históricos e Tribunal dos 25."""
from dataclasses import dataclass, field


@dataclass
class Person:
    id: int
    name: str
    civ_id: int
    born: int
    role: str = "Líder"
    ambition: float = 0.5
    wisdom: float = 0.5
    courage: float = 0.5
    charisma: float = 0.5
    integrity: float = 0.5
    health: float = 1.0
    alive: bool = True
    deeds: list = field(default_factory=list)
    age: int = 0

    @property
    def renown(self):
        return min(100.0, 8 * len(self.deeds) + 12 * self.wisdom + 10 * self.courage
                   + 10 * self.charisma + 10 * self.integrity)


# Os 25 deuses têm domínios e critérios próprios. Não são apenas modificadores numéricos.
GODS = [
    ("Aureon", "Justiça", "integrity"), ("Vharos", "Guerra", "courage"),
    ("Myr", "Sabedoria", "wisdom"), ("Thalassa", "Sobrevivência", "health"),
    ("Eryndor", "Natureza", "wisdom"), ("Kharza", "Conquista", "ambition"),
    ("Selene", "Destino", "integrity"), ("Ormak", "Força", "courage"),
    ("Ilyra", "Compaixão", "integrity"), ("Nexar", "Conhecimento", "wisdom"),
    ("Vael", "Sacrifício", "courage"), ("Zorya", "Liberdade", "ambition"),
    ("Draum", "Morte", "health"), ("Asterion", "Ordem", "wisdom"),
    ("Nymera", "Caos", "ambition"), ("Belisar", "Diplomacia", "charisma"),
    ("Othrys", "Resistência", "health"), ("Luneth", "Esperança", "integrity"),
    ("Rhaziel", "Verdade", "integrity"), ("Mordain", "Riqueza", "ambition"),
    ("Calypso", "Arte", "charisma"), ("Dravok", "Vingança", "courage"),
    ("Eshara", "Fertilidade", "wisdom"), ("Tyrion", "Tempo", "wisdom"),
    ("Varessa", "Equilíbrio", "integrity"),
]


class DivineTribunal:
    """Julgamento em cinco provas. Um veto coletivo pode fechar a ascensão."""
    def __init__(self, rng):
        self.rng = rng
        self.gods = [{"name": n, "domain": d, "criterion": c} for n, d, c in GODS]
        self.sealed_until = 0
        self.active = {}  # candidate key -> trial state
        self.completed = []

    def open_trial(self, key, name, year, attributes):
        if key in self.active or year < self.sealed_until:
            return False
        # Cada deus vota segundo seu domínio e temperamento. Uma maioria absoluta
        # pode decretar a Era Fechada, impedindo qualquer ascensão por 50 anos.
        vetoes = 0
        for god in self.gods:
            value = float(attributes.get(god["criterion"], 0.5))
            # Cada deus julga o candidato pelo seu próprio princípio; há margem
            # para discordância e interpretação, mas não para voto sem critério.
            if value + self.rng.random() * 0.30 < 0.38:
                vetoes += 1
        if vetoes >= 13:
            self.sealed_until = year + 50
            self.completed.append((year, name, "A Era Fechada foi decretada"))
            return False
        self.active[key] = {"name": name, "started": year, "stage": 0,
                            "score": 0.0, "attributes": dict(attributes),
                            "vetoes": vetoes, "failures": 0}
        return True

    def advance(self, key, year):
        trial = self.active.get(key)
        if not trial:
            return None
        tests = ["Prova da Sobrevivência", "Prova da Vontade", "Prova da Sabedoria",
                 "Prova do Sacrifício", "Prova do Equilíbrio"]
        stage = trial["stage"]
        criteria = ["health", "ambition", "wisdom", "courage", "integrity"]
        value = float(trial["attributes"].get(criteria[stage], 0.5))
        # Provas ficam mais exigentes progressivamente. Falhar não significa
        # morte automática: a entidade pode sobreviver e tentar novamente.
        threshold = (0.35, 0.42, 0.48, 0.54, 0.60)[stage]
        roll = self.rng.random() * 0.28
        passed = value + roll >= threshold
        if passed:
            trial["score"] += value
            trial["stage"] += 1
            if trial["stage"] >= len(tests):
                result = {"success": True, "name": trial["name"], "year": year,
                          "message": f"{trial['name']} supera as cinco provas dos 25 deuses."}
                self.completed.append((year, trial["name"], "Ascensão aprovada"))
                del self.active[key]
                return result
            return {"success": None, "name": trial["name"], "stage": tests[stage],
                    "message": f"{trial['name']} supera {tests[stage].lower()}."}
        trial["failures"] += 1
        # Após três fracassos, os deuses encerram o julgamento. A pessoa pode morrer
        # ou sobreviver marcada, conforme o teste final de sobrevivência.
        if trial["failures"] >= 3:
            survives = self.rng.random() < max(0.08, value * 0.55)
            result = {"success": False, "survives": survives, "name": trial["name"],
                      "year": year, "message": (f"{trial['name']} sobrevive ao julgamento, mas é rejeitado."
                      if survives else f"{trial['name']} perece diante dos 25 deuses.")}
            self.completed.append((year, trial["name"], "Rejeitado" if survives else "Morto no julgamento"))
            del self.active[key]
            return result
        return {"success": None, "name": trial["name"], "stage": tests[stage],
                "message": f"{trial['name']} falha em {tests[stage].lower()} e recebe uma nova chance."}
