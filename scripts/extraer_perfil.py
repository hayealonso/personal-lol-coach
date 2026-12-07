#!/usr/bin/env python3
"""
Resume tus partidas descargadas (datos_lol/) en un solo archivo compacto,
datos_lol/perfil_features.json, con lo necesario para analizar tu juego:

  - por partida: campeón, rol, resultado, stats finales, "challenges" de Riot,
    rival de línea y sus stats, composiciones, runas, hechizos e items
  - del timeline: oro/XP/CS tuyo y del rival minuto a minuto, tu posición por
    minuto, tus muertes y kills (minuto, posición, quién participó), objetivos,
    orden de compras y de habilidades, y wards

No usa internet. Uso:
    python extraer_perfil.py
    python extraer_perfil.py --datos datos_top/Gwen --campeon Gwen   (jugadores top)
"""
import argparse
import json
import sys
from pathlib import Path


def resumen_partida(m, tl, puuid=None, campeon=None):
    info = m["info"]
    parts = info["participants"]
    if campeon:
        yo = next((x for x in parts if x.get("championName", "").lower() == campeon.lower()), None)
    else:
        yo = next((x for x in parts if x.get("puuid") == puuid), None)
    if not yo:
        return None
    puuid = yo["puuid"]
    rival = next((x for x in parts if yo.get("teamPosition") and x.get("teamPosition") == yo["teamPosition"]
                  and x["teamId"] != yo["teamId"]), None)
    campos = ["championName", "teamPosition", "win", "kills", "deaths", "assists", "totalMinionsKilled",
              "neutralMinionsKilled", "goldEarned", "totalDamageDealtToChampions", "totalDamageTaken",
              "damageSelfMitigated", "totalHeal", "visionScore", "wardsPlaced", "wardsKilled",
              "detectorWardsPlaced", "firstBloodKill", "firstBloodAssist", "firstTowerKill",
              "turretKills", "dragonKills", "baronKills", "champLevel", "timeCCingOthers",
              "totalTimeSpentDead", "longestTimeSpentLiving", "largestKillingSpree", "largestMultiKill",
              "summoner1Id", "summoner2Id", "teamId", "individualPosition", "totalDamageDealt",
              "damageDealtToObjectives", "damageDealtToTurrets", "physicalDamageDealtToChampions",
              "magicDamageDealtToChampions", "trueDamageDealtToChampions", "spell1Casts", "spell2Casts",
              "spell3Casts", "spell4Casts", "summonerLevel"]
    sel = lambda x: {k: x.get(k) for k in campos} if x else None
    r = {
        "matchId": m["metadata"]["matchId"],
        "creacion": info.get("gameCreation"),
        "duracion_s": info.get("gameDuration"),
        "cola": info.get("queueId"),
        "version": info.get("gameVersion"),
        "yo": sel(yo),
        "yo_items": [yo.get(f"item{i}") for i in range(7)],
        "yo_runas": yo.get("perks"),
        "yo_challenges": yo.get("challenges"),
        "rival": sel(rival),
        "rival_challenges": (rival or {}).get("challenges"),
        "aliados": [x["championName"] for x in parts if x["teamId"] == yo["teamId"] and x is not yo],
        "enemigos": [x["championName"] for x in parts if x["teamId"] != yo["teamId"]],
        "equipos": [{"teamId": t["teamId"], "win": t["win"], "objetivos": t.get("objectives")}
                    for t in info.get("teams", [])],
        "remake": any(x.get("gameEndedInEarlySurrender") for x in parts),
        "surrender": any(x.get("gameEndedInSurrender") for x in parts),
    }
    if not tl:
        return r
    pid = {p["puuid"]: p["participantId"] for p in tl["info"].get("participants", [])}
    campeon_de = {pid.get(x["puuid"]): x["championName"] for x in parts}
    equipo_de = {pid.get(x["puuid"]): x["teamId"] for x in parts}
    a = pid.get(puuid)
    b = pid.get(rival["puuid"]) if rival else None
    serie = {"oro": [], "xp": [], "cs": [], "nivel": [], "pos": [],
             "r_oro": [], "r_xp": [], "r_cs": [], "r_nivel": [], "equipo_oro": [], "enemigo_oro": []}
    muertes, kills, objetivos, compras, habilidades, wards = [], [], [], [], [], []
    for f in tl["info"]["frames"]:
        pf = f["participantFrames"]
        fa = pf.get(str(a), {})
        serie["oro"].append(fa.get("totalGold"))
        serie["xp"].append(fa.get("xp"))
        serie["cs"].append(fa.get("minionsKilled", 0) + fa.get("jungleMinionsKilled", 0))
        serie["nivel"].append(fa.get("level"))
        p = fa.get("position") or {}
        serie["pos"].append([p.get("x"), p.get("y")])
        if b:
            fb = pf.get(str(b), {})
            serie["r_oro"].append(fb.get("totalGold"))
            serie["r_xp"].append(fb.get("xp"))
            serie["r_cs"].append(fb.get("minionsKilled", 0) + fb.get("jungleMinionsKilled", 0))
            serie["r_nivel"].append(fb.get("level"))
        serie["equipo_oro"].append(sum(v.get("totalGold", 0) for k, v in pf.items()
                                       if equipo_de.get(int(k)) == equipo_de.get(a)))
        serie["enemigo_oro"].append(sum(v.get("totalGold", 0) for k, v in pf.items()
                                        if equipo_de.get(int(k)) != equipo_de.get(a)))
        for e in f.get("events", []):
            t = e.get("type")
            s = round(e.get("timestamp", 0) / 1000)
            if t == "CHAMPION_KILL":
                pos = e.get("position") or {}
                d = {"t": s, "x": pos.get("x"), "y": pos.get("y"),
                     "asesino": campeon_de.get(e.get("killerId"), "estructura/neutral"),
                     "victima": campeon_de.get(e.get("victimId")),
                     "asistentes": [campeon_de.get(i) for i in e.get("assistingParticipantIds", [])],
                     "bounty": e.get("bounty"), "shutdown": e.get("shutdownBounty")}
                if e.get("victimId") == a:
                    d["oro_yo"] = fa.get("totalGold")
                    muertes.append(d)
                elif e.get("killerId") == a or a in e.get("assistingParticipantIds", []):
                    d["fui_asesino"] = e.get("killerId") == a
                    kills.append(d)
            elif t == "ELITE_MONSTER_KILL":
                objetivos.append({"t": s, "tipo": e.get("monsterSubType") or e.get("monsterType"),
                                  "equipo": e.get("killerTeamId"), "yo": e.get("killerId") == a
                                  or a in e.get("assistingParticipantIds", [])})
            elif t == "BUILDING_KILL":
                objetivos.append({"t": s, "tipo": e.get("buildingType") + ":" + str(e.get("towerType")),
                                  "carril": e.get("laneType"), "equipo_destruido": e.get("teamId"),
                                  "yo": e.get("killerId") == a or a in e.get("assistingParticipantIds", [])})
            elif t == "TURRET_PLATE_DESTROYED":
                objetivos.append({"t": s, "tipo": "PLACA", "carril": e.get("laneType"),
                                  "equipo_destruido": e.get("teamId"), "yo": e.get("killerId") == a})
            elif e.get("participantId") == a and t in ("ITEM_PURCHASED", "ITEM_SOLD", "ITEM_UNDO"):
                compras.append({"t": s, "tipo": t, "item": e.get("itemId") or e.get("beforeId")})
            elif e.get("participantId") == a and t == "SKILL_LEVEL_UP":
                habilidades.append({"t": s, "slot": e.get("skillSlot")})
            elif t == "WARD_PLACED" and e.get("creatorId") == a:
                wards.append({"t": s, "tipo": e.get("wardType"), "accion": "puesta"})
            elif t == "WARD_KILL" and e.get("killerId") == a:
                wards.append({"t": s, "tipo": e.get("wardType"), "accion": "destruida"})
    r.update({"serie": serie, "muertes": muertes, "kills": kills, "objetivos": objetivos,
              "compras": compras, "habilidades": habilidades, "wards": wards})
    return r


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--datos", default="datos_lol")
    p.add_argument("--campeon", default=None,
                   help="Para partidas de otros (ej. datos_top/Gwen): analiza a quien jugó este campeón")
    a = p.parse_args()
    d = Path(a.datos)
    puuid = None
    if not a.campeon:
        if not (d / "cuenta.json").exists():
            sys.exit(f"No encuentro {d / 'cuenta.json'}. Corre antes descargar_perfil.py.")
        puuid = json.loads((d / "cuenta.json").read_text(encoding="utf-8"))["puuid"]
    salida = []
    archivos = sorted((d / "partidas").glob("*.json"))
    for i, f in enumerate(archivos, 1):
        m = json.loads(f.read_text(encoding="utf-8"))
        ft = d / "timelines" / f.name
        tl = json.loads(ft.read_text(encoding="utf-8")) if ft.exists() else None
        r = resumen_partida(m, tl, puuid, a.campeon)
        if r:
            salida.append(r)
        if i % 100 == 0:
            print(f"  {i}/{len(archivos)}")
    destino = d / "perfil_features.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mb = destino.stat().st_size / 1e6
    print(f"Listo: {len(salida)} partidas en {destino} ({mb:.1f} MB).")


if __name__ == "__main__":
    main()
