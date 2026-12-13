"""Motor da simulação: economia, decisões das civilizações, guerra, eventos.

Não depende de pygame — pode rodar sem janela (veja headless.py).
Tempo: cada step() avança TICK_DAYS (5) dias.
"""
import colorsys
import math
import pickle
import random

import numpy as np

from config import *
from species import SPECIES, SPECIES_ORDER, affinity, make_name
from world import World, dilate4
from mythology import Person, DivineTribunal


def clamp(v, a, b):
    return a if v < a else b if v > b else v


class Civ:
    def __init__(self, cid, name, sp, color, pop, capital, year, rng):
        self.id = cid
        self.name = name
        self.sp = sp
        self.color = color
        self.pop = float(pop)
        self.capital = capital          # (x, y)
        self.born = year
        self.wood = 40.0
        self.ore = 0.0
        self.tech = 0.0
        self.rel = {}                   # id -> relação (-100..100)
        self.allies = set()
        self.trade = set()
        self.wars = set()
        self.weariness = 0.0            # cansaço de guerra
        self.stability = 1.0
        g = rng.gauss
        self.aggr = clamp(sp.aggression + g(0, 0.12), 0.0, 1.2)
        self.dipl = clamp(sp.diplomacy + g(0, 0.12), 0.0, 1.2)
        self.expa = clamp(sp.expansion + g(0, 0.10), 0.05, 1.2)
        # estatísticas recalculadas a cada tick
        self.tiles = 0
        self.cities = 0
        self.K = 1.0
        self.ratio = 0.0
        self.strength = 0.0
        self.patron = None
        self.last_famine = -99
        self.tech_level = 0
        self.last_revolt = year
        self.leader_id = None
        self.cultural_memory = 0.0


class Universe:
    def __init__(self, seed=None, n_civs=INITIAL_CIVS):
        if seed is None:
            seed = random.randrange(1 << 30)
        self.seed = seed
        self.rng = random.Random(seed)
        self.nprng = np.random.default_rng(seed + 1)
        self.world = World(seed)
        self.year = 1
        self.day = 1
        self.tick = 0
        self.civs = {}
        self.next_id = 0
        self.wars = {}                  # (a,b) a<b -> dict
        self.neighbors = {}             # id -> {id: comprimento da fronteira}
        self.chronicle = []             # (ano, texto, importância 1-3)
        self.last_event = "Nenhum"
        self.names_used = set()
        self.history = []               # (ano, população total)
        self.stats = {"wars": 0, "extinct": 0, "revolts": 0, "ascensions": 0, "characters": 0, "trials": 0}
        self.people = {}
        self.next_person_id = 0
        self.tribunal = DivineTribunal(self.rng)
        self.divine_candidates = {}
        self._place_initial(n_civs)
        self.log("O mundo desperta. %d povos caminham sobre a terra." % len(self.civs), 2)

    # ==================================================================
    # utilidades
    # ==================================================================
    def log(self, text, imp=1):
        self.chronicle.append((self.year, text, imp))
        if len(self.chronicle) > 600:
            del self.chronicle[:100]

    @property
    def era(self):
        return 1 + (self.year - 1) // ERA_YEARS

    def total_pop(self):
        return sum(c.pop for c in self.civs.values())

    def civ_at(self, x, y):
        if 0 <= x < self.world.w and 0 <= y < self.world.h:
            o = int(self.world.owner[y, x])
            return self.civs.get(o)
        return None

    def ranked(self):
        return sorted(self.civs.values(), key=lambda c: -c.pop)

    # ==================================================================
    # criação de civilizações
    # ==================================================================
    def _new_civ(self, sp, x, y, pop, claim=True):
        W = self.world
        cid = self.next_id
        self.next_id += 1
        r, g, b = colorsys.hsv_to_rgb((cid * 0.61803) % 1.0,
                                      0.60 + 0.25 * ((cid * 7) % 3) / 2, 0.95)
        color = (int(r * 255), int(g * 255), int(b * 255))
        name = make_name(sp, self.rng, self.names_used)
        c = Civ(cid, name, sp, color, pop, (x, y), self.year, self.rng)
        self.civs[cid] = c
        self._create_leader(c)
        if claim:
            m = W.disc_mask(x, y, 3.2) & W.land & (W.owner < 0)
            W.owner[m] = cid
        W.owner[y, x] = cid
        W.biome[y, x] = CIDADE
        return c

    def _create_leader(self, c, predecessor=None):
        """Cria uma figura histórica que pode mudar o destino do povo."""
        pid = self.next_person_id
        self.next_person_id += 1
        r = self.rng
        p = Person(pid, f"{r.choice(['Aren','Maelia','Theron','Ilyan','Vaelor','Sarya','Orien','Kaela'])} {r.choice(['I','II','III','IV','V','VI'])}",
                   c.id, self.year, role="Fundador" if predecessor is None else "Governante",
                   ambition=clamp(r.random() * 0.75 + 0.15, 0, 1),
                   wisdom=clamp(r.random() * 0.75 + 0.15, 0, 1),
                   courage=clamp(r.random() * 0.75 + 0.15, 0, 1),
                   charisma=clamp(r.random() * 0.75 + 0.15, 0, 1),
                   integrity=clamp(r.random() * 0.75 + 0.15, 0, 1))
        if predecessor is not None:
            p.deeds.append(f"Sucedeu {predecessor.name}")
            p.wisdom = clamp(p.wisdom + predecessor.wisdom * 0.12, 0, 1)
        self.people[pid] = p
        c.leader_id = pid
        self.stats["characters"] += 1
        return p

    def leader_of(self, c):
        return self.people.get(c.leader_id)

    def _yearly_characters(self):
        for c in list(self.civs.values()):
            leader = self.leader_of(c)
            if leader is None or not leader.alive:
                self._create_leader(c)
                leader = self.leader_of(c)
            leader.age = self.year - leader.born
            # Ações históricas emergentes, influenciadas por personalidade e contexto.
            if c.wars and self.rng.random() < 0.12:
                leader.deeds.append("Comandou uma guerra")
                leader.courage = min(1.0, leader.courage + 0.015)
            if not c.wars and c.stability > 0.65 and self.rng.random() < 0.10:
                leader.deeds.append("Consolidou um período de paz")
                leader.integrity = min(1.0, leader.integrity + 0.012)
            if c.tech >= 3 and self.rng.random() < 0.08:
                leader.deeds.append("Patrocinou o conhecimento")
                leader.wisdom = min(1.0, leader.wisdom + 0.012)
            # A personalidade influencia decisões e estabilidade, sem decidir tudo sozinha.
            c.aggr = clamp(c.aggr + (leader.ambition - 0.5) * 0.002, 0, 1.2)
            c.dipl = clamp(c.dipl + (leader.charisma - 0.5) * 0.002, 0, 1.2)
            if leader.age > 65 and self.rng.random() < min(0.35, (leader.age - 65) * 0.008):
                leader.alive = False
                self.log(f"{leader.name}, líder de {c.name}, morre após {leader.age} anos de vida.", 2)
                self._create_leader(c, leader)
            # Líder excepcional pode ser candidato mesmo sem civilização gigantesca.
            if (leader.renown >= 68 and leader.age >= 25 and c.tech >= 5
                    and c.pop >= 500 and not any((k == f"civ:{c.id}" or (k.startswith("person:") and self.people.get(int(k.split(":")[1])) and self.people[int(k.split(":")[1])].civ_id == c.id)) for k in self.tribunal.active)
                    and self.year >= self.tribunal.sealed_until):
                key = f"person:{leader.id}"
                attrs = {"health": leader.health, "ambition": leader.ambition,
                         "wisdom": leader.wisdom, "courage": leader.courage,
                         "integrity": leader.integrity}
                if self.tribunal.open_trial(key, leader.name, self.year, attrs):
                    self.divine_candidates[c.id] = key
                    self.stats["trials"] += 1
                    self.log(f"Os 25 deuses convocam {leader.name} para julgamento.", 3)
            # Civilização pode ser julgada como entidade coletiva.
            if (c.tech >= 8 and c.cities >= 8 and c.pop > 2000
                    and not any((k == f"civ:{c.id}" or (k.startswith("person:") and self.people.get(int(k.split(":")[1])) and self.people[int(k.split(":")[1])].civ_id == c.id)) for k in self.tribunal.active)
                    and self.year >= self.tribunal.sealed_until):
                key = f"civ:{c.id}"
                attrs = {"health": c.stability, "ambition": c.expa,
                         "wisdom": c.tech / 15, "courage": c.strength / max(c.pop, 1) * 5,
                         "integrity": max(0.0, 1.0 - c.weariness / 1.5)}
                if self.tribunal.open_trial(key, c.name, self.year, attrs):
                    self.divine_candidates[c.id] = key
                    self.stats["trials"] += 1
                    self.log(f"A civilização {c.name} é chamada ao Tribunal dos 25 deuses.", 3)

        # Processa todas as provas ativas. A identidade do candidato fica no
        # próprio Tribunal, portanto uma sucessão não abandona julgamentos órfãos.
        for key, trial in list(self.tribunal.active.items()):
            if key.startswith("civ:"):
                cid = int(key.split(":", 1)[1])
                person_candidate = None
            else:
                pid = int(key.split(":", 1)[1])
                person_candidate = self.people.get(pid)
                cid = person_candidate.civ_id if person_candidate else -1
            if cid not in self.civs:
                self.tribunal.active.pop(key, None)
                self.divine_candidates.pop(cid, None)
                continue
            result = self.tribunal.advance(key, self.year)
            if result is None:
                continue
            self.log(result["message"], 3)
            c = self.civs[cid]
            if result["success"]:
                self._ascend(c, person_candidate)
            elif not result.get("survives", True):
                if person_candidate is not None:
                    person_candidate.alive = False
                    self._create_leader(c, person_candidate)
                else:
                    c.pop *= 0.35
                    c.stability *= 0.5
            self.divine_candidates.pop(cid, None)

    def _estimate_K(self, c):
        W = self.world
        m = W.owner == c.id
        pref = np.array(c.sp.pref, np.float32)
        eff = W.fert * W.soil * CAP_PER_FERT * pref[W.base]
        return float(eff[m].sum()) * c.sp.cap_mult + 1.0

    def _place_initial(self, n):
        W = self.world
        pool = []
        while len(pool) < n:
            batch = SPECIES_ORDER[:]
            self.rng.shuffle(batch)
            pool += batch
        placed = []
        min_d = 26
        for name in pool[:n]:
            sp = SPECIES[name]
            pref = np.array(sp.pref, np.float32)
            ok = pref[W.base] >= 0.9 * pref.max()
            ok &= W.base != AGUA
            ok[:6, :] = ok[-6:, :] = False
            ok[:, :6] = ok[:, -6:] = False
            ys, xs = np.nonzero(ok)
            if len(xs) == 0:
                ys, xs = np.nonzero(W.base == PLANICIE)
            tries, md = 0, min_d
            while True:
                tries += 1
                i = self.rng.randrange(len(xs))
                x, y = int(xs[i]), int(ys[i])
                if all((x - px) ** 2 + (y - py) ** 2 >= md * md for px, py in placed):
                    break
                if tries % 400 == 0:
                    md = max(8, md - 4)
            placed.append((x, y))
            c = self._new_civ(sp, x, y, 100, claim=True)
            c.pop = clamp(self.rng.uniform(120, 240), 25, 0.7 * self._estimate_K(c))

    # ==================================================================
    # passo principal
    # ==================================================================
    def step(self):
        self.tick += 1
        self.day += TICK_DAYS
        new_year = False
        if self.day > DAYS_PER_YEAR:
            self.day -= DAYS_PER_YEAR
            self.year += 1
            new_year = True

        self.world.tick_env(self.year)
        if self.civs:
            self._economy()
            self._expansion()
            self._diplomacy()
            self._wars()
            self._upkeep()
        self._events()
        if new_year:
            self._yearly()

    # ==================================================================
    # economia: capacidade, população, recursos, tecnologia
    # ==================================================================
    def _economy(self):
        W = self.world
        n = self.next_id + 2
        oi = W.owner.astype(np.int32) + 1
        flat = oi.ravel()
        tiles = np.bincount(flat, minlength=n)
        city = W.biome == CIDADE
        owned = oi > 0

        pref = np.zeros((n, 5), np.float32)
        capm = np.zeros(n, np.float32)
        popA = np.zeros(n, np.float32)
        for c in self.civs.values():
            i = c.id + 1
            pref[i] = c.sp.pref
            capm[i] = c.sp.cap_mult * (1 + 0.10 * c.tech) \
                * (1 + 0.05 * min(len(c.trade), 4))
            popA[i] = c.pop

        eff = W.fert * W.soil * CAP_PER_FERT * pref[oi, W.base]
        eff = np.where(city, CITY_CAP, eff) * capm[oi]
        eff *= owned
        K = np.bincount(flat, weights=eff.ravel(), minlength=n)
        use = popA / np.maximum(K, 1.0)
        dens = popA / np.maximum(tiles, 1)

        # degradação do solo por sobreuso
        u = np.clip(use[oi], 0, 1.6)
        W.soil -= (0.005 * u * u * owned * ~city).astype(np.float32)
        np.clip(W.soil, 0.03, 1.0, out=W.soil)

        # colheita de madeira e minério
        hw = np.minimum(W.wood, 0.01 * dens[oi]) * owned * ~city
        W.wood -= hw
        wood_inc = np.bincount(flat, weights=hw.ravel(), minlength=n)
        ho = np.minimum(W.ore, 0.004 * dens[oi]) * owned
        W.ore -= ho
        ore_inc = np.bincount(flat, weights=ho.ravel(), minlength=n)

        forest_cnt = np.bincount(flat, weights=((W.biome == FLORESTA) & owned).ravel(),
                                 minlength=n)
        city_cnt = np.bincount(flat, weights=(city & owned).ravel(), minlength=n)

        for c in list(self.civs.values()):
            i = c.id + 1
            sp = c.sp
            c.tiles = int(tiles[i])
            c.cities = int(city_cnt[i])
            c.K = max(float(K[i]), 1.0)
            c.ratio = c.pop / c.K

            # --- população ---
            if sp.name == "Deus":
                pass
            elif c.ratio <= 1.0:
                boost = 1.3 if (sp.name == "Anjo" and not c.wars) else 1.0
                # Espécies de baixa reprodução recebem amortecedor quando ameaçadas.
                rarity = 1.0 + (0.50 if sp.name in ("Vampiro", "Dragão") else 0.0)
                rate = sp.growth * GROWTH_SCALE / TICKS_PER_YEAR * boost * rarity
                c.pop += max(0.02, c.pop * rate * (1.0 - c.ratio))
            else:
                c.pop -= (c.pop - c.K) * 0.06
                if c.ratio > 1.3 and self.year - c.last_famine > 6:
                    c.last_famine = self.year
                    self.log("Fome assola %s: a terra não sustenta tanta gente." % c.name, 2)

            # --- recursos ---
            c.wood = min(c.wood + float(wood_inc[i]), 3000.0)
            c.ore = min(c.ore + float(ore_inc[i]) * (3.0 if sp.name == "Dragão" else 1.0),
                        3000.0)

            # --- tecnologia ---
            c.tech = min(15.0, c.tech
                         + 0.00007 * sp.tech * math.sqrt(max(c.pop, 1) / 100.0)
                         * (1 + 0.4 * len(c.trade)))
            lvl = int(c.tech)
            if lvl > c.tech_level:
                c.tech_level = lvl
                if lvl >= 1:
                    self.log("%s alcança o nível técnico %d." % (c.name, lvl), 1)

            # --- força militar ---
            mil = 0.08 + (0.12 if c.wars else 0.0)
            s = c.pop * mil * (1 + 0.25 * c.tech) * sp.combat \
                * (1 + min(c.ore, 500.0) / 1000.0)
            if sp.name == "Lobisomem" and c.tiles:
                s *= 1 + 0.5 * float(forest_cnt[i]) / c.tiles
            c.strength = s

            # --- bônus raciais no território ---
            if sp.name == "Fada" and c.tiles:
                m = W.owner == c.id
                W.wood[m] = np.minimum(W.wood[m] + 0.006 * W.wood_cap[m], W.wood_cap[m])
                W.soil[m] = np.minimum(W.soil[m] + 0.006, 1.0)

            # --- fundação de cidades ---
            if (c.cities < int(c.pop / 120) + 1 and c.wood >= CITY_COST
                    and c.ratio > 0.5 and self.rng.random() < 0.25):
                self._found_city(c)

    def _found_city(self, c):
        W = self.world
        ok = (W.owner == c.id) & (W.base != AGUA) & (W.base != MONTANHA) \
            & (W.biome != CIDADE) & (W.biome != RUINA)
        idx = np.flatnonzero(ok.ravel())
        if len(idx) == 0:
            return
        ys, xs = np.divmod(idx, W.w)
        d = np.hypot(xs - c.capital[0], ys - c.capital[1])
        p = np.exp(-d / 6.0)
        p /= p.sum()
        k = int(self.nprng.choice(len(idx), p=p))
        W.biome[ys[k], xs[k]] = CIDADE
        c.wood -= CITY_COST

    # ==================================================================
    # expansão territorial
    # ==================================================================
    def _expansion(self):
        W = self.world
        for c in list(self.civs.values()):
            if c.tiles == 0:
                continue
            if c.sp.name == "Deus" and c.tiles >= 12:
                continue
            pressure = clamp(c.ratio, 0.0, 1.5)
            density = clamp(c.pop / (c.tiles * 10.0), 0.0, 1.0)
            want = c.tiles * 0.0035 * c.expa * (0.04 + pressure ** 2) * density
            n = int(want)
            if self.rng.random() < want - n:
                n += 1
            n = min(n, 8)
            if n <= 0:
                continue
            prefv = np.array(c.sp.pref, np.float32)
            cand = dilate4(W.owner == c.id) & (W.owner < 0) & (prefv[W.base] > 0)
            idx = np.flatnonzero(cand.ravel())
            if len(idx) == 0:
                continue
            mine = (W.owner == c.id).astype(np.float32)
            nbr = np.zeros_like(mine)
            nbr[1:, :] += mine[:-1, :]
            nbr[:-1, :] += mine[1:, :]
            nbr[:, 1:] += mine[:, :-1]
            nbr[:, :-1] += mine[:, 1:]
            score = (W.fert.ravel()[idx] * W.soil.ravel()[idx] + 0.1) \
                * prefv[W.base.ravel()[idx]]
            # Continuidade territorial: prioriza células com vários vizinhos e
            # reduz expansão em pontas estreitas; ruído leve evita formas geométricas.
            cohesion = np.clip(nbr.ravel()[idx] / 4.0, 0, 1)
            score = score * 0.72 + 1.05 * cohesion \
                + self.nprng.random(len(idx)) * 0.32
            if n < len(idx):
                sel = idx[np.argpartition(-score, n - 1)[:n]]
            else:
                sel = idx
            W.owner.flat[sel] = c.id

    # ==================================================================
    # diplomacia (IA por utilidade)
    # ==================================================================
    def _compute_contacts(self):
        o = self.world.owner
        out = {}
        for a, b in ((o[:-1, :], o[1:, :]), (o[:, :-1], o[:, 1:])):
            m = (a >= 0) & (b >= 0) & (a != b)
            if not m.any():
                continue
            aa = a[m].astype(np.int64)
            bb = b[m].astype(np.int64)
            key = np.minimum(aa, bb) * 100000 + np.maximum(aa, bb)
            u, cnt = np.unique(key, return_counts=True)
            for k, cn in zip(u.tolist(), cnt.tolist()):
                x, y = divmod(k, 100000)
                out.setdefault(x, {})[y] = out.get(x, {}).get(y, 0) + cn
                out.setdefault(y, {})[x] = out.get(y, {}).get(x, 0) + cn
        return out

    def _diplomacy(self):
        self.neighbors = self._compute_contacts()
        # relações por fronteira
        for a, nb in self.neighbors.items():
            for b, L in nb.items():
                if a >= b:
                    continue
                ca, cb = self.civs.get(a), self.civs.get(b)
                if ca is None or cb is None:
                    continue
                aff = affinity(ca.sp.name, cb.sp.name)
                if b not in ca.rel:
                    ca.rel[b] = cb.rel[a] = aff * 30.0
                d = aff * 0.12 - 0.03 * math.sqrt(L) * (0.4 if b in ca.allies else 1.0)
                if b in ca.trade:
                    d += 0.12
                if b in ca.allies:
                    d += 0.15
                if b in ca.wars:
                    d -= 0.5
                r = clamp(ca.rel[b] + d, -100.0, 100.0)
                ca.rel[b] = cb.rel[a] = r
        for c in self.civs.values():
            for k in c.rel:
                c.rel[k] *= 0.996

        # rompimentos
        for c in list(self.civs.values()):
            for oid in list(c.allies):
                o = self.civs.get(oid)
                if o is None:
                    c.allies.discard(oid)
                elif c.rel.get(oid, 0) < -10 and c.id < oid:
                    c.allies.discard(oid)
                    o.allies.discard(c.id)
                    self.log("A aliança entre %s e %s se desfaz." % (c.name, o.name), 1)
            for oid in list(c.trade):
                o = self.civs.get(oid)
                if o is None or c.rel.get(oid, 0) < -5:
                    c.trade.discard(oid)
                    if o:
                        o.trade.discard(c.id)

        # decisões escalonadas
        for c in list(self.civs.values()):
            if c.id in self.civs and (self.tick + c.id) % DECISION_PERIOD == 0:
                self._decide(c)

    def _share(self, a, b):
        return a.strength / (a.strength + b.strength + 1e-9)

    def _peace_u(self, c, o):
        p = self._share(c, o)
        return (0.2 + 1.3 * c.weariness + 0.7 * (1 - p) + 0.4 * c.dipl
                - 0.6 * c.aggr + 0.004 * c.rel.get(o.id, 0.0))

    def _decide(self, c):
        nb = self.neighbors.get(c.id)
        if not nb:
            return
        g = self.rng.gauss
        options = []
        for oid in nb:
            o = self.civs.get(oid)
            if o is None:
                continue
            rel = c.rel.get(oid, 0.0)
            if oid in c.wars:
                options.append((self._peace_u(c, o) + g(0, 0.12) - 0.8, "peace", o))
                continue
            if c.sp.name != "Deus" and oid not in c.allies \
                    and self.year - o.born >= 20:
                r = c.strength / max(o.strength, 1e-6)
                pressure = clamp(c.ratio - 0.75, 0.0, 1.0) * 2
                u = (0.8 * c.aggr + clamp(0.4 * (r - 1), -0.6, 0.6) + 0.8 * pressure
                     + 0.9 * max(0.0, -rel) / 100 - 0.6 * max(0.0, rel) / 100
                     - 1.4 * c.weariness - 0.7 * len(c.wars) - 0.5 * c.dipl
                     + g(0, 0.15))
                if o.sp.name == "Deus":
                    u -= 3
                options.append((u - 1.15, "war", o))
            if (oid not in c.allies and len(c.allies) < 3 and len(o.allies) < 3
                    and rel > 5):
                u = (0.9 * c.dipl + 0.8 * max(0.0, rel) / 100
                     + 0.6 * (1 if c.wars & o.wars else 0)
                     + 0.3 * (1 if o.strength > 0.8 * c.strength else 0)
                     - 0.5 * c.aggr + g(0, 0.12))
                options.append((u - 0.9, "ally", o))
            if oid not in c.trade and len(c.trade) < 4 and rel > -5:
                need = 0.4 if (c.wood < 25 or c.ore < 5) else 0.0
                u = (0.15 + 0.5 * c.dipl + need + 0.5 * max(0.0, rel + 10) / 100
                     + g(0, 0.12))
                options.append((u - 0.6, "trade", o))
        if not options:
            return
        margin, kind, o = max(options, key=lambda t: t[0])
        if margin <= 0:
            return
        rel = c.rel.get(o.id, 0.0)
        if kind == "war":
            self.declare_war(c, o)
        elif kind == "peace":
            if self._peace_u(o, c) > 0.4 or self.rng.random() < 0.3:
                self.make_peace(c, o)
        elif kind == "ally":
            if o.dipl * 0.8 + rel / 100 * 0.8 + 0.2 > 0.7:
                c.allies.add(o.id)
                o.allies.add(c.id)
                self.log("%s e %s firmam uma aliança." % (c.name, o.name), 2)
        elif kind == "trade":
            if rel > 0 and self.rng.random() < 0.5 + o.dipl * 0.4:
                c.trade.add(o.id)
                o.trade.add(c.id)
                self.log("%s e %s abrem rotas de comércio." % (c.name, o.name), 1)

    def declare_war(self, a, b, joined=False):
        key = (min(a.id, b.id), max(a.id, b.id))
        if key in self.wars:
            return
        self.wars[key] = {"start": self.year, "agg": a.id, "quiet": 0}
        a.wars.add(b.id)
        b.wars.add(a.id)
        a.allies.discard(b.id)
        b.allies.discard(a.id)
        a.trade.discard(b.id)
        b.trade.discard(a.id)
        a.rel[b.id] = b.rel[a.id] = clamp(a.rel.get(b.id, 0.0) - 25, -100, 100)
        self.stats["wars"] += 1
        if not joined:
            self.log("%s declara guerra a %s!" % (a.name, b.name), 2)
            for x_id in list(b.allies):
                x = self.civs.get(x_id)
                if x and x.id != a.id and self.neighbors.get(x.id, {}).get(a.id) \
                        and self.rng.random() < 0.6:
                    self.declare_war(x, a, joined=True)
                    self.log("%s entra na guerra ao lado de %s." % (x.name, b.name), 1)
            for x_id in list(a.allies):
                x = self.civs.get(x_id)
                if x and x.id != b.id and self.neighbors.get(x.id, {}).get(b.id) \
                        and self.rng.random() < 0.6:
                    self.declare_war(x, b, joined=True)
                    self.log("%s entra na guerra ao lado de %s." % (x.name, a.name), 1)

    def make_peace(self, a, b, why=None):
        key = (min(a.id, b.id), max(a.id, b.id))
        if key not in self.wars:
            return
        del self.wars[key]
        a.wars.discard(b.id)
        b.wars.discard(a.id)
        a.rel[b.id] = b.rel[a.id] = clamp(a.rel.get(b.id, 0.0) + 15, -100, 100)
        self.log("Paz entre %s e %s." % (a.name, b.name), 2)

    # ==================================================================
    # guerra: baixas, fronteiras, capitais
    # ==================================================================
    def _wars(self):
        for key in list(self.wars.keys()):
            if key in self.wars:
                self._fight(key, self.wars[key])

    def _end_war(self, key):
        self.wars.pop(key, None)
        for cid in key:
            c = self.civs.get(cid)
            if c:
                c.wars.discard(key[0] if cid == key[1] else key[1])

    def _fight(self, key, w):
        a, b = self.civs.get(key[0]), self.civs.get(key[1])
        if a is None or b is None:
            self._end_war(key)
            return
        L = self.neighbors.get(a.id, {}).get(b.id, 0)
        if L == 0:
            w["quiet"] += 1
            if w["quiet"] > 12:
                self.make_peace(a, b)
            return
        w["quiet"] = 0
        sa, sb = max(a.strength, 1e-6), max(b.strength, 1e-6)
        p = sa / (sa + sb)

        la, lb = a.pop * 0.0025 * (1 - p) * 2, b.pop * 0.0025 * p * 2
        if a.sp.name == "Dragão":
            la *= 0.62
        if b.sp.name == "Dragão":
            lb *= 0.62
        a.pop -= la
        b.pop -= lb
        if a.sp.name == "Vampiro":
            a.pop += 0.25 * lb
        if b.sp.name == "Vampiro":
            b.pop += 0.25 * la
        a.ore *= 0.99
        b.ore *= 0.99

        W = self.world
        ma, mb = W.owner == a.id, W.owner == b.id
        border_b = list(np.flatnonzero((mb & dilate4(ma)).ravel()))
        border_a = list(np.flatnonzero((ma & dilate4(mb)).ravel()))
        n = max(1, int(round(0.07 * (len(border_a) + len(border_b)) / 2)))
        for _ in range(n):
            if self.rng.random() < p and border_b:
                self._transfer(border_b.pop(self.rng.randrange(len(border_b))), a, b)
            elif border_a:
                self._transfer(border_a.pop(self.rng.randrange(len(border_a))), b, a)

        ca = int(np.count_nonzero(W.owner == a.id))
        cb = int(np.count_nonzero(W.owner == b.id))
        if cb <= 2 or b.pop < 4:
            self._eliminate(b, by=a, why="conquistada por " + a.name)
        elif ca <= 2 or a.pop < 4:
            self._eliminate(a, by=b, why="conquistada por " + b.name)

    def _transfer(self, flat, new, old):
        W = self.world
        y, x = divmod(int(flat), W.w)
        W.owner[y, x] = new.id
        if W.biome[y, x] == CIDADE:
            if self.rng.random() < (0.5 if new.sp.name == "Demônio" else 0.15):
                W.biome[y, x] = RUINA
                W.ruin_until[y, x] = self.year + self.rng.randint(30, 90)
        if (x, y) == old.capital:
            self._relocate_capital(old, new)

    def _relocate_capital(self, old, by=None):
        W = self.world
        m = (W.owner == old.id) & (W.biome == CIDADE)
        if not m.any():
            m = (W.owner == old.id) & (W.base != AGUA)
        idx = np.flatnonzero(m.ravel())
        if len(idx) == 0:
            return
        ys, xs = np.divmod(idx, W.w)
        k = int(np.argmin(np.hypot(xs - old.capital[0], ys - old.capital[1])))
        old.capital = (int(xs[k]), int(ys[k]))
        W.biome[ys[k], xs[k]] = CIDADE
        old.pop *= 0.92
        if by is not None:
            self.log("%s toma a capital de %s." % (by.name, old.name), 2)

    def _eliminate(self, victim, by=None, why="extinta"):
        W = self.world
        m = W.owner == victim.id
        idx = np.flatnonzero(m.ravel())
        if by is not None and by.id in self.civs and len(idx):
            keep = self.nprng.random(len(idx)) < 0.7
            W.owner.flat[idx[keep]] = by.id
            W.owner.flat[idx[~keep]] = -1
            by.pop += victim.pop * 0.3
            by.tech = min(15.0, by.tech + victim.tech * 0.15)
        else:
            W.owner[m] = -1
        W.make_ruins(m, self.year, self.nprng)
        self.stats["extinct"] += 1
        self.log("%s (%s) é %s." % (victim.name, victim.sp.name, why), 3)
        for key in [k for k in self.wars if victim.id in k]:
            self.wars.pop(key)
        del self.civs[victim.id]
        for c in self.civs.values():
            c.rel.pop(victim.id, None)
            c.allies.discard(victim.id)
            c.trade.discard(victim.id)
            c.wars.discard(victim.id)

    # ==================================================================
    # manutenção: cansaço, estabilidade, revoltas, extinção
    # ==================================================================
    def _upkeep(self):
        for c in list(self.civs.values()):
            if c.id not in self.civs:
                continue
            if c.wars:
                c.weariness = min(1.5, c.weariness + 0.012)
            else:
                c.weariness = max(0.0, c.weariness - 0.01)
            c.stability = clamp(1 - 0.8 * max(0.0, c.ratio - 1)
                                - 0.6 * c.weariness
                                - max(0, c.tiles - 250) / 400.0, 0.0, 1.0)
            # Populações raras têm resiliência maior, não imunidade à extinção.
            floor = 1.5 if c.sp.name in ("Vampiro", "Dragão") else 3.0
            if c.pop < floor or c.tiles == 0:
                self._eliminate(c, why="extinta")
                continue
            if (c.stability < 0.35 and c.tiles >= 60 and self.year - c.last_revolt > 12
                    and len(self.civs) < int(MAX_CIVS * 1.5)
                    and self.rng.random() < 0.02):
                self._revolt(c)

    def _revolt(self, c):
        W = self.world
        m = W.owner == c.id
        idx = np.flatnonzero(m.ravel())
        ys, xs = np.divmod(idx, W.w)
        d = (xs - c.capital[0]) ** 2 + (ys - c.capital[1]) ** 2
        far = int(np.argmax(d + self.nprng.random(len(d)) * 50))
        sx, sy = int(xs[far]), int(ys[far])
        r = math.sqrt(0.4 * c.tiles / math.pi)
        take = W.disc_mask(sx, sy, r) & m
        take[c.capital[1], c.capital[0]] = False
        n = int(take.sum())
        if n < 8:
            return
        sp = c.sp if (self.rng.random() < 0.85 or c.sp.name == "Deus") \
            else SPECIES[self.rng.choice(SPECIES_ORDER)]
        frac = n / max(c.tiles, 1)
        new_pop = max(30.0, c.pop * frac * 0.9)
        c.pop = max(10.0, c.pop - new_pop)
        nc = self._new_civ(sp, sx, sy, new_pop, claim=False)
        W.owner[take] = nc.id
        W.owner[sy, sx] = nc.id
        nc.tech = c.tech * 0.8
        nc.wood = c.wood * 0.3
        c.wood *= 0.7
        nc.rel[c.id] = c.rel[nc.id] = -35.0
        c.weariness *= 0.5
        c.last_revolt = self.year
        self.stats["revolts"] += 1
        self.log("Revolta: %s se separa de %s e funda um novo povo." % (nc.name, c.name), 3)

    # ==================================================================
    # eventos naturais
    # ==================================================================
    def _events(self):
        if self.rng.random() < 0.010:
            self._disaster()

    def _disaster(self):
        W = self.world
        kind = self.rng.choice(["Seca", "Enchente", "Terremoto", "Erupção", "Peste"])
        if kind == "Peste":
            if not self.civs:
                return
            civs = list(self.civs.values())
            c = self.rng.choices(civs, weights=[max(x.pop, 1) for x in civs])[0]
            c.pop *= 1 - self.rng.uniform(0.12, 0.30)
            self.last_event = "Peste em %s" % c.name
            self.log("Uma peste devasta %s." % c.name, 2)
            for oid in list(self.neighbors.get(c.id, {})):
                o = self.civs.get(oid)
                if o and self.rng.random() < 0.4:
                    o.pop *= 1 - self.rng.uniform(0.05, 0.15)
                    self.log("A peste se espalha para %s." % o.name, 1)
            return

        ys, xs = np.nonzero(W.land)
        i = self.rng.randrange(len(xs))
        cx, cy = int(xs[i]), int(ys[i])
        r = self.rng.randint(4, 9)
        mask = W.disc_mask(cx, cy, r)
        land = W.land
        severity = 0.0

        if kind == "Seca":
            severity = 0.25
            W.soil[mask] *= 0.4
            W.wood[mask] *= 0.6
            pm = mask & (W.base == PLANICIE) & (self.nprng.random(mask.shape) < 0.15)
            W.base[pm] = DESERTO
            W.biome[pm & (W.biome == PLANICIE)] = DESERTO
            W.fert[pm] *= 0.15
            shallow = mask & ~land & (W.elev > W.sea_level - 0.04)
            W.base[shallow] = PLANICIE
            W.biome[shallow] = PLANICIE
            W.fert[shallow] = 0.6
            W.soil[shallow] = 0.6
            self.last_event = "Seca"
            self.log("Uma grande seca atinge a região de (%d,%d)." % (cx, cy), 2)
        elif kind == "Enchente":
            severity = 0.2
            low = mask & land & (W.elev < W.sea_level + 0.05)
            W.base[low] = AGUA
            W.biome[low] = AGUA
            W.owner[low] = -1
            W.wood[low] = W.wood_cap[low] = 0
            W.ore[low] = W.ore_cap[low] = 0
            W.fert[low] = 0
            W.soil[mask & land] = np.minimum(W.soil[mask & land] + 0.2, 1.0)
            self.last_event = "Enchente"
            self.log("Enchente engole terras baixas perto de (%d,%d)." % (cx, cy), 2)
        elif kind == "Terremoto":
            severity = 0.15
            m = mask & (self.nprng.random(mask.shape) < 0.7)
            W.make_ruins(m, self.year, self.nprng)
            self.last_event = "Terremoto"
            self.log("Um terremoto sacode (%d,%d) e derruba cidades." % (cx, cy), 2)
        else:  # Erupção
            severity = 0.45
            core = W.disc_mask(cx, cy, r // 2 + 1) & land
            W.base[core] = MONTANHA
            W.biome[core] = MONTANHA
            W.ore_cap[core] = W.ore[core] = 120
            W.wood_cap[core] = W.wood[core] = 0
            W.fert[core] = 0.25
            W.soil[core] = 0.1
            ring = mask & ~core & land
            W.soil[ring] = np.minimum(W.soil[ring] + 0.3, 1.0)
            self.last_event = "Erupção"
            self.log("Um vulcão entra em erupção perto de (%d,%d)." % (cx, cy), 3)

        owners, counts = np.unique(W.owner[mask & land], return_counts=True)
        for oid, cnt in zip(owners.tolist(), counts.tolist()):
            c = self.civs.get(oid)
            if c is None or c.tiles == 0:
                continue
            frac = cnt / c.tiles
            c.pop *= 1 - min(0.7, severity * (0.3 + 2 * frac))

    # ==================================================================
    # eventos anuais: milagres, ascensão, surgimento de povos
    # ==================================================================
    def _yearly(self):
        self.history.append((self.year - 1, self.total_pop()))
        if len(self.history) > 600:
            del self.history[:100]

        # Deuses: milagres
        for d in [c for c in self.civs.values() if c.sp.name == "Deus"]:
            if self.rng.random() > 0.35:
                continue
            p = self.civs.get(d.patron)
            if p is None:
                continue
            foes = [self.civs[x] for x in p.wars if x in self.civs]
            if foes and self.rng.random() < 0.6:
                t = max(foes, key=lambda f: f.pop)
                t.pop *= 0.8
                self.log("%s pune %s em nome de %s." % (d.name, t.name, p.name), 2)
            else:
                p.pop *= 1.08
                p.tech = min(15.0, p.tech + 0.15)
                self.log("%s abençoa %s." % (d.name, p.name), 1)

        # Personagens históricos e julgamentos do Tribunal dos 25.
        self._yearly_characters()

        # Novos povos em terras livres
        if len(self.civs) < MAX_CIVS and self.rng.random() < 0.04:
            self._spawn_tribe()

    def _ascend(self, c, ascendant=None):
        W = self.world
        cx, cy = c.capital
        m = W.disc_mask(cx, cy, 2.2) & (W.owner == c.id)
        ys, xs = np.nonzero(m)
        ok = [(int(x), int(y)) for x, y in zip(xs, ys) if (int(x), int(y)) != (cx, cy)]
        if not ok:
            return
        x, y = min(ok, key=lambda t: (t[0] - cx) ** 2 + (t[1] - cy) ** 2)
        d = self._new_civ(SPECIES["Deus"], x, y, 30, claim=False)
        if ascendant is not None:
            d.name = "Ascensão de " + ascendant.name
        m[cy, cx] = False
        W.owner[m] = d.id
        W.owner[y, x] = d.id
        d.patron = c.id
        d.rel[c.id] = c.rel[d.id] = 90.0
        d.allies.add(c.id)
        c.allies.add(d.id)
        d.tech = c.tech
        self.stats["ascensions"] += 1
        source = ascendant.name if ascendant is not None else c.name
        self.log("%s recebe autorização dos 25 deuses: nasce %s." % (source, d.name), 3)

    def _spawn_tribe(self):
        W = self.world
        free = (W.owner < 0) & W.land & (W.base != MONTANHA) & (W.fert > 0.3)
        ys, xs = np.nonzero(free)
        if len(xs) < 200:
            return
        for _ in range(60):
            i = self.rng.randrange(len(xs))
            x, y = int(xs[i]), int(ys[i])
            disc = W.disc_mask(x, y, 3.2) & W.land
            if int((disc & (W.owner < 0)).sum()) < 0.9 * int(disc.sum()):
                continue
            # O mundo favorece discretamente espécies raras para evitar extinções
            # irreversíveis, sem garantir sua sobrevivência.
            counts = {name: sum(1 for civ in self.civs.values() if civ.sp.name == name)
                      for name in SPECIES_ORDER}
            weights = [SPECIES[name].start_weight * (1.0 + 2.6 / (1 + counts[name]))
                       for name in SPECIES_ORDER]
            sp = SPECIES[self.rng.choices(SPECIES_ORDER, weights=weights)[0]]
            c = self._new_civ(sp, x, y, 90)
            c.tech = 0.3
            self.log("Um novo povo surge: %s (%s)." % (c.name, sp.name), 2)
            return

    # ==================================================================
    # persistência
    # ==================================================================
    def save(self, path):
        with open(path, "wb") as f:
            pickle.dump(self, f, protocol=pickle.HIGHEST_PROTOCOL)

    @staticmethod
    def load(path):
        with open(path, "rb") as f:
            return pickle.load(f)
