# Informe: Monitorización de ROS 2 con Prometheus

Aplicación robótica simulada (publicador, controlador y monitor) instrumentada con Prometheus, visualizada en Grafana, con alertas notificadas a Discord y una prueba de regresión ejecutada en GitHub Actions.

**Entorno:** Ubuntu 24.04 ARM64 (VM en UTM sobre Mac), ROS 2 Jazzy, Docker Engine + Compose, Prometheus v3.0.1, Grafana 11.4.0, Node Exporter v1.8.2, Alertmanager v0.28.1.

## Documentación

| Contenido | Archivo |
|---|---|
| Consultas PromQL | `docs/consultas.md` |
| Experimentos E1–E6 | `evidencias/README.md` |
| Prueba de regresión | `src/ros2_observability/test/README.md` |
| Preguntas individuales | `docs/preguntas.md` |
| Uso de IA | `AI_USAGE.md` |

## Instrucciones reproducibles

**1. Dependencias** (Ubuntu 24.04 con ROS 2 Jazzy y Docker ya instalados):

```bash
sudo apt install python3-prometheus-client python3-colcon-common-extensions python3-pytest
```

**2. Compilar** (desde la raíz, con un `ROS_DOMAIN_ID` aislado):

```bash
export ROS_DOMAIN_ID=<id asignado>
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install
source install/setup.bash
```

**3. Lanzar los nodos**, uno por terminal (con los `source` anteriores en cada una):

```bash
ros2 run ros2_observability command_publisher
ros2 run ros2_observability robot_controller
ros2 run ros2_observability robot_monitor
```

**4. Webhook de Discord** (no está en el repositorio, cada usuario usa el suyo):

```bash
printf '%s' 'https://discord.com/api/webhooks/...' > monitoring/alertmanager/discord_webhook_url
chmod 644 monitoring/alertmanager/discord_webhook_url
```

**5. Servicios de monitorización:**

```bash
cd monitoring
docker compose up -d
docker compose exec prometheus promtool check rules /etc/prometheus/alert_rules.yml
```

Prometheus en `localhost:9090`, Grafana en `localhost:3000` y Alertmanager en `localhost:9093` (solo loopback).

**6. Grafana:** añadir la fuente de datos Prometheus (`http://127.0.0.1:9090`) e importar `monitoring/dashboard.json` seleccionándola.

**7. Prueba de regresión:**

```bash
python3 -m pytest src/ros2_observability/test -v
```

## Ampliaciones realizadas

- **Node Exporter:** métricas de CPU, memoria y disco con tres alertas propias.
- **Alertmanager con Discord:** las alertas se notifican al canal de la clase, incluido el mensaje de resolución. La URL del webhook se lee desde un archivo excluido de git.
- **GitHub Actions:** la prueba de regresión se ejecuta en cada push y pull request.

## Conclusiones

- **Disponibilidad no es funcionamiento correcto.** En E3 `up` siguió en 1 mientras el robot no recibía comandos; la pérdida solo se detectó con el tiempo desde el último comando.
- **Las ventanas temporales retrasan la detección.** La frecuencia tardó ~1 min en reflejar la pérdida de comandos (E3) y `HighCommandFrequency` tardó ~40 s en dispararse (E4).
- **Los datos obsoletos engañan.** Con el exportador caído (E5), Grafana seguía mostrando batería y tiempo desde el último comando como si fueran actuales; y en E3 las velocidades se quedaron congeladas.
- **Dos observadores pueden ver cosas distintas.** Con `pub --once`, el controlador recibió un comando que el monitor no vio; el contador de errores del controlador permitió detectarlo.
- **Una métrica no revela la intención.** Un comando inválido o una frecuencia alta pueden ser un error, una prueba o un ataque: hace falta más contexto.
- **Shift Right → Shift Left.** La discrepancia potencial de límites entre monitor y controlador (E2) se convirtió en una prueba automatizada que falla si alguien los desincroniza.

## Limitaciones y resultados no alcanzados

- La batería simulada no se recarga: hubo que reiniciar el controlador entre experimentos, y en E2 se disparó `RobotBatteryLow` de forma inesperada.
- `ros2 topic pub --once` sin `-w 2` no reproduce E2 de forma fiable.
- Los tiempos de detección tienen una incertidumbre de ±10 s (scrape y evaluación cada 5 s), y algunos se estimaron a partir de los gráficos.
- En E6 no se observó el mensaje de reinicio detectado, porque el controlador no tenía errores previos.
- Ejecutado en una VM ARM64 propia, no en la máquina del laboratorio.
- No se realizaron las ampliaciones `promtool test rules`, cAdvisor, Loki, ros2_tracing, diagnostic_msgs ni SROS2.
- El endpoint `/metrics` no tiene autenticación; los servicios solo escuchan en loopback y no deben exponerse a Internet.
