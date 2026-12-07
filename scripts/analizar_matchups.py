#!/usr/bin/env python3
"""
Estadísticas de un campeón (por defecto Gwen) contra cada rival de línea,
a partir de las partidas descargadas con descargar_top.py y, si existen,
de tus propias partidas (descargar_perfil.py) para compararte.

Por cada rival calcula:
  - partidas y winrate de los jugadores top (con intervalo de confianza)
  - diferencia media de oro y CS con el rival a los 10 y 15 minutos
  - primer y segundo item legendario más usados, y el winrate con cada primer item
  - botas más usadas
  - tus partidas contra ese rival: cantidad, winrate y diferencia de oro a los 10

Uso:
    python analizar_matchups.py --campeon Gwen

Genera datos_top/<Campeón>/matchups.csv y matchups.md. No usa la API de Riot
(solo Data Dragon, oficial, para los nombres de items).
"""
import argparse
import csv
import json
import math
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

UA = {"User-Agent": "personal-lol-coach/1.0"}


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def datos_items():
    """Nombres de items y cuáles son legendarios / botas, desde Data Dragon."""
    try:
        v = bajar("https://ddragon.leagueoflegends.com/api/versions.json")[0]
        items = bajar(f"https://ddragon.leagueoflegends.com/cdn/{v}/data/es_MX/item.json")["data"]
    except Exception as e:
        print(f"Aviso: no pude bajar los items de Data Dragon ({e}); usaré ids.")
        return {}, None, None
    nombres = {int(k): it["name"] for k, it in items.items()}
    botas = {int(k) for k, it in items.items() if "Boots" in it.get("tags", []) and it.get("from")}
    legendarios = {
        int(k) for k, it in items.items()
        if it.get("gold", {}).get("total", 0) >= 2200 and not it.get("into")
        and it.get("gold", {}).get("purchasable", True) and "Consumable" not in it.get("tags", [])
        and int(k) not in botas
    }
    return nombres, legendarios, botas


def wilson_bajo(g, n, z=1.96):
    if n == 0:
        return 0.0
    p = g / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def frame_en(tl, minuto):
    frames = tl["info"]["frames"]
    return frames[minuto] if len(frames) > minuto else None


def stats_partida(m, tl, champ_id, puuid=None, legendarios=None, botas=None):
    """Devuelve dict con rival, victoria, diferencias y items, o None."""
    parts = m["info"]["participants"]
    if puuid:
        yo = next((x for x in parts if x.get("puuid") == puuid and x.get("championId") == champ_id), None)
    else:
        yo = next((x for x in parts if x.get("championId") == champ_id), None)
    if not yo or m["info"].get("gameDuration", 0) < 600:
        return None
    rival = next((x for x in parts if x.get("teamPosition") == yo.get("teamPosition")
                  and x["teamId"] != yo["teamId"]), None)
    if not rival or not yo.get("teamPosition"):
        return None
    # participantId en el timeline (1-10)
    pid = {p["puuid"]: p["participantId"] for p in tl["info"].get("participants", [])}
    a, b = pid.get(yo["puuid"]), pid.get(rival["puuid"])
    r = {"rival": rival["championName"], "rol": yo["teamPosition"], "victoria": bool(yo["win"])}
    for minuto in (10, 15):
        f = frame_en(tl, minuto)
        if f and a and b:
            fa, fb = f["participantFrames"][str(a)], f["participantFrames"][str(b)]
            cs = lambda x: x.get("minionsKilled", 0) + x.get("jungleMinionsKilled", 0)
            r[f"oro{minuto}"] = fa["totalGold"] - fb["totalGold"]
            r[f"cs{minuto}"] = cs(fa) - cs(fb)
    # orden de compra de legendarios y botas
    leg, bot = [], None
    for f in tl["info"]["frames"]:
        for e in f.get("events", []):
            if e.get("type") == "ITEM_PURCHASED" and e.get("participantId") == a:
                it = e.get("itemId")
                if legendarios and it in legendarios and it not in leg:
                    leg.append(it)
                if botas and it in botas and bot is None:
                    bot = it
    r["item1"] = leg[0] if len(leg) > 0 else None
    r["item2"] = leg[1] if len(leg) > 1 else None
    r["botas"] = bot
    return r


def cargar(carpeta_p, carpeta_t, champ_id, puuid, legendarios, botas):
    filas = []
    for f in sorted(Path(carpeta_p).glob("*.json")):
        ft = Path(carpeta_t) / f.name
        if not ft.exists():
            continue
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
            tl = json.loads(ft.read_text(encoding="utf-8"))
            r = stats_partida(m, tl, champ_id, puuid, legendarios, botas)
        except (KeyError, ValueError):
            continue
        if r:
            filas.append(r)
    return filas


def media(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs)) if xs else ""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--campeon", default="Gwen")
    p.add_argument("--top", default="datos_top", help="Carpeta de descargar_top.py")
    p.add_argument("--mios", default="datos_lol", help="Carpeta de descargar_perfil.py")
    p.add_argument("--rol", default="", help="Solo partidas en este rol (ej. MIDDLE)")
    p.add_argument("--min", type=int, default=5, help="Mínimo de partidas para listar un rival")
    a = p.parse_args()

    carpeta = Path(a.top)
    dirs = [d for d in carpeta.iterdir() if d.is_dir() and d.name.lower() == a.campeon.lower()] if carpeta.exists() else []
    if not dirs:
        sys.exit(f"No encuentro {carpeta}/{a.campeon}. Corre antes descargar_top.py.")
    base = dirs[0]
    # id del campeón: se saca de las propias partidas
    champ_id = None
    for f in (base / "partidas").glob("*.json"):
        m = json.loads(f.read_text(encoding="utf-8"))
        champ_id = next((x["championId"] for x in m["info"]["participants"]
                         if x["championName"].lower() == base.name.lower()), None)
        if champ_id:
            break
    if not champ_id:
        sys.exit("No hay partidas descargadas todavía.")

    nombres, legendarios, botas = datos_items()
    nom = lambda i: nombres.get(i, str(i)) if i else "-"

    top = cargar(base / "partidas", base / "timelines", champ_id, None, legendarios, botas)
    if a.rol:
        rol = a.rol.upper().replace("MID", "MIDDLE").replace("MIDDLEDLE", "MIDDLE")
        top = [r for r in top if r["rol"] == rol]
        mias_filtro = rol
    else:
        mias_filtro = None
    print(f"{len(top)} partidas de alto elo con {base.name} analizadas.")

    mias = []
    cuenta = Path(a.mios) / "cuenta.json"
    if cuenta.exists():
        puuid = json.loads(cuenta.read_text(encoding="utf-8"))["puuid"]
        mias = cargar(Path(a.mios) / "partidas", Path(a.mios) / "timelines", champ_id, puuid, legendarios, botas)
        if mias_filtro:
            mias = [r for r in mias if r["rol"] == mias_filtro]
        print(f"{len(mias)} partidas tuyas con {base.name}.")

    por_rival = defaultdict(list)
    for r in top:
        por_rival[r["rival"]].append(r)
    mias_rival = defaultdict(list)
    for r in mias:
        mias_rival[r["rival"]].append(r)

    salida = []
    for rival, rs in por_rival.items():
        n = len(rs)
        if n < a.min:
            continue
        g = sum(r["victoria"] for r in rs)
        c1 = Counter(r["item1"] for r in rs if r["item1"])
        c2 = Counter(r["item2"] for r in rs if r["item2"])
        cb = Counter(r["botas"] for r in rs if r["botas"])
        # winrate por primer item (mín. 3 partidas)
        wr_item = []
        for it, k in c1.items():
            if k >= 3:
                gi = sum(r["victoria"] for r in rs if r["item1"] == it)
                wr_item.append((gi / k, k, it))
        wr_item.sort(reverse=True)
        yo = mias_rival.get(rival, [])
        salida.append({
            "rival": rival,
            "partidas_top": n,
            "wr_top": round(100 * g / n, 1),
            "wr_top_min95": round(100 * wilson_bajo(g, n), 1),
            "oro10": media([r.get("oro10") for r in rs]),
            "oro15": media([r.get("oro15") for r in rs]),
            "cs10": media([r.get("cs10") for r in rs]),
            "item1_comun": nom(c1.most_common(1)[0][0]) if c1 else "-",
            "item2_comun": nom(c2.most_common(1)[0][0]) if c2 else "-",
            "botas_comunes": nom(cb.most_common(1)[0][0]) if cb else "-",
            "mejor_item1": (f"{nom(wr_item[0][2])} ({round(100*wr_item[0][0])}% en {wr_item[0][1]})"
                            if wr_item else "-"),
            "tus_partidas": len(yo),
            "tu_wr": round(100 * sum(r["victoria"] for r in yo) / len(yo), 1) if yo else "",
            "tu_oro10": media([r.get("oro10") for r in yo]),
        })
    salida.sort(key=lambda r: r["partidas_top"], reverse=True)
    if not salida:
        sys.exit(f"Ningún rival tiene {a.min}+ partidas. Descarga más o usa --min más bajo.")

    with open(base / "matchups.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(salida[0].keys()))
        w.writeheader()
        w.writerows(salida)

    cab = ["Rival", "Partidas", "WR top", "Oro@10", "Oro@15", "CS@10", "1er item común",
           "Mejor 1er item (WR)", "Botas", "Tus partidas", "Tu WR", "Tu oro@10"]
    lineas = [f"# {base.name}: estadísticas por rival de línea", "",
              f"{len(top)} partidas de alto elo; {len(mias)} tuyas. Rivales con {a.min}+ partidas. "
              "Oro y CS = diferencia con el rival (positivo = ventaja).", "",
              "| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    for r in salida:
        lineas.append("| " + " | ".join(str(x) for x in [
            r["rival"], r["partidas_top"], f"{r['wr_top']}%", r["oro10"], r["oro15"], r["cs10"],
            r["item1_comun"], r["mejor_item1"], r["botas_comunes"], r["tus_partidas"],
            f"{r['tu_wr']}%" if r["tu_wr"] != "" else "", r["tu_oro10"]]) + " |")
    (base / "matchups.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Listo: {base / 'matchups.csv'} y {base / 'matchups.md'} ({len(salida)} rivales).")


if __name__ == "__main__":
    main()
