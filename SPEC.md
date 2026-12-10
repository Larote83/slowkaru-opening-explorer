PROYECTO: Master Slowkaru Opening Explorer

1. Objetivo general

Quiero que desarrolles una aplicación web denominada Slowkaru Opening Explorer, destinada a indexar, clasificar, consultar y estudiar todas las partidas de ajedrez que el GM Hikaru Nakamura juega en su serie educativa de YouTube «Master Slowkaru».

El resultado debe ser similar a los exploradores de aperturas existentes para las series educativas de Daniel Naroditsky, pero específicamente dedicado a Hikaru Nakamura y su serie Slowkaru.

No quiero únicamente una propuesta técnica, un prototipo con datos ficticios ni un plan de desarrollo. Quiero que investigues las fuentes, desarrolles las herramientas necesarias, recopiles los datos reales, los verifiques y construyas una aplicación funcional.

Requisitos absolutamente prioritarios

1. Incluir TODAS las partidas que aparecen en TODOS los episodios de la serie, desde el primero hasta el último disponible.
2. Identificar con precisión la apertura y la variante de cada partida.
3. Identificar el episodio exacto en el que aparece cada partida.
4. Proporcionar un enlace directo al vídeo de YouTube, con el minuto y segundo exactos en los que comienza esa partida.
5. Proporcionar un enlace a la partida original en Chess.com, siempre que esté disponible.
6. Garantizar la correspondencia real entre la partida registrada y la partida mostrada en el vídeo.
7. Permitir la actualización del índice conforme se publiquen nuevos episodios.

La exhaustividad y la fiabilidad de los datos son más importantes que la rapidez de ejecución o la apariencia inicial de la aplicación.

No acepto una clasificación basada exclusivamente en los títulos de los vídeos, sus descripciones, sus fechas de publicación o el orden cronológico de las partidas de Chess.com.

2. Contexto y fuentes ya localizadas

He realizado una investigación preliminar con ChatGPT y hemos localizado las siguientes fuentes.

A. Serie oficial de YouTube

Playlist oficial de Master Slowkaru:

https://www.youtube.com/playlist?list=PL4KCWZ5Ti2H4hFLv7HBwVzYflOrUZ3qum

Primer episodio localizado:

https://www.youtube.com/watch?v=oDxyc6i0Jgo

La playlist debe utilizarse como punto de partida para obtener el catálogo completo de episodios.

Comprueba también si existen episodios publicados en el canal que todavía no estén incluidos en la playlist, episodios especiales o vídeos relacionados que formen parte efectiva de la serie.

No presupongas un número fijo de episodios.

B. Cuenta de Chess.com

La cuenta identificada en la investigación preliminar como correspondiente a Slowkaru es:

ch355isgrt

Perfil:

https://www.chess.com/member/ch355isgrt

Historial:

https://www.chess.com/games/archive/ch355isgrt

API pública:

https://api.chess.com/pub/player/ch355isgrt/games/archives

Documentación de la API:

https://www.chess.com/news/view/published-data-api

En la investigación preliminar se encontraron coincidencias entre partidas de esta cuenta y partidas recopiladas en un estudio de Lichess. No obstante, verifica de forma independiente dichas correspondencias.

A fecha de 9 de diciembre de 2026, la API devolvía archivos correspondientes a los siguientes meses:

* 2025: febrero, marzo, abril, mayo, junio, julio, agosto, septiembre y noviembre.
* 2026: enero, febrero, marzo, abril, mayo, junio, julio, agosto, septiembre, octubre y noviembre.

Consulta dinámicamente la API para obtener el listado actualizado, sin limitarte a estos meses.

Ejemplo de archivo mensual JSON:

https://api.chess.com/pub/player/ch355isgrt/games/2025/04

Ejemplo de exportación mensual PGN:

https://api.chess.com/pub/player/ch355isgrt/games/2025/04/pgn

Descarga y conserva localmente todos los registros disponibles que puedan resultar relevantes, respetando las condiciones de uso y los límites de acceso de la API.

C. Estudio de Lichess

Existe un estudio comunitario denominado «Master Slowkaru Educational Speedrun», creado por el usuario zenchess90.

https://lichess.org/study/ebNLDsrt

Exportación:

https://lichess.org/api/study/ebNLDsrt.pgn

Este estudio contiene, según nuestra investigación preliminar, 14 partidas correspondientes a los seis primeros episodios.

Disponemos también de los archivos:

* zenchess90-public-studies.pgn
* Slowkaru_episodios_1-6.pgn

Si están adjuntos al proyecto, utilízalos. En caso contrario, intenta obtener el estudio directamente desde Lichess.

El estudio es incompleto, pero constituye una referencia útil para validar los primeros episodios, las partidas y el funcionamiento del sistema de identificación.

D. Aplicaciones de referencia

Investiga el funcionamiento, la organización y las posibilidades de estas aplicaciones:

* https://ookinizay.github.io/openings.html
* https://chess-memory.com/
* https://yt-chess.com/

Especialmente, me interesa la posibilidad de introducir movimientos de una apertura en un tablero interactivo y obtener una lista de vídeos en los que se alcanza esa posición.

No es necesario copiar su diseño ni su código. Utilízalas como referencias funcionales.

3. Principios fundamentales de la investigación

Debes distinguir claramente tres fuentes de información:

1. YouTube: fuente principal para determinar qué partidas aparecen realmente en cada episodio, su orden y sus marcas temporales.
2. Chess.com: fuente principal para recuperar los movimientos, jugadores, ELO, resultado, fecha y demás datos de las partidas originales.
3. Lichess y otras fuentes comunitarias: fuentes auxiliares para validar correspondencias, clasificar aperturas y facilitar el estudio.

La cuenta de Chess.com puede contener partidas que no aparecen en los vídeos. No debes incluirlas automáticamente como partidas de Slowkaru.

Tampoco debes descartar una partida que aparece en un vídeo únicamente porque no la encuentres en la cuenta identificada.

Investiga si Hikaru utiliza otras cuentas, juega partidas fuera de la serie, repite partidas de episodios anteriores o muestra partidas de otros jugadores.

Distingue entre:

* Partidas efectivamente jugadas por Hikaru durante los episodios.
* Partidas jugadas anteriormente que se analizan posteriormente.
* Partidas de terceros utilizadas como ejemplos.
* Variantes hipotéticas mostradas en un tablero de análisis.

Las primeras constituyen el objetivo principal del proyecto. Las demás pueden registrarse separadamente, identificando claramente su naturaleza.

4. Fase 1: recopilación de todos los episodios

Desarrolla un procedimiento automatizado para obtener todos los episodios de la serie.

Para cada episodio registra:

* Número de episodio.
* Título original.
* Identificador de YouTube.
* URL.
* Fecha de publicación.
* Duración.
* Descripción.
* Capítulos y marcas temporales oficiales, si existen.
* Subtítulos o transcripción, si están disponibles.
* Miniatura.
* Estado de procesamiento.
* Número de partidas identificadas.
* Estado de verificación.

Comprueba si existen irregularidades en la numeración, vídeos duplicados, episodios especiales o publicaciones fuera del orden habitual.

Crea un inventario persistente de todos los episodios.

5. Fase 2: recopilación del historial de Chess.com

Descarga todos los archivos mensuales disponibles de la cuenta identificada.

Utiliza herramientas fiables, como Python y python-chess, para procesar los archivos PGN.

Para cada partida, conserva:

* Identificador único de Chess.com.
* URL de la partida.
* Fecha y hora.
* Usuario de blancas y negras.
* Color con el que juega Hikaru.
* ELO de Hikaru.
* ELO del oponente.
* Nombre de usuario del oponente.
* Resultado.
* Control de tiempo.
* Secuencia completa de movimientos SAN y UCI.
* PGN original.
* Código ECO.
* Apertura y variante.
* Posiciones FEN alcanzadas.
* Información de los relojes, si está disponible.

Conserva los datos originales sin modificar y genera posteriormente una versión normalizada.

Construye índices de secuencias de movimientos y posiciones que permitan identificar rápidamente una partida a partir de sus primeros movimientos o de una posición intermedia.

6. Fase 3: identificación de las partidas y marcas temporales de los vídeos

Esta es la fase más importante y probablemente la más compleja del proyecto.

Necesito que diseñes e implementes un sistema para identificar todas las partidas que aparecen en cada vídeo y localizar el segundo exacto en el que comienzan.

Investiga y combina diferentes métodos, en lugar de depender de uno solo.

Método A. Capítulos y marcas temporales existentes

Examina:

* Capítulos oficiales de YouTube.
* Descripciones de los vídeos.
* Comentarios públicos accesibles que incluyan índices temporales.
* Estudios de Lichess.
* Recursos comunitarios.
* Otras posibles recopilaciones de la serie.

Utiliza estas referencias como puntos de partida, pero verifica que corresponden a las partidas correctas.

Método B. Análisis de transcripciones

Obtén las transcripciones disponibles mediante mecanismos permitidos.

Busca expresiones que indiquen:

* El comienzo de una nueva partida.
* La finalización de la partida anterior.
* La identidad del oponente.
* Su ELO.
* El color de las piezas.
* La apertura.
* Los primeros movimientos.
* Cambios de partida o de tablero.

Utiliza esta información para delimitar ventanas temporales probables.

Ten en cuenta que las transcripciones automáticas pueden contener errores importantes en la terminología ajedrecística.

No consideres la transcripción suficiente por sí sola para verificar una partida o su segundo exacto de inicio.

Método C. Análisis visual automatizado

Investiga la viabilidad de analizar visualmente los vídeos mediante herramientas de visión artificial, OCR y reconocimiento de posiciones de ajedrez, utilizando únicamente métodos de acceso autorizados.

Considera tecnologías como:

* OpenCV.
* FFmpeg, cuando se disponga legítimamente del material audiovisual.
* OCR mediante Tesseract, PaddleOCR u otras alternativas.
* Detección de cambios de escena.
* Reconocimiento de tableros y piezas de ajedrez.
* Clasificación de posiciones mediante FEN.
* Modelos de visión artificial.
* Reconocimiento de la interfaz de Chess.com.

Intenta detectar:

* Aparición de un nuevo tablero.
* Posición inicial.
* Nombres de los jugadores.
* ELO visible.
* Orientación del tablero.
* Cambios en los relojes.
* Lista de movimientos.
* Primera jugada efectiva.
* Finalización de la partida.
* Transición al tablero de análisis.

Diseña una estrategia eficiente de muestreo adaptativo.

Por ejemplo:

1. Analizar inicialmente fotogramas suficientemente espaciados para localizar posibles cambios de partida.
2. Detectar cambios significativos de posición, jugadores o interfaz.
3. Delimitar intervalos candidatos.
4. Analizar esos intervalos con mayor resolución temporal.
5. Refinar la detección hasta obtener precisión de un segundo, o mejor si resulta viable.
6. Confirmar la identidad de la partida mediante movimientos, posiciones, jugadores o ELO.

No presupongas que todos los vídeos utilizan exactamente la misma disposición gráfica.

Ten en cuenta posibles cambios de resolución, superposiciones, edición del vídeo, animaciones de las piezas, orientación del tablero y aparición de pantallas de análisis.

Respeta las condiciones de uso de YouTube y Chess.com. No eludas restricciones técnicas de acceso. Si alguna técnica necesita material audiovisual que no puedes obtener legítimamente, documenta la limitación y desarrolla un procedimiento alternativo de validación.

Método D. Correspondencia con las partidas originales

Cruza la información obtenida de los vídeos con el historial de Chess.com.

Prioriza las siguientes evidencias:

1. Coincidencia exacta de múltiples movimientos consecutivos.
2. Coincidencia de posiciones FEN suficientemente distintivas.
3. Coincidencia del nombre del rival.
4. Coincidencia de los ELO.
5. Coincidencia del color de Hikaru.
6. Coincidencia del control de tiempo.
7. Coherencia cronológica.

La coincidencia de varios movimientos poco habituales constituye una evidencia mucho más fuerte que una coincidencia genérica de los primeros dos o tres movimientos de una apertura.

No utilices exclusivamente la fecha de publicación de los vídeos para asignar partidas.

Varios episodios pueden haberse grabado el mismo día y publicarse en fechas diferentes.

Tampoco presupongas que todas las partidas consecutivas de Chess.com aparecen necesariamente en la serie.

Método E. Revisión manual asistida

Cuando no sea posible identificar automáticamente una partida o su marca temporal con suficiente precisión, desarrolla una interfaz de revisión manual asistida.

Esta interfaz debería mostrar:

* Vídeo de YouTube.
* Intervalo temporal candidato.
* Partidas candidatas de Chess.com.
* Jugadores y ELO.
* Tablero interactivo.
* Secuencia de movimientos.
* Controles para ajustar la marca temporal segundo a segundo.
* Botón para confirmar o rechazar la correspondencia.

El objetivo es minimizar el trabajo manual, pero no sacrificar la exactitud para evitarlo.

No inventes marcas temporales ni marques partidas como verificadas cuando existan dudas.

7. Definición exacta de las marcas temporales

Para cada partida, intenta registrar las siguientes marcas temporales:

* introduction_start: momento en que Hikaru comienza a presentar al rival o comentar la nueva partida.
* game_start: momento en que aparece el tablero de esa partida y comienza la sesión de juego.
* first_move: momento en que se realiza o aparece la primera jugada.
* game_end: momento en que termina la partida.
* analysis_start: momento en que comienza el análisis posterior, si existe.
* analysis_end: momento en que termina dicho análisis, si existe.

La marca fundamental será game_start.

El enlace principal de la aplicación deberá llevar al espectador al comienzo de la partida, evitando que tenga que buscarla manualmente dentro del episodio.

Si Hikaru realiza una introducción educativa relevante inmediatamente antes de empezar a jugar, ofrece también un enlace alternativo a dicha introducción.

Utiliza enlaces como:

https://www.youtube.com/watch?v=VIDEO_ID&t=SEGUNDOSs

Por ejemplo, para una partida que comienza en el minuto 18 y segundo 42:

https://www.youtube.com/watch?v=VIDEO_ID&t=1122s

Este ejemplo es ilustrativo, no un dato real de la serie.

Muestra las marcas temporales en formato legible MM:SS o HH:MM:SS.

Las marcas temporales solo se considerarán verificadas cuando se haya comprobado que el enlace conduce efectivamente al inicio de la partida correcta.

No confundas la hora real en la que se jugó una partida en Chess.com con su posición temporal dentro del vídeo.

8. Fase 4: clasificación rigurosa de las aperturas

Clasifica las partidas utilizando bases de datos de aperturas fiables, preferiblemente con licencia compatible con el proyecto.

Investiga recursos como:

https://github.com/lichess-org/chess-openings

No dependas exclusivamente del nombre de la apertura proporcionado por Chess.com.

Para cada partida registra:

* Familia principal de la apertura.
* Apertura.
* Variante.
* Subvariante.
* Código ECO.
* Nombre en inglés.
* Nombre en español.
* Secuencia de movimientos definitoria.
* Posición característica.
* Profundidad hasta la que puede identificarse la variante con fiabilidad.

Contempla las transposiciones.

Dos partidas que alcanzan la misma posición mediante un orden de movimientos diferente deberían poder encontrarse mediante el explorador de posiciones.

Construye una clasificación jerárquica. Por ejemplo:

* Defensa Caro-Kann.
    * Variante del avance.
    * Variante del cambio.
    * Variante clásica.
    * Ataque Panov.
    * Variante de los dos caballos.
* Defensa Siciliana.
    * Dragón.
    * Dragón acelerado.
    * Najdorf.
    * Alapin.
    * Siciliana cerrada.

No atribuyas a Hikaru la elección de una apertura cuando es el rival quien determina la defensa.

Por ejemplo, distingue entre «Hikaru juega la Caro-Kann con negras» y «Hikaru juega contra la Caro-Kann con blancas».

Cuando no exista una traducción española fiable de una variante, conserva también su denominación original en inglés.

9. Fase 5: sistema de verificación y control de calidad

Implementa un sistema explícito de verificación por partida y por episodio.

Estados de verificación

Utiliza, como mínimo:

* Verificada.
* Identificada con alta confianza, pendiente de verificar la marca temporal.
* Correspondencia probable.
* Pendiente de revisión.
* No localizada.
* Conflicto entre fuentes.

Registra las evidencias utilizadas para cada correspondencia.

Distingue entre la confianza en la identificación de una partida y la confianza en la precisión de su marca temporal.

No muestres porcentajes de confianza arbitrarios como si fueran probabilidades calibradas.

Auditoría por episodio

Para cada episodio, comprueba:

* Cuántas partidas aparecen realmente.
* Cuántas se han identificado.
* Cuántas tienen correspondencia con Chess.com.
* Cuántas tienen marcas temporales verificadas.
* Si existen intervalos del vídeo sin analizar.
* Si hay partidas pendientes.
* Si hay posibles duplicados o transiciones ambiguas.

Un episodio únicamente se considerará completamente procesado cuando se haya revisado su contenido íntegro y se haya identificado cada partida que aparece en él.

La ausencia de una partida en Chess.com no debe provocar que desaparezca del inventario del episodio.

Pruebas iniciales

Utiliza las 14 partidas del estudio de Lichess como conjunto inicial de validación.

Comprueba independientemente:

* Identidad de las partidas.
* Correspondencia con Chess.com.
* Número de episodio.
* Orden de aparición.
* Color de Hikaru.
* Apertura.
* Marca temporal.

No des por correctos los datos preliminares sin contrastarlos.

Antes de procesar toda la serie, valida el procedimiento con varios episodios representativos, incluyendo episodios antiguos, intermedios y recientes.

Si el procedimiento falla, mejora el método antes de escalarlo.

10. Fase 6: base de datos

Diseña una base de datos persistente, preferiblemente SQLite o una alternativa razonablemente sencilla.

Contempla, como mínimo, entidades para:

* Episodios.
* Partidas originales.
* Apariciones de partidas en episodios.
* Aperturas y variantes.
* Posiciones.
* Evidencias de verificación.
* Trabajos de procesamiento.
* Incidencias pendientes.

Separa la entidad «partida» de la entidad «aparición en un vídeo», ya que una misma partida podría aparecer en más de un episodio.

Conserva los datos originales de las fuentes.

Implementa mecanismos de actualización incremental, deduplicación, recuperación ante errores y reanudación del procesamiento.

No es aceptable tener que descargar y analizar toda la serie cada vez que se publique un episodio nuevo.

11. Fase 7: desarrollo de la aplicación web

Desarrolla una interfaz moderna, rápida, responsive y preferiblemente en español, con posibilidad de conservar los nombres originales de las aperturas en inglés.

Debe funcionar correctamente tanto en ordenador como en iPhone y iPad.

A. Buscador de partidas

Permite filtrar por:

* Apertura.
* Familia de aperturas.
* Variante y subvariante.
* Código ECO.
* Color de Hikaru.
* ELO del rival.
* ELO de Hikaru.
* Episodio.
* Fecha.
* Resultado.
* Control de tiempo.
* Estado de verificación.

Permite seleccionar múltiples aperturas simultáneamente.

Incluye filtros para rangos de ELO personalizados y accesos rápidos para niveles de iniciación e intermedios.

B. Resultados de búsqueda

Cada resultado deberá mostrar:

* Apertura y variante.
* Color de Hikaru.
* ELO de ambos jugadores.
* Resultado.
* Episodio.
* Minuto y segundo de inicio.
* Duración de la partida en el vídeo, si se conoce.
* Estado de verificación.
* Enlace directo a YouTube con la marca temporal.
* Enlace a Chess.com.
* Acceso a un tablero interactivo.
* Descarga del PGN.

El botón principal debe ser «Ver partida en YouTube», enlazando directamente al momento en que comienza.

Cuando exista un análisis posterior, incluye un botón separado para acceder a él.

C. Explorador interactivo de aperturas

Implementa un tablero de ajedrez interactivo que permita:

* Realizar movimientos legales.
* Retroceder y avanzar.
* Reiniciar la posición.
* Cambiar la orientación.
* Introducir una secuencia de movimientos.
* Importar una posición FEN.
* Buscar todas las partidas de Slowkaru que alcanzan esa posición.
* Encontrar transposiciones.
* Mostrar las continuaciones disponibles.
* Mostrar el número de partidas para cada continuación.

Cuando el usuario llegue, por ejemplo, a una posición de la Caro-Kann, deben aparecer automáticamente las partidas de la serie que alcanzan dicha posición.

Investiga bibliotecas existentes y mantenidas para la interfaz del tablero y la validación de movimientos.

D. Repertorio personal

Incluye una función opcional para guardar aperturas favoritas y crear un repertorio de estudio.

Inicialmente estoy especialmente interesado en:

* Ruy López con blancas.
* Apertura Vienesa con blancas.
* Caro-Kann con negras contra e4.
* Defensa India de Rey con negras contra d4.
* Otras aperturas relativamente sencillas para jugadores de nivel principiante e intermedio.

Mi nivel actual es aproximadamente 750 ELO en rápidas de Chess.com y 1400 en rápidas de Lichess.

Por tanto, me interesa especialmente poder encontrar vídeos en los que Hikaru juega estas aperturas contra rivales de nivel similar al mío.

No limites la base de datos a esas aperturas o niveles. Son únicamente preferencias para personalizar la experiencia de estudio.

E. Explorador de episodios

Crea una vista que muestre todos los episodios ordenados y que permita desplegar todas las partidas incluidas en cada uno.

Muestra las partidas en su orden real de aparición, con sus respectivas marcas temporales.

F. Estadísticas

Incluye estadísticas sobre:

* Aperturas más jugadas por Hikaru con blancas.
* Defensas más jugadas por Hikaru con negras.
* Aperturas contra las que se enfrenta.
* Distribución por rangos de ELO.
* Número de partidas por apertura y variante.
* Evolución del repertorio a lo largo de la serie.
* Número de episodios y partidas procesados.
* Cobertura y estado de verificación.

No interpretes automáticamente el porcentaje de victorias de Hikaru como una medida de la eficacia objetiva de una apertura para jugadores de menor nivel.

12. Exportación de datos

Permite exportar los resultados en:

* CSV.
* JSON.
* PGN.
* SQLite.

La exportación PGN debería incluir, cuando sea posible, el número de episodio y el enlace temporal al vídeo mediante comentarios o metadatos adicionales.

Permite exportar tanto la colección completa como los resultados de una búsqueda concreta.

13. Actualización automática

Desarrolla un procedimiento para detectar nuevos episodios de Slowkaru y procesarlos de forma incremental.

El sistema deberá:

1. Consultar periódicamente la playlist y el canal.
2. Detectar episodios nuevos o modificados.
3. Actualizar los archivos de Chess.com.
4. Identificar las nuevas partidas.
5. Obtener sus marcas temporales.
6. Validar las correspondencias.
7. Actualizar la base de datos.
8. Registrar los casos que requieren intervención manual.

Implementa, si resulta viable, un flujo de actualización programable mediante GitHub Actions, cron u otro sistema equivalente.

No dependas innecesariamente de servicios de pago.

Si alguna técnica requiere una API comercial o un servicio de IA de pago, analiza primero las alternativas gratuitas y documenta sus costes antes de utilizarla.

14. Arquitectura y requisitos técnicos

Elige una arquitectura mantenible y suficientemente sencilla para un proyecto personal.

Considera:

* Python para la recopilación y procesamiento.
* python-chess para PGN, posiciones, movimientos y validación.
* SQLite para almacenamiento.
* OpenCV y herramientas OCR para análisis visual autorizado.
* Una biblioteca mantenida de tableros de ajedrez.
* React, TypeScript, Vite o alternativas equivalentes para la interfaz, si resultan apropiadas.

No impongo estas tecnologías. Puedes elegir otras si justificas que ofrecen mejores resultados.

Valora especialmente una arquitectura que permita publicar la aplicación como una web estática, por ejemplo mediante GitHub Pages, dejando el procesamiento intensivo en herramientas independientes.

Si el tamaño de los datos o las funcionalidades requieren un backend, documenta la decisión.

Incluye:

* README completo.
* Instrucciones de instalación.
* Dependencias reproducibles.
* Configuración mediante variables de entorno cuando proceda.
* Scripts de recopilación.
* Scripts de procesamiento.
* Scripts de verificación.
* Pruebas automatizadas.
* Registro de errores.
* Documentación de las fuentes.
* Licencias y condiciones de uso.
* Instrucciones de despliegue.
* Procedimiento de actualización.

No incluyas credenciales ni secretos en el repositorio.

15. Criterios de aceptación

El proyecto no se considerará completo simplemente porque la aplicación funcione o porque haya descargado todas las partidas de Chess.com.

Los criterios de aceptación principales son:

* Todos los episodios disponibles están inventariados.
* Todos los vídeos accesibles han sido revisados íntegramente.
* Todas las partidas jugadas en ellos están registradas.
* Las partidas aparecen asociadas a sus episodios correctos.
* El orden de aparición es correcto.
* Las aperturas y variantes están clasificadas.
* Cada partida tiene una marca temporal de inicio verificada.
* Los enlaces de YouTube conducen al comienzo de la partida correcta.
* Las correspondencias con Chess.com están verificadas cuando existe la partida original.
* El explorador de posiciones funciona correctamente.
* Los filtros funcionan.
* Los datos son exportables.
* El proyecto permite actualizaciones incrementales.
* Los casos pendientes están identificados expresamente.
* No existen datos inventados ni correspondencias presentadas como ciertas sin evidencias.

Genera un informe de cobertura que incluya:

* Total de episodios localizados.
* Total de episodios revisados completamente.
* Total de partidas detectadas en los vídeos.
* Total de partidas identificadas en Chess.com.
* Total de marcas temporales verificadas.
* Total de partidas pendientes.
* Episodios incompletos.
* Motivos de cualquier limitación.

El objetivo es alcanzar el 100 % de cobertura de las partidas y de sus marcas temporales verificadas.

Si existen restricciones técnicas que impiden alcanzar ese objetivo, no declares el proyecto completo. Entrega los resultados disponibles junto con un inventario preciso del trabajo pendiente y herramientas para completar su verificación.

16. Instrucciones sobre tu forma de trabajar

Actúa como un ingeniero de software sénior, especialista en ingeniería de datos, visión artificial y tratamiento de partidas de ajedrez.

Trabaja de forma autónoma y rigurosa.

Antes de implementar:

1. Investiga las fuentes y herramientas disponibles.
2. Comprueba qué métodos de acceso funcionan realmente.
3. Evalúa la viabilidad de identificar partidas y marcas temporales automáticamente.
4. Compara los métodos posibles.
5. Diseña una arquitectura y un plan de implementación.

Después, ejecuta el plan. No te limites a describírmelo.

Prioriza primero la resolución del problema difícil: identificar exhaustivamente las partidas de los vídeos y sus marcas temporales. No inviertas grandes cantidades de trabajo en la interfaz antes de comprobar que disponemos de un método fiable para obtener los datos.

Realiza experimentos, valida los resultados y mejora iterativamente los procedimientos.

Si encuentras un bloqueo técnico, investiga alternativas antes de solicitar mi intervención.

Utiliza fuentes primarias siempre que sea posible.

Mantén un archivo PROGRESS.md actualizado con el estado del proyecto, decisiones técnicas, resultados obtenidos, limitaciones y tareas pendientes, de forma que otra sesión de Codex pueda continuar el trabajo sin perder contexto.

Mantén también un archivo DATA_QUALITY.md con los criterios de verificación, evidencias, cobertura e incidencias.

Trabaja mediante fases reproducibles y conserva los resultados intermedios.

No confundas una demostración funcional con un producto terminado.

Recuerda: la finalidad de este proyecto es que pueda seleccionar una apertura, una variante, un color y un rango de ELO, y encontrar todas las partidas educativas de Slowkaru que cumplen esos criterios, pudiendo acceder con un solo clic al minuto y segundo exactos en los que Hikaru comienza a jugar cada una de ellas.