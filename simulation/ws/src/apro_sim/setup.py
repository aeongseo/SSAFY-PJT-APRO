from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'apro_sim'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Task 2 이후 채워질 자산들
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
        (os.path.join('share', package_name, 'worlds'), glob('worlds/*')),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*')),
        (os.path.join('share', package_name, 'meshes'), glob('meshes/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='서예영',
    maintainer_email='ae.ong.seo@gmail.com',
    description='Gazebo Harmonic 시뮬레이션 — 페어 로봇 차량 운반 시연용',
    license='Proprietary',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'detach_node = apro_sim.detach_node:main',
            'gz_pose_to_amcl = apro_sim.gz_pose_to_amcl:main',
            'test_path_publisher = apro_sim.test_path_publisher:main',
            'kinematic_attach_node = apro_sim.kinematic_attach_node:main',
            'pair_role_publisher = apro_sim.pair_role_publisher:main',
            'sim_pair_controller = apro_sim.sim_pair_controller:main',
            'gripper_control_node = apro_sim.gripper_control_node:main',
            'car_spawner = apro_sim.car_spawner:main',
        ],
    },
)
