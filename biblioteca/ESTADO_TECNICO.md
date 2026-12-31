# Estado técnico de la Biblioteca de Ulpiano

Actualizado el 11 de diciembre de 2026.

## Resultado

- Se completaron los **28 traslados pendientes** y se incorporaron las **6 obras restantes**. Google Drive tiene **34 originales en sus carpetas definitivas** y la bandeja de nuevas incorporaciones quedó vacía.
- Se cotejaron los **34 destinos** tanto en Google Drive como en OneDrive mediante el tamaño y la huella de cada PDF. Los traslados de Drive conservaron el identificador de cada original. Las copias anteriores de OneDrive siguen disponibles para que los enlaces ya distribuidos continúen funcionando.
- El índice pasó a **2.199 documentos**. Se corrigieron los datos bibliográficos y la ubicación de cinco fichas provisionales, y se añadió una ficha nueva. Una prueba por título con el código del buscador encontró los 34 documentos.
- OneDrive devolvió una URL institucional para cada uno de los 34 PDF y se comprobó que las 34 rutas coincidían con las del buscador. Las solicitudes anónimas recibieron una respuesta de acceso denegado.
- El repositorio local se sincronizó con GitHub. Se publicaron el actualizador, las fichas y el índice. Los PDF permanecen en los servicios de almacenamiento con acceso institucional.

## Revisión de las seis obras

| Autoría | Obra | Año | Carpeta |
| --- | --- | --- | --- |
| Antonio Angelosanto | Predictability of Judicial Decisions and Foundations of European Law: Legal Security in Roman Law Beyond the Subjection of the Judge to the Statute [I] | 2022 | Derecho Romano / proceso romano |
| Francisco Ortego Pérez | Poderes del juez y eficacia en los procesos colectivos: entre la dogmática y la praxis | 2020 | Libros / Procesal |
| Giuseppe Carle | La dottrina giuridica del fallimento nel diritto privato internazionale | 1872 | Civil |
| Giuseppe Carle | La faillite dans le droit international privé | 1875 | Civil |
| Giuseppe Carle | Il fallimento nei rapporti internazionali | 1880 | Civil |
| Andrés de la Oliva Santos, Ignacio Díez-Picazo Giménez y Jaime Vegas Torres | Curso de Derecho procesal civil I. Parte general. Cuarta edición | 2019 | Libros / Procesal |

La identificación se hizo a partir de las portadas y primeras páginas. Se empleó OCR en los tres escaneos de Carle. Para el curso de Derecho procesal civil, la portada acredita la cuarta edición y el catálogo de la editorial fecha esa edición en julio de 2019. El PDF disponible contiene 40 páginas. [Ficha de la editorial](https://www.cerasa.es/media/areces/files/pdfcatalog-673.pdf#page=1)

## Operación del actualizador

El remoto habitual de rclone conserva su acceso de solo lectura. El remoto separado de escritura se probó en producción y se utilizó para crear la carpeta de proceso romano en Drive y mover los originales. El actualizador muestra el progreso y genera un informe local. Antes de retirar de la bandeja un PDF, comprueba el destino publicado, la copia sincronizada de OneDrive y la ausencia de otro archivo con el mismo nombre.

El primer despliegue del índice en GitHub Pages falló por una respuesta temporal 503 de la API de GitHub durante la compilación. La publicación de este informe activa un nuevo despliegue con el mismo índice verificado.

## Incidencia del cliente de OneDrive

Diagnóstico del 10 de diciembre de 2026 tras un aviso de posible corrupción de la base local.

- Al iniciar el diagnóstico había un solo proceso activo, el monitor de OneDrive. Los ciclos anteriores habían terminado correctamente y el registro del servicio no recogía errores de corrupción. Un bloqueo durante las consultas simultáneas de verificación es una causa posible del aviso.
- El disco de la biblioteca tenía 231 GiB libres y el de la base de datos, 667 GiB libres. La comprobación completa de SQLite devolvió un resultado correcto para 106.392 registros y no detectó relaciones inválidas.
- Se detuvo el monitor de forma ordenada para respaldar la configuración y la base de datos. Se cotejaron las huellas de cinco archivos del respaldo, guardado en un directorio privado de la cuenta local. Las credenciales y la configuración activa se conservaron.
- La comparación de solo lectura de toda la unidad superó los cuatro minutos y se interrumpió. Tras reanudar el monitor, el cliente consultó Microsoft, comprobó la base, revisó el sistema de archivos local y completó un ciclo sin errores de subida, descarga ni papelera. No encontró cambios remotos que aplicar.
- La comparación de la Biblioteca Jurídica desde un perfil temporal terminó con estado `IN SYNC` y sin diferencias pendientes en ninguna dirección. El monitor completó un segundo ciclo sin errores.
- Tras el reinicio se confirmaron de nuevo los 34 destinos de la biblioteca mediante tamaño y huella. No se ejecutó una resincronización completa ni se reemplazó la base. No se eliminó ni se sobrescribió ningún documento en la intervención.

## Texto completo para NotebookLM

Diagnóstico del 11 de diciembre de 2026. El índice público contiene 2.199 documentos. La biblioteca local contiene 6.679 PDF y el índice textual conoce 6.611 rutas. Las 68 rutas restantes estaban pendientes de extracción al comenzar el diagnóstico.

| Estado del índice textual | PDF por ruta |
| --- | ---: |
| Con texto extraído | 6.468 |
| Sin texto extraíble | 107 |
| Error de extracción | 36 |
| Total en SQLite | 6.611 |

SQLite guarda **281.722.669 palabras**, **1.768.359.982 caracteres Unicode** y **1.424.252 separadores de página**, contando todas sus copias. Se consideró palabra cada secuencia separada por espacios en blanco. La tabla de contenido de FTS5 conserva el resultado de Poppler, incluidos los saltos de página. Todos los registros con texto terminan en un separador. El ordinal corresponde a la posición en el PDF. La numeración impresa solo se puede atribuir al original tras revisarla.

Hay **890.354 páginas sin texto extraído** repartidas entre **2.338 PDF con capa textual**. En **1.706** de esos PDF la extracción deja vacía al menos la mitad de las páginas. Una página vacía puede ser una página de cortesía, una imagen o un escaneo sin OCR. Hay 42 extracciones con caracteres de sustitución de Unicode. Estas cifras miden la cobertura del texto disponible y son compatibles con PDF que solo contienen una portada o un fragmento de la edición.

En seis PDF de muestra se reprodujo el texto guardado byte a byte con Poppler y se cotejaron los separadores con el número de páginas devuelto por `pdfinfo`. Los 36 PDF con error de extracción también dieron errores de estructura en `pdfinfo`.

### Resultado tras deduplicar y extraer los pendientes

Se identificaron **3.391 PDF únicos** por SHA-256 y **3.288 copias binarias**. El generador preparó el texto disponible de **3.301 PDF únicos**, incluidos 31 cuyo texto se recuperó durante la ejecución. El corpus resultante contiene **188.994.631 palabras**, **1.186.529.887 caracteres Unicode** y **824.080 páginas representadas**.

Quedan **70 PDF únicos sin texto**, pendientes de OCR, y **20 PDF únicos con error de extracción**. Los volúmenes representan **472.336 páginas sin texto** de 1.275 PDF con extracción parcial. En 885 de esos documentos falta texto en al menos la mitad de las páginas. El informe local también identifica 25 documentos con caracteres de sustitución.

| Materia | Volúmenes privados |
| --- | ---: |
| Derecho civil | 487 |
| Derecho romano, incluidas fuentes y proceso | 199 |
| Derecho mercantil | 8 |
| Derecho procesal | 6 |
| Derecho penal | 3 |
| Administrativo, constitucional, internacional y laboral | 4 |
| Por clasificar | 569 |
| **Total** | **1.276** |

El reparto inicial ocupa **26 cuadernos privados**, con 50 fuentes en cada uno de los primeros 25 y 26 en el último. A 100, 300, 500 o 600 fuentes cabrían en 13, 5, 3 o 3 cuadernos, respectivamente. El manifiesto registra la distribución y conserva las asignaciones existentes cuando la capacidad lo permite. El volumen más largo contiene 950.000 unidades UTF-16 y el más extenso en palabras contiene 301.536.

### Preparación incremental

El mismo acceso directo del actualizador ejecuta la preparación al terminar el flujo normal. Reutiliza el texto recién extraído durante un alta y consulta el SQLite existente en modo de solo lectura. Una caché privada de tamaño, fecha de modificación y SHA-256 evita volver a leer originales cuyo tamaño y fecha coinciden. El generador extrae las altas y versiones que todavía carecen de texto utilizable. Un PDF sin texto queda pendiente de OCR. Los errores se reintentan al detectar cambios en el PDF o al ejecutar el generador con `--reintentar-errores`.

Los volúmenes contienen el texto disponible y una cabecera bibliográfica por obra o continuación. Usan la materia de las carpetas o una materia inequívoca de la ficha existente. Las obras sin clasificación suficientemente clara quedan en «Por clasificar». Se conserva cada PDF distinto, incluidas ediciones distintas. Solo se colapsan copias con la misma huella binaria. Distintos escaneos o compresiones de una misma edición pueden seguir apareciendo por separado.

El directorio habitual es `~/.local/share/biblioteca-ulpiano/notebooklm/`. El manifiesto `informe.json` incluye el reparto por cuaderno, los recuentos, los pendientes de extracción y las rutas que conviene revisar para OCR. Los volúmenes de investigación son privados por defecto. El fichero de trabajo `derechos.json` puede acreditar la publicación por SHA-256 real de la edición. Cada entrada aprobada usa `acceso: "publico"` y una cadena `evidencia` con la justificación verificable. Los campos opcionales `materia` y `bibliografia` permiten registrar correcciones verificadas. El dominio público de una obra se revisa para la edición concreta, incluidas traducciones y materiales añadidos.

### Capacidad de Google Docs y NotebookLM

| Límite | Capacidad |
| --- | ---: |
| Google Docs | 1.020.000 caracteres |
| Archivo de texto convertido a Google Docs | 50 MB |
| NotebookLM por fuente | 500.000 palabras |
| Archivo subido a NotebookLM | 200 MB |
| Fuentes por cuaderno según el plan | 50, 100, 300, 500 o 600 |
| Tope del generador por volumen | 950.000 unidades UTF-16 y 450.000 palabras |

El plan conservador usa 50 fuentes por cuaderno nuevo. Las fuentes que ya están en un cuaderno consumen capacidad. Se puede ajustar el reparto con el plan real de la cuenta. [Límites de Drive](https://support.google.com/drive/answer/37603?hl=es), [fuentes admitidas en NotebookLM](https://support.google.com/gemininotebook/answer/16215270?hl=es), [planes y cuotas](https://support.google.com/gemininotebook/answer/16213268?hl=es).

### Drive, piloto y pasos pendientes

La búsqueda en Drive encontró documentos individuales de texto y el **Suplemento bibliográfico permanente**. El suplemento sirve de fuente de inventario. La búsqueda por nombres y contenido no confirmó una serie de volúmenes temáticos de cobertura completa cuya paginación y derechos se pudieran verificar. Cualquier documento ya existente se puede mantener enlazado desde su ubicación actual si se verifica su edición, cobertura y autorización para ese cuaderno.

El piloto usó una cita del artículo 1 de la Constitución de Cádiz de 1812 en un Google Doc independiente. Se leyó el marcador inicial y se cambió por un segundo marcador. La lectura posterior confirmó una nueva revisión con el mismo identificador. El acceso a la interfaz de NotebookLM falló en esta sesión. Para completar el piloto, una sesión autenticada debe importar ese Doc desde el selector de Drive en un cuaderno de prueba y observar el cambio de un marcador nuevo tras editar el mismo Doc. Google documenta la sincronización automática de las fuentes importadas desde Drive y un control manual para pedir la actualización. [Fuente histórica del Congreso](https://www.congreso.es/constitucion/ficheros/historicas/cons_1812.pdf#page=1), [sincronización de fuentes de Drive](https://support.google.com/gemininotebook/answer/16215270?hl=es).

Las pruebas aisladas verificaron la deduplicación de copias binarias, la conservación de ediciones diferentes, el reaprovechamiento de SQLite y la caché, la división de una página superior al límite, el reparto por acceso y el rechazo de un documento de destino compartido. Un simulador de Drive comprobó que la segunda ejecución evita escrituras y que modificar un volumen conserva su ID. Se cotejaron los 1.276 archivos locales con sus huellas y límites. En Drive real, la conversión mediante el remoto de escritura conservó el ID y la secuencia completa de palabras del piloto. Google Docs modificó tabulaciones y líneas en blanco al exportar. Los archivos TXT locales conservan el espaciado original del texto extraído, con marcadores explícitos en los saltos de página.

La API oficial de NotebookLM para empresas permite incorporar fuentes por lote con `notebooks.sources.batchCreate`. Requiere un cuaderno del proyecto de Google Cloud y autorización de Drive mediante credenciales de usuario para Google Docs. Para el cuaderno existente se requiere vincular las fuentes nuevas desde la interfaz, salvo que se confirme que pertenece a un despliegue empresarial compatible. [API oficial de fuentes](https://docs.cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/api-notebooks-sources), [compatibilidad de cuadernos](https://docs.cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/faq).

La sincronización masiva queda pendiente del piloto. Una vez comprobado, el archivo privado `drive.json` registra `piloto_verificado: true`, la capacidad opcional `fuentes_por_cuaderno` y el objeto `carpetas`, que admite los identificadores de carpetas personales y exclusivas para `publico` y `privado`. El actualizador usa el remoto `gdrive-ulpiano` para renovar la autorización y la API de Drive v3 para crear o actualizar los Google Docs derivados. Comprueba los permisos del destino, conserva los identificadores y coteja todas las palabras de la exportación antes de registrar cada revisión como sincronizada. Las revisiones aplicadas quedan en `drive-estado.json`. Si retira un volumen gestionado, su documento conserva el ID y muestra un aviso de retirada. La fuente retirada puede seguir contando para la cuota hasta que se desvincule del cuaderno. [Conversión y actualización de archivos en Drive](https://developers.google.com/workspace/drive/api/guides/manage-uploads).

Antes de vincular los volúmenes hay que comprobar los accesos del cuaderno de destino. El cuaderno compartido solo recibe fuentes con derechos acreditados. Los volúmenes de investigación requieren cuadernos privados. También queda pendiente revisar los OCR parciales, los errores de extracción y las materias sin identificar.

## Exclusión selectiva de manuales comerciales

El catálogo conserva fichas bibliográficas de *El Derecho romano como introducción al Derecho*, *Lecciones de Derecho Romano* y *Bases del sistema jurídico continental*. Las fichas muestran «Sin acceso al texto completo». En el manual de introducción se cotejó la secuencia de ediciones de 2010, 2013, 2019 y 2023 con los preliminares. La ficha de 2019 conserva su año y editorial. Su ISBN requiere confirmación independiente. *Lecciones de Derecho Romano* cuenta con ficha comercial de 2026 y el corpus local cotejado carece de una copia identificada de esa obra. La regla protege futuras altas del autor y las copias con ISBN identificado. [Introducción, edición de 2013](https://dialnet.unirioja.es/servlet/libro?codigo=501746) · [Edición de 2023](https://www.marcialpons.es/libros/el-derecho-romano-como-introduccion-al-derecho/9788419628404/) · [Lecciones](https://libreriabosch.com/libro/73267/LECCIONES-DE-DERECHO-ROMANO) · [Bases](https://portalinvestigacion.um.es/documentos/6a3909cc17a6741e2ce2ef47).

Se retiraron 25 rutas locales identificadas por título, portada o huella de copia. De ellas, 12 ocupaban identificadores en el índice posicional público, con 738.586 posiciones, y dos figuraban en el índice anterior. También se retiraron los vínculos cruzados de las ediciones protegidas. Los identificadores vacíos conservan la numeración de los documentos ajenos a la exclusión. Las antiguas URL de PDF del perfil devolvieron HTTP 404 en el perfil de la UM y en Netlify durante la comprobación.

Las altas y los exportadores públicos aplican la exclusión por nombre, portada e identidad binaria según corresponda. Para depurar un índice posicional nuevo, ejecutar `proteger_indice.py` en la copia de publicación con la lista privada de rutas verificadas y comprobar el resultado con `tests/manuales-restringidos.py`. La revisión de nuevas ediciones debe distinguir variantes de nombre, copias recompuestas y obras de otros autores con títulos parecidos.

Los originales, la base SQLite y NotebookLM quedan bajo su gestión privada habitual. Las revisiones antiguas de Git y copias en caché pueden conservar rutas o índices previos. Los enlaces de OneDrive que ya circulaban dependen de los permisos del servicio y se revisan de forma separada.
