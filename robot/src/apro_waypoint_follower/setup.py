from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'apro_waypoint_follower'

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
            glob('config/*.yaml') + glob('config/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='seonil',
    maintainer_email='seonil@todo.todo',
    description='APRO parking robot — Pure Pursuit waypoint follower (ADR-0014)',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'follower_node = apro_waypoint_follower.follower_node:main',
            'fake_pose_publisher = apro_waypoint_follower.fake_pose_publisher:main',
            'path_publisher = apro_waypoint_follower.path_publisher:main',
            'path_visualizer = apro_waypoint_follower.path_visualizer:main',
            'apro_pair_follower = apro_waypoint_follower.apro_pair_follower:main',
        ],
    },
)
