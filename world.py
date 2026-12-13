"""Terreno e recursos do mundo (numpy). Nenhuma dependência de pygame."""
import numpy as np
from config import (WORLD_W, WORLD_H, AGUA, PLANICIE, FLORESTA, DESERTO,
                    MONTANHA, CIDADE, RUINA)

# fertilidade base por bioma natural: [Água, Planície, Floresta, Deserto, Montanha, Cidade, Ruína]
FERT_TABLE = np.array([0.0, 1.0, 0.75, 0.15, 0.25, 0.9, 0.1], np.float32)


def _upsample(grid, w, h):
    gh, gw = grid.shape
    xs = np.linspace(0, gw - 1.001, w)
    ys = np.linspace(0, gh - 1.001, h)
    x0 = xs.astype(int)
    y0 = ys.astype(int)
    fx = xs - x0
    fy = ys - y0
    fx = fx * fx * (3 - 2 * fx)
    fy = fy * fy * (3 - 2 * fy)
    g00 = grid[np.ix_(y0, x0)]
    g01 = grid[np.ix_(y0, x0 + 1)]
    g10 = grid[np.ix_(y0 + 1, x0)]
    g11 = grid[np.ix_(y0 + 1, x0 + 1)]
    top = g00 * (1 - fx)[None, :] + g01 * fx[None, :]
    bot = g10 * (1 - fx)[None, :] + g11 * fx[None, :]
    return top * (1 - fy)[:, None] + bot * fy[:, None]


def fbm(rng, w, h, base=4, octaves=5, persistence=0.5):
    """Ruído fractal suave normalizado em 0..1 (terreno coerente)."""
    total = np.zeros((h, w))
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        gw = base * (2 ** o) + 2
        gh = max(2, int(round(gw * h / w))) + 2
        total += amp * _upsample(rng.random((gh, gw)), w, h)
        norm += amp
        amp *= persistence
    total /= norm
    lo, hi = total.min(), total.max()
    return (total - lo) / (hi - lo)


def dilate4(m):
    d = m.copy()
    d[1:, :] |= m[:-1, :]
    d[:-1, :] |= m[1:, :]
    d[:, 1:] |= m[:, :-1]
    d[:, :-1] |= m[:, 1:]
    return d


class World:
    def __init__(self, seed, w=WORLD_W, h=WORLD_H):
        self.w, self.h = w, h
        self.rng = np.random.default_rng(seed)
        self._generate()

    # ------------------------------------------------------------------
    def _generate(self):
        w, h, rng = self.w, self.h, self.rng
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        elev = 0.62 * fbm(rng, w, h, base=3, octaves=5) \
            + 0.38 * (1 - np.clip(d, 0, 1.15) ** 1.6)
        elev = (elev - elev.min()) / (elev.max() - elev.min())
        moist = fbm(rng, w, h, base=4, octaves=4)

        self.sea_level = float(np.quantile(elev, 0.36))
        land = elev >= self.sea_level
        mount_t = np.quantile(elev[land], 0.88)
        mountain = land & (elev >= mount_t)
        rest = land & ~mountain
        desert_t = np.quantile(moist[rest], 0.15)
        forest_t = np.quantile(moist[rest], 0.52)

        base = np.full((h, w), AGUA, np.int8)
        base[land] = PLANICIE
        base[rest & (moist >= forest_t)] = FLORESTA
        base[rest & (moist <= desert_t)] = DESERTO
        base[mountain] = MONTANHA

        self.elev = elev.astype(np.float32)
        self.base = base
        self.biome = base.copy()

        coast = dilate4(base == AGUA) & (base != AGUA)
        fert = FERT_TABLE[base].copy()
        fert[coast & (base != MONTANHA)] += 0.25
        fert *= (0.85 + 0.3 * rng.random((h, w))).astype(np.float32)
        fert[base == AGUA] = 0
        self.fert = fert.astype(np.float32)
        self.soil = np.ones((h, w), np.float32)

        self.wood_cap = np.where(base == FLORESTA, 100.0, 0.0).astype(np.float32)
        self.wood = self.wood_cap.copy()
        self.ore_cap = np.where(base == MONTANHA, 100.0, 0.0).astype(np.float32)
        self.ore = self.ore_cap.copy()

        self.owner = np.full((h, w), -1, np.int16)
        self.ruin_until = np.zeros((h, w), np.int32)

    # ------------------------------------------------------------------
    @property
    def land(self):
        return self.base != AGUA

    def disc_mask(self, cx, cy, r):
        m = np.zeros((self.h, self.w), bool)
        y0, y1 = max(0, int(cy - r) - 1), min(self.h, int(cy + r) + 2)
        x0, x1 = max(0, int(cx - r) - 1), min(self.w, int(cx + r) + 2)
        yy, xx = np.ogrid[y0:y1, x0:x1]
        m[y0:y1, x0:x1] = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
        return m

    def make_ruins(self, mask, year, rng):
        """Cidades na máscara viram ruínas temporárias."""
        m = mask & (self.biome == CIDADE)
        n = int(m.sum())
        if n:
            self.biome[m] = RUINA
            self.ruin_until[m] = year + rng.integers(30, 90, size=n)
        return n

    # ------------------------------------------------------------------
    def tick_env(self, year):
        """Regeneração natural: solo, madeira, florestas e ruínas."""
        land = self.land
        self.soil += 0.012 * (1.0 - self.soil) * land
        np.clip(self.soil, 0.03, 1.0, out=self.soil)

        notcity = self.biome != CIDADE
        self.wood += 0.004 * self.wood_cap * notcity
        np.minimum(self.wood, self.wood_cap, out=self.wood)

        rm = (self.biome == RUINA) & (year >= self.ruin_until)
        if rm.any():
            self.biome[rm] = self.base[rm]

        fm = (self.biome == FLORESTA) & (self.wood < 0.2 * self.wood_cap)
        self.biome[fm] = PLANICIE
        pm = (self.biome == PLANICIE) & (self.wood_cap > 0) \
            & (self.wood > 0.6 * self.wood_cap)
        self.biome[pm] = FLORESTA
