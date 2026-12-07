#!/usr/bin/env python3
"""
Descarga partidas de jugadores Challenger / Grandmaster que juegan un campeón
(por defecto Gwen), con su detalle y timeline, para usarlas como referencia.

Cómo elige las partidas:
  1. Lista los jugadores de Challenger y Grandmaster de cada región (league-v4).
  2. Mira cuánta maestría tiene cada uno con el campeón (champion-mastery-v4)
     y se queda con los que más lo juegan.
  3. Revisa sus partidas recientes de Solo/Dúo (match-v5) y guarda las que
     tienen ese campeón, con su timeline.

Solo usa la API oficial de Riot y Data Dragon (datos estáticos oficiales).
Necesita estar en la misma carpeta que descargar_perfil.py.

Uso:
    python descargar_top.py --campeon Gwen --regiones las,kr --partidas 300

Se puede cortar y volver a lanzar: no repite lo ya descargado.
"""
import argparse
import csv
import getpass
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path

from descargar_perfil import REGIONES, Riot, guardar_json

PLATAFORMAS = {
    "lan": "la1", "las": "la2", "na": "na1", "br": "br1",
    "euw": "euw1", "eune": "eun1", "tr": "tr1", "ru": "ru", "me": "me1",
    "kr": "kr", "jp": "jp1", "oce": "oc1", "sg": "sg2", "tw": "tw2", "vn": "vn2",
}
LIGAS = {
    "challenger": "challengerleagues",
    "grandmaster": "grandmasterleagues",
    "master": "masterleagues",
}
UA = {"User-Agent": "personal-lol-coach/1.0"}


def en_paralelo(funcion, elementos):
    """Corre funcion(e) para cada elemento en hilos aparte, sin bloquear Ctrl+C."""
    resultados = [None] * len(elementos)

    def correr(i, e):
        resultados[i] = funcion(e)

    hilos = [threading.Thread(target=correr, args=(i, e), daemon=True) for i, e in enumerate(elementos)]
    for h in hilos:
        h.start()
    while any(h.is_alive() for h in hilos):
        time.sleep(0.5)  # el hilo principal queda libre para recibir Ctrl+C
    return resultados


def leer_clave():
    if os.environ.get("RIOT_API_KEY"):
        print("Usando la clave de la variable RIOT_API_KEY.")
        clave = os.environ["RIOT_API_KEY"]
    else:
        clave = getpass.getpass("Pega tu clave de la API de Riot (no se verá): ")
    clave = "".join(c for c in clave if c.isprintable() and not c.isspace())
    if not clave.startswith("RGAPI-") or len(clave) < 40:
        sys.exit('La clave no se leyó bien. En PowerShell usa:  $env:RIOT_API_KEY = "RGAPI-..."')
    return clave


def id_campeon(nombre):
    """Busca el id numérico del campeón en Data Dragon (oficial de Riot)."""
    def bajar(url):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    version = bajar("https://ddragon.leagueoflegends.com/api/versions.json")[0]
    datos = bajar(f"https://ddragon.leagueoflegends.com/cdn/{version}/data/en_US/champion.json")["data"]
    for c in datos.values():
        if c["id"].lower() == nombre.lower() or c["name"].lower() == nombre.lower():
            return int(c["key"]), c["id"]
    sys.exit(f"No encontré el campeón '{nombre}' en Data Dragon.")


def jugadores_top(riot, plataforma, ligas):
    jugadores = []
    for liga in ligas:
        datos = riot.get(f"https://{plataforma}.api.riotgames.com/lol/league/v4/"
                         f"{LIGAS[liga]}/by-queue/RANKED_SOLO_5x5")
        for e in datos.get("entries", []):
            puuid = e.get("puuid")
            if not puuid and e.get("summonerId"):  # respaldo para respuestas antiguas
                s = riot.get(f"https://{plataforma}.api.riotgames.com/lol/summoner/v4/"
                             f"summoners/{e['summonerId']}", permitir_404=True)
                puuid = s and s.get("puuid")
            if puuid:
                jugadores.append({"puuid": puuid, "liga": liga, "lp": e.get("leaguePoints", 0)})
    return jugadores


def main():
    p = argparse.ArgumentParser(description="Partidas de alto elo con un campeón.")
    p.add_argument("--campeon", default="Gwen")
    p.add_argument("--regiones", default="las,kr", help="Separadas por coma, ej. las,kr,euw")
    p.add_argument("--ligas", default="challenger,grandmaster", help="challenger,grandmaster,master")
    p.add_argument("--partidas", type=int, default=300, help="Partidas a juntar en total (por defecto 300)")
    p.add_argument("--min-maestria", type=int, default=100000,
                   help="Puntos de maestría mínimos con el campeón (por defecto 100000)")
    p.add_argument("--dias", type=int, default=120, help="Solo partidas de los últimos N días (por defecto 120)")
    p.add_argument("--salida", default="datos_top")
    p.add_argument("--solo-jugadores", action="store_true",
                   help="No buscar en Challenger/GM: usar solo los de --jugadores")
    p.add_argument("--rol", default="", help="Guardar solo partidas donde el campeón jugó este rol: TOP, MIDDLE, JUNGLE, BOTTOM, UTILITY")
    p.add_argument("--jugadores", default="",
                   help='Jugadores concretos a incluir primero, "Nombre#TAG@region" separados por coma')
    a = p.parse_args()

    regiones = [r.strip().lower() for r in a.regiones.split(",") if r.strip()]
    for r in regiones:
        if r not in PLATAFORMAS:
            sys.exit(f"Región desconocida: {r}. Opciones: {', '.join(sorted(PLATAFORMAS))}")
    ligas = [l.strip().lower() for l in a.ligas.split(",") if l.strip()]
    for l in ligas:
        if l not in LIGAS:
            sys.exit(f"Liga desconocida: {l}. Opciones: {', '.join(LIGAS)}")

    champ_id, champ_nombre = id_campeon(a.campeon)
    print(f"Campeón: {champ_nombre} (id {champ_id})")
    riot = Riot(leer_clave())

    salida = Path(a.salida) / champ_nombre
    d_p, d_t = salida / "partidas", salida / "timelines"
    d_p.mkdir(parents=True, exist_ok=True)
    d_t.mkdir(parents=True, exist_ok=True)
    f_jug = salida / "jugadores.json"
    f_rev = salida / "revisadas.json"   # partidas ya miradas que no tenían al campeón
    revisadas = set(json.loads(f_rev.read_text())) if f_rev.exists() else set()

    # 1-2. Jugadores top con maestría alta (se guarda para no repetirlo)
    if a.solo_jugadores:
        if not a.jugadores:
            sys.exit("--solo-jugadores necesita --jugadores.")
        candidatos = []
    elif f_jug.exists():
        candidatos = json.loads(f_jug.read_text())
        print(f"Usando {len(candidatos)} jugadores ya seleccionados ({f_jug}).")
    else:
        def maestria_region(reg):
            plat = PLATAFORMAS[reg]
            jug = jugadores_top(riot, plat, ligas)
            print(f"{reg.upper()}: {len(jug)} jugadores en {', '.join(ligas)}. Revisando maestría...")
            elegidos = []
            for i, j in enumerate(jug, 1):
                m = riot.get(f"https://{plat}.api.riotgames.com/lol/champion-mastery/v4/champion-masteries/"
                             f"by-puuid/{j['puuid']}/by-champion/{champ_id}", permitir_404=True)
                pts = (m or {}).get("championPoints", 0)
                if pts >= a.min_maestria:
                    elegidos.append({**j, "region": reg, "maestria": pts})
                if i % 100 == 0:
                    print(f"  {reg.upper()} {i}/{len(jug)}")
            return elegidos

        # cada región tiene su propio límite en Riot: se revisan en paralelo
        candidatos = []
        for r in en_paralelo(maestria_region, regiones):
            candidatos.extend(r)
        candidatos.sort(key=lambda c: c["maestria"], reverse=True)
        guardar_json(f_jug, candidatos)
        print(f"{len(candidatos)} jugadores con {a.min_maestria:,}+ puntos de maestría.")
    # Jugadores pedidos a mano: van primero, aunque no estén en Challenger/GM
    import urllib.parse
    extra = []
    for txt in [x.strip() for x in a.jugadores.split(",") if x.strip()]:
        if "#" not in txt or "@" not in txt:
            sys.exit(f'Formato de --jugadores: "Nombre#TAG@region" (recibí: {txt})')
        rid, reg = txt.rsplit("@", 1)
        reg = reg.lower()
        if reg not in PLATAFORMAS:
            sys.exit(f"Región desconocida en --jugadores: {reg}")
        nombre, tag = rid.rsplit("#", 1)
        cta = riot.get(f"https://{REGIONES[reg][0]}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/"
                       f"{urllib.parse.quote(nombre)}/{urllib.parse.quote(tag)}", permitir_404=True)
        if not cta:
            print(f"No encontré a {rid} en {reg.upper()}; lo salto.")
            continue
        m = riot.get(f"https://{PLATAFORMAS[reg]}.api.riotgames.com/lol/champion-mastery/v4/champion-masteries/"
                     f"by-puuid/{cta['puuid']}/by-champion/{champ_id}", permitir_404=True)
        extra.append({"puuid": cta["puuid"], "liga": f"elegido ({rid})", "lp": 0, "region": reg,
                      "maestria": (m or {}).get("championPoints", 0)})
        print(f"Incluyo a {rid} ({extra[-1]['maestria']:,} pts de maestría).")
    vistos = {e["puuid"] for e in extra}
    candidatos = extra + [c for c in candidatos if c["puuid"] not in vistos]

    if not candidatos:
        sys.exit("Ningún jugador supera la maestría mínima. Prueba con --min-maestria más bajo.")

    # 3. Partidas recientes de esos jugadores que incluyan al campeón
    desde = int(time.time()) - a.dias * 86400
    rol = a.rol.upper().replace("MID", "MIDDLE").replace("MIDDLEDLE", "MIDDLE")
    tengo = {f.stem for f in d_p.glob("*.json")}
    print(f"Ya tienes {len(tengo)} partidas. Buscando hasta {a.partidas}...")
    lock = threading.Lock()
    en_curso = set()
    conocidos = {c["puuid"] for c in candidatos}

    def buscar(grupo):
        for c in grupo:
            if len(tengo) >= a.partidas:
                return
            base = f"https://{REGIONES[c['region']][1]}.api.riotgames.com"
            ids = riot.get(f"{base}/lol/match/v5/matches/by-puuid/{c['puuid']}/ids"
                           f"?queue=420&startTime={desde}&count=100") or []
            nuevas = 0
            for mid in ids:
                if len(tengo) >= a.partidas:
                    break
                with lock:
                    if mid in tengo or mid in revisadas or mid in en_curso:
                        continue
                    en_curso.add(mid)
                m = riot.get(f"{base}/lol/match/v5/matches/{mid}", permitir_404=True)
                jugadores_champ = [x for x in (m or {}).get("info", {}).get("participants", [])
                                   if x.get("championId") == champ_id]
                if a.solo_jugadores:  # solo partidas donde el campeón lo jugó la persona pedida
                    jugadores_champ = [x for x in jugadores_champ if x.get("puuid") == c["puuid"]]
                if not jugadores_champ:
                    with lock:
                        revisadas.add(mid)  # sin el campeón: no se vuelve a mirar
                    continue
                if rol and not any(x.get("teamPosition") == rol for x in jugadores_champ):
                    continue  # otro rol: se salta, pero puede servir en otra corrida sin --rol
                tl = riot.get(f"{base}/lol/match/v5/matches/{mid}/timeline", permitir_404=True)
                if not tl:
                    with lock:
                        revisadas.add(mid)
                    continue
                # quien juega el campeón en una partida de alto elo también es buen candidato
                for x in m["info"]["participants"]:
                    if (not a.solo_jugadores and x.get("championId") == champ_id and x.get("puuid")
                            and (not rol or x.get("teamPosition") == rol)):
                        with lock:
                            if x["puuid"] not in conocidos:
                                conocidos.add(x["puuid"])
                                grupo.append({"puuid": x["puuid"], "liga": "descubierto en partida",
                                              "lp": 0, "region": c["region"], "maestria": 0})
                guardar_json(d_p / f"{mid}.json", m)
                guardar_json(d_t / f"{mid}.json", tl)
                with lock:
                    tengo.add(mid)
                nuevas += 1
            with lock:
                guardar_json(f_rev, sorted(revisadas))
                print(f"  {c['region'].upper()} {c['liga']} ({c['maestria']:,} pts): +{nuevas}  -> total {len(tengo)}")

    # agrupar por servidor de partidas (americas, asia, europe, sea) y buscar en paralelo
    grupos = {}
    for c in candidatos:
        grupos.setdefault(REGIONES[c["region"]][1], []).append(c)
    en_paralelo(buscar, list(grupos.values()))

    # 4. Índice: una fila por partida con los datos del jugador del campeón
    filas = []
    for f in sorted(d_p.glob("*.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        info = m["info"]
        for x in info["participants"]:
            if x.get("championId") != champ_id:
                continue
            dur = info.get("gameDuration", 0) / 60 or 1
            cs = x.get("totalMinionsKilled", 0) + x.get("neutralMinionsKilled", 0)
            rival = next((y["championName"] for y in info["participants"]
                          if y.get("teamPosition") == x.get("teamPosition") and y["teamId"] != x["teamId"]), "")
            filas.append({
                "match_id": m["metadata"]["matchId"],
                "parche": ".".join(str(info.get("gameVersion", "")).split(".")[:2]),
                "duracion_min": round(dur, 1),
                "rol": x.get("teamPosition"), "rival": rival,
                "victoria": x.get("win"),
                "kills": x.get("kills"), "muertes": x.get("deaths"), "asistencias": x.get("assists"),
                "cs_min": round(cs / dur, 2), "oro": x.get("goldEarned"),
                "dano_campeones": x.get("totalDamageDealtToChampions"), "vision": x.get("visionScore"),
                "items": " ".join(str(x.get(f"item{i}", 0)) for i in range(6)),
            })
    if filas:
        with open(salida / "resumen.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)
    print(f"\nListo. {len(filas)} partidas de {champ_nombre} en '{salida}'. Resumen: {salida / 'resumen.csv'}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrumpido. Vuelve a lanzarlo para continuar donde quedó.")
        os._exit(1)
