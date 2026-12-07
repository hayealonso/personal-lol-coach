#!/usr/bin/env python3
"""
Tabla de estados de partida minuto a minuto, a partir de los JSON de partidas
y timelines que bajan descargar_perfil.py y descargar_top.py.

Genera una fila por partida, equipo y minuto con:
  - oro, XP y CS del equipo y del rival, y sus diferencias
  - asesinatos, dragones, larvas, Heraldo, Barón, Atakhan, torres e
    inhibidores acumulados hasta ese minuto, de cada lado
  - si ese equipo ganó la partida
  - el campeón de mid de cada lado

Es la base de curvas_poder.py (y de un futuro modelo de probabilidad de
victoria). No llama a ninguna API: solo lee archivos ya descargados.

Uso:
    python estados_partida.py --datos datos_lol
    python estados_partida.py --datos datos_top/Gwen --salida estados_top.csv
"""
import argparse
import csv
import json
import sys
from pathlib import Path

# monsterType del evento ELITE_MONSTER_KILL -> nombre de columna
MONSTRUOS = {
    "DRAGON": "dragones",
    "HORDE": "larvas",
    "RIFTHERALD": "heraldos",
    "BARON_NASHOR": "barones",
    "ATAKHAN": "atakhan",
}
CONTADORES = ["asesinatos", *MONSTRUOS.values(), "torres", "inhibidores"]
MIN_DURACION_S = 900  # descarta remakes y partidas de menos de 15 minutos


def cs(pf):
    return pf.get("minionsKilled", 0) + pf.get("jungleMinionsKilled", 0)


def leer_partida(f_partida, f_timeline):
    """Devuelve (partida, timeline) o None si falta algo o no se puede leer."""
    if not f_timeline.exists():
        return None
    try:
        m = json.loads(f_partida.read_text(encoding="utf-8"))
        tl = json.loads(f_timeline.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if m.get("info", {}).get("gameDuration", 0) < MIN_DURACION_S:
        return None
    if not tl.get("info", {}).get("frames"):
        return None
    return m, tl


def recorrer(carpeta):
    """Itera (id, partida, timeline) de una carpeta con partidas/ y timelines/."""
    carpeta = Path(carpeta)
    for f in sorted((carpeta / "partidas").glob("*.json")):
        par = leer_partida(f, carpeta / "timelines" / f.name)
        if par:
            yield f.stem, par[0], par[1]


def ids_timeline(m, tl):
    """puuid -> participantId del timeline (1-10)."""
    pid = {p["puuid"]: p["participantId"] for p in tl["info"].get("participants", [])}
    if not pid:  # timelines antiguos: mismo orden que la partida
        pid = {p["puuid"]: i + 1 for i, p in enumerate(m["info"]["participants"])}
    return pid


def estados(m, tl):
    """Lista de dicts, uno por equipo y minuto."""
    info = m["info"]
    parts = info["participants"]
    pid = ids_timeline(m, tl)
    equipo_de = {pid[p["puuid"]]: p["teamId"] for p in parts if p["puuid"] in pid}
    gano = {p["teamId"]: bool(p["win"]) for p in parts}
    mid = {p["teamId"]: p["championName"] for p in parts if p.get("teamPosition") == "MIDDLE"}
    otro = {100: 200, 200: 100}

    acum = {t: dict.fromkeys(CONTADORES, 0) for t in (100, 200)}
    filas = []
    for minuto, frame in enumerate(tl["info"]["frames"]):
        # los eventos de este frame ocurrieron durante el minuto que termina aquí
        for e in frame.get("events", []):
            tipo = e.get("type")
            if tipo == "CHAMPION_KILL":
                t = equipo_de.get(e.get("killerId"))
                if t:
                    acum[t]["asesinatos"] += 1
            elif tipo == "ELITE_MONSTER_KILL":
                col = MONSTRUOS.get(e.get("monsterType"))
                t = e.get("killerTeamId")
                if col and t in acum:
                    acum[t][col] += 1
            elif tipo == "BUILDING_KILL":
                # teamId es el equipo DUEÑO del edificio destruido
                t = otro.get(e.get("teamId"))
                if t:
                    if e.get("buildingType") == "TOWER_BUILDING":
                        acum[t]["torres"] += 1
                    elif e.get("buildingType") == "INHIBITOR_BUILDING":
                        acum[t]["inhibidores"] += 1

        pf = frame.get("participantFrames", {})
        tot = {t: {"oro": 0, "xp": 0, "cs": 0} for t in (100, 200)}
        for k, v in pf.items():
            t = equipo_de.get(int(k))
            if t:
                tot[t]["oro"] += v.get("totalGold", 0)
                tot[t]["xp"] += v.get("xp", 0)
                tot[t]["cs"] += cs(v)
        for t in (100, 200):
            r = {
                "partida": info.get("gameId") or m.get("metadata", {}).get("matchId"),
                "parche": ".".join(str(info.get("gameVersion", "")).split(".")[:2]),
                "duracion_min": round(info["gameDuration"] / 60, 1),
                "equipo": t,
                "minuto": minuto,
                "gano": int(gano.get(t, False)),
                "mid": mid.get(t, ""),
                "mid_rival": mid.get(otro[t], ""),
                "oro": tot[t]["oro"], "oro_rival": tot[otro[t]]["oro"],
                "xp": tot[t]["xp"], "xp_rival": tot[otro[t]]["xp"],
                "cs": tot[t]["cs"], "cs_rival": tot[otro[t]]["cs"],
            }
            r["dif_oro"] = r["oro"] - r["oro_rival"]
            r["dif_xp"] = r["xp"] - r["xp_rival"]
            for c in CONTADORES:
                r[c] = acum[t][c]
                r[c + "_rival"] = acum[otro[t]][c]
            filas.append(r)
    return filas


def main():
    p = argparse.ArgumentParser(description="Tabla de estados de partida por minuto.")
    p.add_argument("--datos", default="datos_lol", help="Carpeta con partidas/ y timelines/")
    p.add_argument("--salida", default="", help="CSV de salida (por defecto <datos>/estados.csv)")
    a = p.parse_args()

    filas, n = [], 0
    for _, m, tl in recorrer(a.datos):
        try:
            filas.extend(estados(m, tl))
            n += 1
        except (KeyError, TypeError):
            continue
    if not filas:
        sys.exit(f"No encontré partidas con timeline de 15+ minutos en {a.datos}.")
    salida = Path(a.salida) if a.salida else Path(a.datos) / "estados.csv"
    with open(salida, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
    print(f"Listo: {salida} ({n} partidas, {len(filas)} filas).")


if __name__ == "__main__":
    main()
