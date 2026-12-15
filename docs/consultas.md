# Consultas PromQL

Todas las consultas se han verificado en Prometheus (http://localhost:9090, pestaña *Graph*) con los tres nodos en marcha. Antes de anotar resultados de consultas con ventana temporal (`[1m]`) se ha esperado al menos un minuto para que la ventana contenga datos estables.

Configuración relevante: `scrape_interval: 5s`, `evaluation_interval: 5s`, job `ros2_robot` en `127.0.0.1:8000`.

| Objetivo | Consulta | Interpretación |
|---|---|---|
| Disponibilidad | `up{job="ros2_robot"}` | `1` si el último scrape de `/metrics` tuvo éxito y `0` si falló. La genera Prometheus, no el monitor. Indica que el exportador responde, no que el robot funcione correctamente: si el publicador se detiene, `up` sigue en `1`. |
| Mensajes acumulados | `ros2_messages_total` | Counter con una serie por topic (`/cmd_vel` y `/robot/status`). Crece de forma monótona y vuelve a 0 si se reinicia el monitor. Su valor absoluto sirve de poco por sí solo; lo útil es su variación con `rate` o `increase`. |
| Frecuencia de comandos (1 min) | `rate(ros2_messages_total{topic="/cmd_vel"}[1m])` | Mensajes por segundo recibidos por el monitor, promediados en el último minuto. En funcionamiento normal debe estar cerca de **10 Hz**. `rate` gestiona automáticamente los reinicios del Counter. |
| Velocidad lineal y angular | `ros2_linear_velocity_mps` y `ros2_angular_velocity_radps` | Gauges con la última velocidad solicitada en `/cmd_vel` (m/s y rad/s). Valen `NaN` hasta recibir el primer comando, para distinguir "sin datos" de "velocidad 0". Registran también valores fuera de rango (se solicitan aunque el controlador los rechace), pero no valores no finitos. |
| Comandos inválidos (1 min) | `sum(increase(ros2_invalid_commands_total[1m]))` | Número de comandos inválidos observados en el último minuto, sumando los motivos `out_of_range` y `non_finite`. `increase` extrapola al borde de la ventana, por lo que puede devolver valores no enteros (p. ej. `1.08`). Para ver el motivo: `sum by (reason) (increase(ros2_invalid_commands_total[1m]))`. |
| Batería | `ros2_robot_battery_percent` | Gauge con la batería simulada que publica el controlador (0–100 %). Baja 0,1 % por segundo y vuelve a 100 si el controlador se reinicia. Vale `NaN` hasta recibir el primer estado válido. Es un Gauge y no un Counter porque puede subir y bajar. |
| Tiempo desde último comando | `time() - ros2_last_message_timestamp_seconds` | Segundos transcurridos desde el último mensaje de `/cmd_vel`. En funcionamiento normal está entre 0 y unos 5 s, porque el valor solo se actualiza en cada scrape (5 s). Si el publicador se detiene, crece sin parar. |
| Errores | `increase(ros2_robot_errors_total[5m])` | Errores del controlador observados en los últimos 5 minutos. El monitor convierte el contador acumulado del JSON de estado en incrementos: la primera muestra se toma como línea base y los reinicios del controlador no producen incrementos negativos. El total acumulado se consulta con `ros2_robot_errors_total`. |
| Percentil 95 del callback | `histogram_quantile(0.95, sum by (le) (rate(ros2_callback_duration_seconds_bucket[1m])))` | Duración por debajo de la cual queda el 95 % de las ejecuciones del callback de `/cmd_vel` en el último minuto. Es una estimación: Prometheus interpola linealmente dentro del bucket donde cae el percentil, así que su precisión depende de los límites de los buckets. |
| Duración media del callback | `rate(ros2_callback_duration_seconds_sum[1m]) / rate(ros2_callback_duration_seconds_count[1m])` | Tiempo medio de procesamiento por callback en el último minuto (se observaron unos 70 µs). Mide solo el procesamiento dentro del monitor, no la latencia extremo a extremo desde el publicador. |

## Resultados observados

Valores anotados durante el funcionamiento normal (experimento E1):

| Consulta | Valor observado | Captura |
|---|---|---|
| Disponibilidad | 1 | ![evidencias/images/B_up.png](evidencias/images/B_up.png) |
| Mensajes | **/cmd_vel** 6268 y **/robot/status** 627  | ![evidencias/images/B_mensajes.png](../evidencias/images/B_mensajes.png) |
| Frecuencia de comandos | 10.000727325623682  | ![evidencias/images/B_frecuencia.png](../evidencias/images/B_frecuencia.png) |
| Velocidad lineal / angular | 0.3 y 0.1 | ![evidencias/images/B_velocidades.png](../evidencias/images/B_velocidades.png)  |
| Comandos inválidos (1 min) | 0 | ![evidencias/images/B_invalidos.png](../evidencias/images/B_invalidos.png)|
| Batería | Línea descendente | ![evidencias/images/B_bateria.png](../evidencias/images/B_bateria.png)|
| Tiempo desde último comando | 4.947525978088379 | ![evidencias/images/B_ultimo_comando.png](../evidencias/images/B_ultimo_comando.png)|
| Errores (5 min) | 0 | ![evidencias/images/B_errores.png](../evidencias/images/B_errores.png) |
| Percentil 95 del callback | 0.00009950657894736845 | ![evidencias/images/B_p95.png](../evidencias/images/B_p95.png) |
| Duración media del callback | 0.000052589509098404296 | ![evidencias/images/B_media.png](../evidencias/images/B_media.png) |

## Percentil 95 frente a media

La **media** resume todas las ejecuciones en un único valor, y unas pocas ejecuciones muy lentas apenas la mueven si la mayoría son rápidas. El **percentil 95** indica el valor que superan solo el 5 % de las ejecuciones, así que refleja mejor la "cola" de casos lentos, que es lo que afecta a un sistema con requisitos temporales. Un p95 que sube mientras la media se mantiene estable señala picos esporádicos (por ejemplo, contención de CPU o recolección de basura de Python) que la media ocultaría.

Por cómo funciona el Histogram, el p95 es una aproximación: Prometheus solo conoce cuántas observaciones caen en cada bucket y estima el valor interpolando dentro de él. Por eso los buckets se eligieron entre 10 µs y 25 ms: con los valores por defecto de la librería (a partir de 5 ms), todas las ejecuciones (unos 70 µs) caerían en el primer bucket y el p95 no tendría resolución útil.

## Frecuencia recibida frente a frecuencia publicada

`rate(ros2_messages_total{topic="/cmd_vel"}[1m])` mide la frecuencia con la que **el monitor recibe** mensajes, no la frecuencia con la que **el publicador los envía**. Ambas coinciden en condiciones normales (unos 10 Hz), pero pueden diferir por:

- **Pérdida de mensajes** por la QoS (cola de 10 mensajes) o por saturación del suscriptor.
- **Descubrimiento DDS:** durante las pruebas, `ros2 topic pub --once` publicó un comando que recibió el controlador pero no el monitor, porque el proceso terminó antes de que el monitor completara el descubrimiento. El contador de errores del controlador (`ros2_robot_errors_total`) subió y el de inválidos del monitor no.
- **Reinicios del monitor**, durante los cuales no se cuenta nada.
- **La ventana de `rate`**, que promedia: un pico breve queda suavizado en la media de 1 minuto.

Para conocer la frecuencia realmente publicada habría que instrumentar el propio publicador. `ros2 topic hz` tampoco la mide directamente: también es un suscriptor y mide lo que recibe.

## Ampliación: recursos de la máquina (Node Exporter)

| Objetivo | Consulta | Interpretación |
|---|---|---|
| Uso de CPU (%) | `100 - (avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)` | Porcentaje de tiempo de CPU no ocioso, promediado entre todos los núcleos. |
| Uso de memoria (%) | `(1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes) * 100` | Porcentaje de RAM no disponible para nuevos procesos. |
| Disco libre (%) | `node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"} * 100` | Porcentaje de espacio libre en la partición raíz. |