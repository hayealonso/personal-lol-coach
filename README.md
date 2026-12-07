# Personal LoL Coach

Proyecto personal, privado y **no comercial** de análisis de mis propias partidas de League of Legends.

## Qué hace

1. Descarga mi historial de partidas clasificatorias y sus timelines desde la **API oficial de Riot Games**.
2. Descarga partidas de jugadores Challenger y Grandmaster con los mismos campeones y rol.
3. Compara mis estadísticas por minuto (oro, CS, XP, posicionamiento, objetivos) con esos benchmarks.
4. Entrena un modelo de machine learning que sugiere qué mejorar en cada etapa de la partida. El análisis se hace **después de jugar**, nunca en tiempo real.

## Alcance

- Uso exclusivamente personal. No se publica, no se vende y no tiene otros usuarios.
- Solo usa la API oficial de Riot: `account-v1`, `match-v5` (partidas y timelines) y `league-v4`.
- No usa scraping de sitios de terceros, ni el cliente del juego, ni información oculta.
- Las claves de la API nunca se guardan en este repositorio.

## Uso

```bash
python scripts/descargar_perfil.py --riot-id "Nombre#TAG" --region las
```

### Curvas de poder por minuto

Idea del video "The math behind champion scaling" (MachineLoLing): comparar igual con igual, minuto a minuto, en vez de mirar el winrate según la duración.

```bash
python scripts/estados_partida.py --datos datos_lol          # tabla de estados por minuto (estados.csv)
python scripts/curvas_poder.py --fuente "Tú=datos_lol" --fuente "Challenger/GM=datos_top/Gwen" --fuente "Sol1XD=datos_sol"
```

`curvas_poder.py` genera `curvas/curvas_poder.md` con la diferencia de oro con el rival de línea, el ritmo de oro del equipo, el winrate a la par por minuto y las ventanas de poder por rival. No llama a la API de Riot.

El script pide la clave de Riot por teclado (o la lee de la variable `RIOT_API_KEY`). Solo usa la librería estándar de Python.

---

Personal LoL Coach isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
