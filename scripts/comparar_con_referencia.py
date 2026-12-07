#!/usr/bin/env python3
"""
Compara TUS partidas de un campeón con las de un jugador de referencia
(por ejemplo Sol1XD con Gwen mid), usando el detalle y el timeline de
match-v5 que bajan los scripts de descarga. No usa la API de Riot
(solo Data Dragon, oficial, para nombres de items).

Antes hay que tener las dos carpetas, cada una con cuenta.json,
partidas/ y timelines/:
    python descargar_perfil.py --riot-id "TuNombre#LAS" --region las --salida datos_lol
    (para Sol: la carpeta datos_sol/ de descargar_top.py --solo-jugadores, que
     junta sus varias cuentas; sin cuenta.json el jugador es quien usa el campeón)

Uso:
    python comparar_con_referencia.py --yo datos_lol --ref datos_sol --campeon Gwen --rol MIDDLE

--ref también acepta datos_top (alto elo, se filtra por rol).

Genera comparacion_<campeon>_<rol>.md (informe legible) y .csv (una fila por
partida, para el modelo) dentro de la carpeta --yo.

Qué compara, por fase:
  - Línea: CS, oro, XP y nivel a los 5/10/15 min; diferencia con el rival de línea
  - Recalls: minuto de la 1ª y 2ª compra en base (los timelines no traen el
    evento "recall"; una compra = estabas en base)
  - Build: 1er/2º legendario y minuto en que se completan; botas; runas; hechizos;
    orden de las 3 primeras habilidades
  - Mapa: % de minutos 14–25 fuera de mid (side lane / jungla), muertes antes del 14
  - Objetivos y visión: placas, torres, wards por minuto, daño a estructuras
"""
import argparse
import csv
import json
import math
import sys
import urllib.request
from collections import Counter
from pathlib import Path

LEGENDARIOS_GWEN = [3100, 2510, 4645, 3089, 3135, 3157, 4633, 3115, 3152, 4646, 3137, 6653, 3116]
UA = {"User-Agent": "personal-lol-coach/1.0"}
FONTANA = {100: (500, 500), 200: (14300, 14400)}   # aprox. base azul / roja


def bajar(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def datos_items():
    try:
        v = bajar("https://ddragon.leagueoflegends.com/api/versions.json")[0]
        items = bajar(f"https://ddragon.leagueoflegends.com/cdn/{v}/data/es_MX/item.json")["data"]
        runas = bajar(f"https://ddragon.leagueoflegends.com/cdn/{v}/data/es_MX/runesReforged.json")
        hechizos = bajar(f"https://ddragon.leagueoflegends.com/cdn/{v}/data/es_MX/summoner.json")["data"]
    except Exception as e:
        print(f"Aviso: sin Data Dragon ({e}); se mostrarán ids.")
        # respaldo: legendarios habituales de Gwen y botas comunes (ids estables)
        return {}, set(LEGENDARIOS_GWEN), {3020, 3047, 3111, 3006, 3158, 3009}, {}, {}
    nombres = {int(k): it["name"] for k, it in items.items()}
    botas = {int(k) for k, it in items.items() if "Boots" in it.get("tags", []) and it.get("from")}
    legendarios = {
        int(k) for k, it in items.items()
        if it.get("gold", {}).get("total", 0) >= 2200 and not it.get("into")
        and it.get("gold", {}).get("purchasable", True) and "Consumable" not in it.get("tags", [])
        and int(k) not in botas
    }
    n_runas = {}
    for arbol in runas:
        n_runas[arbol["id"]] = arbol["name"]
        for fila in arbol["slots"]:
            for r in fila["runes"]:
                n_runas[r["id"]] = r["name"]
    n_hech = {int(h["key"]): h["name"] for h in hechizos.values()}
    return nombres, legendarios, botas, n_runas, n_hech


def en_mid(x, y):
    """Carril central ≈ la diagonal del mapa (x ≈ y), sin contar las bases."""
    return abs(x - y) < 1800 and 2500 < (x + y) / 2 < 12300


def en_base(pos, equipo):
    fx, fy = FONTANA[equipo]
    return math.hypot(pos["x"] - fx, pos["y"] - fy) < 2500


def analizar(m, tl, puuid, campeon, rol, legendarios, botas):
    info = m["info"]
    if info.get("gameDuration", 0) < 900:          # descarta remakes y partidas < 15 min
        return None
    parts = info["participants"]
    if puuid:
        yo = next((x for x in parts if x.get("puuid") == puuid), None)
    else:   # carpeta sin cuenta.json: el jugador es quien usa el campeón (en ese rol)
        yo = next((x for x in parts if x.get("championName", "").lower() == campeon.lower()
                   and (not rol or x.get("teamPosition") == rol)), None)
    if not yo or yo.get("championName", "").lower() != campeon.lower():
        return None
    if rol and yo.get("teamPosition") != rol:
        return None
    rival = next((x for x in parts if x.get("teamPosition") == yo.get("teamPosition")
                  and x["teamId"] != yo["teamId"]), None)
    pid = {p["puuid"]: p["participantId"] for p in tl["info"].get("participants", [])}
    a = pid.get(yo["puuid"])
    b = pid.get(rival["puuid"]) if rival else None
    if not a:
        return None
    frames = tl["info"]["frames"]
    dur = info["gameDuration"] / 60
    r = {
        "match_id": m["metadata"]["matchId"],
        "parche": ".".join(str(info.get("gameVersion", "")).split(".")[:2]),
        "victoria": int(bool(yo["win"])),
        "duracion": round(dur, 1),
        "rival": rival["championName"] if rival else "",
        "kills": yo["kills"], "muertes": yo["deaths"], "asist": yo["assists"],
        "dano_min": round(yo.get("totalDamageDealtToChampions", 0) / dur),
        "dano_estructuras": yo.get("damageDealtToBuildings", 0),
        "vision_min": round(yo.get("visionScore", 0) / dur, 2),
        "hechizos": tuple(sorted((yo.get("summoner1Id"), yo.get("summoner2Id")))),
    }
    try:
        estilos = yo["perks"]["styles"]
        r["keystone"] = estilos[0]["selections"][0]["perk"]
        r["arbol_sec"] = estilos[1]["style"]
    except (KeyError, IndexError):
        r["keystone"] = r["arbol_sec"] = None

    cs = lambda f: f.get("minionsKilled", 0) + f.get("jungleMinionsKilled", 0)
    for t in (5, 10, 15):
        if len(frames) > t:
            fa = frames[t]["participantFrames"][str(a)]
            r[f"cs{t}"] = cs(fa)
            r[f"oro{t}"] = fa["totalGold"]
            r[f"nivel{t}"] = fa["level"]
            if b:
                fb = frames[t]["participantFrames"][str(b)]
                r[f"dif_cs{t}"] = cs(fa) - cs(fb)
                r[f"dif_oro{t}"] = fa["totalGold"] - fb["totalGold"]
                r[f"dif_xp{t}"] = fa["xp"] - fb["xp"]

    # mapa: minutos 14–25 fuera de mid; muertes antes del 14
    fuera = total = 0
    for t in range(14, min(26, len(frames))):
        pos = frames[t]["participantFrames"][str(a)].get("position")
        if pos and not en_base(pos, yo["teamId"]):
            total += 1
            fuera += not en_mid(pos["x"], pos["y"])
    r["pct_fuera_mid_14_25"] = round(100 * fuera / total) if total else None

    compras, leg, habil = [], [], []
    muertes14 = placas = torres = wards = 0
    bota = None
    for f in frames:
        for e in f.get("events", []):
            tipo, minuto = e.get("type"), e.get("timestamp", 0) / 60000
            if tipo == "ITEM_PURCHASED" and e.get("participantId") == a:
                if minuto > 1.5 and (not compras or minuto - compras[-1] > 1.5):
                    compras.append(minuto)
                it = e.get("itemId")
                if it in legendarios and it not in [x for x, _ in leg]:
                    leg.append((it, minuto))
                if it in botas and bota is None:
                    bota = it
            elif tipo == "SKILL_LEVEL_UP" and e.get("participantId") == a and len(habil) < 3:
                habil.append("QWER"[e.get("skillSlot", 1) - 1])
            elif tipo == "CHAMPION_KILL" and e.get("victimId") == a and minuto < 14:
                muertes14 += 1
            elif tipo == "TURRET_PLATE_DESTROYED" and e.get("killerId") == a:
                placas += 1
            elif tipo == "BUILDING_KILL" and (e.get("killerId") == a or a in e.get("assistingParticipantIds", [])):
                torres += 1
            elif tipo == "WARD_PLACED" and e.get("creatorId") == a:
                wards += 1
    r["recall1"] = round(compras[0], 1) if len(compras) > 0 else None
    r["recall2"] = round(compras[1], 1) if len(compras) > 1 else None
    r["item1"], r["min_item1"] = (leg[0][0], round(leg[0][1], 1)) if len(leg) > 0 else (None, None)
    r["item2"], r["min_item2"] = (leg[1][0], round(leg[1][1], 1)) if len(leg) > 1 else (None, None)
    r["botas"] = bota
    r["habilidades_1_3"] = "".join(habil)
    r["muertes_antes_14"] = muertes14
    r["placas"] = placas
    r["torres"] = torres
    r["wards_min"] = round(wards / dur, 2)
    return r


def cargar(carpeta, campeon, rol, legendarios, botas):
    carpeta = Path(carpeta)
    if not (carpeta / "partidas").exists() and (carpeta / campeon / "partidas").exists():
        carpeta = carpeta / campeon          # layout de descargar_top.py: datos_sol/Gwen/
    if not (carpeta / "partidas").exists():
        sys.exit(f"No encuentro {carpeta / 'partidas'}.")
    cuenta = carpeta / "cuenta.json"
    # sin cuenta.json (descargar_top.py, varias cuentas): se toma a quien juega el campeón
    puuid = json.loads(cuenta.read_text(encoding="utf-8"))["puuid"] if cuenta.exists() else None
    filas = []
    for f in sorted((carpeta / "partidas").glob("*.json")):
        ft = carpeta / "timelines" / f.name
        if not ft.exists():
            continue
        try:
            r = analizar(json.loads(f.read_text(encoding="utf-8")),
                         json.loads(ft.read_text(encoding="utf-8")),
                         puuid, campeon, rol, legendarios, botas)
        except (KeyError, ValueError, TypeError):
            continue
        if r:
            filas.append(r)
    return filas


def media(rs, k):
    xs = [r[k] for r in rs if r.get(k) is not None]
    return sum(xs) / len(xs) if xs else None


def desv(rs, k):
    xs = [r[k] for r in rs if r.get(k) is not None]
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


METRICAS = [
    ("Línea", "cs5", "CS a los 5 min"), ("Línea", "cs10", "CS a los 10 min"), ("Línea", "cs15", "CS a los 15 min"),
    ("Línea", "oro10", "Oro a los 10"), ("Línea", "oro15", "Oro a los 15"),
    ("Línea", "nivel10", "Nivel a los 10"),
    ("Línea", "dif_cs10", "Dif. CS vs rival @10"), ("Línea", "dif_oro10", "Dif. oro vs rival @10"),
    ("Línea", "dif_oro15", "Dif. oro vs rival @15"), ("Línea", "dif_xp10", "Dif. XP vs rival @10"),
    ("Línea", "muertes_antes_14", "Muertes antes del 14"),
    ("Recalls", "recall1", "Minuto 1ª vuelta a base"), ("Recalls", "recall2", "Minuto 2ª vuelta a base"),
    ("Build", "min_item1", "Minuto 1er legendario"), ("Build", "min_item2", "Minuto 2º legendario"),
    ("Mapa", "pct_fuera_mid_14_25", "% min 14–25 fuera de mid"),
    ("Mapa", "placas", "Placas tiradas"), ("Mapa", "torres", "Torres (kill o asistencia)"),
    ("Mapa", "dano_estructuras", "Daño a estructuras"),
    ("Pelea", "dano_min", "Daño a campeones / min"), ("Pelea", "kills", "Kills"), ("Pelea", "muertes", "Muertes"),
    ("Visión", "wards_min", "Wards / min"), ("Visión", "vision_min", "Visión / min"),
]
# métricas donde MÁS es peor
INVERTIDAS = {"muertes_antes_14", "muertes", "min_item1", "min_item2"}


def fmt(x, dec=1):
    return "-" if x is None else (f"{x:.{dec}f}" if isinstance(x, float) else str(x))


def main():
    p = argparse.ArgumentParser(description="Compara tus partidas con las de un jugador de referencia.")
    p.add_argument("--yo", default="datos_lol")
    p.add_argument("--ref", default="datos_sol")
    p.add_argument("--campeon", default="Gwen")
    p.add_argument("--rol", default="MIDDLE", help="TOP, JUNGLE, MIDDLE, BOTTOM, UTILITY o vacío")
    p.add_argument("--nombre-ref", default="Sol1XD")
    a = p.parse_args()
    rol = {"MID": "MIDDLE", "ADC": "BOTTOM", "SUPPORT": "UTILITY"}.get(a.rol.upper(), a.rol.upper())

    nombres, legendarios, botas, n_runas, n_hech = datos_items()
    nom = lambda i: nombres.get(i, str(i)) if i else "-"

    yo = cargar(a.yo, a.campeon, rol, legendarios, botas)
    ref = cargar(a.ref, a.campeon, rol, legendarios, botas)
    print(f"{len(yo)} partidas tuyas y {len(ref)} de {a.nombre_ref} con {a.campeon} {rol or ''}.")
    if not yo or not ref:
        sys.exit("Hace falta al menos una partida con timeline en cada carpeta.")

    wr = lambda rs: 100 * sum(r["victoria"] for r in rs) / len(rs)
    L = [f"# {a.campeon} {rol}: tú vs {a.nombre_ref}", "",
         f"Tus partidas: {len(yo)} (WR {wr(yo):.0f}%). {a.nombre_ref}: {len(ref)} (WR {wr(ref):.0f}%).",
         "Ojo: él juega en Challenger EUW y tú en otro elo; compara hábitos (tiempos, decisiones), "
         "no números absolutos de daño.", ""]

    # diferencias más grandes (en desviaciones estándar de la referencia)
    difs = []
    for fase, k, txt in METRICAS:
        my, mr = media(yo, k), media(ref, k)
        if my is None or mr is None or my == mr:
            continue
        sr = desv(ref, k) or desv(yo, k) or max(abs(mr), 1) * 0.25
        z = (my - mr) / sr
        peor = z > 0 if k in INVERTIDAS else z < 0
        difs.append((abs(z), fase, txt, my, mr, peor))
    difs.sort(reverse=True)
    L += ["## Las 5 diferencias más grandes", ""]
    for z, fase, txt, my, mr, peor in difs[:5]:
        L.append(f"- **{txt}** ({fase}): tú {fmt(my)} vs {a.nombre_ref} {fmt(mr)} "
                 f"→ {'peor' if peor else 'mejor'} ({z:.1f} desviaciones)")
    L.append("")

    L += ["## Tabla completa", "", f"| Fase | Métrica | Tú | {a.nombre_ref} | Diferencia |", "|---|---|---|---|---|"]
    for fase, k, txt in METRICAS:
        my, mr = media(yo, k), media(ref, k)
        d = (my - mr) if my is not None and mr is not None else None
        L.append(f"| {fase} | {txt} | {fmt(my)} | {fmt(mr)} | {fmt(d)} |")
    L.append("")

    def top(rs, k, n=3, f=lambda x: x):
        c = Counter(r[k] for r in rs if r.get(k))
        tot = sum(c.values()) or 1
        return ", ".join(f"{f(x)} {100*v/tot:.0f}%" for x, v in c.most_common(n)) or "-"

    hech = lambda t: " + ".join(n_hech.get(x, str(x)) for x in t)
    L += ["## Elecciones", "", f"| | Tú | {a.nombre_ref} |", "|---|---|---|",
          f"| Keystone | {top(yo, 'keystone', f=lambda x: n_runas.get(x, x))} | {top(ref, 'keystone', f=lambda x: n_runas.get(x, x))} |",
          f"| Árbol secundario | {top(yo, 'arbol_sec', f=lambda x: n_runas.get(x, x))} | {top(ref, 'arbol_sec', f=lambda x: n_runas.get(x, x))} |",
          f"| Hechizos | {top(yo, 'hechizos', f=hech)} | {top(ref, 'hechizos', f=hech)} |",
          f"| 1er legendario | {top(yo, 'item1', f=nom)} | {top(ref, 'item1', f=nom)} |",
          f"| 2º legendario | {top(yo, 'item2', f=nom)} | {top(ref, 'item2', f=nom)} |",
          f"| Botas | {top(yo, 'botas', f=nom)} | {top(ref, 'botas', f=nom)} |",
          f"| Habilidades 1–3 | {top(yo, 'habilidades_1_3')} | {top(ref, 'habilidades_1_3')} |", ""]

    base = Path(a.yo)
    nombre = f"comparacion_{a.campeon.lower()}_{(rol or 'todos').lower()}"
    (base / f"{nombre}.md").write_text("\n".join(L), encoding="utf-8")
    campos = sorted({k for r in yo + ref for k in r})
    with open(base / f"{nombre}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["jugador"] + campos)
        w.writeheader()
        for quien, rs in (("yo", yo), (a.nombre_ref, ref)):
            for r in rs:
                w.writerow({"jugador": quien, **{k: (" + ".join(map(str, v)) if isinstance(v, tuple) else v)
                                                for k, v in r.items()}})
    print(f"Listo: {base / (nombre + '.md')} y .csv")


if __name__ == "__main__":
    main()
