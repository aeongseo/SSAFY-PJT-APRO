import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'apro_lift_align'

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
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='seonil',
    maintainer_email='seony1ll98@gmail.com',
    description='LiDAR 기반 차량 바퀴 정렬 + 페어 sync (ADR-0022).',
    license='MIT',
    entry_points={
        'console_scripts': [
            'lift_align_node = apro_lift_align.lift_align_node:main',
        ],
    },
)
