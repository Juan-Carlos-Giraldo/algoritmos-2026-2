# Datos de prueba — segunda entrega

Un archivo por variante, con 10 nodos. G1 no tiene casos.

Sirven para probar el código antes de la sustentación. No traen el resultado.

## G2

`f(A)` es la cantidad de elementos distintos en la unión de `cubre`.

La utilidad de ruido es la tabla `utilidad`: la posición `x` es \(u(x)\).

- `g2/variante_1.json`. Costos de participación distintos. El presupuesto es `presupuesto_participacion_W`.
- `g2/variante_2.json`. Rondas con fallas. Las fallas están en `fallas.por_ronda`; no se sortean. El reparto de cada ronda usa solo los nodos elegidos. Lo que una ronda no gasta pasa a la siguiente. En la primera ronda el cupo de las dos políticas supera lo que los nodos elegidos pueden recibir.
- `g2/variante_3.json`. Nodos unidos por un grafo. Trae dos entradas, `aditivo` y `competencia`, sobre los mismos 10 nodos. En el aditivo, \(h\) está en el campo `h`. El grafo no es dirigido: es un camino N01–N10 con cinco aristas de más. En competencia el presupuesto es 2 y el voraz por ganancia total no da el óptimo.

## G3

Hay una interacción de auditoría por etapa. El costo es `costo_auditoria` y las categorías son `riesgos_cubiertos_auditoria_completa`. `variaciones_auditoria` repite esos mismos datos; no es otra interacción.

- `g3/variante_1.json`. Auditoría ponderada por costo. Duración y flujo no se usan.
- `g3/variante_2.json`. Un solo presupuesto para auditar y acelerar. La cadena es E01→E02→…→E10. El voraz de auditoría cuesta más que la cobertura mínima, y a la mochila le queda menos presupuesto.
- `g3/variante_3.json`. Paralelo sin cruce. E01 abre tres ramas (E02–E04, E05–E07 y E08–E09) que se juntan en E10. Ninguna arista pasa de una rama a otra. La auditoría de este archivo no se usa.
- `g3/variante_4.json`. Solo equipos de tres. Diez etapas, con aristas que cruzan de una rama a la otra. La auditoría de este archivo no se usa.
