# 01. Especificación de la entrada de datos

## 1. Propósito

Define el formato de entrada aceptado por el Subproyecto 3. El formato principal
es **G3**, usado por `entrada_G3_mochila_20_nodos_ejemplo.json`. El cargador
también acepta el formato plano anterior por compatibilidad.

La Etapa 1 resuelve la aceleración de una cadena y la Etapa 2 selecciona
variantes de auditoría para cubrir los riesgos. La Etapa 3 combina ambas
decisiones bajo un presupuesto conjunto y también admite flujos DAG para
optimizar la ruta crítica. Las variantes de una misma etapa son mutuamente
excluyentes.

## 2. Formato G3

La raíz del JSON contiene cuatro secciones:

```json
{
  "parametros": {
    "numero_etapas": 20,
    "presupuesto_aceleracion_B": 72,
    "presupuesto_conjunto_aceleracion_y_auditoria": 100,
    "numero_categorias_riesgo": 12
  },
  "flujo": [
    { "origen": "E01", "destino": "E02" }
  ],
  "categorias_riesgo": [
    { "id": "R01", "categoria": "sesgo", "importancia": 4 }
  ],
  "etapas": [
    {
      "id": "E01",
      "duracion_normal": 18,
      "costo_aceleracion": 7,
      "reduccion_tiempo_si_acelera": 5,
      "riesgos_cubiertos_auditoria_completa": ["R01"],
      "variaciones_auditoria": [
        { "id": "parcial", "costo": 3, "riesgos_cubiertos": ["R01"] },
        { "id": "completa", "costo": 6, "riesgos_cubiertos": ["R01"] }
      ]
    }
  ]
}
```

El ejemplo es esquemático; para una instancia ejecutable, usar el archivo G3
completo, que contiene las 20 etapas, el flujo, los 12 riesgos y sus variantes.

### 2.1 Parámetros

| Campo | Tipo | Obligatorio | Significado |
|---|---|---:|---|
| `numero_etapas` | entero no negativo | Sí | Debe coincidir con la cantidad de elementos de `etapas`. |
| `presupuesto_aceleracion_B` | entero no negativo | Uno de los dos | Presupuesto usado por la DP de aceleración de la Etapa 1. |
| `presupuesto_conjunto_aceleracion_y_auditoria` | entero no negativo | Uno de los dos | Presupuesto reservado al caso conjunto de aceleración y auditoría. La Etapa 1 lo conserva, pero no lo consume. |

Segunda entrega: cada variante declara un solo presupuesto (V1 y V3, el de
aceleración; V2, el conjunto). Debe estar al menos uno. Si falta el de
aceleración se toma el conjunto, porque en V2 es el único B; si falta el
conjunto, los comandos que lo necesitan (`conjunto`, `presupuesto-unico` sin
`--presupuesto`) responden con un error claro. Un valor presente sigue
validándose: negativo, booleano o no entero se rechaza.
| `numero_categorias_riesgo` | entero no negativo | Sí | Debe coincidir con la cantidad de registros en `categorias_riesgo`. |

### 2.2 Flujo

`flujo` es una lista de objetos `{origen, destino}` que representa precedencias
dirigidas entre etapas. El cargador valida que las referencias existan, que no
haya aristas repetidas y que el grafo sea acíclico. Para el comando `cadena`,
debe describir la cadena lineal en el mismo orden que `etapas`: E1→E2, E2→E3,
etc.; para *n* etapas hay exactamente *n*−1 aristas. El comando `dag` admite
flujos DAG generales, incluidas ramificaciones y componentes independientes.

### 2.3 Categorías de riesgo

| Campo | Tipo | Regla |
|---|---|---|
| `id` | cadena no vacía | Identificador único, por ejemplo `R01`. Es el valor referenciado desde las etapas. |
| `categoria` | cadena no vacía | Nombre legible del riesgo, por ejemplo `sesgo`. |
| `importancia` | entero no negativo | Peso/prioridad descriptiva que se conserva en el modelo. |

### 2.4 Etapas

| Campo | Tipo | Regla | Equivalencia |
|---|---|---|---|
| `id` | cadena no vacía | Único entre las etapas. | Identificador de la etapa *i*. |
| `duracion_normal` | entero no negativo | Tiempo sin aceleración. | *t_i*. |
| `costo_aceleracion` | entero no negativo | Costo de aplicar la aceleración, pagado una sola vez. | *c_i*. |
| `reduccion_tiempo_si_acelera` | entero no negativo | No puede superar `duracion_normal`. | *d_i*. |
| `riesgos_cubiertos_auditoria_completa` | lista de IDs | Todos los IDs deben estar declarados en `categorias_riesgo`. | Cobertura completa asociada a la etapa. |
| `variaciones_auditoria` | lista no vacía | Cada variante tiene id único dentro de la etapa, costo y lista de riesgos. | Opciones de auditoría que se guardan para etapas posteriores. |
| `costo_auditoria` | entero no negativo, opcional | Datos del monitor: una interacción por etapa. Debe coincidir con el costo de la variación `completa`; si `variaciones_auditoria` falta, se genera la variación `completa` con este costo y `riesgos_cubiertos_auditoria_completa`. | Costo de la auditoría completa. |

La duración acelerada se deriva internamente:

\[
t_i^a = \text{duracion\_normal}_i -
        \text{reduccion\_tiempo\_si\_acelera}_i.
\]

Por tanto, el sistema conserva las propiedades `tiempo_ejecucion`,
`duracion_acelerada` y `reduccion` del modelo normalizado.

Cada etapa debe incluir una variante `completa`. La lista de
`riesgos_cubiertos` de esa variante debe coincidir con
`riesgos_cubiertos_auditoria_completa`; las demás variantes solo pueden cubrir
riesgos de esa cobertura completa. Los costos y las coberturas de auditoría se
normalizan como interacciones candidatas identificadas por `etapa:variante`,
con la etapa como grupo de exclusividad. Una solución puede seleccionar como
máximo una variante por etapa.

## 3. Validaciones del formato G3

El cargador rechaza la entrada con el campo y el motivo cuando:

1. El JSON raíz, `parametros`, `flujo`, `categorias_riesgo` o `etapas` tiene un
   tipo incorrecto.
2. Un valor numérico obligatorio no es entero no negativo. Los booleanos no se
   aceptan como enteros.
3. Las cantidades declaradas de etapas o riesgos no coinciden con las listas.
4. Hay IDs repetidos en riesgos, etapas o variantes de una misma etapa.
5. La reducción supera la duración normal.
6. El flujo no conecta consecutivamente las etapas en el orden de la lista.
7. Una cobertura referencia un riesgo no declarado, una variante cubre riesgos
   fuera de la cobertura completa, o falta la variante `completa`.
8. La cobertura de la variante completa no coincide con la lista de cobertura
   completa de su etapa.
9. La unión de las coberturas completas de todas las etapas no cubre el universo
   de riesgos declarado.

En el formato plano anterior, se mantienen las validaciones para
`presupuesto`, `tiempo_ejecucion`, `duracion_acelerada`, `precedencias` y
`auditoria.interacciones`. Su aceptación es solo una compatibilidad de carga;
el formato de referencia documentado es G3.

## 4. Mapeo al modelo interno

| Entrada G3 | Modelo interno |
|---|---|
| `presupuesto_aceleracion_B` | `Entrada.presupuesto` |
| `presupuesto_conjunto_aceleracion_y_auditoria` | `Entrada.presupuesto_conjunto` |
| `flujo` | `Entrada.precedencias` |
| `categorias_riesgo[].id` | `Entrada.categorias` |
| `categorias_riesgo[]` | `Entrada.categorias_riesgo` (con nombre e importancia) |
| `duracion_normal` | `Etapa.tiempo_ejecucion` |
| `costo_aceleracion` | `Etapa.costo_aceleracion` |
| `reduccion_tiempo_si_acelera` | `Etapa.reduccion`, derivada como duración normal menos duración acelerada |
| `variaciones_auditoria` | `Etapa.variaciones_auditoria` y candidatas normalizadas en `Entrada.interacciones`, agrupadas por etapa |

El formato se identifica como `G3`. La DP de la Etapa 1 solo consulta
`Entrada.presupuesto`, que en este caso es el presupuesto específico de
aceleración, no el presupuesto conjunto.

La Etapa 2 usa `Entrada.categorias` como universo de riesgos y
`Entrada.interacciones` como candidatas de cobertura. En la Etapa 3, estas
candidatas se combinan con aceleraciones bajo el presupuesto conjunto. La
variante `dag` usa `Entrada.precedencias` para calcular la ruta crítica.

## 5. Entrada de referencia

La entrada completa de 20 etapas es `entrada_G3_mochila_20_nodos_ejemplo.json`.
Contiene:

- 20 etapas y 19 aristas que forman una cadena ordenada;
- presupuesto de aceleración 72;
- presupuesto conjunto 100;
- 12 categorías de riesgo;
- cobertura y variantes de auditoría por etapa.
