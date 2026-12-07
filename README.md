# Personal LoL Coach

Proyecto personal, privado y **no comercial** de análisis de mis propias partidas de League of Legends.

## Qué hace

1. Descarga mi historial de partidas clasificatorias y sus timelines desde la **API oficial de Riot Games**.
2. Descarga partidas de jugadores Challenger y Grandmaster con los mismos campeones y rol.
3. Compara mis estadísticas por minuto (oro, CS, XP, posicionamiento, objetivos) con esos benchmarks.
4. Entrena un modelo de machine learning que sugiere qué mejorar en cada etapa de la partida. El análisis se hace **después de jugar**, nunca en tiempo real.

## Alcance

- Uso exclusivamente personal. No se publica, no se vende y no tiene otros usuarios.
- Solo usa la API oficial de Riot: `account-v1`, `match-v5` (partidas y timelines), `league-v4` y `champion-mastery-v4`, más Data Dragon (datos estáticos oficiales de Riot) para nombres de campeones e items.
- No usa scraping de sitios de terceros, ni el cliente del juego, ni información oculta.
- Las claves de la API nunca se guardan en este repositorio.

## Scripts

| Script | Qué hace | Usa internet |
|---|---|---|
| `scripts/descargar_perfil.py` | Baja tus partidas rankeds y sus timelines a `datos_lol/` | Sí (API de Riot) |
| `scripts/extraer_perfil.py` | Resume una carpeta de partidas en `perfil_features.json` | No |
| `scripts/descargar_top.py` | Baja partidas de Challenger/GM (o de jugadores que elijas) con un campeón | Sí (API de Riot) |
| `scripts/analizar_matchups.py` | Estadísticas del campeón contra cada rival (`matchups.md` / `.csv`) | Solo Data Dragon |
| `scripts/comparar_con_referencia.py` | Compara tus partidas con las de un jugador de referencia | Solo Data Dragon |

Todos usan solo la librería estándar de Python: **no hay que instalar paquetes** (nada de `pip install`).

---

# Guía paso a paso para replicarlo (sin saber programar)

Esta guía es para alguien que nunca usó Python ni una terminal. La idea es que la sigas con ayuda de Claude: si algo no sale como dice aquí, copia el mensaje de error y pídele ayuda (al final hay [prompts listos para pegar](#prompts-para-pedirle-ayuda-a-claude)).

Los ejemplos usan Gwen mid porque es el caso para el que se armó, pero sirve para cualquier campeón y rol.

## Qué vas a obtener

- Todas tus rankeds recientes con su timeline minuto a minuto (oro, CS, posición, muertes, compras...).
- Unas cientos de partidas de jugadores Challenger/Grandmaster con tu campeón.
- Una tabla de tu campeón contra cada rival: winrate, diferencia de oro y CS a los 10 y 15 minutos, items más usados.
- Un informe que te compara con un jugador de referencia (por ejemplo un OTP de tu campeón).

## Cuánto tarda

| Paso | Tiempo aproximado |
|---|---|
| Preparar todo (clave, Python, descargar el proyecto) | 15–20 min |
| Descargar tu perfil | ~20 min |
| Descargar partidas de Challenger + Grandmaster | 1 a 1,5 h |
| Descargar a un jugador de referencia | 10–30 min |
| Análisis y comparación | 1–2 min cada uno |

Las descargas son lentas a propósito: Riot limita cuántas consultas por minuto se pueden hacer y los scripts esperan solos cuando llegan al límite. Puedes dejar el PC haciendo otra cosa, pero **no cierres la ventana** (cerrarla con la X detiene la descarga). Si se corta, vuelve a lanzar el mismo comando: sigue donde quedó y no repite lo ya bajado.

## Paso 0. Requisitos

- Un PC con **Windows 10 u 11** (en Mac o Linux funciona igual; más abajo están las diferencias).
- Una cuenta de Riot (la misma con la que juegas LoL).
- Tu **Riot ID** completo, con el tag: por ejemplo `MiNombre#LAS`. Lo ves en el cliente de LoL, arriba a la derecha.
- Tu **servidor**: `las`, `lan`, `na`, `br`, `euw`, `eune`, `kr`, `jp`, `oce`, `tr`, `ru`, `me`, `sg`, `tw` o `vn`.
- Espacio en disco: unos 2–3 GB si haces todo.

## Paso 1. Conseguir la clave de la API de Riot

La clave es lo que permite a los scripts pedirle datos a Riot. Es personal: **no la compartas con nadie, no la pegues en el chat con Claude, no la subas a GitHub y no le saques captura.**

1. Entra a <https://developer.riotgames.com> y haz clic en **Login** con tu cuenta de Riot.
2. Acepta los términos si te los pide.
3. En la página principal (Dashboard) verás **Development API Key**: una clave que empieza con `RGAPI-`. Si dice que expiró, haz clic en **Regenerate API Key**.
4. Deja esa pestaña abierta: la vas a copiar en el paso 5.

Sobre los tipos de clave:

- **Development API Key**: se obtiene al instante pero **caduca cada 24 horas**. Para hacer todo en una tarde, alcanza. Si vuelves otro día, regenérala.
- **Personal API Key**: no caduca, pero hay que pedirla en *Register Product → Personal API Key* y esperar a que Riot la apruebe (pueden tardar días). Solo vale la pena si lo vas a usar seguido.

## Paso 2. Instalar Python

Instálalo **solo desde la página oficial** (no desde otros sitios).

1. Entra a <https://www.python.org/downloads/> y haz clic en el botón amarillo **Download Python 3.x**.
2. Abre el instalador descargado.
3. **Muy importante:** en la primera pantalla marca la casilla **"Add python.exe to PATH"** (abajo) antes de hacer clic en **Install Now**.
4. Espera a que termine y cierra el instalador.

Para comprobarlo, abre PowerShell (tecla Windows, escribe `PowerShell`, Enter) y escribe:

```powershell
python --version
```

Debe responder algo como `Python 3.13.1`. Si en vez de eso se abre la Microsoft Store o dice que no reconoce `python`, mira [Errores comunes](#errores-comunes).

## Paso 3. Descargar el proyecto

No necesitas instalar Git.

1. Entra a <https://github.com/hayealonso/personal-lol-coach>.
2. Haz clic en el botón verde **Code** y luego en **Download ZIP**.
3. Ve a tu carpeta de Descargas, haz clic derecho en `personal-lol-coach-main.zip` → **Extraer todo...**
4. Mueve la carpeta extraída a un lugar fácil, por ejemplo `C:\lol-coach`. Dentro debe estar la carpeta `scripts` y este `README.md`.

> Evita carpetas sincronizadas con OneDrive (como "Documentos" o "Escritorio" en muchos PCs): con miles de archivos chicos se vuelve lento.

## Paso 4. Abrir PowerShell en la carpeta del proyecto

1. Abre la carpeta `C:\lol-coach` en el Explorador de archivos (donde ves `scripts` y `README.md`).
2. Haz clic derecho en un espacio vacío → **Abrir en Terminal** (en Windows 10: Shift + clic derecho → **Abrir la ventana de PowerShell aquí**).
3. Comprueba que estás en el lugar correcto escribiendo:

```powershell
dir scripts
```

Debe listar los archivos `.py`. Todos los comandos que siguen se escriben **en esta misma ventana**.

## Paso 5. Darle la clave a los scripts

En la ventana de PowerShell escribe esto, cambiando el texto entre comillas por tu clave (cópiala de la página de Riot y pégala con **clic derecho** o Ctrl+V):

```powershell
$env:RIOT_API_KEY = "RGAPI-xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
```

y presiona Enter. No muestra nada: es normal.

- Esto dura **solo mientras esa ventana esté abierta**. Si la cierras o abres otra, repite este paso.
- Si la clave caduca (24 h) o la regeneras, repite este paso con la nueva.
- Si no defines la variable, el script te pide la clave con un aviso oculto; en ese aviso pegar con Ctrl+V suele fallar, así que es mejor usar siempre `$env:RIOT_API_KEY`.

## Paso 6. Descargar tus partidas (~20 min)

Cambia el Riot ID y el servidor por los tuyos (las comillas son necesarias por el `#`):

```powershell
python scripts\descargar_perfil.py --riot-id "MiNombre#LAS" --region las
```

Qué esperar:

```
Usando la clave de la variable RIOT_API_KEY.
Cuenta encontrada: MiNombre#LAS
452 partidas encontradas. Descargando (se saltan las que ya tienes)...
  10/452
  20/452
  Límite de Riot alcanzado, espero 87 s...
  ...
Listo. 452 partidas en 'datos_lol/'.
Resumen: datos_lol\resumen.csv
```

Los mensajes de "Límite de Riot alcanzado, espero..." son normales. Al terminar tendrás la carpeta `datos_lol` con `partidas\`, `timelines\`, `cuenta.json` y `resumen.csv` (este último se abre con Excel).

Opciones útiles: `--colas solo` (solo Solo/Dúo), `--max 300` (revisar menos partidas), `--sin-timeline` (más rápido, pero sin minuto a minuto). Riot guarda los timelines solo ~1 año, así que conviene descargar pronto.

## Paso 7. Resumir tus partidas (1 min, sin internet)

```powershell
python scripts\extraer_perfil.py
```

Crea `datos_lol\perfil_features.json`: un solo archivo con lo importante de cada partida (stats, rival de línea, oro/CS por minuto, muertes, compras, wards...). Es el archivo que conviene pasarle a Claude para que analice tu juego.

## Paso 8. Descargar partidas de Challenger y Grandmaster (1 a 1,5 h)

```powershell
python scripts\descargar_top.py --campeon Gwen --rol MIDDLE --regiones las,kr
```

- Busca a los jugadores de Challenger y Grandmaster de esas regiones, se queda con los que tienen mucha maestría con el campeón (100.000+ puntos) y baja sus partidas recientes con ese campeón en ese rol.
- El nombre del campeón va en inglés y sin espacios, como en Data Dragon: `Gwen`, `Ahri`, `LeeSin`, `MonkeyKing` (Wukong).
- Roles: `TOP`, `JUNGLE`, `MIDDLE`, `BOTTOM`, `UTILITY` (support).
- Guarda todo en `datos_top\Gwen\`.

Opciones útiles:

| Opción | Para qué | Por defecto |
|---|---|---|
| `--regiones las,kr,euw` | Servidores donde buscar | `las,kr` |
| `--ligas challenger,grandmaster,master` | Incluir Master si hay pocos jugadores | `challenger,grandmaster` |
| `--partidas 500` | Cuántas partidas juntar en total | `300` |
| `--dias 60` | Solo partidas de los últimos N días (parche más reciente) | `120` |
| `--min-maestria 50000` | Bajar la maestría mínima si encuentra pocos jugadores | `100000` |

## Paso 9. Estadísticas contra cada rival (1–2 min)

```powershell
python scripts\analizar_matchups.py --campeon Gwen --rol MIDDLE
```

Genera `datos_top\Gwen\matchups.md` (para leer) y `matchups.csv` (para Excel): por cada rival, winrate de los jugadores top, diferencia de oro y CS a los 10 y 15 minutos, primer y segundo item, botas, y tus propias partidas contra ese rival. Con `--min 3` muestra también rivales con pocas partidas.

Opcional, para tener el mismo resumen de los jugadores top:

```powershell
python scripts\extraer_perfil.py --datos datos_top\Gwen --campeon Gwen
```

## Paso 10. Compararte con un jugador de referencia

Primero descarga sus partidas. Necesitas su Riot ID y servidor, con el formato `Nombre#TAG@servidor`; si tiene varias cuentas, sepáralas con comas:

```powershell
python scripts\descargar_top.py --solo-jugadores --jugadores "SOL1XD#6XX@euw" --campeon Gwen --rol MIDDLE --salida datos_sol --dias 365
```

`--solo-jugadores` hace que no busque en Challenger/GM sino solo esas cuentas, y que guarde solo las partidas en que esa persona jugó el campeón. Los Riot ID de jugadores conocidos se pueden buscar en sitios como lolpros.gg (solo para consultar el nombre; los datos se bajan siempre de la API oficial).

Después, compara:

```powershell
python scripts\comparar_con_referencia.py --yo datos_lol --ref datos_sol --campeon Gwen --rol MIDDLE --nombre-ref Sol1XD
```

Genera `datos_lol\comparacion_gwen_middle.md` (informe) y `.csv` (una fila por partida): CS, oro y XP a los 5/10/15 minutos, minutos de las primeras vueltas a base, build y cuándo se completa cada item, runas, hechizos, orden de habilidades, tiempo fuera de mid, muertes tempranas, placas, torres y wards. También acepta `--ref datos_top` para compararte con todo el alto elo.

## Paso 11. Pedirle a Claude que lo interprete

Los `.md` se abren con el Bloc de notas o directamente en Claude. Sube a una conversación de Claude:

- `datos_lol\comparacion_gwen_middle.md`
- `datos_top\Gwen\matchups.md`
- si quieres más detalle, `datos_lol\perfil_features.json` (puede pesar varios MB)

y usa el prompt de análisis de la sección siguiente. Estos archivos **no** contienen tu clave, así que se pueden compartir sin problema.

## Actualizar más adelante

Abre PowerShell en la carpeta (paso 4), define la clave de nuevo (paso 5) y vuelve a correr los comandos de los pasos 6 a 10. Solo baja lo nuevo, así que tarda mucho menos. Si cambió el parche, usa `--dias` en el paso 8 para quedarte con partidas recientes.

## Errores comunes

| Lo que ves | Qué significa | Qué hacer |
|---|---|---|
| Se abre la Microsoft Store, o `python : El término 'python' no se reconoce...` | Python no quedó en el PATH | Reinstala Python marcando **Add python.exe to PATH**. Alternativa: usa `py` en vez de `python` en todos los comandos. También puedes desactivar los alias en *Configuración → Aplicaciones → Configuración avanzada → Alias de ejecución de aplicaciones* (apaga los dos de Python). |
| `can't open file ... scripts\descargar_perfil.py` / `No such file or directory` | PowerShell no está en la carpeta del proyecto | Repite el paso 4. `dir scripts` debe mostrar los `.py`. |
| `HTTP 401` o `HTTP 403` con "Revisa que esa sea la clave nueva" | Clave caducada, mal copiada o con espacios | Regenera la clave en developer.riotgames.com y repite el paso 5. Revisa que esté entre comillas y sin espacios extra. |
| `error code: 1010` | Cloudflare bloqueando la conexión | Ya está corregido en la versión actual. Descarga de nuevo el ZIP (paso 3) y copia tus carpetas `datos_*` a la nueva. |
| `Riot respondió 400` | Riot ID mal escrito o clave mal pegada | Revisa el `#TAG` (respeta mayúsculas y espacios del nombre) y que el `--region` sea tu servidor. |
| `No encontrado (404)` o `No encontré a ... lo salto` | Ese Riot ID no existe en ese servidor | Revisa el nombre, el tag y el servidor (`@euw`, `@kr`...). |
| `Límite de Riot alcanzado, espero N s...` | No es un error | Espera, sigue solo. |
| `No encuentro datos_lol\cuenta.json` | Falta el paso 6, o estás en otra carpeta | Corre primero `descargar_perfil.py` desde la carpeta del proyecto. |
| `Ningún jugador supera la maestría mínima` | Pocos jugadores juegan ese campeón en esas ligas | Agrega regiones (`--regiones las,kr,euw,na`), `--ligas challenger,grandmaster,master` o baja `--min-maestria`. |
| `Hace falta al menos una partida con timeline en cada carpeta` | Una de las dos carpetas no tiene partidas de ese campeón/rol con timeline | Revisa `--campeon` y `--rol`, y que la descarga terminara. |
| `Aviso: no pude bajar los items de Data Dragon` | Sin conexión a Data Dragon | No es grave: el informe muestra números de item en vez de nombres. Reintenta más tarde. |
| La descarga parece congelada | Puede que hayas hecho clic dentro de la ventana (modo selección) | Presiona Esc o Enter una vez. Para cortar a propósito usa Ctrl+C y luego relanza el comando. |

## Prompts para pedirle ayuda a Claude

Puedes usar **claude.ai** (en el navegador o la app; le pegas errores o subes archivos) o **Claude Code** (trabaja directamente en la carpeta del proyecto y puede correr los comandos por ti). Con cualquiera de los dos, **nunca pegues tu clave de Riot en el chat**: defínela tú en PowerShell (paso 5).

**Para empezar desde cero:**

```text
No sé programar. Quiero usar el proyecto https://github.com/hayealonso/personal-lol-coach
para analizar mis partidas de League of Legends. Tengo Windows. Mi Riot ID es
"MiNombre#TAG", mi servidor es LAS y juego [campeón] en [rol].
Guíame paso a paso siguiendo la "Guía paso a paso" del README, de a un paso por vez,
y espera a que te confirme antes de pasar al siguiente. No me pidas mi clave de Riot:
yo la defino en PowerShell.
```

**Cuando algo falla:**

```text
Estoy en el paso [número] de la guía del README de personal-lol-coach.
Corrí este comando:
[pega el comando]
y me salió esto:
[pega todo el texto del error, borrando la clave si aparece]
¿Qué significa y qué hago? Explícamelo sin términos técnicos.
```

**Para adaptar los comandos a otro campeón o rol:**

```text
Con los scripts de personal-lol-coach quiero analizar [campeón] en [rol] y compararme
con el jugador [Nombre#TAG] del servidor [euw/kr/...]. Escríbeme los comandos de los
pasos 8, 9 y 10 del README listos para copiar y pegar en PowerShell, explicando qué
hace cada opción.
```

**Para interpretar los resultados** (subiendo `comparacion_..._....md` y `matchups.md`):

```text
Te adjunto la comparación de mis partidas con un jugador de referencia y las
estadísticas por rival de jugadores Challenger/GM. Juego [campeón] [rol] en [rango].
1) Dime las 3 diferencias más importantes entre él y yo, con los números que lo muestran.
2) Para cada una, qué hábito concreto practicar en mis próximas 10 partidas.
3) Contra qué rivales me va peor y qué hacen distinto los jugadores top en esos matchups.
No inventes datos que no estén en los archivos.
```

**Si usas Claude Code** (abierto en la carpeta del proyecto):

```text
Lee el README y ayúdame a correr la guía paso a paso en este PC con Windows.
Mi Riot ID es "MiNombre#TAG" en LAS. Ya definí $env:RIOT_API_KEY en mi terminal;
no me pidas la clave ni la escribas en ningún archivo. Antes de cada comando dime
qué va a hacer y cuánto tarda.
```

> Nota: si Claude Code corre los comandos en su propia terminal, esa terminal no ve la variable que definiste en tu ventana. En ese caso, lo más simple es que Claude te dé el comando y tú lo pegues en tu PowerShell.

## En Mac o Linux

Es igual, con estas diferencias:

- Instala Python desde python.org (en Mac viene un instalador `.pkg`). Usa `python3` en vez de `python`.
- Abre la app **Terminal**, escribe `cd ` (con espacio), arrastra la carpeta del proyecto a la ventana y presiona Enter.
- La clave se define así: `export RIOT_API_KEY="RGAPI-..."`
- Las rutas usan `/` en vez de `\`: `python3 scripts/descargar_perfil.py --riot-id "MiNombre#LAS" --region las`

## Privacidad y reglas

- Todo se baja de la API oficial de Riot; no se usan descargas ni herramientas no oficiales.
- Las carpetas `datos_*` quedan en tu PC y están excluidas de Git (`.gitignore`), así que no se suben por error si algún día haces un fork.
- La clave no se guarda en ningún archivo: solo vive en la ventana de PowerShell mientras está abierta.
- Respeta las [políticas para desarrolladores de Riot](https://developer.riotgames.com/policies/general): uso personal y no comercial.

---

Personal LoL Coach isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
