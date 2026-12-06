# 03. Diseño

## 1. Visión general

El sistema se organiza en módulos independientes que se conectan por una estructura de datos común. Cada módulo corresponde a una etapa del plan.

```
entrada_G3.json
    │
    ▼
[cargador_validador] ──► Entrada (modelo interno)
    │
    ├──► [cadena_dp]          (Parte I, etapa 1)
    │
    ├──► [cobertura]          (Parte II, etapa 2)
    │       ├── voraz_no_ponderado
    │       ├── voraz_ponderado
    │       └── fuerza_bruta   (verificación)
    │
    └──► [conjunto]           (etapa 3)
            ├── exacto (a* + DP con B − a*)
            ├── heuristico (voraz ponderado + DP)
            ├── mejora_local  (búsqueda local / recocido)
            └── dag           (ruta crítica, enumeración, heurística)
                    │
                    ▼
            [reporte] ──► salida.json + tabla comparativa
```

## 2. Modelo interno de datos

### 2.1 Etapa

```
Etapa {
  id: string
  t: int          // duracion_normal
  c: int          // costo_aceleracion
  d: int          // reduccion_tiempo_si_acelera
  ta: int          // derivado: t − d
  riesgos_completa: set<id_riesgo>
  variaciones_auditoria: list<AuditoriaVariante>
}

AuditoriaVariante {
  id: string
  costo: int
  riesgos_cubiertos: set<id_riesgo>
}

CategoriaRiesgo {
  id: string
  categoria: string
  importancia: int
}
```

### 2.2 Interacción

```
Interaccion {
  id: string
  categorias: set<string>   // conjunto, sin repetidos
  a: int | null             // costo_auditoria (null si no se requiere)
  grupo_exclusivo: string | null // etapa G3; null implica candidata independiente
}
```

### 2.3 Entrada

```
Entrada {
  presupuesto: int               // presupuesto_aceleracion_B
  presupuesto_conjunto: int      // presupuesto conjunto, no usado por E1
  etapas: list<Etapa>
  precedencias: list<(string,string)>  // flujo G3
  categorias: set<id_riesgo>
  categorias_riesgo: list<CategoriaRiesgo>
  interacciones: list<Interaccion>  // candidatas etapa:variante
  formato: "G3" | "legado"
}
```

### 2.4 Solución

```
Solucion {
  metodo: string
  exacta: bool
  etapas_aceleradas: list<string>
  interacciones_auditadas: list<string>
  costo_aceleracion: int
  costo_auditoria: int
  reduccion_total: int
  duracion_total: int
  factible: bool
  registro: list<string>       // decisiones, para trazabilidad (RNF-04)
}
```

## 3. Módulos

### 3.1 `cargador_validador`
- **Entrada:** ruta a un JSON.
- **Salida:** `Entrada` o lista de errores con campo y motivo.
- **Responsabilidad:** detectar G3 (`parametros`, `flujo`, `categorias_riesgo`,
  `etapas`) o el formato legado; normalizar ambos al mismo modelo.
- Para G3 valida cantidades declaradas, valores enteros no negativos, IDs,
  reducciones, cobertura de riesgos y que el flujo sea un DAG válido. El solver
  `cadena` aplica además la restricción de aristas consecutivas.
- Conserva las alternativas de auditoría como candidatas `etapa:variante`.
  La etapa se guarda como grupo de exclusividad para la cobertura de Etapa 2.

### 3.2 `cadena_dp` (Parte I)

**Presupuesto.** En formato G3, el límite de esta tabla es
`presupuesto_aceleracion_B`. El presupuesto conjunto se conserva separado para
la Etapa 3.

**Recurrencia.** Sea DP[*i*][*b*] la máxima reducción usando las primeras *i* etapas con presupuesto usado a lo sumo *b*:

- DP[0][*b*] = 0 para todo *b*.
- DP[*i*][*b*] = max(DP[*i*−1][*b*], DP[*i*−1][*b* − *c_i*] + *d_i*) si *c_i* ≤ *b*; si no, DP[*i*−1][*b*].

**Reconstrucción.** Recorrer desde DP[*n*][*B*] hacia atrás: si DP[*i*][*b*] ≠ DP[*i*−1][*b*], la etapa *i* fue acelerada y *b* se reduce en *c_i*.

**Duración total.** Σ *t_i* − DP[*n*][*B*].

**Complejidad.** O(*n* · *B*) en tiempo y memoria. Para recuperar solo la reducción se puede usar un arreglo de una fila, pero la reconstrucción y la consulta de RF-12 requieren la tabla completa.

**Nota de diseño.** La tabla completa ocupa (*n*+1)·(*B*+1) enteros. Para *B* grande conviene advertir al usuario antes de ejecutar, con un umbral configurable.

### 3.3 `cobertura` (Parte II)

**Interfaz:**

```
resolver_cobertura_exacta(entrada, ponderado: bool) -> dict
voraz_cobertura(entrada, ponderado: bool) -> dict
comparar_cobertura(entrada, ponderado: bool) -> dict
```

**Exclusividad:** `grupo_exclusivo` identifica alternativas que no se pueden
seleccionar juntas. En G3 el grupo es el ID de la etapa; las candidatas del
formato legado sin grupo son independientes.

**`voraz_no_ponderado`:** en cada paso elige la candidata elegible que cubre
más riesgos no cubiertos. Empates: menor *id* lexicográfico, para asegurar
reproducibilidad (RNF-03).

**`voraz_ponderado`:** elige la menor razón entre costo y cantidad de riesgos
nuevos cubiertos. Solo considera candidatas con riesgos nuevos; empates: menor
*id*. En ambos métodos se descartan decisiones que impidan completar la
cobertura. Para grupos con variantes, el voraz requiere que una variante cubra
la unión del grupo (en G3 esa es la variante `completa`).

**`dp_mascara_riesgos`:** procesa un grupo a la vez y conserva para cada
máscara de riesgos el menor número de variantes o el menor costo. En cada grupo
se puede no seleccionar una variante o escoger exactamente una. Esta DP es
exacta y respeta exclusividad.

**`fuerza_bruta`:** enumera subconjuntos, descarta los que eligen más de una
opción del mismo grupo y minimiza cantidad o costo. Límite: 20 candidatas.

**Complejidad.** Sean *r* los riesgos, *m* candidatas, *g* grupos y *q_i* las
opciones del grupo *i*. La DP exacta usa
O(2^*r* · Σ*q_i*) = O(2^*r* · *m*) tiempo y O(2^*r*) memoria. Fuerza bruta
cuesta O(*m* · 2^*m*) tiempo y O(*m*) espacio. El voraz hace a lo sumo
min(*g*, *r*) selecciones; al revisar candidatas y factibilidad por grupos,
cuesta O(min(*g*, *r*) · (*m*+*g*) · *r*) con máscaras de bits.

Para Set Cover estándar sin exclusividad, cada candidata forma un grupo:
*m*=*g*=*n*. Así la expresión queda
O(*n* · *r* · min(*n*,*r*)) ⊆ O(*n* · *r*²), la notación usada en el
análisis experimental. En cada ronda se escanean *n* conjuntos y se evalúan
hasta *r* elementos nuevos; como hay a lo sumo *r* rondas, se obtiene
directamente O(*n* · *r*²).

**Verificación y cota.** `comparar_cobertura` informa la razón
solución/óptimo y `H(d) = Σ_{k=1}^{d} 1/k`, donde *d* es la mayor cobertura de
una candidata. Para Set Cover estándar sin exclusividad, H(*d*) es una cota
teórica del voraz. Con grupos excluyentes (como en G3), solo se reporta la
comparación empírica: la garantía estándar no se transfiere automáticamente.
El experimento reproducible de `medir_complejidad.py` contrasta además la
cota en Set Cover estándar sin grupos, usando 900 instancias para revisar
empíricamente `H_r`. Sus resultados y la prueba armónica están en
`informe_tecnico_etapa1.md`.

### 3.4 `conjunto` (etapa 3)

**`exacto`:** procesa las etapas en orden y mantiene estados
`(máscara_de_riesgos, costo_total)`. Para cada etapa se elige no auditar o una
sola variante del grupo; independientemente, se acelera o no. Cada estado
conserva la mayor reducción alcanzable. Se descartan costos que, para la misma
máscara, no mejoran la reducción de un estado más barato. La respuesta debe
cubrir la máscara completa y respetar `presupuesto_conjunto`.

Si *r* es el número de riesgos, *B* el presupuesto conjunto y *q_i* la cantidad
de variantes de la etapa *i*, la DP dispersa requiere en el peor caso
`O((B+1) · 2^r · log(B+2) · Σ_i(q_i+1))` tiempo, incluida la poda ordenada
de estados, y `O((B+1) · 2^r)` espacio; es pseudopolinomial respecto al
presupuesto. Las decisiones se codifican para reconstruir auditorías y
aceleraciones.

**`heuristico`:** ejecuta el voraz ponderado de auditoría, comprueba el
presupuesto que queda y resuelve la aceleración con `cadena_dp` sobre ese
remanente. Reporta la pérdida de reducción frente al método exacto.

**`mejora_local` y `recocido_simulado`:** parten de la solución voraz y exploran
adiciones, retiros e intercambios de candidatas de auditoría. Cada vecino debe
cubrir todos los riesgos, respetar la exclusividad y caber en el presupuesto;
para cada uno se vuelve a optimizar la aceleración mediante DP. La búsqueda
local acepta solo mejoras; el recocido también puede aceptar una reducción
temporal con probabilidad `exp(Δ/T)`. Ambos conservan la mejor solución
encontrada. La semilla y el número de iteraciones son configurables.

**`dag`:**
- Duración: ruta más larga con programación dinámica sobre orden topológico, O(*n* + *m*).
- `exacto_dag`: enumeración de subconjuntos de aceleraciones, O(2^*n* · (*n* + *m*)). Límite configurable, por defecto *n* ≤ 15.
- `heuristico_dag`: en cada paso recalcula la ruta crítica y entre sus etapas que caben en el presupuesto restante elige la de mayor *d_i* / *c_i*. Costo O(*n* · (*n* + *m*)).

### 3.5 `reporte`
- Los comandos `conjunto` y `dag` exportan sus resultados y tablas comparativas a JSON con `--salida`.
- Campos comparados: método, valor objetivo, costos, tiempo de ejecución y carácter exacto.

## 4. Reparto de presupuestos

G3 tiene dos parámetros distintos. `presupuesto_aceleracion_B` se usa solo en
la optimización de cadena de la Parte I. La Etapa 3 usa
`presupuesto_conjunto_aceleracion_y_auditoria` para auditoría y aceleración
combinadas. El método exacto optimiza ambas decisiones conjuntamente; los
métodos heurísticos obtienen primero una cobertura y aplican la DP con el
remanente. No se debe confundir ni reemplazar uno por el otro.

## 5. Interfaces de línea de comandos

```
subproyecto3 validar entrada.json
subproyecto3 cadena entrada.json
subproyecto3 cobertura entrada.json [--ponderado] [--fuerza-bruta] [--salida carpeta]
subproyecto3 conjunto entrada.json [--metodo exacto|heuristico|mejora_local|recocido_simulado|comparar]
subproyecto3 dag entrada.json [--metodo exacto|heuristico|comparar] [--max-etapas 15]
```

`conjunto --metodo comparar` y `dag --metodo comparar` generan las tablas de
calidad/tiempo para sus respectivos métodos.

Para la entrada de referencia de G3:

```
py -3 -m subproyecto3 validar entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cadena entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json
py -3 -m subproyecto3 cobertura entrada_G3_mochila_20_nodos_ejemplo.json --ponderado --salida salidas
py -3 -m subproyecto3 conjunto entrada_G3_mochila_20_nodos_ejemplo.json --metodo comparar --salida salidas
py -3 -m subproyecto3 dag entrada_G3_mochila_20_nodos_ejemplo.json --metodo heuristico --salida salidas
```

## 6. Decisiones de diseño

| Decisión | Motivo |
|---|---|
| G3 como formato principal y legado compatible | Mantiene los presupuestos separados, el flujo, las categorías y las variantes de auditoría de la instancia real, sin perder la forma anterior de entrada. |
| DP usa solo el presupuesto de aceleración | `presupuesto_aceleracion_B` no se debe confundir con el presupuesto conjunto de la variante V2. |
| Desempate por *id* lexicográfico | Reproducibilidad (RNF-03). |
| Factibilidad verificada antes de algoritmos | Evita resultados engañosos sobre instancias sin solución. |
| Tabla DP completa guardada | Permite RF-12 y el análisis de la fila final pedido en V2. |
| Límites configurables para fuerza bruta | Evita tiempos de ejecución excesivos sin cambiar el código. |
| Semilla fija para mejora local | Reproducibilidad con métodos aleatorios. |
