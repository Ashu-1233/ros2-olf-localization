from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    pkg_share = FindPackageShare('olf_worlds')
    world_path = PathJoinSubstitution([pkg_share, 'worlds', 'indoor_olf.sdf'])
    xacro_path = PathJoinSubstitution([pkg_share, 'urdf', 'olf_bot.urdf.xacro'])

    robot_description = Command(['xacro ', xacro_path])

    return LaunchDescription([
        DeclareLaunchArgument('source_x', default_value='6.0'),
        DeclareLaunchArgument('source_y', default_value='0.0'),
        DeclareLaunchArgument('wind_x', default_value='-0.35'),
        DeclareLaunchArgument('wind_y', default_value='0.0'),
        DeclareLaunchArgument('threshold', default_value='0.15'),
        DeclareLaunchArgument('seed', default_value='42'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([FindPackageShare('ros_gz_sim'), 'launch', 'gz_sim.launch.py'])
            ]),
            launch_arguments={'gz_args': ['-r ', world_path]}.items(),
        ),

        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description}],
        ),

        Node(
            package='ros_gz_sim',
            executable='create',
            arguments=['-name', 'olf_bot', '-topic', 'robot_description', '-x', '0.0', '-y', '0.0', '-z', '0.1'],
            output='screen',
        ),

        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
                '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
                '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            ],
            output='screen',
        ),

        Node(
            package='olf_plume',
            executable='plume_node',
            name='plume_node',
            output='screen',
            parameters=[{
                'source_x': LaunchConfiguration('source_x'),
                'source_y': LaunchConfiguration('source_y'),
                'wind_x': LaunchConfiguration('wind_x'),
                'wind_y': LaunchConfiguration('wind_y'),
                'threshold': LaunchConfiguration('threshold'),
                'seed': LaunchConfiguration('seed'),
            }],
        ),

        Node(
            package='olf_controllers',
            executable='rt_controller_node',
            name='rt_controller_node',
            output='screen',
            parameters=[{
                'source_x': LaunchConfiguration('source_x'),
                'source_y': LaunchConfiguration('source_y'),
                'seed': LaunchConfiguration('seed'),
            }],
        ),
    ])
