#!/usr/bin/env python3
"""
Descarga tu historial de League of Legends desde la API oficial de Riot:
detalle de cada partida (match-v5) y su timeline minuto a minuto.

Solo usa la librería estándar de Python (3.8+). No hace falta instalar nada.

Uso:
    python descargar_perfil.py --riot-id "Nombre#TAG" --region las

La clave de la API se lee de la variable de entorno RIOT_API_KEY; si no
existe, el script la pide por teclado (sin mostrarla). Nunca se guarda.

Se puede cortar y volver a lanzar: salta las partidas ya descargadas.
"""
import argparse
import csv
import getpass
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

# región del jugador -> (routing de cuentas, routing de partidas)
REGIONES = {
    "lan": ("americas", "americas"),
    "las": ("americas", "americas"),
    "na": ("americas", "americas"),
    "br": ("americas", "americas"),
    "euw": ("europe", "europe"),
    "eune": ("europe", "europe"),
    "tr": ("europe", "europe"),
    "ru": ("europe", "europe"),
    "me": ("europe", "europe"),
    "kr": ("asia", "asia"),
    "jp": ("asia", "asia"),
    "oce": ("americas", "sea"),
    "sg": ("asia", "sea"),
    "tw": ("asia", "sea"),
    "vn": ("asia", "sea"),
}

COLAS = {
    "solo": [420],          # Clasificatoria Solo/Dúo
    "flex": [440],          # Clasificatoria Flexible
    "ranked": [420, 440],
    "todas": [None],        # cualquier cola
}


class Limitador:
    """Respeta los límites de Riot: 20 peticiones/1 s y 100 peticiones/2 min."""

    def __init__(self, ventanas=((20, 1.0), (100, 120.0))):
        self.ventanas = [(n, s, deque()) for n, s in ventanas]

    def esperar(self):
        while True:
            ahora = time.monotonic()
            espera = 0.0
            for n, s, q in self.ventanas:
                while q and ahora - q[0] >= s:
                    q.popleft()
                if len(q) >= n:
                    espera = max(espera, s - (ahora - q[0]) + 0.05)
            if espera <= 0:
                break
            time.sleep(espera)
        ahora = time.monotonic()
        for _, _, q in self.ventanas:
            q.append(ahora)


class Riot:
    def __init__(self, clave):
        self.clave = clave
        self.limitadores = {}  # Riot limita por región: un limitador por host

    def get(self, url, permitir_404=False):
        ultimo_error = None
        host = urllib.parse.urlparse(url).netloc
        limitador = self.limitadores.setdefault(host, Limitador())
        for intento in range(6):
            limitador.esperar()
            req = urllib.request.Request(url, headers={
                "X-Riot-Token": self.clave,
                # Cloudflare bloquea el User-Agent por defecto de urllib (error 1010)
                "User-Agent": "personal-lol-coach/1.0",
                "Accept": "application/json",
            })
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    espera = int(e.headers.get("Retry-After", "10"))
                    print(f"  Límite de Riot alcanzado, espero {espera} s...")
                    time.sleep(espera)
                    continue
                if e.code == 404 and permitir_404:
                    return None
                if e.code == 400:
                    sys.exit(f"Riot respondió 400 (petición inválida): {url.split('?')[0]}. "
                             "Suele ser una clave mal pegada o un Riot ID mal escrito.")
                if e.code in (401, 403):
                    try:
                        detalle = e.read().decode("utf-8", "replace")[:300]
                    except Exception:
                        detalle = ""
                    sys.exit(
                        f"Riot rechazó la petición: HTTP {e.code}.\n"
                        f"  Endpoint: {url.split('?')[0]}\n"
                        f"  Respuesta de Riot: {detalle}\n"
                        f"  Clave usada: {self.clave[:10]}... ({len(self.clave)} caracteres)\n"
                        "Revisa que esa sea la clave nueva (las de desarrollo caducan cada 24 h)."
                    )
                if e.code == 404:
                    sys.exit(f"No encontrado (404): {url.split('?')[0]}")
                if e.code >= 500:
                    time.sleep(2 ** intento)
                    continue
                raise
            except urllib.error.URLError as e:
                ultimo_error = e.reason
                time.sleep(2 ** intento)
        sys.exit(f"Falló varias veces ({ultimo_error}): {url.split('?')[0]}. Revisa tu conexión a internet.")


def guardar_json(ruta, datos):
    tmp = ruta.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ruta)


def main():
    p = argparse.ArgumentParser(description="Descarga tus partidas de LoL desde la API de Riot.")
    p.add_argument("--riot-id", required=True, help='Tu Riot ID, por ejemplo "Nombre#LAS"')
    p.add_argument("--region", required=True, choices=sorted(REGIONES), help="Tu servidor, por ejemplo las")
    p.add_argument("--colas", default="ranked", choices=sorted(COLAS),
                   help="Qué partidas bajar (por defecto: ranked = Solo/Dúo + Flex)")
    p.add_argument("--max", type=int, default=1000, help="Máximo de partidas a revisar (por defecto 1000)")
    p.add_argument("--salida", default="datos_lol", help="Carpeta de salida (por defecto datos_lol)")
    p.add_argument("--sin-timeline", action="store_true", help="No bajar timelines (más rápido)")
    a = p.parse_args()

    if "#" not in a.riot_id:
        sys.exit('El Riot ID debe llevar el tag, por ejemplo "Nombre#LAS".')
    nombre, tag = a.riot_id.rsplit("#", 1)

    if os.environ.get("RIOT_API_KEY"):
        print("Usando la clave de la variable RIOT_API_KEY.")
    clave = os.environ.get("RIOT_API_KEY") or getpass.getpass("Pega tu clave de la API de Riot (no se verá): ")
    # quita espacios y caracteres invisibles (p. ej. Ctrl+V en PowerShell mete \x16)
    clave = "".join(c for c in clave if c.isprintable() and not c.isspace())
    if not clave.startswith("RGAPI-") or len(clave) < 40:
        sys.exit(
            f"La clave no se leyó bien (llegaron {len(clave)} caracteres; debe empezar por RGAPI- "
            "y tener unos 42). En PowerShell, Ctrl+V no funciona en ese campo oculto. "
            "Usa clic derecho para pegar, o define la clave antes de lanzar el script:\n"
            '  $env:RIOT_API_KEY = "RGAPI-..."'
        )

    riot = Riot(clave)
    ruta_cuentas, ruta_partidas = REGIONES[a.region]
    base_cuentas = f"https://{ruta_cuentas}.api.riotgames.com"
    base_partidas = f"https://{ruta_partidas}.api.riotgames.com"

    # 1. PUUID
    cuenta = riot.get(
        f"{base_cuentas}/riot/account/v1/accounts/by-riot-id/"
        f"{urllib.parse.quote(nombre)}/{urllib.parse.quote(tag)}"
    )
    puuid = cuenta["puuid"]
    print(f"Cuenta encontrada: {cuenta.get('gameName')}#{cuenta.get('tagLine')}")

    salida = Path(a.salida)
    d_partidas = salida / "partidas"
    d_timelines = salida / "timelines"
    d_partidas.mkdir(parents=True, exist_ok=True)
    d_timelines.mkdir(parents=True, exist_ok=True)
    guardar_json(salida / "cuenta.json", {
        "gameName": cuenta.get("gameName"), "tagLine": cuenta.get("tagLine"),
        "puuid": puuid, "region": a.region,
        "descargado": datetime.now(timezone.utc).isoformat(),
    })

    # 2. IDs de partidas
    ids = []
    for cola in COLAS[a.colas]:
        inicio = 0
        while inicio < a.max:
            q = {"start": inicio, "count": min(100, a.max - inicio)}
            if cola is not None:
                q["queue"] = cola
            lote = riot.get(f"{base_partidas}/lol/match/v5/matches/by-puuid/{puuid}/ids?"
                            + urllib.parse.urlencode(q))
            if not lote:
                break
            ids.extend(lote)
            inicio += len(lote)
            if len(lote) < q["count"]:
                break
    ids = list(dict.fromkeys(ids))
    print(f"{len(ids)} partidas encontradas. Descargando (se saltan las que ya tienes)...")

    # 3. Detalle y timeline
    sin_timeline = 0
    for i, mid in enumerate(ids, 1):
        f_p = d_partidas / f"{mid}.json"
        f_t = d_timelines / f"{mid}.json"
        if not f_p.exists():
            datos = riot.get(f"{base_partidas}/lol/match/v5/matches/{mid}", permitir_404=True)
            if datos:
                guardar_json(f_p, datos)
        if not a.sin_timeline and not f_t.exists():
            tl = riot.get(f"{base_partidas}/lol/match/v5/matches/{mid}/timeline", permitir_404=True)
            if tl:
                guardar_json(f_t, tl)
            else:
                sin_timeline += 1
        if i % 10 == 0 or i == len(ids):
            print(f"  {i}/{len(ids)}")

    # 4. Resumen en CSV (una fila por partida, solo tus datos)
    filas = []
    for f in sorted(d_partidas.glob("*.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        info = m.get("info", {})
        yo = next((x for x in info.get("participants", []) if x.get("puuid") == puuid), None)
        if not yo:
            continue
        dur_min = info.get("gameDuration", 0) / 60 or 1
        cs = yo.get("totalMinionsKilled", 0) + yo.get("neutralMinionsKilled", 0)
        filas.append({
            "match_id": m["metadata"]["matchId"],
            "fecha": datetime.fromtimestamp(info.get("gameCreation", 0) / 1000).strftime("%Y-%m-%d %H:%M"),
            "cola": info.get("queueId"),
            "parche": ".".join(str(info.get("gameVersion", "")).split(".")[:2]),
            "duracion_min": round(dur_min, 1),
            "campeon": yo.get("championName"),
            "rol": yo.get("teamPosition"),
            "victoria": yo.get("win"),
            "kills": yo.get("kills"), "muertes": yo.get("deaths"), "asistencias": yo.get("assists"),
            "cs": cs, "cs_min": round(cs / dur_min, 2),
            "oro": yo.get("goldEarned"),
            "dano_campeones": yo.get("totalDamageDealtToChampions"),
            "vision": yo.get("visionScore"),
            "tiene_timeline": (d_timelines / f.name).exists(),
        })
    filas.sort(key=lambda r: r["fecha"], reverse=True)
    if filas:
        with open(salida / "resumen.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(filas[0].keys()))
            w.writeheader()
            w.writerows(filas)

    print(f"\nListo. {len(filas)} partidas en '{salida}/'.")
    if sin_timeline:
        print(f"{sin_timeline} partidas no tienen timeline (Riot solo los guarda ~1 año).")
    print(f"Resumen: {salida / 'resumen.csv'}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nInterrumpido. Vuelve a lanzarlo para continuar donde quedó.")
