# Jugar con amigos

Esto funciona igual en Linux y en Windows, y se puede mezclar: uno con Linux y otro con Windows juegan juntos sin problema, siempre que usen el mismo emulador.

Hay dos maneras de jugar juntos:

1. **Duallocke o Soul Link compartido:** cada uno juega su partida y el launcher une vuestros seguimientos. Funciona con **cualquier juego**, fangames incluidos.
2. **Online de verdad:** intercambios y combates en directo. Depende del emulador.

| Juego | Intercambiar y combatir online | Duallocke o Soul Link compartido |
|---|---|---|
| 3DS (X/Y, ROZA, Sol/Luna, USUL) | ✔ Salas de Azahar | ✔ |
| DS (Diamante/Perla/Platino, HG/SS, Negro/Blanco y 2) | ✔ Wiimmfi | ✔ |
| GameCube (Colosseum, XD) | ✔ Netplay de Dolphin | ✔ |
| Switch | ✔ LDN de Ryujinx | ✔ |
| GB, GBC y GBA (y sus hacks) | ✘ mGBA no tiene cable link por Internet | ✔ |
| Fangames de RPG Maker y Game Maker | ✘ No traen juego en red | ✔ |

> Lo que no existe en ningún juego de Pokémon es «dos jugadores en la misma partida»: cada uno juega la suya. Lo más parecido es el Soul Link, donde vuestras capturas van atadas por parejas.

## Duallocke y Soul Link compartidos

1. Elegid el mismo juego, o cada uno el suyo, que también vale.
2. En la ficha del juego oficial, **Crear un desafío › Duallocke** (o Soul Link). En un fangame, activa el Nuzlocke en su ficha y marca la regla **«Capturas en pareja»**.
3. Poned vuestro nombre en **Ajustes › Tu nombre**.
4. Cuando queráis sincronizar, por ejemplo al final de cada sesión:
   - Cada uno pulsa **📤 Exportar el mío** y le pasa el `.json` al otro por Discord, WhatsApp o lo que uséis.
   - Cada uno pulsa **📥 Importar el suyo** con el archivo del otro.
5. El launcher empareja las capturas **por zona**: tu Pokémon de la «Ruta 1» queda atado al suyo de la «Ruta 1». Si tenéis la regla «Si cae uno de la pareja, cae el otro» y el suyo ha muerto, el tuyo pasa a muerto también.

Apuntad las zonas con el mismo nombre los dos («Ruta 1», «Bosque Verde»…). Da igual si usáis mayúsculas o no.

## 3DS: salas de Azahar

Azahar simula el **modo inalámbrico local** de la 3DS por Internet, así que intercambiar y combatir funciona como si estuvierais juntos. La GTS y el resto de servicios de Nintendo cerraron en 2024 y esos no funcionan.

1. Todos con la misma versión de Azahar. El launcher baja la última.
2. Uno crea la sala: en Azahar, **Multijugador › Crear sala**. Pon un nombre, una contraseña y el juego. Para que entren desde fuera hay que abrir el puerto en el router (24872 UDP por defecto) o usar una red privada como Tailscale o ZeroTier (lo explico más abajo).
3. Los demás entran en **Multijugador › Unirse a sala directa** con la IP y la contraseña. También pueden buscar la sala en el navegador de salas públicas si la creaste pública.
4. En el juego:
   - **X/Y y ROZA:** en el PSS, entrad en «Inalámbrico local» y elegid intercambio o combate.
   - **Sol/Luna y USUL:** en el Festi Plaza, «Intercambio» o «Combate», con la opción de **comunicación inalámbrica local**.

## DS: Wiimmfi

Wiimmfi sustituye a la antigua Conexión Wi-Fi de Nintendo. Con él funcionan los intercambios y combates con amigos, el Wi-Fi Club y, según el juego, la GTS.

1. melonDS necesita la **BIOS y el firmware de tu DS**, porque el firmware guarda los ajustes de red. Configúralos en *Config › Emu settings › DS-mode*.
2. Dentro del juego, ve a **Ajustes de la Conexión Wi-Fi de Nintendo › Opciones › DNS** y pon el DNS a mano. Coge la dirección actual de [wiimmfi.de](https://wiimmfi.de), porque cambia de vez en cuando y no la pongo aquí para que no se quede vieja.
3. Algunos juegos piden además un parche *NoSSL*. Lo tienes en la misma web y se aplica con **🩹 Aplicar parche** en la ficha.
4. Registraos como amigos con el código de amigo del juego y conectaos.

**Alternativa sin Wiimmfi:** melonDS tiene multijugador local (*Multiplayer › LAN*). Si os unís a la misma red privada con Tailscale o ZeroTier, funciona como si estuvierais en la misma casa.

## GameCube: netplay de Dolphin

1. Todos con la misma versión de Dolphin y **la misma ROM** (comprobad que coincide el hash).
2. Uno abre **Herramientas › NetPlay**, elige el juego y pulsa *Alojar*. Le saldrá un código para compartir.
3. Los demás, en **NetPlay › Unirse**, pegan el código.

Así funcionan los combates de Colosseum y XD. Los intercambios con la GBA por cable no van por netplay.

## Switch: LDN de Ryujinx

1. En Ryujinx, **Opciones › Ajustes › Red › Modo multijugador: LDN**.
2. Todos con la misma versión del juego y de Ryujinx.
3. En el juego, usad **comunicación local**: en Espada/Escudo, el Poké Portal sin conectar a Internet, y en Escarlata/Púrpura, la Unión Picnic en modo local. Ryujinx lo lleva por Internet.

## Red privada (Tailscale o ZeroTier)

Si no queréis tocar el router, instalad [Tailscale](https://tailscale.com) (o ZeroTier) en cada ordenador y uníos a la misma red. Cada uno recibe una IP del tipo `100.x.x.x` y os veis como si estuvierais en la misma casa. Usad esa IP en Azahar, melonDS o Dolphin.
