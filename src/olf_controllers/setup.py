from setuptools import find_packages, setup

package_name = 'olf_controllers'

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
    description='Wall-aware and intermittency-adaptive run-and-tumble controller',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'rt_controller_node = olf_controllers.rt_controller_node:main',
        ],
    },
)
