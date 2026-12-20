import math
import random
from typing import Optional

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from olf_interfaces.msg import GasReading, SearchStatus


class RunAndTumbleController(Node):
    def __init__(self) -> None:
        super().__init__('rt_controller_node')

        self.declare_parameter('source_x', 8.0)
        self.declare_parameter('source_y', 0.0)
        self.declare_parameter('goal_radius', 0.6)
        self.declare_parameter('base_linear_speed', 0.35)
        self.declare_parameter('wall_clear_dist', 0.65)
        self.declare_parameter('tumble_min_sec', 0.5)
        self.declare_parameter('tumble_max_sec', 1.4)
        self.declare_parameter('intermittency_timeout_sec', 3.0)
        self.declare_parameter('control_rate_hz', 20.0)
        self.declare_parameter('seed', 42)

        self.rng = random.Random(int(self.get_parameter('seed').value))

        self.state = 'RUN'
        self.state_until = self.get_clock().now()
        self.tumble_yaw_rate = 0.0

        self.robot_x = 0.0
        self.robot_y = 0.0
        self.min_front_dist = float('inf')
        self.min_any_dist = float('inf')
        self.detected = False
        self.time_since_detection = 0.0

        self.tumble_count = 0
        self.trap_events = 0
        self.near_wall_ticks = 0
        self.total_ticks = 0
        self.source_found = False
        self.start_time = self.get_clock().now()

        self.pub_cmd = self.create_publisher(Twist, '/cmd_vel', 10)
        self.pub_status = self.create_publisher(SearchStatus, '/search_status', 10)

        self.sub_gas = self.create_subscription(GasReading, '/gas_reading', self._gas_cb, 10)
        self.sub_scan = self.create_subscription(LaserScan, '/scan', self._scan_cb, 10)
        self.sub_odom = self.create_subscription(Odometry, '/odom', self._odom_cb, 10)

        period = 1.0 / float(self.get_parameter('control_rate_hz').value)
        self.timer = self.create_timer(period, self._control_loop)
        self.get_logger().info('olf_controllers rt_controller_node started.')

    def _gas_cb(self, msg: GasReading) -> None:
        self.detected = bool(msg.detected)
        self.time_since_detection = float(msg.time_since_detection)

    def _scan_cb(self, msg: LaserScan) -> None:
        if not msg.ranges:
            return
        valid = [r for r in msg.ranges if math.isfinite(r) and r > 0.0]
        self.min_any_dist = min(valid) if valid else float('inf')

        # Front sector: roughly +/- 35 degrees around index 0
        n = len(msg.ranges)
        window = max(1, int(math.radians(35.0) / max(msg.angle_increment, 1e-3)))
        front_ranges = []
        for i in range(-window, window + 1):
            r = msg.ranges[i % n]
            if math.isfinite(r) and r > 0.0:
                front_ranges.append(r)
        self.min_front_dist = min(front_ranges) if front_ranges else float('inf')

    def _odom_cb(self, msg: Odometry) -> None:
        self.robot_x = msg.pose.pose.position.x
        self.robot_y = msg.pose.pose.position.y

    def _start_tumble(self, now, reason: str, yaw_override: Optional[float] = None) -> None:
        t_min = float(self.get_parameter('tumble_min_sec').value)
        t_max = float(self.get_parameter('tumble_max_sec').value)
        dur = self.rng.uniform(t_min, t_max)
        direction = self.rng.choice([-1.0, 1.0])
        self.tumble_yaw_rate = yaw_override if yaw_override is not None else direction * self.rng.uniform(0.9, 1.8)
        self.state = 'TUMBLE_WALL' if reason == 'wall' else 'TUMBLE_PLUME'
        self.state_until = now + rclpy.duration.Duration(seconds=dur)
        self.tumble_count += 1
        if reason == 'wall':
            self.trap_events += 1

    def _control_loop(self) -> None:
        now = self.get_clock().now()
        src_x = float(self.get_parameter('source_x').value)
        src_y = float(self.get_parameter('source_y').value)
        goal_radius = float(self.get_parameter('goal_radius').value)
        base_speed = float(self.get_parameter('base_linear_speed').value)
        wall_clear = float(self.get_parameter('wall_clear_dist').value)
        timeout_sec = float(self.get_parameter('intermittency_timeout_sec').value)

        dist = math.hypot(src_x - self.robot_x, src_y - self.robot_y)
        if dist <= goal_radius:
            self.source_found = True
            self.state = 'GOAL_REACHED'

        self.total_ticks += 1
        if self.min_any_dist < wall_clear:
            self.near_wall_ticks += 1

        cmd = Twist()

        if self.state == 'GOAL_REACHED':
            cmd.linear.x = 0.0
            cmd.angular.z = 0.0
        elif self.state in ('TUMBLE_WALL', 'TUMBLE_PLUME'):
            if now >= self.state_until:
                self.state = 'RUN'
            else:
                cmd.linear.x = 0.05 if self.state == 'TUMBLE_PLUME' else 0.0
                cmd.angular.z = self.tumble_yaw_rate
        else:
            # Wall-aware guard takes priority over plume runs
            if self.min_front_dist < wall_clear:
                self._start_tumble(now, reason='wall')
                cmd.angular.z = self.tumble_yaw_rate
            elif (not self.detected) and (self.time_since_detection > timeout_sec):
                self._start_tumble(now, reason='plume')
                cmd.linear.x = 0.05
                cmd.angular.z = self.tumble_yaw_rate
            else:
                # Modulate run speed modestly with detection state
                speed_scale = 1.0 if self.detected else 0.75
                cmd.linear.x = base_speed * speed_scale
                cmd.angular.z = 0.0

        self.pub_cmd.publish(cmd)

        wall_frac = (self.near_wall_ticks / self.total_ticks) if self.total_ticks > 0 else 0.0
        elapsed = (now - self.start_time).nanoseconds * 1e-9

        status = SearchStatus()
        status.header.stamp = now.to_msg()
        status.header.frame_id = 'map'
        status.state = self.state
        status.distance_to_source = float(dist)
        status.wall_residence_fraction = float(wall_frac)
        status.tumble_count = int(self.tumble_count)
        status.trap_events = int(self.trap_events)
        status.elapsed_sec = float(elapsed)
        status.source_found = bool(self.source_found)
        self.pub_status.publish(status)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = RunAndTumbleController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
