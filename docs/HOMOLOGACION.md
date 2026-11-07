# Cómo probar Kairos contra la homologación de ARCA

## Estado de esta entrega

Actualización del 7 de noviembre de 2026: el usuario generó un certificado en WSASS y autorizó WSFE. Se verificó localmente que la clave restaurada corresponde al certificado. La autenticación WSAA, la consulta WSFEv1 y el test de sólo lectura fueron exitosos. Posteriormente se ejecutó una única emisión de homologación: factura B `00001-00000001`, exenta, ARS 100.00. Se obtuvo CAE, la consulta independiente coincidió y se generó el PDF rotulado sin validez fiscal. No se enviaron correos ni se utilizaron endpoints de producción.

El acceso al motor Docker estuvo inicialmente denegado. Después de que el usuario habilitó las aprobaciones, se pudo compilar y probar el proyecto con permisos explícitos. Los pasos siguientes quedan como guía reproducible; siguen pendientes las pruebas reales de factura A e IVA 21%.

## 1. Habilitar el acceso de pruebas

1. Ingresar al portal oficial con la clave fiscal de una persona humana autorizada. No compartir la clave fiscal con la aplicación.
2. En el Administrador de Relaciones, adherir **WSASS — Autoservicio de Acceso a APIs de Homologación**.
3. Generar una clave privada y una solicitud de certificado (CSR) para homologación. Por ejemplo, con OpenSSL, desde la raíz del proyecto:

```powershell
openssl genrsa -out secrets/arca.key 2048
openssl req -new -key secrets/arca.key -out secrets/arca.csr -subj "/C=AR/O=Kairos/CN=kairos-homologacion/serialNumber=CUIT TU_CUIT_DE_11_DIGITOS"
```

Reemplazar el CUIT del ejemplo por el que corresponda al trámite. La clave permanece en el equipo; el CSR es lo que se presenta a WSASS. Esta implementación espera una clave PEM sin contraseña, protegida mediante permisos del sistema de archivos y montaje de sólo lectura.

4. Gestionar el certificado de homologación en WSASS y guardarlo en formato PEM como `secrets/arca.crt`. Si se descargó en DER, convertirlo con `openssl x509 -inform DER -in certificado.cer -out secrets/arca.crt`.
5. Autorizar/asociar el certificado al servicio **WSFE** y al CUIT representado que se usará para probar. Para obtener el ticket por WSAA, el nombre técnico del servicio es `wsfe`.
6. Consultar/habilitar el punto de venta de homologación correspondiente. No asumir que el punto de venta de producción está disponible en pruebas. Usar los datos y permisos efectivamente habilitados.

La guía oficial determina los requisitos vigentes de WSASS y de representación. Si el portal deniega el trámite o la asociación, detenerse y resolverlo con el administrador de clave fiscal/ARCA; no sustituir por credenciales de terceros.

## 2. Configurar el proyecto

Copiar `.env.example` a `.env`, cambiar contraseñas y completar:

```dotenv
ARCA_CUIT=CUIT_REPRESENTADO_DE_11_DIGITOS
ARCA_CERT=/run/secrets/arca.crt
ARCA_KEY=/run/secrets/arca.key
ARCA_POINT_OF_SALE=PUNTO_HABILITADO_EN_HOMOLOGACION
ISSUER_NAME=Kairos
ISSUER_ADDRESS=DOMICILIO_FISCAL
ISSUER_IVA=Responsable inscripto
ISSUER_IIBB=IDENTIFICACION_CORRESPONDIENTE
ISSUER_START_DATE=FECHA_CORRESPONDIENTE
```

Los valores de arriba son marcadores, no credenciales válidas. No versionar `.env`, la clave ni el certificado. El ejemplo de cliente CSV tampoco garantiza que ARCA acepte ese receptor: usar datos admitidos para tu prueba.

## 3. Probar autenticación y consulta, sin emitir

Una vez iniciado el proyecto según el README:

```powershell
docker compose run --rm backend python manage.py check_arca
docker compose run --rm -e RUN_ARCA_SANDBOX=1 backend python -m unittest discover -s tests -p test_homologation.py -v
```

Esto firma un ticket, llama a WSAA, y consulta el último comprobante B del punto de venta configurado. No emite comprobantes. El resultado esperado es una consulta exitosa y un número mayor o igual a cero. Guardar fecha y resultado, sin copiar tokens ni claves.

Los workers comparten un caché de tickets en el volumen `media` para evitar pedir tickets repetidos desde distintos procesos. Si se ejecuta otra aplicación con el mismo certificado, puede haber conflictos de tickets; usar un certificado dedicado a este piloto.

## 4. Probar emisión real en homologación

1. Ingresar con el usuario creado en la interfaz de Kairos.
2. Registrar un cliente de prueba admitido por ARCA con documento y código IVA adecuados al comprobante.
3. Crear una factura B por un importe pequeño en ARS. Dejar **Exento**, que es el valor predeterminado. Indicar fechas válidas y programarla para el día de hoy y una hora ya alcanzada. El vencimiento no puede ser anterior al fin del servicio.
4. Con worker y Beat funcionando, actualizar el listado después del próximo ciclo. Verificar estado `authorized`, número y CAE. Descargar el PDF de prueba.
5. Registrar el ID interno y ejecutar una consulta independiente del comprobante:

```powershell
docker compose run --rm backend python manage.py consult_arca --type 6 --number NUMERO_OBTENIDO
```

6. Confirmar que la consulta devuelve autorización y que coincide con el PDF, cuyo total debe ser igual al importe exento. Repetir con otro concepto/período y **Agregar IVA 21%**, verificando neto, IVA y total; luego repetir con factura A y un receptor habilitado para ese tipo.
7. Intentar crear otra factura para el mismo cliente/concepto/período: debe rechazarse por duplicada. No cambiar artificialmente el concepto para evitar la restricción.

La prueba de emisión es deliberada y se dispara al crear/programar una factura; no se ejecuta desde la suite automática. El código sólo contiene URLs de homologación y todos los PDF indican que carecen de validez fiscal.

## Diagnóstico

- **Faltan credenciales:** completar certificado, clave y CUIT; revisar rutas dentro del contenedor.
- **Usuario no autorizado/CUIT no incluido:** revisar asociación en WSASS y representación.
- **Ticket ya válido:** usar el caché compartido y un certificado dedicado. No insistir generando tickets en bucle.
- **Punto de venta o datos rechazados:** verificar configuración y tablas del servicio; no es un problema que deba corregirse enviando repetidamente la misma factura.
- **Timeout/estado uncertain:** usar reintento; primero se consulta el número reservado. No eliminar la fila, cambiarle el número o emitir desde otra aplicación para eludir el problema.
- **rejected/blocked:** la serie se detiene. El MVP requiere revisión técnica y fiscal; no incluye aún un editor para corregir estos casos. Resolver antes de continuar el piloto.
- **Acceso de red o Docker denegado:** ejecutar desde un equipo autorizado. No desactivar la validación TLS.

## Fuentes oficiales consultadas

- [WSAA: certificados, asociación y endpoints](https://www.arca.gob.ar/ws/documentacion/wsaa.asp).
- [Entorno de prueba y WSASS](https://www.arca.gob.ar/fe/ayuda/entorno-prueba.asp).
- [Manuales WSFEv1](https://www.arca.gob.ar/ws/documentacion/ws-factura-electronica.asp).
- [Manual WSFEv1 consultado: v4.7, revisión 01/09/2026](https://www.arca.gob.ar/ws/documentacion/manuales/manual-desarrollador-ARCA-COMPG.pdf).

WSAA homologación: `https://wsaahomo.afip.gov.ar/ws/services/LoginCms?WSDL`.
WSFEv1 homologación: `https://wswhomo.afip.gov.ar/wsfev1/service.asmx?WSDL`.

Antes de ampliar o pasar a producción, volver a consultar la documentación oficial: los manuales de homologación pueden tener adecuaciones adicionales.
