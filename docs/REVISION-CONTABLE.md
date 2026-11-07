# Revisión contable previa a producción — Kairos Facturación

Fecha: ____________________  Revisor/a: ____________________

## Objetivo

Validar que el sistema facture las operaciones de Kairos con el tratamiento fiscal correcto antes de habilitar ARCA en producción. El contador revisa los criterios fiscales y los comprobantes; la revisión de infraestructura y código corresponde al responsable técnico.

El sistema es un piloto funcional probado en homologación. La aceptación de una solicitud por ARCA en ese entorno demuestra el funcionamiento de la integración, pero no acredita que cada operación esté correctamente encuadrada ni autoriza su uso en producción.

## Funcionamiento y alcance actual

La aplicación administra clientes, prepara facturas A/B de servicios, permite revisar y aprobar lotes y programar facturación mensual. Admite importes fijos o variables aprobados por período, IVA exento por defecto e IVA 21% opcional. Solicita autorización a ARCA, genera el PDF con QR y CAE, lo archiva en Drive y prepara su envío por correo.

Si faltan datos obligatorios o un importe variable aprobado, no se emite ni se envía y se muestra un aviso en el panel. No se completan datos por suposición. Los comprobantes autorizados conservan sus datos y las decisiones administrativas dejan historial.

Actualmente se utilizan exclusivamente los servicios de homologación. Los correos se redirigen a una casilla de pruebas y el envío a clientes reales está bloqueado. No se implementaron notas de crédito/débito, exportación, percepciones, otros tributos ni todos los regímenes especiales; confirmar si alguno resulta necesario antes de aprobar el alcance.

## Datos y criterios que debe confirmar el contador

| Tema | Confirmación requerida | Resultado / observaciones |
|---|---|---|
| Emisor | CUIT que realmente factura, razón social, domicilio fiscal, condición IVA, Ingresos Brutos e inicio de actividades. Verificar contra documentación vigente. | |
| Servicios | Enumerar los servicios que se facturan y su descripción en el comprobante. | |
| IVA | Confirmar por servicio cuándo corresponde exento, gravado o no gravado y la alícuota aplicable. Justificar la exención. La condición fiscal del cliente por sí sola no determina el tratamiento de la operación. | |
| Precios | Confirmar si el precio acordado es neto o final con IVA incluido. La aplicación toma el importe cargado como neto y suma IVA cuando se selecciona 21%. | |
| Comprobantes | Determinar cuándo corresponde A/B y si hacen falta otros tipos, leyendas o regímenes no implementados. | |
| Clientes | Validar identificación, condición frente al IVA, domicilio y datos obligatorios de cada caso. | |
| Fechas | Definir período del servicio, fecha de emisión, vencimiento y momento en que corresponde facturar. No confundir el mes del archivo PDF con la fecha fiscal. | |
| Variables | Acordar origen de horas, tarifa, redondeo, ajustes y quién aprueba el importe antes de emitir. La futura integración con RR. HH. todavía no está implementada. | |
| Otros conceptos | Confirmar si aplican descuentos, anticipos, retenciones, percepciones u otros tributos y qué debe mostrar o calcular la aplicación. | |
| PDF | Comparar con comprobantes habituales: datos fiscales, letra, numeración, conceptos, fechas, neto, exento, IVA, total, CAE, vencimiento del CAE y QR. | |
| Producción | Confirmar punto de venta para Web Services, domicilio asociado y habilitaciones necesarias para los comprobantes previstos. No copiar automáticamente el punto de venta de prueba. | |
| Correcciones | Acordar cómo emitir y registrar notas de crédito/débito cuando corresponda. Cancelar un intento local no anula una factura autorizada. | |
| Control mensual | Definir quién compara las facturas autorizadas con ARCA y los registros contables y cómo recibe la información. | |

## Material para revisar

- Un comprobante habitual de la empresa, con datos representativos.
- PDF de homologación A y B generados por la aplicación y detalle de sus importes.
- Listado de servicios, precios y tratamiento fiscal propuesto para cada uno.
- Un ejemplo de servicio variable: horas, tarifa, aprobación y total.
- Listado de excepciones que ocurren realmente en la empresa.

## Casos de aceptación

Registrar para cada caso el resultado esperado, el resultado observado y el comprobante de prueba correspondiente. No emitir comprobantes reales para realizar esta revisión inicial.

| Caso | Resultado esperado por el contador | Resultado / evidencia |
|---|---|---|
| Servicio exento | Tratamiento e importes correctos para un servicio cuya exención fue confirmada. | |
| Servicio gravado al 21% | Neto 100, IVA 21, total 121; confirmar además el criterio de precios contratado. | |
| Factura A | Receptor y tratamiento admitidos para ese tipo de comprobante. | |
| Factura B | Receptor y tratamiento admitidos para ese tipo de comprobante. | |
| Servicio variable | Coincidencia entre horas aprobadas, tarifa, neto e impuestos. | |
| Datos o importe faltantes | Sin emisión ni envío; aviso visible para el operador. | |
| Aprobación repetida de un lote | Sin duplicación de sus facturas. | |
| Factura autorizada incorrecta | Procedimiento de ajuste definido, sin editar ni borrar el comprobante autorizado. | |

## Decisión

- [ ] Conforme para el alcance indicado, sujeto a completar el despliegue técnico y las habilitaciones de producción.
- [ ] Conforme con condiciones que deben resolverse antes de emitir.
- [ ] No conforme; requiere cambios y nueva revisión.

Servicios y operaciones aprobados: __________________________________________

Excepciones y operaciones excluidas: ________________________________________

Cambios requeridos, responsables y fecha: ___________________________________

Nombre del contador/a y constancia de conformidad: ___________________________

La conformidad contable no activa automáticamente producción. Antes de habilitarla deben completarse credenciales, punto de venta, acceso seguro, backups y revisión técnica. La habilitación de correos a clientes reales requiere una decisión separada.

## Referencias

- [ARCA: datos de los comprobantes](https://www.arca.gob.ar/fe/emision-autorizacion/datos-comprobantes.asp).
- [ARCA: documentación de Web Services de factura electrónica](https://www.arca.gob.ar/ws/documentacion/ws-factura-electronica.asp).
- [Guía de operación y límites del piloto](OPERACION.md).
