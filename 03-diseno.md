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
  reducciones, cobertura de riesgos y consistencia del flujo lineal requerido
  por `cadena`.
- Conserva las alternativas de auditoría como candidatas `etapa:variante`.
  La Etapa 1 no las selecciona ni consume el presupuesto conjunto.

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

**Interfaz común:**

```
cubrir(entrada, ponderado: bool) -> Solucion
```

**`voraz_no_ponderado`:** en cada paso elige la interacción con mayor número de categorías nuevas. Empates: menor *id* lexicográfico, para asegurar reproducibilidad (RNF-03).

**`voraz_ponderado`:** en cada paso elige la interacción con menor *a_j* / nuevas_*j*. Solo considera interacciones con nuevas_*j* > 0. Empates: menor *id*.

En G3, las interacciones candidatas se derivan de las variantes de cada etapa.
Una vez combinadas con el caso conjunto, debe impedirse elegir más de una
variante de auditoría de la misma etapa, salvo que el modelo de negocio indique
explícitamente lo contrario.

**`fuerza_bruta`:** recorre subconjuntos por tamaño creciente y devuelve el primero que cubre todo (no ponderado), o el de menor costo entre todos (ponderado). Límite configurable, por defecto *n* ≤ 20.

**Complejidad del voraz.** Como cada paso cubre al menos una categoría nueva, hay a lo sumo min(*n*, *r*) pasos. Cada paso revisa *n* interacciones con costo O(*r*) por interacción, dando O(min(*n*, *r*) · *n* · *r*).

**Verificación.** `comparador` calcula la razón solución/óptimo y la compara contra H(*d*) = Σ_{k=1}^{*d*} 1/*k*.

### 3.4 `conjunto` (etapa 3)

**`exacto`:**
1. Ejecutar cobertura ponderada exacta sobre las candidatas `etapa:variante`,
   permitiendo como máximo una variante por etapa, para obtener el costo mínimo
   de auditoría *a**.
2. Si *a** > `presupuesto_conjunto_aceleracion_y_auditoria`, devolver infactible.
3. Ejecutar `cadena_dp` con el presupuesto de aceleración restante
   `presupuesto_conjunto_aceleracion_y_auditoria` − *a**.
4. Combinar: interacciones auditadas del paso 1 y etapas aceleradas del paso 3.

**`heuristico`:** igual que `exacto`, pero en el paso 1 usa `voraz_ponderado`
respetando la exclusividad de variantes por etapa. Se verifica que el costo
voraz no supere el presupuesto conjunto.

**`mejora_local`:** parte de la solución de `heuristico` y explora vecindarios. Movimientos:
- Agregar o quitar una interacción auditada.
- Intercambiar una interacción auditada por otra no auditada.
- Acelerar o desacelerar una etapa.

Cada movimiento mantiene la factibilidad (costo total ≤ *B*) y la cobertura. Se acepta si mejora la reducción, y en recocido simulado también con probabilidad exp(−Δ/*T*). Parámetros: número de iteraciones, temperatura inicial y factor de enfriamiento, todos configurables y fijados por semilla.

**`dag`:**
- Duración: ruta más larga con programación dinámica sobre orden topológico, O(*n* + *m*).
- `exacto_dag`: enumeración de subconjuntos, O(2^*n* · (*n* + *m*)). Límite configurable, por defecto *n* ≤ 15.
- `heuristico_dag`: en cada paso recalcula la ruta crítica y entre sus etapas que caben en el presupuesto restante elige la de mayor *d_i* / *c_i*. Costo O(*n* · (*n* + *m*)).

### 3.5 `reporte`
- Genera `salida.json` con la `Solucion` y la tabla comparativa de RF-35.
- Campos de la tabla: método, valor objetivo, costo de aceleración, costo de auditoría, tiempo de ejecución en segundos, exacto (sí/no).

## 4. Reparto de presupuestos

G3 tiene dos parámetros distintos. `presupuesto_aceleracion_B` se usa solo en la
Parte I. `presupuesto_conjunto_aceleracion_y_auditoria` se usa en la variante
V2: primero se cubren los riesgos con costo mínimo de auditoría (*a*), luego se
aplica la DP con el remanente `presupuesto_conjunto_aceleracion_y_auditoria` −
*a*. No se debe confundir ni reemplazar uno por el otro.

## 5. Interfaces de línea de comandos

```
subproyecto3 validar entrada.json
subproyecto3 cadena entrada.json
subproyecto3 cobertura entrada.json [--ponderado] [--fuerza-bruta]
subproyecto3 conjunto entrada.json [--metodo exacto|heuristico|mejora]
subproyecto3 dag entrada.json [--metodo exacto|heuristico]
subproyecto3 comparar entrada.json
```

`comparar` ejecuta todos los métodos aplicables y genera la tabla de RF-35.

Para la entrada de referencia de G3:

```
python -m subproyecto3 validar entrada_G3_mochila_20_nodos_ejemplo.json
python -m subproyecto3 cadena entrada_G3_mochila_20_nodos_ejemplo.json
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
