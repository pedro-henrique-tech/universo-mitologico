"""Converte o estado do mundo em uma imagem RGB (numpy). Sem pygame."""
import numpy as np
from config import AGUA

BIOME_RGB = np.array([
    (52, 102, 170),    # água
    (116, 176, 92),    # planície
    (44, 120, 52),     # floresta
    (214, 190, 120),   # deserto
    (122, 112, 108),   # montanha
    (200, 200, 212),   # cidade
    (104, 92, 80),     # ruína
], np.float32)


def build_color_map(U, territory=True):
    """Retorna array uint8 (h, w, 3) com terreno sombreado + territórios."""
    W = U.world
    rgb = BIOME_RGB[W.biome]
    sea = W.sea_level
    water = W.base == AGUA
    shade = np.where(
        water,
        0.62 + 0.55 * np.clip(W.elev / sea, 0, 1),
        0.86 + 0.28 * np.clip((W.elev - sea) / (1 - sea), 0, 1))
    rgb = rgb * shade[..., None]

    if territory and U.civs:
        o = W.owner
        cols = np.zeros((U.next_id + 2, 3), np.float32)
        for c in U.civs.values():
            cols[c.id + 1] = c.color
        col = cols[o.astype(np.int32) + 1]
        owned = (o >= 0)[..., None]
        rgb = np.where(owned, rgb * 0.58 + col * 0.42, rgb)

        land = ~water
        diff = np.zeros(o.shape, bool)
        d1 = (o[:, 1:] != o[:, :-1]) & land[:, 1:] & land[:, :-1]
        diff[:, 1:] |= d1
        diff[:, :-1] |= d1
        d2 = (o[1:, :] != o[:-1, :]) & land[1:, :] & land[:-1, :]
        diff[1:, :] |= d2
        diff[:-1, :] |= d2
        edge = (diff & (o >= 0))[..., None]
        rgb = np.where(edge, col * 0.95, rgb)

    return np.clip(rgb, 0, 255).astype(np.uint8)
