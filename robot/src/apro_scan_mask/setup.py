import os
from glob import glob

from setuptools import find_packages, setup

package_name = 'apro_scan_mask'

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
    description='리프팅 중 LiDAR 좌·우 시야 마스킹 (ADR-0022 §5).',
    license='MIT',
    entry_points={
        'console_scripts': [
            'scan_mask_node = apro_scan_mask.scan_mask_node:main',
        ],
    },
)
