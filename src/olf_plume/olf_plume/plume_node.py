import math
import random
from dataclasses import dataclass
from typing import List

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from olf_interfaces.msg import GasReading
from olf_interfaces.srv import ResetScenario


@dataclass
class Filament:
    x: float
    y: float
    sigma: float
    age: float
    strength: float


class PlumeNode(Node):
    def __init__(self) -> None:
        super().__init__('plume_node')

        self.declare_parameter('source_x', 8.0)
        self.declare_parameter('source_y', 0.0)
        self.declare_parameter('wind_x', -0.4)
        self.declare_parameter('wind_y', 0.0)
        self.declare_parameter('release_rate_hz', 5.0)
        self.declare_parameter('diffusivity', 0.08)
        self.declare_parameter('max_age_sec', 25.0)
        self.declare_parameter('threshold', 0.15)
        self.declare_parameter('seed', 42)
        self.declare_parameter('publish_rate_hz', 10.0)

        self.rng = random.Random(int(self.get_parameter('seed').value))
        self.filaments: List[Filament] = []
        self.robot_x = 0.0
        self.robot_y = 0.0
        self.hit_count = 0
        self.last_detection_time = self.get_clock().now()
        self.last_release_time = self.get_clock().now()
        self.last_step_time = self.get_clock().now()

        self.pub_gas = self.create_publisher(GasReading, '/gas_reading', 10)
        self.sub_odom = self.create_subscription(Odometry, '/odom', self._odom_cb, 10)
        self.srv_reset = self.create_service(ResetScenario, '/reset_scenario', self._reset_cb)

        period = 1.0 / float(self.get_parameter('publish_rate_hz').value)
        self.timer = self.create_timer(period, self._step)
        self.get_logger().info('olf_plume plume_node started.')

    def _odom_cb(self, msg: Odometry) -> None:
        self.robot_x = msg.pose.pose.position.x
        self.robot_y = msg.pose.pose.position.y

    def _reset_cb(self, request: ResetScenario.Request, response: ResetScenario.Response) -> ResetScenario.Response:
        self.rng = random.Random(int(request.seed))
        self.filaments.clear()
        self.hit_count = 0
        now = self.get_clock().now()
        self.last_detection_time = now
        self.last_release_time = now
        self.last_step_time = now
        response.success = True
        response.message = f'Reset plume for scenario={request.scenario_id}, seed={request.seed}'
        self.get_logger().info(response.message)
        return response

    def _step(self) -> None:
        now = self.get_clock().now()
        dt = max(1e-3, (now - self.last_step_time).nanoseconds * 1e-9)
        self.last_step_time = now

        src_x = float(self.get_parameter('source_x').value)
        src_y = float(self.get_parameter('source_y').value)
        wind_x = float(self.get_parameter('wind_x').value)
        wind_y = float(self.get_parameter('wind_y').value)
        diffusivity = float(self.get_parameter('diffusivity').value)
        max_age = float(self.get_parameter('max_age_sec').value)
        release_period = 1.0 / float(self.get_parameter('release_rate_hz').value)
        threshold = float(self.get_parameter('threshold').value)

        # Spawn new filaments with slight turbulent meander
        if (now - self.last_release_time).nanoseconds * 1e-9 >= release_period:
            self.last_release_time = now
            self.filaments.append(
                Filament(
                    x=src_x + self.rng.gauss(0.0, 0.05),
                    y=src_y + self.rng.gauss(0.0, 0.05),
                    sigma=0.22,
                    age=0.0,
                    strength=1.0,
                )
            )

        # Advect and diffuse existing filaments
        alive: List[Filament] = []
        for f in self.filaments:
            f.age += dt
            if f.age <= max_age:
                f.x += wind_x * dt + self.rng.gauss(0.0, math.sqrt(2.0 * diffusivity * dt))
                f.y += wind_y * dt + self.rng.gauss(0.0, math.sqrt(2.0 * diffusivity * dt))
                f.sigma = math.sqrt(f.sigma ** 2 + 0.04 * dt)
                alive.append(f)
        self.filaments = alive

        # Compute instantaneous concentration at robot position
        conc = 0.0
        for f in self.filaments:
            dx = self.robot_x - f.x
            dy = self.robot_y - f.y
            r2 = dx * dx + dy * dy
            conc += f.strength * math.exp(-r2 / (2.0 * f.sigma * f.sigma))

        detected = conc >= threshold
        if detected:
            self.hit_count += 1
            self.last_detection_time = now
            time_since = 0.0
        else:
            time_since = (now - self.last_detection_time).nanoseconds * 1e-9

        msg = GasReading()
        msg.header.stamp = now.to_msg()
        msg.header.frame_id = 'map'
        msg.concentration = float(conc)
        msg.threshold = float(threshold)
        msg.detected = bool(detected)
        msg.time_since_detection = float(time_since)
        msg.hit_count = int(self.hit_count)
        self.pub_gas.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = PlumeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
