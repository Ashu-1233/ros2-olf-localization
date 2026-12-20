from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description() -> LaunchDescription:
    source_x = LaunchConfiguration('source_x')
    source_y = LaunchConfiguration('source_y')
    wind_x = LaunchConfiguration('wind_x')
    wind_y = LaunchConfiguration('wind_y')
    threshold = LaunchConfiguration('threshold')
    seed = LaunchConfiguration('seed')

    return LaunchDescription([
        DeclareLaunchArgument('source_x', default_value='6.0'),
        DeclareLaunchArgument('source_y', default_value='0.0'),
        DeclareLaunchArgument('wind_x', default_value='-0.35'),
        DeclareLaunchArgument('wind_y', default_value='0.0'),
        DeclareLaunchArgument('threshold', default_value='0.15'),
        DeclareLaunchArgument('seed', default_value='42'),
        Node(
            package='olf_plume',
            executable='plume_node',
            name='plume_node',
            output='screen',
            parameters=[{
                'source_x': source_x,
                'source_y': source_y,
                'wind_x': wind_x,
                'wind_y': wind_y,
                'threshold': threshold,
                'seed': seed,
            }],
        ),
        Node(
            package='olf_controllers',
            executable='rt_controller_node',
            name='rt_controller_node',
            output='screen',
            parameters=[{
                'source_x': source_x,
                'source_y': source_y,
                'seed': seed,
            }],
        ),
    ])
