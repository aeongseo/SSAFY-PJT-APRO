# 단일 waypoint 정의
geometry_msgs/Pose pose
uint8 action
string node_id              # VDA5050 매핑 (예: "C5", "tag36h11:42")

# Action enum
uint8 ACTION_MOVE   = 0     # pure pursuit 추종
uint8 ACTION_ROTATE = 1     # 자전 (Phase 2)
uint8 ACTION_STOP   = 2     # 정지