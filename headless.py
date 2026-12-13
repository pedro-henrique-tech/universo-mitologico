"""Roda a simulação sem janela (útil para testar e calibrar).

    python headless.py --years 300 --seed 1 [--png mapa.png]
"""
import argparse
import time

from config import TICKS_PER_YEAR
from universe import Universe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--png", default=None)
    ap.add_argument("--report", type=int, default=50)
    a = ap.parse_args()

    U = Universe(seed=a.seed)
    t0 = time.perf_counter()
    for y in range(a.years):
        for _ in range(TICKS_PER_YEAR):
            U.step()
        if (y + 1) % a.report == 0:
            print(f"--- ano {U.year}: {len(U.civs)} povos, "
                  f"pop {U.total_pop():,.0f}, guerras ativas {len(U.wars)}")
            for c in U.ranked()[:10]:
                print(f"   {c.name:<18}{c.sp.name:<10} pop {c.pop:>8,.0f} "
                      f"K {c.K:>8,.0f} tiles {c.tiles:>4} cid {c.cities:>3} "
                      f"tec {c.tech:4.1f} estab {c.stability:.2f} "
                      f"aliados {len(c.allies)} guerras {len(c.wars)}")
    dt = time.perf_counter() - t0
    ticks = a.years * TICKS_PER_YEAR
    print(f"\n{ticks} ticks em {dt:.1f}s = {dt / ticks * 1000:.2f} ms/tick")
    print("stats:", U.stats)
    print("personagens vivos:", sum(1 for p in U.people.values() if p.alive))
    print("julgamentos ativos:", len(U.tribunal.active), "julgamentos concluídos:", len(U.tribunal.completed))
    print("Era Fechada até:", U.tribunal.sealed_until)
    from collections import Counter
    print("espécies vivas:", dict(Counter(c.sp.name for c in U.civs.values())))
    print("maior império (tiles):", max((c.tiles for c in U.civs.values()), default=0))
    print("\nÚltimos eventos:")
    for yr, txt, imp in U.chronicle[-12:]:
        print(f"  [{yr}] {txt}")

    if a.png:
        from PIL import Image
        from viewmodel import build_color_map
        img = Image.fromarray(build_color_map(U)).resize(
            (U.world.w * 6, U.world.h * 6), Image.NEAREST)
        img.save(a.png)
        print("PNG salvo em", a.png)


if __name__ == "__main__":
    main()
