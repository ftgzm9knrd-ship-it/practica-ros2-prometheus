# Evidencias experimentales

**Fecha:** 2026-12-15 · **Entorno:** Ubuntu 24.04 ARM64 (VM UTM), ROS 2 Jazzy, Prometheus v3.0.1, Grafana 11.4.0, Alertmanager v0.28.1 (notificaciones a Discord) · `scrape_interval` y `evaluation_interval`: 5 s · `ROS_DOMAIN_ID` aislado.

El controlador se reinicia antes de cada experimento: la batería simulada baja 0,1 %/s y sin reinicio `RobotBatteryLow` salta a los ~13 min.

## Resumen

| Experimento | Resultado | Tiempo de detección | Evidencia | Interpretación |
|---|---|---|---|---|
| E1. Normal | Sin alertas; ~10 Hz, up = 1, batería en descenso normal | N/A | ![images/E1_dashboard.png](images/E1_dashboard.png) ![images/E1_alertas.png](images/E1_alertas.png) | Línea base: ~10 Hz, sin alertas inesperadas. |
| E2. Comando inválido | Rechazado por el controlador; InvalidRobotCommands en Firing y aviso en Discord | ≤10 s (Discord ~35 s) | ![images/E2_dashboard.png](images/E2_dashboard.png) | Se detecta el comando, pero no su intención. |
| E3. Pérdida de comandos | RobotCommunicationLost en Firing; up siguió en 1 | … s | ![images/E3_dashboard.png](images/E3_dashboard.png) | `up` sigue en 1: disponibilidad ≠ funcionamiento correcto. |
| E4. Frecuencia alta | HighCommandFrequency en Firing con ~50 Hz; p95 sin degradación | ~40 s | ![images/E4_dashboard.png](images/E4_dashboard.png) | Anomalía de carga, no necesariamente un incidente. |
| E5. Exportador caído | ROS2ExporterDown en Firing; contadores reiniciados a 0 tras recuperar | ~20–25 s | ![images/E5_dashboard.png](images/E5_dashboard.png) | Se pierde la observabilidad; los contadores se reinician. |
| E6. Batería baja | RobotBatteryLow en Firing con 17,8 %; contador de errores sin bajar | ~12–15 s | ![images/E6_dashboard.png](images/E6_dashboard.png) | La alerta solo salta tras recibir un estado válido. |

Tiempo de detección = desde la acción hasta que la alerta pasa a **Firing** en Prometheus. Depende del scrape (≤5 s), la evaluación (≤5 s), la ventana y el `for`. Discord recibe el aviso unos 30 s después (`group_wait` de Alertmanager).

## E1. Funcionamiento normal

- **Comandos:** los tres nodos en marcha.
- **Esperado:** ~10 Hz, `up` = 1, ninguna alerta.
- **Observado:** frecuencia estable en 10,0 Hz (entre 9,998 y 10,01 Hz) · velocidad lineal 0,3 m/s / angular 0,1 rad/s (constantes) · batería 76,8 % y bajando · tiempo desde último comando 1,8 s · `up` = 1 · inválidos 0 · errores 0 · p95 del callback 100–200 µs · alertas: ninguna
- **Conclusión:** El sistema se comporta según lo esperado y queda establecida la línea base. La frecuencia apenas varía (±0,01 Hz); el pico que se ve es el efecto de la escala automática del eje, no una anomalía real. El p95 tiene picos aislados de ~200 µs, que la media ocultaría.

## E2. Comando inválido

- **Comando:** `ros2 topic pub --once -w 2 /cmd_vel geometry_msgs/msg/Twist '{linear: {x: 2.0}, angular: {z: 0.0}}'`
- **Esperado:** el controlador lo rechaza, `ros2_invalid_commands_total` sube y `InvalidRobotCommands` pasa a Firing en ≤10 s.
- **Observado:** comando enviado a las 18:59:30 (log del controlador) · `ros2_invalid_commands_total{reason="out_of_range"}` +1 · `ros2_robot_errors_total` +1 · el controlador registró `Invalid command rejected` · `InvalidRobotCommands` pasó directamente a Firing (sin Pending, al no tener `for`) en ≤10 s · aviso en Discord a las 19:00 · el valor de la alerta fue 1,048 por la extrapolación de `increase()` · se resolvió sola al salir el comando de la ventana de 1 min.
- **Alerta inesperada:** `RobotBatteryLow` también estaba en Firing (batería al 0 %) por no haber reiniciado el controlador; no tiene relación con este experimento.

## E3. Pérdida de comandos

- **Acción:** Ctrl+C en el publicador a las 19:10:41; reinicio a las 19:13:58.
- **Observado:** `RobotCommunicationLost` pasó a Pending y después a Firing a los … s · aviso en Discord a las … · `up` = 1 durante todo el experimento · tiempo desde último comando llegó a 1,4 min · la frecuencia bajó de 10 a 0 Hz en rampa durante ~1 min (efecto de la ventana de `rate[1m]`) · las velocidades se quedaron congeladas en 0,3 m/s y 0,1 rad/s (la Gauge conserva el último valor) · la alerta se resolvió tras reiniciar el publicador.
- **Conclusión:** El timestamp del último comando detecta la pérdida en segundos, mientras que la frecuencia tarda ~1 min. Las Gauges de velocidad muestran datos obsoletos sin indicarlo: hay que leerlas junto al tiempo desde el último comando.

## E4. Frecuencia anómala

- **Acción:** publicador normal detenido y publicador de prueba a 50 Hz durante más de 90 s; después se restauró el normal.
- **Observado:** la frecuencia subió de 10 a 49,8 Hz en rampa durante ~1 min (ventana de `rate[1m]`) · velocidad lineal de 0,3 a 0,2 m/s · `HighCommandFrequency` pasó a Firing a los ~40 s (estimado) con 41,2 Hz, y siguió subiendo hasta 49,8 Hz · aviso en Discord a las 19:19 · el p95 del callback no aumentó con la carga (<150 µs) · sin alertas inesperadas.
- **Conclusión:** El sistema absorbe 50 Hz sin degradar el procesamiento del monitor. La alerta tarda en dispararse porque depende de que el promedio de 1 min supere 30 Hz.

## E5. Caída del exportador

- **Acción:** Ctrl+C en `robot_monitor` a las 19:28:14; reinicio a las 19:31:07.
- **Observado:** `up` = 0 y `ROS2ExporterDown` pasó a Firing a los ~20–25 s · aviso en Discord a las 19:29 · tras el reinicio, `up` volvió a 1 y la alerta se resolvió · `ros2_messages_total` volvió a 0 y empezó a crecer de nuevo; `rate()` no dio valores negativos.
- **Hallazgo:** mientras el exportador estaba caído, Grafana seguía mostrando el último valor conocido en los paneles Stat y Gauge (1,8 s desde el último comando, batería 89,6 %). Solo el panel de disponibilidad indicaba el problema.
- **Conclusión:** La caída del exportador se detecta rápido, pero deja al sistema sin observabilidad y con paneles que muestran datos obsoletos como si fueran actuales. Cualquier panel debe leerse junto a la disponibilidad.

## E6. Batería baja

- **Acción:** controlador reiniciado con `initial_battery:=19.0` a las 19:36:23; restaurado después con la batería normal.
- **Observado:** batería al 19 % y bajando 0,1 %/s · `RobotBatteryLow` pasó a Firing a los ~12–15 s (aviso en Discord con la batería al 17,8 %, a las 19:37) · gauge de Grafana en rojo · `ros2_robot_errors_total` se mantuvo sin bajar tras el reinicio.
- **Conclusión:** La alerta solo se dispara tras recibir un estado válido, sin falsos positivos al arrancar. El reinicio del controlador no provoca incrementos negativos en el Counter de errores. Como el controlador no tenía errores previos (0 → 0), en este experimento no se observó el mensaje de reinicio detectado del monitor.

## Limitaciones

- La batería simulada no se recarga: obliga a reiniciar el controlador entre experimentos.
- `pub --once` sin `-w` no reproduce E2 de forma fiable (condición de carrera en el descubrimiento DDS).
- Los tiempos de detección tienen una incertidumbre de ±10 s por el scrape y la evaluación de 5 s.