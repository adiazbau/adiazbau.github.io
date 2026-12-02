# Revisión docente de Derecho Romano 2027

## Estado de publicación

La revisión docente fue aprobada por Adolfo y la solicitud #7 se fusionó en `main` el 2 de diciembre de 2026. El commit de publicación es `8cf346b7a6e129e74a1b89889d8203d2baf24b53`. La web revisada está publicada en Netlify y en la Universidad de Murcia; el servidor de los asistentes se ha desplegado en Render. El historial de los cambios se conserva.

## Cambios docentes e inventario

| Bloque | Temas | Encabezados | Viñetas | Revisión |
| --- | --- | ---: | ---: | --- |
| I. Fundamentos e Historia | 1–2 | 18 | 33 | Jurisprudencia romana, funciones de los juristas y ubicación del contraste con el common law al final del tema 2. |
| II. Sujetos de Derecho | 3–4 | 29 | 53 | Status, capacidad, poderes del paterfamilias, matrimonio, dote y disolución. Calculadora de parentesco. |
| III. Negocio Jurídico | 5 | 20 | 34 | Representación, formación y declaración de voluntad, invalidez, rescisión, hechos posteriores, convalidación y conversión. |
| IV. El Proceso | 6–9 | 51 | 88 | La intentio contiene la base fáctica o jurídica de la pretensión. La condemnatio recoge el petitum y faculta al juez para condenar o absolver. Nombramiento del juez en § 7.9 y congruencia con la fórmula fijada en la litis contestatio. |
| V. Derechos Reales | 10–14 | 81 | 119 | Protección interdictal del poseedor natural, excepciones de mera detentación, limitaciones del dominio, prenda e hipoteca y acciones de protección de los distintos señoríos. Se respeta la numeración impresa 12.3.1.1 y 12.3.1.2. |
| VI. Obligaciones y Contratos | 15–20 | 55 | 102 | Responsabilidad, delitos y acciones, contratos reales y consensuales, verbales y literales, garantías personales y reales. |
| VII. Sucesiones | 21–23 | 36 | 56 | Sucesión intestada civil, pretoria y justinianea. Legítima formal, legítima material y reforma de Justiniano. Se conservan cinco ejercicios de sucesión. |

## Inventario de las ilustraciones

Cada lámina procede de una imagen distinta del DOCX definitivo. Los WebP de la copia de trabajo conservan las dimensiones originales. Ocupan 9 260 644 bytes en conjunto. La doble referencia de Word para compatibilidad gráfica se contó una sola vez. Las dos láminas de adquisición de la propiedad contienen una síntesis y una comparación con ejemplos.

| N.º | Epígrafe | Contenido | Cambio en la web |
| ---: | --- | --- | --- |
| 1 | 2.2 | Estructura de la República romana | Sustitución |
| 2 | 2.5 | Tetrarquía y Dominado | Sustitución |
| 3 | 2.9 | Legado del Derecho romano desde las XII Tablas al Código Civil | Sustitución temática del esquema de fuentes |
| 4 | 3.2 | Capacidad jurídica | Sustitución |
| 5 | 4.1.2 | Cómputo del parentesco | Incorporación junto a la calculadora |
| 6 | 4.1.2 | Parentesco entre hermanos y entre tío y sobrino | Incorporación |
| 7 | 5.3 | Elementos del negocio jurídico | Sustitución |
| 8 | 5.5 | Anomalías y vicios de la voluntad | Incorporación |
| 9 | 5.8 | Categorías de ineficacia | Incorporación |
| 10 | 7.1 | Bipartición del procedimiento formulario | Incorporación |
| 11 | 7.7 | Partes de la fórmula romana | Sustitución |
| 12 | 7.7.2 | Exceptio, praescriptio y replicatio | Incorporación |
| 13 | 9.1 | Evolución del proceso | Incorporación |
| 14 | 10.3 | Interdictos posesorios | Incorporación |
| 15 | 10.3.1 | Cláusula de posesión viciosa | Incorporación |
| 16 | 10.3.2 | Clases de interdictos posesorios | Incorporación |
| 17 | 11.3 | Modos originarios y derivativos de adquirir | Sustitución |
| 18 | 11.3 | Comparación de los modos de adquirir | Incorporación |
| 19 | 12.1.2 | Servidumbres prediales | Sustitución |
| 20 | 14.3 | Triple protección del propietario pretorio | Sustitución |
| 21 | 15.6 | Responsabilidad del deudor | Sustitución |
| 22 | 16.1 | Acción penal y acción reipersecutoria | Sustitución |
| 23 | 17.1 | Clasificación de los contratos | Sustitución |
| 24 | 17.1 | Contratos unilaterales y bilaterales | Incorporación |
| 25 | 17.1 | Contratos de Derecho estricto y de buena fe | Incorporación |
| 26 | 20.2 | Refuerzo y garantía de las obligaciones | Incorporación |
| 27 | 22.3 | Evolución de la sucesión intestada | Sustitución |
| 28 | 23.3 | Sucesión forzosa y legítima | Sustitución |

## Comprobaciones repetidas en la recuperación

- Sintaxis de los scripts del navegador y del servidor correcta.
- Las 14 rutas HTML se analizaron sin errores ni identificadores duplicados.
- Los 290 encabezados coinciden con el manual en título, numeración y orden.
- Se conservan los enlaces externos, comprobados por página.
- Pruebas DOM satisfactorias de los siete bloques, sus desplegables, los 23 temas de proyección y los seis casos del constructor de fórmulas.
- Las 28 imágenes transferidas conservan exactamente las huellas de la copia revisada.

## Commits de implementación

| Commit | Cambio |
| --- | --- |
| `a58c338` | Las 28 láminas definitivas y su integración. |
| `f98c351` | Bloqueos de rutas históricas de descarga. |
| `a7a2b6e` | Los 23 temas, mapa mental y retirada de respuestas precargadas. |
| `066eb25` | Adaptación de los asistentes docentes. |

## Vista previa verificada

[Vista previa de Netlify](https://deploy-preview-7--derechoromano.netlify.app/). El HTML servido coincide byte a byte con la rama y las 28 imágenes devuelven HTTP 200 y coinciden con sus archivos en GitHub. La vista previa correspondió a la solicitud [#7](https://github.com/adiazbau/adiazbau.github.io/pull/7), posteriormente aprobada y fusionada.

## Verificación en producción

- Netlify y UMU devuelven HTTP 200 y sirven exactamente el HTML revisado y las 28 imágenes definitivas, contrastados byte a byte con la copia de trabajo.
- Las rutas históricas de los manuales quedan bloqueadas: HTTP 404 en Netlify y HTTP 403 en UMU.
- Render confirma que la versión publicada está activa.
- Cinco consultas HTTP reales de los asistentes devolvieron HTTP 200 y referencias de Lecciones de Derecho Romano de 2027: nombramiento del juez, posesión natural, partes de la fórmula y generación y resolución de un caso sobre contratos literales.
- Las respuestas generativas usaron Gemini 3.1 Pro Preview. La explicación docente revisada de intentio y condemnatio mantiene su identificación diferenciada. No se cambiaron proveedores, modelos alternativos ni mecanismos de registro.
- El enlace complementario a la biblioteca universitaria volvió a responder con HTTP 200.
- Se comprobaron la carga documental privada y el rechazo de configuraciones incompletas antes de abrir el servicio, sin publicar los manuales ni credenciales.

## Retirada autorizada de archivos históricos

Con autorización expresa de Adolfo del 2 de diciembre de 2026 se han retirado `manual.txt` y `manual1.txt` de esta rama. Se conservan el historial y los bloqueos de sus rutas web. No se encontraron referencias activas a esos archivos en el HTML docente ni en el servidor actual. La retirada se incorporó posteriormente a `main` durante la publicación autorizada.

## Estado de la sincronización institucional

La web docente de la UMU y sus 28 imágenes están publicadas y verificadas. La tarea general de sincronización SFTP del repositorio completo todavía aparece en curso: [seguimiento del despliegue institucional](https://github.com/adiazbau/adiazbau.github.io/actions/runs/46833561804). No se declara terminada esa tarea hasta que GitHub comunique su resultado final.

## Publicación y reversión

[Web de Netlify](https://derechoromano.netlify.app/) · [Web institucional](https://www.um.es/derechoromano/).

La publicación fue autorizada y ejecutada. Se conservan los commits anteriores para una reversión coordinada del código y de su configuración compatible si fuera necesaria. Las respuestas de IA siguen siendo orientativas y deben contrastarse con el manual y las explicaciones docentes.
