"""Universo Mitológico — Mundo Vivo (v2). Interface em pygame.

Execute:  python main.py [--seed N]

Controles
  WASD / setas ... mover câmera        Roda do mouse ... zoom
  Arrastar ....... mover câmera        Clique ........... selecionar povo
  ESPAÇO ......... pausar              [ ] ou - + ...... velocidade
  TAB ............ territórios on/off  L ............... nomes on/off
  F5 / F9 ........ salvar / carregar   N ............... novo mundo
  H .............. ajuda
"""
import argparse
import math
import os
import random
import sys
import time

import numpy as np
import pygame

from config import *
from universe import Universe
from viewmodel import build_color_map

SAVE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saves")
ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SPEEDS = [0.25, 0.5, 1, 2, 4, 8, 16, 32]

VIEW_W = SCREEN_W - SIDEBAR_W
VIEW_H = SCREEN_H

C_PANEL = (24, 24, 34)
C_TEXT = (230, 230, 235)
C_DIM = (150, 150, 165)
C_ACCENT = (255, 215, 120)
IMP_COLORS = {1: (190, 190, 200), 2: (255, 220, 150), 3: (255, 140, 120)}


def fmt(n):
    n = float(n)
    if n >= 1e6:
        return "%.1fM" % (n / 1e6)
    if n >= 1e3:
        return "%.1fk" % (n / 1e3)
    return "%d" % n


# ======================================================================
class Camera:
    def __init__(self, vw, vh, ww, wh):
        self.vw, self.vh, self.ww, self.wh = vw, vh, ww, wh
        self.zoom_min = max(vw / ww, vh / wh) / BASE_TILE
        self.zoom_max = 4.0
        self.zoom = max(1.0, self.zoom_min)
        self.x = 0.0
        self.y = 0.0
        self.clamp()

    @property
    def tp(self):
        return BASE_TILE * self.zoom

    def clamp(self):
        tp = self.tp
        self.x = max(0.0, min(self.x, self.ww - self.vw / tp))
        self.y = max(0.0, min(self.y, self.wh - self.vh / tp))

    def pan_pixels(self, dx, dy):
        self.x += dx / self.tp
        self.y += dy / self.tp
        self.clamp()

    def screen_to_world(self, sx, sy):
        return self.x + sx / self.tp, self.y + sy / self.tp

    def world_to_screen(self, wx, wy):
        return (wx - self.x) * self.tp, (wy - self.y) * self.tp

    def zoom_at(self, factor, sx, sy):
        wx, wy = self.screen_to_world(sx, sy)
        self.zoom = max(self.zoom_min, min(self.zoom_max, self.zoom * factor))
        self.x = wx - sx / self.tp
        self.y = wy - sy / self.tp
        self.clamp()

    def center_on(self, wx, wy):
        self.x = wx - self.vw / self.tp / 2
        self.y = wy - self.vh / self.tp / 2
        self.clamp()


# ======================================================================
class Textures:
    """Texturas opcionais da pasta assets/. Sem elas, usa cores do mapa."""
    NAMES = {
        PLANICIE: ["plains_1.png", "plains_2.png", "plains.png"],
        FLORESTA: ["forest_tile.png", "trees.png"],
        MONTANHA: ["mountain.png", "mountain_tile.png"],
        AGUA: ["water.png", "lake.png"],
        CIDADE: ["town_tile.png", "medieval_1.jpg", "medieval_2.png"],
        RUINA: ["ruin_1.png", "ruin_2.png"],
    }

    def __init__(self):
        self.raw = {}
        self.cache = {}
        for biome, names in self.NAMES.items():
            for n in names:
                path = os.path.join(ASSETS_DIR, n)
                if os.path.exists(path):
                    try:
                        self.raw[biome] = pygame.image.load(path).convert_alpha()
                        break
                    except Exception as e:  # noqa
                        print("Erro carregando", path, e)

    @property
    def available(self):
        return len(self.raw) >= 3

    def get(self, biome, size):
        key = (biome, size)
        s = self.cache.get(key)
        if s is None:
            raw = self.raw.get(biome)
            if raw is None:
                return None
            if len(self.cache) > 200:
                self.cache.clear()
            s = pygame.transform.smoothscale(raw, (size, size))
            self.cache[key] = s
        return s


# ======================================================================
class App:
    def __init__(self, seed=None):
        pygame.init()
        pygame.display.set_caption("Universo Mitológico — Mundo Vivo")
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()
        names = "dejavusansmono,consolas,menlo,couriernew,monospace"
        self.f_s = pygame.font.SysFont(names, 12)
        self.f_m = pygame.font.SysFont(names, 14)
        self.f_b = pygame.font.SysFont(names, 16, bold=True)
        self.text_cache = {}
        self.tex = Textures()

        self.U = Universe(seed=seed)
        self.cam = Camera(VIEW_W, VIEW_H, self.U.world.w, self.U.world.h)
        self.selected = None
        self.speed_i = 2
        self.paused = False
        self.accum_days = 0.0
        self.show_territory = True
        self.show_labels = True
        self.show_help = False
        self.drag = None
        self.drag_moved = 0
        self.map_surf = None
        self.map_tick = -1
        self.map_territory = None
        self.mini_rect = pygame.Rect(SCREEN_W - SIDEBAR_W + 12, SCREEN_H - 184,
                                     SIDEBAR_W - 24, 172)
        self.list_rects = []
        self.toast = ("", 0)

    # ------------------------------------------------------------ utilidades
    def text(self, s, font, color):
        key = (s, id(font), color)
        surf = self.text_cache.get(key)
        if surf is None:
            if len(self.text_cache) > 3000:
                self.text_cache.clear()
            surf = font.render(s, True, color)
            self.text_cache[key] = surf
        return surf

    def draw_text(self, s, pos, font=None, color=C_TEXT, shadow=False):
        font = font or self.f_m
        if shadow:
            self.screen.blit(self.text(s, font, (0, 0, 0)), (pos[0] + 1, pos[1] + 1))
        self.screen.blit(self.text(s, font, color), pos)

    def say(self, msg):
        self.toast = (msg, time.time() + 2.5)

    # ------------------------------------------------------------ persistência
    def save(self):
        os.makedirs(SAVE_DIR, exist_ok=True)
        self.U.save(os.path.join(SAVE_DIR, "mundo.sav"))
        self.say("Mundo salvo.")

    def load(self):
        path = os.path.join(SAVE_DIR, "mundo.sav")
        if not os.path.exists(path):
            self.say("Nenhum save encontrado.")
            return
        try:
            self.U = Universe.load(path)
            self.selected = None
            self.map_tick = -1
            self.say("Mundo carregado.")
        except Exception as e:  # noqa
            self.say("Falha ao carregar: %s" % e)

    def new_world(self):
        self.U = Universe(seed=random.randrange(1 << 30))
        self.selected = None
        self.map_tick = -1
        self.say("Novo mundo (seed %d)." % self.U.seed)

    # ------------------------------------------------------------ entrada
    def in_view(self, pos):
        return 0 <= pos[0] < VIEW_W and 0 <= pos[1] < VIEW_H

    def handle_events(self):
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return False
            elif ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_SPACE:
                    self.paused = not self.paused
                elif k in (pygame.K_RIGHTBRACKET, pygame.K_EQUALS, pygame.K_PLUS,
                           pygame.K_KP_PLUS):
                    self.speed_i = min(len(SPEEDS) - 1, self.speed_i + 1)
                elif k in (pygame.K_LEFTBRACKET, pygame.K_MINUS, pygame.K_KP_MINUS):
                    self.speed_i = max(0, self.speed_i - 1)
                elif k == pygame.K_TAB:
                    self.show_territory = not self.show_territory
                elif k == pygame.K_l:
                    self.show_labels = not self.show_labels
                elif k == pygame.K_h:
                    self.show_help = not self.show_help
                elif k == pygame.K_F5:
                    self.save()
                elif k == pygame.K_F9:
                    self.load()
                elif k == pygame.K_n:
                    self.new_world()
                elif k == pygame.K_ESCAPE:
                    self.selected = None
                    self.show_help = False
            elif ev.type == pygame.MOUSEWHEEL:
                mp = pygame.mouse.get_pos()
                if self.in_view(mp):
                    self.cam.zoom_at(1.18 ** ev.y, mp[0], mp[1])
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if self.mini_rect.collidepoint(ev.pos):
                    self.minimap_jump(ev.pos)
                    self.drag = "mini"
                elif self.in_view(ev.pos):
                    self.drag = ev.pos
                    self.drag_moved = 0
                else:
                    self.click_sidebar(ev.pos)
            elif ev.type == pygame.MOUSEMOTION and ev.buttons[0]:
                if self.drag == "mini":
                    self.minimap_jump(ev.pos)
                elif self.drag is not None:
                    self.cam.pan_pixels(-ev.rel[0], -ev.rel[1])
                    self.drag_moved += abs(ev.rel[0]) + abs(ev.rel[1])
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                if self.drag not in (None, "mini") and self.drag_moved < 6:
                    self.click_map(ev.pos)
                self.drag = None
        return True

    def click_map(self, pos):
        wx, wy = self.cam.screen_to_world(*pos)
        c = self.U.civ_at(int(wx), int(wy))
        self.selected = c.id if c else None

    def click_sidebar(self, pos):
        for rect, cid in self.list_rects:
            if rect.collidepoint(pos):
                self.selected = cid
                c = self.U.civs.get(cid)
                if c:
                    self.cam.center_on(*c.capital)
                return

    def minimap_jump(self, pos):
        r = self.mini_rect
        fx = (pos[0] - r.x) / r.w
        fy = (pos[1] - r.y) / r.h
        self.cam.center_on(fx * self.U.world.w, fy * self.U.world.h)

    def update_camera_keys(self, dt):
        keys = pygame.key.get_pressed()
        sp = 520 * dt
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        if dx or dy:
            self.cam.pan_pixels(dx * sp, dy * sp)

    # ------------------------------------------------------------ simulação
    def advance(self, dt):
        if self.paused:
            return
        self.accum_days += dt * SPEEDS[self.speed_i] * (DAYS_PER_YEAR / YEAR_SECONDS)
        t0 = time.perf_counter()
        while self.accum_days >= TICK_DAYS:
            self.U.step()
            self.accum_days -= TICK_DAYS
            if time.perf_counter() - t0 > 0.012:   # orçamento por frame
                self.accum_days = min(self.accum_days, TICK_DAYS * 2)
                break

    # ------------------------------------------------------------ desenho
    def refresh_map_surface(self):
        if self.map_tick == self.U.tick and self.map_territory == self.show_territory:
            return
        arr = build_color_map(self.U, self.show_territory)
        self.map_surf = pygame.surfarray.make_surface(
            np.ascontiguousarray(arr.swapaxes(0, 1)))
        self.map_tick = self.U.tick
        self.map_territory = self.show_territory

    def draw_world(self):
        cam, W = self.cam, self.U.world
        tp = cam.tp
        self.screen.fill((10, 10, 16), (0, 0, VIEW_W, VIEW_H))
        x0 = int(max(0, math.floor(cam.x)))
        y0 = int(max(0, math.floor(cam.y)))
        x1 = int(min(W.w, math.ceil(cam.x + VIEW_W / tp)))
        y1 = int(min(W.h, math.ceil(cam.y + VIEW_H / tp)))
        if x1 <= x0 or y1 <= y0:
            return
        clip = pygame.Rect(0, 0, VIEW_W, VIEW_H)
        self.screen.set_clip(clip)

        use_tex = self.tex.available and tp >= 14 \
            and (x1 - x0) * (y1 - y0) <= 4500
        if use_tex:
            size = int(math.ceil(tp))
            for gy in range(y0, y1):
                for gx in range(x0, x1):
                    b = int(W.biome[gy, gx])
                    sx = int((gx - cam.x) * tp)
                    sy = int((gy - cam.y) * tp)
                    t = self.tex.get(b, size)
                    if t is not None:
                        self.screen.blit(t, (sx, sy))
                    else:
                        self.screen.fill(tuple(int(v) for v in
                                               self.map_surf.get_at((gx, gy))[:3]),
                                         (sx, sy, size, size))
                    o = int(W.owner[gy, gx])
                    if o >= 0 and self.show_territory and o in self.U.civs:
                        pygame.draw.rect(self.screen, self.U.civs[o].color,
                                         (sx, sy, size, size), 1)
        else:
            sub = self.map_surf.subsurface((x0, y0, x1 - x0, y1 - y0))
            size = (max(1, round((x1 - x0) * tp)), max(1, round((y1 - y0) * tp)))
            self.screen.blit(pygame.transform.scale(sub, size),
                             (round((x0 - cam.x) * tp), round((y0 - cam.y) * tp)))

        # capitais e nomes
        for c in self.U.civs.values():
            sx, sy = cam.world_to_screen(c.capital[0] + 0.5, c.capital[1] + 0.5)
            if not (-60 < sx < VIEW_W + 60 and -20 < sy < VIEW_H + 20):
                continue
            rad = max(3, int(tp * 0.45))
            pygame.draw.circle(self.screen, (15, 15, 20), (int(sx), int(sy)), rad + 2)
            pygame.draw.circle(self.screen, c.sp.color, (int(sx), int(sy)), rad)
            if c.id == self.selected:
                pygame.draw.circle(self.screen, (255, 255, 255), (int(sx), int(sy)),
                                   rad + 6, 2)
            if self.show_labels or c.id == self.selected:
                label = c.name
                surf = self.text(label, self.f_s, (255, 255, 255))
                shadow = self.text(label, self.f_s, (0, 0, 0))
                px = int(sx - surf.get_width() / 2)
                py = int(sy + rad + 3)
                self.screen.blit(shadow, (px + 1, py + 1))
                self.screen.blit(surf, (px, py))
        self.screen.set_clip(None)

    def draw_hud(self):
        U = self.U
        bar = pygame.Surface((VIEW_W, 28), pygame.SRCALPHA)
        bar.fill((10, 10, 16, 200))
        self.screen.blit(bar, (0, 0))
        spd = "PAUSADO" if self.paused else "x%g" % SPEEDS[self.speed_i]
        s = "Ano %d  Dia %d  Era %d   |   Povos %d   Pop %s   Guerras %d   |   %s" % (
            U.year, U.day, U.era, len(U.civs), fmt(U.total_pop()), len(U.wars), spd)
        self.draw_text(s, (10, 6), self.f_m, C_TEXT)
        ev = "Evento: %s" % U.last_event
        w = self.text(ev, self.f_m, C_ACCENT).get_width()
        self.draw_text(ev, (VIEW_W - w - 10, 6), self.f_m, C_ACCENT)

        # hover
        mp = pygame.mouse.get_pos()
        if self.in_view(mp):
            wx, wy = self.cam.screen_to_world(*mp)
            gx, gy = int(wx), int(wy)
            if 0 <= gx < U.world.w and 0 <= gy < U.world.h:
                b = BIOME_NAMES[int(U.world.biome[gy, gx])]
                c = U.civ_at(gx, gy)
                info = "%s%s" % (b, " · " + c.name if c else "")
                self.draw_text(info, (10, 34), self.f_s, C_DIM, shadow=True)

        # crônica
        lines = U.chronicle[-8:]
        h = 8 + 16 * len(lines)
        panel = pygame.Surface((VIEW_W - 20, h), pygame.SRCALPHA)
        panel.fill((10, 10, 16, 170))
        self.screen.blit(panel, (10, VIEW_H - h - 10))
        for i, (yr, txt, imp) in enumerate(lines):
            line = "[%d] %s" % (yr, txt)
            while self.f_s.size(line)[0] > VIEW_W - 40 and len(line) > 10:
                line = line[:-2]
            self.draw_text(line, (20, VIEW_H - h - 6 + i * 16), self.f_s,
                           IMP_COLORS.get(imp, C_DIM))

        if self.toast[0] and time.time() < self.toast[1]:
            self.draw_text(self.toast[0], (VIEW_W // 2 - 80, 40), self.f_b, C_ACCENT,
                           shadow=True)

    def draw_sidebar(self):
        U = self.U
        x0 = VIEW_W
        pygame.draw.rect(self.screen, C_PANEL, (x0, 0, SIDEBAR_W, SCREEN_H))
        pygame.draw.line(self.screen, (60, 60, 80), (x0, 0), (x0, SCREEN_H))
        self.draw_text("Civilizações", (x0 + 12, 8), self.f_b, C_ACCENT)
        self.draw_text("H = ajuda", (x0 + SIDEBAR_W - 80, 10), self.f_s, C_DIM)

        self.list_rects = []
        y = 32
        for c in U.ranked()[:11]:
            rect = pygame.Rect(x0 + 6, y, SIDEBAR_W - 12, 20)
            if c.id == self.selected:
                pygame.draw.rect(self.screen, (50, 50, 75), rect, border_radius=3)
            pygame.draw.rect(self.screen, c.color, (x0 + 12, y + 4, 12, 12))
            pygame.draw.circle(self.screen, c.sp.color, (x0 + 32, y + 10), 4)
            nm = c.name[:14] + (" [G]" if c.wars else "")
            self.draw_text(nm, (x0 + 42, y + 3), self.f_s, C_TEXT)
            p = fmt(c.pop)
            pw = self.text(p, self.f_s, C_DIM).get_width()
            self.draw_text(p, (x0 + SIDEBAR_W - pw - 14, y + 3), self.f_s, C_DIM)
            self.list_rects.append((rect, c.id))
            y += 21

        y += 6
        pygame.draw.line(self.screen, (60, 60, 80), (x0 + 10, y), (x0 + SIDEBAR_W - 10, y))
        y += 8
        c = U.civs.get(self.selected) if self.selected is not None else None
        if c is None:
            self.draw_text("Clique em um povo", (x0 + 12, y), self.f_s, C_DIM)
            self.draw_text("para ver detalhes.", (x0 + 12, y + 16), self.f_s, C_DIM)
        else:
            self.draw_civ_detail(c, x0 + 12, y)

        # minimapa
        r = self.mini_rect
        if self.map_surf is not None:
            mini = pygame.transform.scale(self.map_surf, (r.w, r.h))
            self.screen.blit(mini, r.topleft)
        pygame.draw.rect(self.screen, (90, 90, 110), r, 1)
        cam, W = self.cam, U.world
        vx = r.x + cam.x / W.w * r.w
        vy = r.y + cam.y / W.h * r.h
        vw = VIEW_W / cam.tp / W.w * r.w
        vh = VIEW_H / cam.tp / W.h * r.h
        pygame.draw.rect(self.screen, (255, 255, 255), (vx, vy, vw, vh), 1)

    def draw_civ_detail(self, c, x, y):
        U = self.U
        self.draw_text(c.name, (x, y), self.f_b, c.color)
        self.draw_text("%s  ·  fundada no ano %d" % (c.sp.name, c.born),
                       (x, y + 18), self.f_s, C_DIM)
        rows = [
            ("População", "%s / %s" % (fmt(c.pop), fmt(c.K))),
            ("Território", "%d tiles · %d cidades" % (c.tiles, c.cities)),
            ("Tecnologia", "%.1f" % c.tech),
            ("Madeira / Minério", "%s / %s" % (fmt(c.wood), fmt(c.ore))),
            ("Força militar", fmt(c.strength)),
            ("Estabilidade", "%d%%" % int(c.stability * 100)),
            ("Cansaço de guerra", "%d%%" % int(min(c.weariness, 1) * 100)),
        ]
        yy = y + 38
        leader = U.leader_of(c) if hasattr(U, "leader_of") else None
        if leader is not None:
            rows.insert(0, ("Líder", f"{leader.name} · {leader.age} anos"))
        for k, v in rows:
            self.draw_text(k, (x, yy), self.f_s, C_DIM)
            w = self.text(v, self.f_s, C_TEXT).get_width()
            self.draw_text(v, (x + SIDEBAR_W - 36 - w, yy), self.f_s, C_TEXT)
            yy += 15
        yy += 4
        if leader is not None:
            self.draw_text("Figura histórica", (x, yy), self.f_s, C_ACCENT)
            yy += 15
            self.draw_text("Sabedoria %.0f%% · Coragem %.0f%%" %
                           (leader.wisdom * 100, leader.courage * 100),
                           (x, yy), self.f_s, C_TEXT)
            yy += 15
            self.draw_text("Integridade %.0f%% · Renome %.0f" %
                           (leader.integrity * 100, leader.renown),
                           (x, yy), self.f_s, C_TEXT)
            yy += 17
        if U.tribunal.active:
            self.draw_text("Tribunal dos 25: julgamento ativo", (x, yy), self.f_s, (230, 190, 110))
            yy += 15
        elif U.year < U.tribunal.sealed_until:
            self.draw_text("Era Fechada: ascensão vedada", (x, yy), self.f_s, (230, 130, 130))
            yy += 15

        def names(ids):
            out = [U.civs[i].name for i in ids if i in U.civs]
            return ", ".join(out) if out else "—"

        for label, ids in (("Guerras", c.wars), ("Aliados", c.allies),
                           ("Comércio", c.trade)):
            txt = "%s: %s" % (label, names(ids))
            while self.f_s.size(txt)[0] > SIDEBAR_W - 24 and len(txt) > 12:
                txt = txt[:-2]
            self.draw_text(txt, (x, yy), self.f_s, C_TEXT)
            yy += 15
        rels = sorted(((v, i) for i, v in c.rel.items() if i in U.civs),
                      key=lambda t: t[0])
        if rels:
            lo, hi = rels[0], rels[-1]
            self.draw_text("Rival: %s (%d)" % (U.civs[lo[1]].name, lo[0]),
                           (x, yy), self.f_s, (255, 150, 140))
            self.draw_text("Amigo: %s (%d)" % (U.civs[hi[1]].name, hi[0]),
                           (x, yy + 15), self.f_s, (150, 230, 160))

    def draw_help(self):
        lines = [
            "UNIVERSO MITOLÓGICO — AJUDA",
            "",
            "WASD / setas / arrastar : mover a câmera",
            "Roda do mouse           : zoom",
            "Clique                  : selecionar povo",
            "ESPAÇO                  : pausar",
            "[ ]  ou  - +            : velocidade (0.25x até 32x)",
            "TAB                     : mostrar/ocultar territórios",
            "L                       : mostrar/ocultar nomes",
            "F5 / F9                 : salvar / carregar",
            "N                       : novo mundo",
            "ESC                     : fechar ajuda / desselecionar",
            "",
            "Cada povo decide sozinho: expandir, comerciar, aliar-se,",
            "declarar guerra ou pedir paz, conforme necessidades,",
            "recursos, rancores e a natureza da sua espécie.",
        ]
        w, h = 560, 20 * len(lines) + 24
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((10, 10, 16, 235))
        x, y = (VIEW_W - w) // 2, (VIEW_H - h) // 2
        self.screen.blit(panel, (x, y))
        pygame.draw.rect(self.screen, (90, 90, 110), (x, y, w, h), 1)
        for i, ln in enumerate(lines):
            self.draw_text(ln, (x + 16, y + 12 + i * 20),
                           self.f_b if i == 0 else self.f_m,
                           C_ACCENT if i == 0 else C_TEXT)

    # ------------------------------------------------------------ loop
    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.1)
            running = self.handle_events()
            self.update_camera_keys(dt)
            self.advance(dt)
            self.refresh_map_surface()
            self.draw_world()
            self.draw_hud()
            self.draw_sidebar()
            if self.show_help:
                self.draw_help()
            pygame.display.flip()
        pygame.quit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    App(seed=a.seed).run()


if __name__ == "__main__":
    main()
