# Estado técnico de la Biblioteca de Ulpiano

Actualizado el 10 de diciembre de 2026.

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
