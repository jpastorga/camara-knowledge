# Muestra de citas para revisión humana

Versión editorial en español. [Original preservado](../../../evaluation/rag-pipeline-2026-12-03/citation-review.md) · [Índice de entrega](../README.md).
Estado: **Evidencia histórica o auxiliar del 3 de diciembre de 2026**. Las propuestas y pendientes históricos se leen con su fecha;
los resultados actuales están en el estudio prospectivo. Los comandos y rutas
en código se interpretan desde la raíz del repositorio.

Origen: tres respuestas históricas; ocho pares grupo de afirmaciones–fuente. La columna de revisión humana sigue vacía.

Para cada par, marcar: respaldado, parcial, no respaldado o incierto. Comprobar la versión y todas las afirmaciones del grupo. Cuando una afirmación cita dos versiones, una fuente puede respaldar solo una parte: no confundir respaldo conjunto con respaldo de una sola fuente.

Registrar cada ID y el juicio propio, sin etiquetas sugeridas. Si un par es parcial o incorrecto, indicar brevemente qué falta.

### c01

Pregunta: En SIM Swap 2.2.0, ¿qué endpoint permite comprobar si hubo un cambio de SIM durante las últimas 24 horas, cómo se configura ese período y qué campo devuelve el resultado?

Afirmación: En **SIM Swap 2.2.0**, el endpoint es **`POST /check`**. Para consultar las últimas 24 horas, enviá `maxAge: 24` en el cuerpo JSON; el período se expresa en horas. [9]

Fuente citada [9], chunk 99607aae-df50-58f4-b975-5265b3a8e6a0:

```yaml
API: sim-swap
Version: 2.2.0
Title: POST /check · checkSimSwap · request

api: SIM Swap
version: 2.2.0
method: POST
path: /check
operationId: checkSimSwap
summary: Check SIM swap
kind: request
section_path: /requestBody
data:
  description: 'Create a check SIM swap request for a phone number.

    '
  content:
    application/json:
      schema:
        type: object
        description: Definition of the data that must be provided in the request body
          for check operation
        properties:
          phoneNumber:
            description: A public identifier addressing a telephone subscription.
              In mobile networks it corresponds to the MSISDN (Mobile Station International
              Subscriber Directory Number). In order to be globally unique it has
              to be formatted in international format, according to E.164 standard,
              prefixed with '+'.
            type: string
            pattern: ^\+[1-9][0-9]{4,14}$
            maxLength: 16
            example: '+123456789'
          maxAge:
            type: integer
            example: 240
            description: 'Period in hours to be checked for SIM swap.

              '
            format: int32
            minimum: 1
            maximum: 2400
            default: 240
      examples:
        CHECK_3LEGS:
          summary: Check request with 3-legged access tokens
          description: Check request with 3-legged access tokens
          value:
            maxAge: 120
        CHECK_2LEGS:
          summary: Check request without 3-legged access tokens
          description: Check request in 2-legs (with phoneNumber in the request body)
          value:
            phoneNumber: '+346661113334'
            maxAge: 120
  required: true

```

Juicio humano: pendiente.

### c02

Pregunta: En SIM Swap 2.2.0, ¿qué endpoint permite comprobar si hubo un cambio de SIM durante las últimas 24 horas, cómo se configura ese período y qué campo devuelve el resultado?

Afirmación: La respuesta devuelve el campo booleano **`swapped`**, que indica si hubo un cambio de SIM dentro del período especificado. [3]

Fuente citada [3], chunk e38f330f-503b-5985-a8df-088cf96472a6:

```yaml
API: sim-swap
Version: 2.2.0
Title: POST /check · checkSimSwap · response 200

api: SIM Swap
version: 2.2.0
method: POST
path: /check
operationId: checkSimSwap
summary: Check SIM swap
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Returns whether a SIM swap has been performed during a past period
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        description: Correlator string, UUID format recommended but any string matching
          the pattern can be used
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        maxLength: 256
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        description: Definition of the data that can be returned in the response body
          for check operation
        required:
        - swapped
        properties:
          swapped:
            type: boolean
            description: Indicates whether the SIM card has been swapped during the
              period within the provided age.

```

Juicio humano: pendiente.

### c03

Pregunta: En Device Swap, ¿qué cambió en la definición y los límites de monitoredPeriod de POST /retrieve-date entre 1.0.0 y 1.1.0?

Afirmación: - **Significado:** en **1.0.0** se decía que podía incluirse si el último cambio de dispositivo ocurrió antes del período monitoreado. En **1.1.0** se define como **opcional** y, cuando está presente, indica el período de supervisión (en días) que admite el operador; además, señala que **no se detectaron cambios de dispositivo durante ese período**. [2] [1]

Fuente citada [2], chunk e472998c-192a-51c0-b72d-8de766143b6a:

```yaml
API: device-swap
Version: 1.0.0
Title: POST /retrieve-date · retrieveDeviceSwapDate · response 200

api: Device Swap
version: 1.0.0
method: POST
path: /retrieve-date
operationId: retrieveDeviceSwapDate
summary: Get last device swap date
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Contains information about Device swap change
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        required:
        - latestDeviceChange
        properties:
          latestDeviceChange:
            type: string
            format: date-time
            description: Timestamp of latest device swap performed. It must follow
              [RFC 3339](https://datatracker.ietf.org/doc/html/rfc3339#section-5.6)
              and must have time zone.
            nullable: true
            example: '2023-07-03T14:27:08.312+02:00'
          monitoredPeriod:
            type: integer
            description: Timeframe in days for device change supervision for the phone
              number. It could be valued in the response if the latest Device swap
              occurred before this monitored period.
            example: 120
      examples:
        RETRIEVE_DATE:
          summary: Lastest Device swap date is send back
          value:
            latestDeviceChange: 2024-09-18 07:37:53.471829+00:00
        RETRIEVE_MONITORED_PERIOD:
          summary: null is send back for the date but a monitoredPeriod is provided
          value:
            latestDeviceChange: null
            monitoredPeriod: 120
        RETRIEVE_MONITORED_NULL:
          summary: Only null value is retrieved
          value:
            latestDeviceChange: null

```

Juicio humano: pendiente.

### c04

Pregunta: En Device Swap, ¿qué cambió en la definición y los límites de monitoredPeriod de POST /retrieve-date entre 1.0.0 y 1.1.0?

Afirmación: - **Significado:** en **1.0.0** se decía que podía incluirse si el último cambio de dispositivo ocurrió antes del período monitoreado. En **1.1.0** se define como **opcional** y, cuando está presente, indica el período de supervisión (en días) que admite el operador; además, señala que **no se detectaron cambios de dispositivo durante ese período**. [2] [1]

Fuente citada [1], chunk 90f64047-59f1-5d8d-be9f-0ca5d0c20ddf:

```yaml
API: device-swap
Version: 1.1.0
Title: POST /retrieve-date · retrieveDeviceSwapDate · response 200

api: Device Swap
version: 1.1.0
method: POST
path: /retrieve-date
operationId: retrieveDeviceSwapDate
summary: Get last device swap date
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Contains information about Device swap change
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        description: Correlator string, UUID format recommended but any string matching
          the pattern can be used
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        maxLength: 256
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        description: Definition of the data that can be returned in the response body
          for retrieve-date operation
        required:
        - latestDeviceChange
        properties:
          latestDeviceChange:
            type: string
            format: date-time
            description: Timestamp of latest device swap performed. It must follow
              [RFC 3339](https://datatracker.ietf.org/doc/html/rfc3339#section-5.6)
              and must have time zone.
            maxLength: 64
            nullable: true
            example: '2023-07-03T14:27:08.312+02:00'
          monitoredPeriod:
            type: integer
            description: Timeframe in days for device change supervision for the phone
              number. Optional. Included in the response to indicate the monitored
              time frame (in days) supported by the Network Operator. When present,
              it indicates that no device swap events were detected during this monitored
              period.
            format: int32
            minimum: 1
            maximum: 999
      examples:
        RETRIEVE_DATE:
          summary: Latest Device swap date is sent back
          description: Latest device swap date is sent back
          value:
            latestDeviceChange: '2024-09-18T07:37:53.471829447Z'
        RETRIEVE_MONITORED_PERIOD:
          summary: null is sent back for the date but a monitoredPeriod is provided
          description: As latest device swap date is too long ago, null value is sent
            back with a monitored period
          value:
            latestDeviceChange: null
            monitoredPeriod: 120
        RETRIEVE_MONITORED_NULL:
          summary: Only null value is retrieved
          description: As latest device swap date is too long ago, null value is sent
            back
          value:
            latestDeviceChange: null

```

Juicio humano: pendiente.

### c05

Pregunta: En Device Swap, ¿qué cambió en la definición y los límites de monitoredPeriod de POST /retrieve-date entre 1.0.0 y 1.1.0?

Afirmación: - **Límites y formato:** en **1.0.0** solo se especificaba que era un entero, sin formato numérico ni límites declarados. En **1.1.0** se especifica `int32`, con mínimo **1** y máximo **999**. [2] [1]

Fuente citada [2], chunk e472998c-192a-51c0-b72d-8de766143b6a:

```yaml
API: device-swap
Version: 1.0.0
Title: POST /retrieve-date · retrieveDeviceSwapDate · response 200

api: Device Swap
version: 1.0.0
method: POST
path: /retrieve-date
operationId: retrieveDeviceSwapDate
summary: Get last device swap date
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Contains information about Device swap change
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        required:
        - latestDeviceChange
        properties:
          latestDeviceChange:
            type: string
            format: date-time
            description: Timestamp of latest device swap performed. It must follow
              [RFC 3339](https://datatracker.ietf.org/doc/html/rfc3339#section-5.6)
              and must have time zone.
            nullable: true
            example: '2023-07-03T14:27:08.312+02:00'
          monitoredPeriod:
            type: integer
            description: Timeframe in days for device change supervision for the phone
              number. It could be valued in the response if the latest Device swap
              occurred before this monitored period.
            example: 120
      examples:
        RETRIEVE_DATE:
          summary: Lastest Device swap date is send back
          value:
            latestDeviceChange: 2024-09-18 07:37:53.471829+00:00
        RETRIEVE_MONITORED_PERIOD:
          summary: null is send back for the date but a monitoredPeriod is provided
          value:
            latestDeviceChange: null
            monitoredPeriod: 120
        RETRIEVE_MONITORED_NULL:
          summary: Only null value is retrieved
          value:
            latestDeviceChange: null

```

Juicio humano: pendiente.

### c06

Pregunta: En Device Swap, ¿qué cambió en la definición y los límites de monitoredPeriod de POST /retrieve-date entre 1.0.0 y 1.1.0?

Afirmación: - **Límites y formato:** en **1.0.0** solo se especificaba que era un entero, sin formato numérico ni límites declarados. En **1.1.0** se especifica `int32`, con mínimo **1** y máximo **999**. [2] [1]

Fuente citada [1], chunk 90f64047-59f1-5d8d-be9f-0ca5d0c20ddf:

```yaml
API: device-swap
Version: 1.1.0
Title: POST /retrieve-date · retrieveDeviceSwapDate · response 200

api: Device Swap
version: 1.1.0
method: POST
path: /retrieve-date
operationId: retrieveDeviceSwapDate
summary: Get last device swap date
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Contains information about Device swap change
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        description: Correlator string, UUID format recommended but any string matching
          the pattern can be used
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        maxLength: 256
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        description: Definition of the data that can be returned in the response body
          for retrieve-date operation
        required:
        - latestDeviceChange
        properties:
          latestDeviceChange:
            type: string
            format: date-time
            description: Timestamp of latest device swap performed. It must follow
              [RFC 3339](https://datatracker.ietf.org/doc/html/rfc3339#section-5.6)
              and must have time zone.
            maxLength: 64
            nullable: true
            example: '2023-07-03T14:27:08.312+02:00'
          monitoredPeriod:
            type: integer
            description: Timeframe in days for device change supervision for the phone
              number. Optional. Included in the response to indicate the monitored
              time frame (in days) supported by the Network Operator. When present,
              it indicates that no device swap events were detected during this monitored
              period.
            format: int32
            minimum: 1
            maximum: 999
      examples:
        RETRIEVE_DATE:
          summary: Latest Device swap date is sent back
          description: Latest device swap date is sent back
          value:
            latestDeviceChange: '2024-09-18T07:37:53.471829447Z'
        RETRIEVE_MONITORED_PERIOD:
          summary: null is sent back for the date but a monitoredPeriod is provided
          description: As latest device swap date is too long ago, null value is sent
            back with a monitored period
          value:
            latestDeviceChange: null
            monitoredPeriod: 120
        RETRIEVE_MONITORED_NULL:
          summary: Only null value is retrieved
          description: As latest device swap date is too long ago, null value is sent
            back
          value:
            latestDeviceChange: null

```

Juicio humano: pendiente.

### c07

Pregunta: En Device Swap, ¿qué cambió en la definición y los límites de monitoredPeriod de POST /retrieve-date entre 1.0.0 y 1.1.0?

Afirmación: Así, la versión 1.1.0 hace explícitos los límites y refina el significado; no convierte el campo en obligatorio. [1]

Fuente citada [1], chunk 90f64047-59f1-5d8d-be9f-0ca5d0c20ddf:

```yaml
API: device-swap
Version: 1.1.0
Title: POST /retrieve-date · retrieveDeviceSwapDate · response 200

api: Device Swap
version: 1.1.0
method: POST
path: /retrieve-date
operationId: retrieveDeviceSwapDate
summary: Get last device swap date
response_code: '200'
kind: response
section_path: /responses/200
data:
  description: Contains information about Device swap change
  headers:
    x-correlator:
      description: Correlation id for the different services
      schema:
        type: string
        description: Correlator string, UUID format recommended but any string matching
          the pattern can be used
        pattern: ^[a-zA-Z0-9-_:;.\/<>{}]{0,256}$
        maxLength: 256
        example: b4333c46-49c0-4f62-80d7-f0ef930f1c46
  content:
    application/json:
      schema:
        type: object
        description: Definition of the data that can be returned in the response body
          for retrieve-date operation
        required:
        - latestDeviceChange
        properties:
          latestDeviceChange:
            type: string
            format: date-time
            description: Timestamp of latest device swap performed. It must follow
              [RFC 3339](https://datatracker.ietf.org/doc/html/rfc3339#section-5.6)
              and must have time zone.
            maxLength: 64
            nullable: true
            example: '2023-07-03T14:27:08.312+02:00'
          monitoredPeriod:
            type: integer
            description: Timeframe in days for device change supervision for the phone
              number. Optional. Included in the response to indicate the monitored
              time frame (in days) supported by the Network Operator. When present,
              it indicates that no device swap events were detected during this monitored
              period.
            format: int32
            minimum: 1
            maximum: 999
      examples:
        RETRIEVE_DATE:
          summary: Latest Device swap date is sent back
          description: Latest device swap date is sent back
          value:
            latestDeviceChange: '2024-09-18T07:37:53.471829447Z'
        RETRIEVE_MONITORED_PERIOD:
          summary: null is sent back for the date but a monitoredPeriod is provided
          description: As latest device swap date is too long ago, null value is sent
            back with a monitored period
          value:
            latestDeviceChange: null
            monitoredPeriod: 120
        RETRIEVE_MONITORED_NULL:
          summary: Only null value is retrieved
          description: As latest device swap date is too long ago, null value is sent
            back
          value:
            latestDeviceChange: null

```

Juicio humano: pendiente.

### c08

Pregunta: En KYC Match 1.0.0, ¿cuándo se devuelve emailMatchScore y cuál es su rango permitido?

Afirmación: En **KYC Match 1.0.0**, `emailMatchScore` se devuelve únicamente cuando `emailMatch` es `false`; representa la similitud del email proporcionado con el registrado. Su rango permitido es **de 0 a 99, inclusive**. Si `emailMatch` es `true`, el resultado perfecto (100) se expresa con ese valor y no se devuelve `emailMatchScore`. [4]

Fuente citada [4], chunk a6a3db49-07c1-5365-ac4c-c0e34058d9f1:

```yaml
API: kyc-match
Version: 1.0.0
Title: POST /match · kycMatch · response 200 · /responses/200/content/application~1json/schema/properties

api: Know Your Customer Match
version: 1.0.0
method: POST
path: /match
operationId: kycMatch
summary: Matching a customer identity by checking a set of attributes related against
  the account data bound to their phone number.
response_code: '200'
kind: response
section_path: /responses/200/content/application~1json/schema/properties
parent_constraints:
  type: object
data:
  countryMatch:
    description: Indicates whether the country of the customer's address matches with
      the one on the Operator's system.
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  houseNumberExtensionMatch:
    description: Indicates whether the house number extension of the customer's address
      with the one on the Operator's system.
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  birthdateMatch:
    description: Indicates whether the birthdate of the customer matches with the
      one on the Operator's system.
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  emailMatch:
    description: Indicates whether the email address of the customer matches with
      the one on the Operator's system.
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  emailMatchScore:
    type: integer
    format: int32
    description: 'Indicates the similarity score assigned to the input value when
      it does not exactly match the value stored in the operator''s system.

      This property shall only be returned when the value of the corresponding match
      field is `false`.

      A perfect match with a score of 100 is indicated by `match` being ''true'' and
      no `matchScore` is returned in this case.

      '
    minimum: 0
    maximum: 99
  genderMatch:
    description: Indicates whether the gender of the customer matches with the one
      on the Operator's system.
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  cityOfBirthMatch:
    description: Indicates whether the city at birth of the customer matches with
      the one on the Operator's system
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available
  cityOfBirthMatchScore:
    type: integer
    format: int32
    description: 'Indicates the similarity score assigned to the input value when
      it does not exactly match the value stored in the operator''s system.

      This property shall only be returned when the value of the corresponding match
      field is `false`.

      A perfect match with a score of 100 is indicated by `match` being ''true'' and
      no `matchScore` is returned in this case.

      '
    minimum: 0
    maximum: 99
  countryOfBirthMatch:
    description: Indicates whether the country at birth of the customer matches with
      the one on the Operator's system
    allOf:
    - type: string
      maxLength: 13
      description: 'true -  the attribute provided matches with the one in the Operator
        systems, which is equal to a `match_score` of 100.

        false - the attribute provided does not match with the one in the Operator
        systems.

        not_available - the attribute is not available to validate.

        '
      enum:
      - 'true'
      - 'false'
      - not_available

```

Juicio humano: pendiente.

## Alcance y limitaciones

Las muestras son pequeñas y reutilizadas para desarrollo; los juicios de los nuevos subchunks son asistidos. Las métricas automáticas no sustituyen corrección humana de respuestas, calibración de jueces ni revisión de citas. El costo monetario total no está registrado. Las variantes de selección de versiones, gate y presupuesto de tokens no se presentan como cambios desplegados.

Las herramientas de revisión se describen en el [catálogo de entrega](../README.md#herramientas-de-revisión).
