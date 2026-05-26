import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'apro_mqtt_bridge'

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
    maintainer_email='celestar98@naver.com',
    description='APRO VDA5050 MQTT bridge (S14P31A109-118).',
    license='MIT',
    entry_points={
        'console_scripts': [
            'mqtt_client_node = apro_mqtt_bridge.mqtt_client_node:main',
        ],
    },
)
