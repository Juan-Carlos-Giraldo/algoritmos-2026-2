# 02. Requisitos

El formato principal de entrada es G3, definido en `01-entrada-datos.md` y
ejemplificado por `entrada_G3_mochila_20_nodos_ejemplo.json`. Las referencias
`[E1]`, `[E2]` y `[E3]` indican la etapa de implementación asociada en
`04-tareas.md`.

## 1. Entrada y validación

**RF-01 [E1, E2, E3]** El sistema carga el formato G3 desde JSON y normaliza sus
parámetros, flujo, riesgos, etapas y variantes de auditoría.
- Aceptación: la entrada G3 de referencia se carga con 20 etapas, presupuesto
  de aceleración 72, presupuesto conjunto 100 y 12 riesgos.

**RF-02 [E1, E2, E3]** El sistema valida la entrada antes de ejecutar algoritmos
y reporta el campo y el motivo de cada error.
- Aceptación: hay pruebas para tipos/cantidades, valores negativos, IDs
  duplicados, reducción mayor que la duración, flujo incompatible, riesgos
  desconocidos y coberturas completas inconsistentes.

**RF-03 [E1]** El sistema deriva la reducción `d_i` de los campos G3:
`reduccion_tiempo_si_acelera`, verificando `0 ≤ d_i ≤ duracion_normal`.
- Aceptación: `Etapa.reduccion` coincide con el valor de entrada y la duración
  acelerada normalizada es `duracion_normal - d_i`.

**RF-04 [E1, E2, E3]** El cargador mantiene compatibilidad con el formato plano
anterior mientras los consumidores migran al formato G3.
- Aceptación: un archivo plano válido se carga como formato `legado`; G3 se
  identifica como formato `G3`.

## 2. Parte I: aceleración de la cadena

**RF-10 [E1]** El sistema calcula las etapas que maximizan
`Σ d_i` sujeto a `Σ c_i ≤ presupuesto_aceleracion_B`.
- Aceptación: la solución DP coincide con fuerza bruta en instancias pequeñas;
  para la entrada G3 los costos no superan 72.

**RF-11 [E1]** El sistema reconstruye el conjunto acelerado y reporta la
duración normal total menos la reducción lograda.
- Aceptación: la duración reportada coincide con `Σ duracion_normal_i -
  reduccion_total`.

**RF-12 [E1]** El sistema conserva la tabla DP completa y permite consultar la
mejor reducción para todo presupuesto `b ≤ presupuesto_aceleracion_B`.
- Aceptación: la fila final contiene un valor por cada presupuesto, incluido
  cero y el límite.

**RF-13 [E1]** El solver de cadena acepta el flujo G3 si sus aristas conectan
etapas consecutivas en el orden de la lista.
- Aceptación: la entrada G3 de 20 etapas y 19 aristas es válida; un flujo con
ramificaciones o con orden incompatible se rechaza para el comando `cadena`.

## 3. Parte II: cobertura de auditoría (implementación pendiente)

**RF-20 [E2]** El sistema verifica que la unión de las coberturas completas
asociadas a las etapas cubra todos los IDs de `categorias_riesgo`.
- Aceptación: la entrada infactible produce un error de validación antes del
algoritmo de cobertura.

**RF-21 [E2]** El sistema calcula cobertura voraz no ponderada eligiendo la
alternativa que cubre más riesgos no cubiertos.
- Aceptación: cubre todas las categorías en a lo sumo `min(n, r)` pasos.

**RF-22 [E2]** El sistema calcula cobertura exacta por fuerza bruta en
instancias pequeñas.
- Aceptación: está disponible hasta el límite configurado para el número de
candidatas.

**RF-23 [E2]** El sistema compara el voraz no ponderado con el óptimo y reporta
su razón de aproximación.
- Aceptación: la razón medida no supera `H(d)` en los casos de prueba.

**RF-24 [E2]** El sistema ofrece cobertura voraz ponderada usando costo por
riesgo nuevo cubierto.
- Aceptación: cubre todos los riesgos y se compara con el óptimo ponderado.

Para G3, cada opción de `variaciones_auditoria` se conserva como candidata con
ID compuesto `etapa:variante`, costo y conjunto de IDs de riesgo. La regla de
exclusividad entre variantes de una misma etapa debe respetarse al combinar
auditoría con aceleración; la Etapa 1 aún no selecciona estas variantes.

## 4. Caso conjunto y variante DAG (implementación pendiente)

**RF-30 [E3]** El caso conjunto usa
`presupuesto_conjunto_aceleracion_y_auditoria`, no el presupuesto específico de
aceleración, y determina una solución factible para ambas partes.
- Aceptación: la suma de costos de aceleración y auditoría no supera el
presupuesto conjunto; si no es posible, se informa infactibilidad.

**RF-31 [E3]** El sistema ofrece una solución heurística con cobertura voraz y
reporta la pérdida de reducción frente al método exacto.

**RF-32 [E3]** La mejora heurística preserva la factibilidad y no empeora la
solución inicial.

**RF-33 [E3]** Para flujos DAG generales, el sistema calcula la duración como
ruta más larga en orden topológico.

**RF-34 [E3]** Para el DAG, el sistema ofrece enumeración exacta en instancias
pequeñas y una heurística de aceleración sobre la ruta crítica.

**RF-35 [E3]** El sistema genera una tabla comparativa de calidad y tiempo de
ejecución para cada método implementado.

## 5. Requisitos no funcionales

**RNF-01** La DP de cadena usa `O(n · B_acc)` tiempo y memoria con tabla completa,
donde `B_acc = presupuesto_aceleracion_B`.

**RNF-02** El voraz no ponderado cumple la cota de diseño
`O(min(n, r) · n · r)` en el modelo de cobertura definido.

**RNF-03** Dada la misma entrada y semilla, la salida es reproducible.

**RNF-04** Las soluciones registran las decisiones tomadas.

**RNF-05** Las salidas se pueden exportar a JSON.

**RNF-06** Las pruebas automatizadas cubren los requisitos implementados.

## 6. Fuera de alcance de la Etapa 1

- Seleccionar las variantes de auditoría o resolver cobertura de riesgos.
- Consumir el presupuesto conjunto.
- Resolver flujos DAG con ramificaciones.
- Interfaz gráfica o persistencia en base de datos.
