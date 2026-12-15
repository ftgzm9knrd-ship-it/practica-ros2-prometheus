import json
import math
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import String
from prometheus_client import Counter, Gauge, Histogram, start_http_server

# Límites reutilizados de robot_controller.py (deben coincidir con los del controlador).
MAX_LINEAR_MPS = 1.0
MAX_ANGULAR_RADPS = 2.0

# TODO 1: métricas del README.
MESSAGES = Counter('ros2_messages_total', 'ROS 2 messages received', ['topic'])
LINEAR_VELOCITY = Gauge('ros2_linear_velocity_mps', 'Last requested linear velocity (m/s)')
ANGULAR_VELOCITY = Gauge('ros2_angular_velocity_radps', 'Last requested angular velocity (rad/s)')
INVALID_COMMANDS = Counter(
    'ros2_invalid_commands_total', 'Invalid commands observed on /cmd_vel', ['reason'])
LAST_COMMAND_TS = Gauge(
    'ros2_last_message_timestamp_seconds', 'Unix time of the last /cmd_vel command received')
# Buckets de 10 us a 25 ms: un callback Python tarda decenas de microsegundos;
# los buckets por defecto (desde 5 ms) no darían resolución útil.
CALLBACK_DURATION = Histogram(
    'ros2_callback_duration_seconds',
    'Processing time of the /cmd_vel callback (not end-to-end latency)',
    buckets=(0.00001, 0.000025, 0.00005, 0.0001, 0.00025, 0.0005,
             0.001, 0.0025, 0.005, 0.01, 0.025))
BATTERY = Gauge('ros2_robot_battery_percent', 'Simulated battery reported by the controller (%)')
ROBOT_ERRORS = Counter(
    'ros2_robot_errors_total', 'Increments of the controller error counter observed')
# Métrica adicional (no exigida): estados descartados por estar malformados.
MALFORMED_STATUS = Counter(
    'ros2_malformed_status_total', 'Malformed /robot/status messages discarded')


def classify_command(linear, angular):
    """Devuelve None si el comando es válido, o el motivo ('non_finite' / 'out_of_range')."""
    if not (math.isfinite(linear) and math.isfinite(angular)):
        return 'non_finite'
    if abs(linear) > MAX_LINEAR_MPS or abs(angular) > MAX_ANGULAR_RADPS:
        return 'out_of_range'
    return None


def error_increment(previous, current):
    """Incremento a sumar al Counter de errores; nunca negativo.

    previous=None: primera muestra, se toma como línea base (0).
    current < previous: el controlador se ha reiniciado; se suman los errores desde el reinicio.
    """
    if previous is None:
        return 0
    if current >= previous:
        return current - previous
    return current


class RobotMonitor(Node):
    def __init__(self):
        super().__init__('robot_monitor')
        self.previous_errors = None
        self.command_subscription = self.create_subscription(
            Twist, '/cmd_vel', self.command_callback, 10)
        self.status_subscription = self.create_subscription(
            String, '/robot/status', self.status_callback, 10)
        MESSAGES.labels(topic='/cmd_vel')
        MESSAGES.labels(topic='/robot/status')

        # TODO 2: inicializar métricas y estado de seguimiento.
        # Etiquetas creadas a 0 para que la serie exista desde el arranque.
        for reason in ('non_finite', 'out_of_range'):
            INVALID_COMMANDS.labels(reason=reason)
        # NaN = "sin datos todavía" (distinto de 0). En PromQL, NaN < 20 es falso,
        # por lo que no hay alerta de batería falsa antes del primer estado válido.
        nan = float('nan')
        LINEAR_VELOCITY.set(nan)
        ANGULAR_VELOCITY.set(nan)
        LAST_COMMAND_TS.set(nan)
        BATTERY.set(nan)

        start_http_server(8000, addr='127.0.0.1')
        self.get_logger().info('Exporter listening on localhost:8000')

    def command_callback(self, msg):
        # TODO 3: velocidad, timestamp, comandos inválidos y duración.
        # Se mide solo el procesamiento del callback, no la latencia extremo a extremo.
        with CALLBACK_DURATION.time():
            MESSAGES.labels(topic='/cmd_vel').inc()
            LAST_COMMAND_TS.set(time.time())
            linear, angular = msg.linear.x, msg.angular.z
            reason = classify_command(linear, angular)

            # Velocidad "solicitada": se registra aunque esté fuera de rango (no si no es finita).
            if reason != 'non_finite':
                LINEAR_VELOCITY.set(linear)
                ANGULAR_VELOCITY.set(angular)

            if reason is not None:
                INVALID_COMMANDS.labels(reason=reason).inc()

    def status_callback(self, msg):
        MESSAGES.labels(topic='/robot/status').inc()
        # TODO 4: validar JSON, actualizar batería y contabilizar errores.
        status = self._parse_status(msg.data)
        if status is None:
            MALFORMED_STATUS.inc()
            self.get_logger().warning('Malformed /robot/status message discarded')
            return

        battery, errors = status
        BATTERY.set(battery)

        # Primera muestra = línea base; si el contador baja, el controlador se reinició.
        if self.previous_errors is not None and errors < self.previous_errors:
            self.get_logger().info('Controller restart detected (error counter reset)')
        delta = error_increment(self.previous_errors, errors)
        if delta:
            ROBOT_ERRORS.inc(delta)
        self.previous_errors = errors

    @staticmethod
    def _parse_status(raw):
        """Devuelve (battery, errors) si el estado es válido, o None si está malformado."""
        try:
            data = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            return None
        if not isinstance(data, dict):
            return None
        battery = data.get('battery')
        errors = data.get('errors')
        if isinstance(battery, bool) or not isinstance(battery, (int, float)):
            return None
        if not math.isfinite(battery) or not 0.0 <= battery <= 100.0:
            return None
        if isinstance(errors, bool) or not isinstance(errors, int) or errors < 0:
            return None
        return float(battery), errors


def main(args=None):
    rclpy.init(args=args)
    node = RobotMonitor()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
