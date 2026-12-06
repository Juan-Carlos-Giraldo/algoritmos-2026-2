# Subproyecto 3: aceleración de flujo y cobertura de riesgos

## Contexto y entrada de referencia

El formato principal del proyecto es G3 y está ejemplificado por
`entrada_G3_mochila_20_nodos_ejemplo.json`. La instancia contiene:

- 20 etapas identificadas `E01`–`E20`;
- 19 aristas en `flujo`, que enlazan consecutivamente las etapas y forman una
  cadena;
- `presupuesto_aceleracion_B = 72`;
- `presupuesto_conjunto_aceleracion_y_auditoria = 100`;
- 12 categorías de riesgo, identificadas `R01`–`R12`, con nombre e importancia;
- por etapa, una duración normal, un costo y una reducción de tiempo al
  acelerar, además de cobertura completa de riesgos y opciones de auditoría.

La entrada declara dos presupuestos con propósitos distintos. La Etapa 1 usa
solo el presupuesto de aceleración (72). El presupuesto conjunto (100) se
reserva para la integración de aceleración y auditoría en la Etapa 3.

El cargador normaliza `duracion_normal` a `tiempo_ejecucion` y deriva
`duracion_acelerada = duracion_normal - reduccion_tiempo_si_acelera`. Los
riesgos y variantes se conservan en el modelo; las variantes se exponen además
como candidatas de cobertura con ID `etapa:variante`.

El cargador mantiene compatibilidad con la entrada plana anterior, pero G3 es el
esquema de referencia. Valida que el flujo sea un DAG. El comando `cadena`
requiere aristas consecutivas en el orden de `etapas`; el comando `dag` opera
sobre flujos generales con ramificaciones.

## Parte I: aceleración de la cadena bajo presupuesto

Cada etapa \(i\) tiene:

- \(t_i\): duración normal;
- \(c_i\): costo de aceleración;
- \(d_i\): reducción al acelerar;
- \(t_i^a = t_i-d_i\): duración acelerada.

La aceleración es binaria: cada etapa se acelera o no se acelera. El objetivo es
maximizar la reducción total con costo a lo sumo
\(B_{\text{acc}}=\texttt{presupuesto\_aceleracion\_B}\):

\[
\max \sum_{i \in S} d_i
\quad\text{sujeto a}\quad
\sum_{i \in S} c_i \le B_{\text{acc}}.
\]

Como el flujo de referencia es una cadena, la duración final es
\(\sum_i t_i-\sum_{i\in S}d_i\).

### Reducción desde Mochila 0/1

Para una instancia de Mochila 0/1 con objetos \((w_i,v_i)\), capacidad \(W\) y
umbral de valor \(V\), se crea una etapa por objeto con:

- \(c_i=w_i\);
- \(d_i=v_i\);
- \(t_i=v_i\);
- \(B_{\text{acc}}=W\).

Así, una solución con valor al menos \(V\) existe si y solo si se pueden
acelerar etapas con reducción total al menos \(V\) y costo total a lo sumo
\(B_{\text{acc}}\). Esto establece la reducción en la dirección Mochila 0/1 →
aceleración.

### Programación dinámica

Sea \(DP[i][b]\) la reducción máxima con las primeras \(i\) etapas y presupuesto
de aceleración a lo sumo \(b\). La fila cero vale cero. Para la etapa \(i\):

\[
DP[i][b] =
\begin{cases}
DP[i-1][b], & c_i>b,\\
\max(DP[i-1][b],DP[i-1][b-c_i]+d_i), & c_i\le b.
\end{cases}
\]

La tabla tiene \((n+1)(B_{\text{acc}}+1)\) celdas; el tiempo y memoria con tabla
completa son \(O(nB_{\text{acc}})\), y la reconstrucción recorre las filas hacia
atrás en \(O(n)\). La DP es pseudo-polinomial: depende del valor de
\(B_{\text{acc}}\), no de su longitud binaria. Esto es compatible con la
NP-dificultad débil de Mochila.

## Parte II: cobertura de riesgos de auditoría

El universo es `categorias_riesgo[].id`. Cada etapa tiene
`riesgos_cubiertos_auditoria_completa` y una lista `variaciones_auditoria`; cada
variante contiene un costo y los riesgos que cubre. La variante `completa` debe
coincidir con la cobertura completa declarada. Las demás opciones no pueden
cubrir riesgos fuera de esa cobertura.

La unión de las coberturas completas debe abarcar todas las categorías de
riesgo. Una etapa puede ofrecer opción parcial, completa o solo completa. Como
las opciones pertenecen a una etapa, una solución de auditoría selecciona como
máximo una variante por etapa. El modelo interno marca cada candidata
`etapa:variante` con su grupo de exclusividad.

El objetivo de cobertura no ponderada es seleccionar el menor número de
candidatas que cubra todos los riesgos. En la variante ponderada se minimiza la
suma de costos de auditoría.

### Reducción desde Cobertura de Vértices

Para una instancia de Cobertura de Vértices, cada arista se representa como una
categoría de riesgo y cada vértice como una candidata que cubre sus aristas
incidentes. Hay una cobertura de vértices de tamaño a lo sumo \(k\) si y solo
si existe una selección de a lo sumo \(k\) candidatas que cubre todos los
riesgos. Esta es la construcción estándar asociada a la Proposición 4.3.1 y
Karp (1972).

### Algoritmo voraz y cota

El voraz no ponderado selecciona en cada iteración la candidata que cubre más
riesgos aún no cubiertos. Si \(d\) es el máximo número de riesgos cubiertos por
una candidata, la cota clásica para Set Cover estándar es el número armónico
\(H(d)=\sum_{j=1}^{d}1/j\), conforme al análisis de Johnson (1974) y Chvátal
(1979). Para el voraz con exclusividad, con \(m\) candidatas, \(g\) grupos y
\(r\) riesgos, el costo de implementación se acota por
\(O(\min(g,r)(m+g)r)\). La garantía clásica no se transfiere automáticamente a
las restricciones de grupos de G3.

En cobertura ponderada se escoge la menor razón entre costo y cantidad de
riesgos nuevos cubiertos. La DP exacta por máscaras procesa un grupo por etapa y conserva el mejor costo
o cantidad para cada máscara. Su tiempo es \(O(2^r m)\) y su espacio
\(O(2^r)\), donde \(r\) es el número de riesgos y \(m\) el de candidatas.
También se incluye fuerza bruta con límite de 20 candidatas para pruebas
pequeñas.

La garantía clásica \(H(d)\) de Set Cover (Johnson, 1974; Chvátal, 1979)
presupone que las candidatas se pueden escoger independientemente. La
exclusividad por etapa de G3 introduce restricciones de grupos; por ello el
programa presenta \(H(d)\) y la razón voraz/óptimo como comparación empírica,
sin atribuirle esa garantía teórica al caso G3.

Como contraste de complejidad, para \(n\) candidatas independientes y \(r\)
riesgos el voraz escanea \(n\) conjuntos y considera hasta \(r\) elementos en
cada una de como máximo \(r\) rondas: \(T(n,r)=O(nr^2)\). La cota más detallada
para exclusividad es \(O(\min(g,r)(m+g)r)\); con \(g=m=n\) queda contenida en
\(O(nr^2)\). El experimento `medir_complejidad.py` también probó \(H_r\) en
900 instancias aleatorias de Set Cover estándar sin exclusividad, comparando
cada voraz con el óptimo de la DP. No hubo razones mayores a \(H_r\); esto es
verificación empírica del conjunto de pruebas, no una prueba adicional ni una
garantía para G3.

## Caso conjunto y presupuesto compartido

La Etapa 3 usa
\(B_{\text{conjunto}}=\texttt{presupuesto\_conjunto\_aceleracion\_y\_auditoria}\).
La cobertura de riesgos es obligatoria, solo se puede escoger una variante por
etapa y el costo combinado de auditoría y aceleración no puede exceder ese
presupuesto.

La solución exacta procesa etapas y mantiene estados de máscara de riesgos y
costo total. Para cada etapa considera no auditar o elegir una variante y, de
forma independiente, acelerarla o no. Cada estado conserva la mayor reducción;
la reconstrucción entrega ambas selecciones. Si \(r\) es el número de riesgos,
\(B\) el presupuesto conjunto y \(q_i\) las variantes de la etapa \(i\), la cota
de peor caso, incluida la poda ordenada, es
\(O((B+1)\,2^r\log(B+2)\sum_i(q_i+1))\) en tiempo y
\(O((B+1)\,2^r)\) en espacio.

El heurístico usa el voraz ponderado para fijar la cobertura y optimiza la
aceleración con DP sobre el presupuesto restante. Búsqueda local y recocido
exploran adiciones, retiros e intercambios de variantes; para cada vecino
factible vuelven a optimizar aceleración con DP. El recocido usa semilla fija y
ambos métodos conservan su mejor solución.

## Variante V3: flujo DAG general

La instancia G3 de referencia es lineal; un flujo con ramificaciones requiere
la variante DAG. Para un DAG de \(n\) etapas y \(m\) aristas, la duración de la
ruta más larga se obtiene en orden topológico en \(O(n+m)\). La selección de
aceleraciones cambia qué camino es crítico, por lo que la DP de Mochila de la
Parte I no resuelve directamente esa variante.

- Enumeración exacta de subconjuntos: \(O(2^n(n+m))\), límite por defecto de
  15 etapas. En una cadena se usa la mochila \(O(nB)\) sin límite.
- Heurística: recalcular la ruta crítica y acelerar una etapa elegible de esa
  ruta según su razón reducción/costo, en \(O(n(n+m))\).
- Se comparan ambos métodos y se conserva un contraejemplo donde la heurística
  no es óptima.

El compromiso discreto tiempo-costo con precedencias generales es fuertemente
NP-difícil; la DP pseudo-polinomial de la cadena no elimina esa dificultad.
La atribución teórica indicada en el planteamiento es De et al. (1997).

## Etapas del proyecto

### Etapa 1: aceleración de la cadena

- Cargar G3 y validar sus parámetros, etapas, riesgos y flujo lineal.
- Resolver la mochila 0/1 usando exclusivamente `presupuesto_aceleracion_B`.
- Reconstruir aceleraciones, duración final y tabla DP.
- Comparar con fuerza bruta en instancias pequeñas.

### Etapa 2: cobertura de auditoría

- Usar riesgos y variantes de auditoría G3 como candidatas de cobertura.
- Validar factibilidad, respetar la exclusividad de variantes por etapa y
  comparar voraces contra la DP exacta en instancias pequeñas y G3.
- La instancia de referencia: mínimo de 4 variantes; costo mínimo 24; el voraz
  ponderado usa costo 26. La razón observada es 26/24 ≈ 1.0833 y
  \(H(4) ≈ 2.0833\); esto no prueba una garantía general bajo exclusividad.
- Documentar la reducción estándar desde Cobertura de Vértices y las hipótesis
  de las cotas clásicas.

La implementación y los resultados de esta etapa se detallan en `ETAPA-2.md`.

### Etapa 3: presupuesto conjunto y DAG

- Implementar DP exacta conjunta, voraz más DP, búsqueda local y recocido.
- Comparar calidad, costo y tiempo con tabla JSON exportable.
- Implementar cálculo de ruta crítica, enumeración exacta y heurística para DAG.
- Resultado G3 exacto: costo auditoría 24, aceleración 76, presupuesto total
  100, reducción 58 y duración 443.
- Resultado del voraz, mejora local y recocido: costo auditoría 26,
  aceleración 74, reducción 56 y duración 445.
- La heurística DAG sobre la entrada lineal G3 logra reducción 55 con costo 72
  y duración 446. Al ser una cadena, el exacto es la mochila de la Etapa 1 (también
  reducción 55 con presupuesto 72), así que la heurística coincide con el óptimo.
- El contraejemplo de tres etapas en `ETAPA-3.md` muestra una duración final 8
  para la heurística frente a 7 para el exacto.

Los detalles de implementación, comandos y resultados medidos están en
`ETAPA-3.md`.

La validación de tiempo y cota, con gráficas PNG y el informe técnico unificado,
está en `informe_tecnico_etapa1.md`. Las mediciones no sustituyen los análisis
asintóticos ni la demostración armónica.

## Referencias teóricas indicadas por el proyecto

- Karp (1972): reducciones clásicas de NP-completitud y Cobertura de Vértices.
- Johnson (1974) y Chvátal (1979): análisis del algoritmo voraz de Set Cover.
- De et al. (1997): complejidad del problema discreto tiempo-costo con
  precedencias generales.

Toda afirmación de complejidad o aproximación debe mantenerse asociada al
modelo y las hipótesis correspondientes; los resultados empíricos en una
instancia G3 no sustituyen una demostración teórica.
