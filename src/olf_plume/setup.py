from setuptools import find_packages, setup

package_name = 'olf_plume'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='manir',
    maintainer_email='manir@todo.todo',
    description='Filament-based intermittent odor plume simulator for ROS 2',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'plume_node = olf_plume.plume_node:main',
        ],
    },
)
