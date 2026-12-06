# Etapa 4 (segunda entrega, G3): auditoría ponderada, presupuesto único y paralelo sin cruce

Grupo G3, dos integrantes: se implementan las tres variantes de la guía sobre la
cadena y la auditoría ya entregadas. La variante del grafo con ramas cruzadas es
solo para equipos de tres integrantes y no se implementa como pieza aparte (el
código de DAG ya admite cualquier DAG).

Notación: \(n\) etapas (= \(g\) grupos de exclusividad), \(m\) variantes de
auditoría candidatas, \(r\) riesgos, \(B\) presupuesto, \(m_e\) aristas del flujo.

## V1. Auditoría ponderada por costo (con traza)

**Problema.** Cubrir los \(r\) riesgos con el menor costo de auditoría, como
máximo una variante por etapa. Exacto: DP por máscaras de bits; el algoritmo
hace \(O(2^r m)\) transiciones sobre \(O(2^r)\) estados. La implementación guarda
con cada estado la lista ordenada de ids elegidos (para reconstruir sin tabla de
padres), lo que suma \(O(s\log s)\) por transición y \(O(s)\) de espacio por estado,
con \(s\le\min(g,r)\): el orden exponencial no cambia. Voraz: en cada ronda se elige la
candidata de menor razón \(c_j/|S_j\setminus C|\) (\(C\) = riesgos ya cubiertos).

**Traza.** `voraz_cobertura(..., ponderado=True)` devuelve `traza`: por paso,
la candidata, sus riesgos nuevos, su costo, la razón, el acumulado cubierto, los
pendientes, el costo acumulado y las tres siguientes mejores candidatas. Se
guarda en `salidas/segunda_entrega/control_v1_auditoria_ponderada.json`.
En G3: E01:completa → E16:completa → E06:completa → E03:parcial, costo 26 frente
al óptimo 24 (razón 1.0833).

**\(T(n,r)\).** Cada ronda cubre al menos un riesgo nuevo y consume un grupo:
a lo sumo \(\min(g,r)\) rondas. Cada ronda calcula uniones prefijo/sufijo por
grupo, \(O(g\,r)\), y revisa las \(m\) candidatas a \(O(r)\) cada una:
\(O((m+g)r)\). Total \(T=O(\min(g,r)(m+g)\,r)\); sin exclusividad
(\(m=g=n\)) queda \(O(n\,r\min(n,r))\subseteq O(n r^2)\), la cota del enunciado.
La traza añade \(O(r)\) por ronda y no cambia el orden. Se miden dos
implementaciones: el voraz "de libro" sobre conjuntos
(`voraz_cobertura_referencia`, exactamente \(\Theta(nr^2)\) en el peor caso) y el
entregado con máscaras de bits, que es bit-paralelo (\(\lceil r/w\rceil\) en
vez de \(r\) por operación) y por eso crece más lento que \(r^2\).

**Garantía.** Chvátal (1979): en Set Cover ponderado el voraz por
costo/riesgos-nuevos cumple \(\text{voraz}\le H(d)\cdot\text{óptimo}\), con
\(d=\max_j|S_j|\) y \(H(d)=\sum_{k=1}^{d}1/k\le H_r\). Idea de la prueba: al cubrir
un riesgo \(e\) se le asigna el precio \(p_e=c_j/|S_j\setminus C|\); el costo del
voraz es \(\sum_e p_e\). Para cada conjunto \(S\) del óptimo, ordenando sus
elementos por el momento en que se cubren, el \(k\)-ésimo último paga a lo sumo
\(c_S/k\) (porque \(S\) seguía disponible con al menos \(k\) elementos nuevos), y
\(\sum_{e\in S}p_e\le H(|S|)c_S\). Sumando sobre el óptimo se obtiene la cota.
Con las variantes **exclusivas por etapa** de G3 las candidatas no se escogen de
forma independiente y la garantía no se transfiere automáticamente; por eso en G3
\(H(d)\) se reporta como comparación empírica (`garantia_teorica_aplicable:
false`). Evidencia: 900 instancias ponderadas sin exclusividad
(`verificacion_cota_ponderada.json`), 0 violaciones de \(H(d)\); y la familia de
peor caso (`familia_adversaria_voraz.json`) donde la razón crece como \(k/2\)
con \(r=2^{k+1}-2\) sin superar \(H_r\).

## V2. Un solo presupuesto B para auditar y acelerar

1. Cobertura de costo mínimo (V1 exacto): costo \(C^*\).
2. Mochila 0/1 (Etapa 1) con \(B-C^*\). Se construye **una sola** tabla DP con
   presupuesto \(B\); su última fila `fila[b]` es la mayor reducción con \(b\) de
   presupuesto de aceleración, para todo \(b\le B\).
3. Si el voraz hace la cobertura (costo \(C_v\ge C^*\)): reducción `fila[B-C_v]`.
   **Pérdida** \(=\) `fila[B-C*] - fila[B-C_v]`.

En G3 con \(B=100\): \(C^*=24\), \(C_v=26\), `fila[76]=58`, `fila[74]=56`, pérdida
**2** unidades de tiempo (duración 443 frente a 445). Comando y evidencia:
`salidas/segunda_entrega/control_v2_presupuesto_unico.json`.

**\(T\).** \(O(2^r m)\) (cobertura exacta) \(+\,O(\min(g,r)(m+g)r)\) (voraz)
\(+\,O(nB)\) (tabla) \(+\,O(n)\) (reconstrucciones): \(T=O(2^r m + nB)\) en el modelo
de transiciones, exponencial en \(r\) y pseudopolinomial en \(B\) (la implementación
añade el factor \(O(s\log s)\) de la nota de V1). Leer dos presupuestos de la misma última fila
evita construir dos tablas. Nota: fijar primero la cobertura mínima no es
necesariamente el óptimo conjunto de la Etapa 3 (que puede preferir una
cobertura más cara); aquí coinciden en G3.

## V3. Paralelo sin cruce (DAG)

**Ruta crítica en \(O(n+m_e)\).** Con el grafo ya preparado (orden topológico de
Kahn y sucesores ordenados por ID, una sola vez en \(O(n+m_e\log m_e)\)),
\(f[i]=d_i+\max_{j\in succ(i)}f[j]\) (con \(d_i\) la duración vigente de la etapa) se
calcula en \(O(n+m_e)\); la duración es \(\max f\) sobre las fuentes. La ruta crítica
**lexicográficamente menor** se reconstruye desde la fuente de menor ID con \(f\)
máximo, avanzando al sucesor de menor ID que conserve la longitud: otro
\(O(n+m_e)\) (el orden de los sucesores se fija una vez en el preproceso).

**Heurística** (desempate: mayor \(d_i/c_i\); luego mayor \(d_i\); luego menor
índice). Cada iteración recalcula la ruta crítica y acelera la etapa elegible de
esa ruta; elige una etapa nueva, así que hay a lo sumo \(n\) iteraciones.
Cada una cuesta \(O(n+m_e)\) más ordenar hasta \(n\) elegibles (\(O(n\log n)\), lo que
también deja ordenada la traza): \(T=O(n(n+m_e)+n^2\log n)\).

**Exacto.** Enumeración con poda por presupuesto: \(O(2^n(n+m_e+n\log n))\) en un
DAG general (el \(n\log n\) ordena los ids de cada hoja; límite configurable de 15
etapas). **Sobre una cadena** la duración es
\(\sum t_i-\sum_{i\in S}d_i\) y el exacto es la Mochila 0/1 de la primera entrega:
\(O(nB)\), sin límite de etapas; el resultado (subconjunto, reducción y duración)
coincide con el de `cadena`.

**NP-dureza.** Una cadena es un caso particular de DAG, así que el problema
general es al menos tan difícil como la Mochila 0/1.

**Contraejemplo (control, \(B=4\)).** Aristas \(A\to B, A\to C, B\to C, C\to D\).
La heurística elige \(B\) (mayor razón) y agota el presupuesto: duración 35. El
óptimo es \(\{C\}\), que pertenece a todos los caminos: duración 28.

> **Nota sobre la instancia.** La guía fija el grafo, \(B=4\) y los resultados
> (\(\{B\}\), 35; \(\{C\}\), 28), pero no publica los tiempos ni los costos de las
> etapas. `casos_control/paralelo_sin_cruce_B4.json` es una instancia **construida
> por el equipo** que reproduce esos resultados; si se cambian sus `etapas`, basta
> volver a ejecutar `python controles_segunda_entrega.py`, sin tocar el código.

## Validación experimental

`python medir_complejidad.py` mide, con semilla fija, cada pieza en al menos
cinco tamaños (mediana de al menos 5 muestras de una sola llamada, hasta 301 si la
operación es rápida) y contrasta contra \(T(n)\) ajustando una constante en escala
logarítmica (en V2, mínimos cuadrados relativos de los dos términos). Exponentes
medidos (pendiente log-log) frente a teóricos. «Global» es la pendiente de la corrida
guardada en `resultados_complejidad.json` (`empirical_exponents`); el rango resume
tres corridas completas, y la mediana local (pendientes entre tamaños consecutivos)
no se deja engañar por un cambio de régimen de memoria:

| Pieza | Modelo \(T\) | Teórico | Global | Rango, 3 corridas | Mediana local |
|---|---|---:|---:|---:|---:|
| V1 voraz con traza, \(r=6\) | \(\min(g,r)(m+g)r\) | 1 | 0.93 | 0.93 – 0.97 | 0.95 |
| V3 ruta crítica | \(n+m_e\) | 1 | 1.00 | 1.00 – 1.04 | 0.98 |
| V3 heurística | \(n(n+m_e)\) | 2 | 1.84 | 1.84 – 1.94 | 1.78 |
| V3 exacto en cadena (mochila), \(B=3n\) | \(nB\) | 2 | 1.89 | 1.86 – 1.89 | 1.90 |
| Mochila de la primera entrega, \(B=3n\) | \(nB\) | 2 | 2.03 | 1.98 – 2.11 | 2.03 |
| Voraz de libro, \(r=128\), \(n\) crece | \(nr^2\) | 1 | 1.51 | 1.36 – 1.51 | 0.98 |
| Voraz de libro, \(n=r/2\) | \(nr^2=r^3/2\) | 3 | 2.64 | 2.64 – 2.73 | 2.64 |

El 1.51 del voraz de libro con \(n\) creciente es un salto de régimen de memoria
(de 4.3 ms a 30 ms entre \(n=128\) y \(n=256\), y luego crecimiento lineal); la
mediana local, 0.98, recupera el 1 teórico. V2 y el exacto en DAG general no tienen
un exponente único: V2 se ajusta con dos términos y el exacto crece \(2.00\times\)
por etapa. El análisis completo está en `informe_segunda_entrega.md`, sección 8.

El voraz entregado, con máscaras de bits, crece más lento que \(r^2\) (pendiente
≈ 2 con \(n=r/2\)): es una cota superior válida, no ajustada, porque cada
operación sobre \(r\) bits cuesta \(\lceil r/w\rceil\) palabras.

La figura `salidas/validacion_experimental/segunda_entrega_tiempos.png`
reúne V1, V2 y V3. Los tiempos son de una máquina concreta; lo que se compara es
la forma del crecimiento, no los segundos.

## Datos de prueba del monitor (`data-segunda-entrega/g3/`)

El monitor entregó cuatro archivos de 10 etapas **sin resultados**; la variante 4
(tres integrantes) no aplica a este grupo. Cada archivo declara un solo
presupuesto y repite el costo de auditoría en `costo_auditoria` y en
`variaciones_auditoria`; el cargador lo admite y comprueba que ambos coincidan
(ver `01-entrada-datos.md`). Como no hay valores de referencia, cada resultado se
verificó con fuerza bruta sobre los \(2^{10}\) subconjuntos, con un oráculo que
solo lee el JSON.

| Archivo | Comando | Óptimo | Algoritmo del paquete |
|---|---|---|---|
| `variante_1.json` · V1 | `cobertura … --ponderado` | costo 13: E01, E05, E06 | voraz: costo 14 (E03, E01, E05, E09); razón 1.077 ≤ \(H(3)\) = 1.833 |
| `variante_2.json` · V2 | `presupuesto-unico` | B = 30, cobertura mínima 7 (E01, E02): reducción 31 | voraz cuesta 10, deja 20 a la mochila: reducción 27; **pérdida 4** |
| `variante_3.json` · V3 | `dag … --metodo comparar` | B = 20, base 69: {E01, E02, E07, E10}, costo 19, duración 48 | heurística {E02, E03, E06, E07}, costo 17, duración 57 |

En V2 el voraz cuesta más que la cobertura mínima y a la mochila le queda menos
presupuesto, como anticipa el LEEME del monitor. La pérdida sale de la última fila
de la DP: `fila[30 − 7] − fila[30 − 10] = 31 − 27 = 4`.

En V3 la heurística pierde 9 unidades de duración. Las ramas E02–E04 (41) y E05–E07
(37) compiten por ser la crítica; la heurística alterna entre ellas gastando en
etapas de buena razón \(d_i/c_i\) (E02, E07, E03, E06), mientras que el óptimo
paga E01 y E10, que acortan **todas** las ramas a la vez y la razón no lo ve.

## Informe HTML

`generar-informe` ya no es solo de la primera etapa: además de la DP de aceleración y
la cobertura, dibuja la **traza del voraz ponderado** (V1), la sección de **un solo
presupuesto B** (V2, con la última fila de la DP y las dos lecturas resaltadas) y la
**ruta crítica con heurística y óptimo** (V3, con la traza de la heurística). Elige
las secciones por la `variante` del archivo (`auditoria_ponderada`,
`presupuesto_conjunto`, `paralelo_sin_cruce`) y, si no la declara, por lo que pueden
calcular sus datos; las que no aplican se omiten y el informe dice por qué. Con
`variante_2.json` ya no muestra el presupuesto conjunto como si fuera solo de
aceleración. El código está en `subproyecto3/reporte_variantes.py` y los informes de
los datos del monitor en `salidas/informes_monitor/`.

```powershell
py -3 -m subproyecto3 generar-informe data-segunda-entrega/g3/variante_2.json --salida salidas/informes_monitor/variante_2
```

## Casos de control

```powershell
py -3 controles_segunda_entrega.py   # imprime OK/ERR por control y guarda las trazas
```

Escribe `salidas/segunda_entrega/control_v{1,2,3}_*.json` (V1 y V2 sobre la entrada G3
de 20 etapas; V3 sobre el caso \(B=4\)), `monitor_v{1,2,3}_*.json` (datos del
monitor, si existe la carpeta) y `resumen_controles.json`; termina con código 1 si
algún total, subconjunto o duración difiere de lo esperado o del oráculo de fuerza
bruta.
