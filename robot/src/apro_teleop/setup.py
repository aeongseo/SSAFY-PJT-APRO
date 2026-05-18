import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'apro_teleop'

setup(
    name=package_name,
    version='0.1.0',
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
    maintainer_email='seony1ll98@gmail.com',
    description='Xbox 360 joystick teleop for APRO robot (SLAM mapping).',
    license='MIT',
    entry_points={
        'console_scripts': [
            'joy_teleop_node = apro_teleop.joy_teleop_node:main',
            'keyboard_pair_demo_node = apro_teleop.keyboard_pair_demo_node:main',
        ],
    },
)
