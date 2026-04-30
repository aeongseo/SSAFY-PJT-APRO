import math
import networkx as nx
from sqlalchemy import text
from sqlalchemy.orm import Session

# 열 수 설정: 1 = 시연 맵, 7 = 풀 맵
PARKING_COLS: int = 1

# 노드 간 간격 (픽셀 단위, 추후 m 단위로 교체 시 이 값만 변경)
COL_GAP: float = 60.0
ROW_GAP: float = 60.0

# 점유 슬롯 통과 페널티
OCCUPIED_SLOT_PENALTY: float = 1000.0


def _load_nodes(G: nx.Graph, db: Session) -> None: # G : 그래프 객체, db : 데이터베이스 세션
    # apriltag 테이블 전체를 조회해서 결과 목록을 rows에 저장
    rows = db.execute(text("SELECT id, pos_x, pos_y, zone FROM apriltag")).fetchall() # fetchall(): 모든 행을 한 번에 반환
    for row in rows:
        # 각 태그를 그래프에 노드로 추가
        G.add_node(row.id, pos_x=row.pos_x, pos_y=row.pos_y, zone=row.zone) 
