#!/usr/bin/env python3
import argparse
import csv
import subprocess
import time
from pathlib import Path

import rclpy
from rclpy.node import Node
import yaml

from olf_interfaces.msg import GasReading, SearchStatus


class BenchmarkRecorder(Node):
    def __init__(self, gas_csv: Path, status_csv: Path) -> None:
        super().__init__('benchmark_recorder')
        self.gas_file = gas_csv.open('w', newline='')
        self.status_file = status_csv.open('w', newline='')

        self.gas_writer = csv.writer(self.gas_file)
        self.gas_writer.writerow([
            't_sec', 'concentration', 'threshold', 'detected',
            'time_since_detection', 'hit_count'
        ])

        self.status_writer = csv.writer(self.status_file)
        self.status_writer.writerow([
            't_sec', 'state', 'distance_to_source', 'wall_residence_fraction',
            'tumble_count', 'trap_events', 'elapsed_sec', 'source_found'
        ])

        self.t0 = self.get_clock().now()
        self.create_subscription(GasReading, '/gas_reading', self._on_gas, 50)
        self.create_subscription(SearchStatus, '/search_status', self._on_status, 50)

    def _rel_sec(self) -> float:
        return (self.get_clock().now() - self.t0).nanoseconds * 1e-9

    def _on_gas(self, msg: GasReading) -> None:
        self.gas_writer.writerow([
            f'{self._rel_sec():.4f}',
            msg.concentration,
            msg.threshold,
            int(msg.detected),
            msg.time_since_detection,
            msg.hit_count,
        ])

    def _on_status(self, msg: SearchStatus) -> None:
        self.status_writer.writerow([
            f'{self._rel_sec():.4f}',
            msg.state,
            msg.distance_to_source,
            msg.wall_residence_fraction,
            msg.tumble_count,
            msg.trap_events,
            msg.elapsed_sec,
            int(msg.source_found),
        ])

    def close(self) -> None:
        self.gas_file.flush()
        self.status_file.flush()
        self.gas_file.close()
        self.status_file.close()

def _kill_gazebo_stack() -> None:
    import subprocess, time
    patterns = [
        "gz sim",
        "gz-sim",
        "ruby.*gz",
        "parameter_bridge",
        "robot_state_publisher",
    ]
    for pat in patterns:
        subprocess.run(["pkill", "-9", "-f", pat], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.0)

def main() -> None:
    parser = argparse.ArgumentParser(description='Run olf_worlds scenarios and export CSVs.')
    parser.add_argument('--duration', type=float, default=15.0, help='Seconds per scenario')
    parser.add_argument('--record-bag', action='store_true', help='Also record rosbag2 per scenario')
    parser.add_argument(
        '--gazebo',
        action='store_true',
        help='Launch olf_gazebo.launch.py instead of headless olf_sim.launch.py',
    )
    parser.add_argument(
        '--csv-dir',
        type=Path,
        default=None,
        help='Override CSV output directory (defaults to benchmarks/csv or benchmarks/csv_gazebo)',
    )
    args = parser.parse_args()

    ws_root = Path.home() / 'olf_ws'
    scenarios_path = ws_root / 'src/olf_worlds/config/scenarios.yaml'
    scenarios = yaml.safe_load(scenarios_path.read_text())

    launch_file = 'olf_gazebo.launch.py' if args.gazebo else 'olf_sim.launch.py'
    default_csv_root = ws_root / ('benchmarks/csv_gazebo' if args.gazebo else 'benchmarks/csv')
    csv_root = args.csv_dir if args.csv_dir is not None else default_csv_root

    rclpy.init()
    try:
        for name, cfg in scenarios.items():
            mode_label = 'gazebo' if args.gazebo else 'headless'
            print(f'[Member 1] Running scenario: {name} [{mode_label}, {args.duration}s]')
            out_dir = csv_root / name
            out_dir.mkdir(parents=True, exist_ok=True)

            launch_cmd = [
                'ros2', 'launch', 'olf_worlds', launch_file,
                f"source_x:={cfg['source_x']}",
                f"source_y:={cfg['source_y']}",
                f"wind_x:={cfg['wind_x']}",
                f"wind_y:={cfg['wind_y']}",
                f"threshold:={cfg['threshold']}",
                f"seed:={cfg['seed']}",
            ]
            launch_proc = subprocess.Popen(launch_cmd)

            bag_proc = None
            if args.record_bag:
                bag_dir = ws_root / 'benchmarks/raw' / f'{name}_{mode_label}_{int(time.time())}'
                bag_proc = subprocess.Popen([
                    "ros2", "bag", "record", "-o", str(bag_dir),
                    "--topics", "/gas_reading", "/search_status", "/odom", "/scan",
                ])

            recorder = BenchmarkRecorder(
                out_dir / 'gas_reading.csv',
                out_dir / 'search_status.csv',
            )

            end_time = time.monotonic() + args.duration
            try:
                while time.monotonic() < end_time:
                    rclpy.spin_once(recorder, timeout_sec=0.1)
            finally:
                recorder.close()
                recorder.destroy_node()

                if bag_proc is not None:
                    bag_proc.terminate()
                    bag_proc.wait(timeout=5)

                launch_proc.terminate()
                try:
                    launch_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    launch_proc.kill()

            time.sleep(1.0)
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
