# Estado técnico de la Biblioteca de Ulpiano

Revisión del 9 de diciembre de 2026.

## Inventario y diagnóstico

- La bandeja de Google Drive contenía **34 PDF**. El registro local reunía **28 traslados pendientes**, dos más que los 26 de la estimación inicial. Los 28 destinos figuraban en el índice publicado y coincidían con las copias locales. El cliente de OneDrive confirmó la sincronización de los 28 mediante tamaño y huella digital.
- Los otros **6 PDF** se revisaron sin trasladarlos. La clasificación propuesta asigna dos a Procesal, uno a Proceso romano y tres a Civil. Quedó sin confirmar el año de uno de los manuales.
- El remoto habitual de rclone tenía acceso de solo lectura. Se preparó un remoto separado y Google aceptó la autorización con el cliente que ya se utilizaba para la lectura. Queda por comprobar el permiso efectivo de traslado en las carpetas de destino. El acceso a los PDF del sitio sigue pasando por la autenticación de la Universidad de Murcia.

## Cambios y pruebas

El actualizador lee hasta tres páginas, recurre a OCR cuando el texto extraído es insuficiente y contrasta el autor y el título con el nombre del archivo. Propone una carpeta según la materia y deja en la bandeja los casos ambiguos. Muestra el progreso y genera un informe local con el resultado y el motivo de cada incidencia.

Antes de publicar una incorporación exige una copia de OneDrive confirmada. Antes de retirar el original de la bandeja de Drive comprueba que el destino está publicado, que las huellas coinciden y que no existe otro archivo con el mismo nombre. El traslado está diseñado como un cambio de carpeta que conserva el identificador de Drive. Se conservan las copias antiguas de OneDrive que sostienen enlaces existentes.

Se verificaron los 28 destinos con el inventario real de OneDrive y se ejecutó el OCR sobre tres PDF escaneados de la bandeja. La prueba de principio a fin se hizo en un entorno temporal, con un PDF real, un repositorio Git de prueba y un Drive simulado. Comprobó la espera hasta confirmar OneDrive, la actualización del índice, el bloqueo ante un destino ocupado, el reintento y la conservación del original. Se verificó también que una segunda ejecución no repite un traslado completado.

## Pendiente

La bandeja real queda intacta. Falta comprobar el traslado con escritura en Drive y ejecutar el lote real en una sesión de mantenimiento. El índice público y sus enlaces no se modificaron durante las pruebas. Esta publicación solo incluye el actualizador y este informe.
