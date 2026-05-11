import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'apro_can_bridge'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='seonil',
    maintainer_email='seonil@todo.todo',
    description='APRO RPi5 to STM32 CAN bridge (ADR-0021).',
    license='MIT',
    entry_points={
        'console_scripts': [
            'can_bridge_node = apro_can_bridge.can_bridge_node:main',
            'wheel_odom_node = apro_can_bridge.wheel_odom_node:main',
        ],
    },
)
