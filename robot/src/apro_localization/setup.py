from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'apro_localization'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # launch 파일 install 추가
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
        # config 파일도 미리 install 경로 잡아둠
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml') + glob('config/*.rviz') + glob('config/*.lua')),
        # 저장된 맵 (mapping 후 map_saver_cli 결과)
        (os.path.join('share', package_name, 'maps'),
            glob('maps/*.yaml') + glob('maps/*.pgm')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='seonil',
    maintainer_email='seonil@todo.todo',
    description='APRO parking robot localization — AprilTag detection pipeline',
    license='MIT',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'image_publisher = apro_localization.image_publisher:main',
        ],
    },
)
