# 백엔드 초기 세팅 가이드

## 사전 요구사항

- Python 3.8 이상
- Docker Desktop 설치 및 실행 중
- Git

## 1. 프로젝트 클론 및 이동
 
```bash
git clone https://lab.ssafy.com/s14-final/S14P31A109.git
cd backend/apro
```
 
---
 
## 2. 가상환경 생성 및 활성화
 
```bash
# 가상환경 생성
python -m venv venv
 
# 활성화 (Windows)
venv\Scripts\activate
 
# 활성화 (Mac/Linux)
source venv/bin/activate
```
 
터미널 앞에 `(venv)` 표시되면 활성화 성공
 
---
 
## 3. 패키지 설치
 
```bash
pip install -r requirements.txt
```
 
---
 
## 4. 환경변수 설정
 
`.env` 파일을 `backend/apro/` 경로에 직접 생성
 
```env
POSTGRES_USER=myuser
POSTGRES_PASSWORD=mypassword
POSTGRES_DB=mydb
DATABASE_URL=postgresql+psycopg2://myuser:mypassword@localhost:5432/mydb
REDIS_URL=redis://localhost:6379/0
```
 
---
 
## 5. Docker 컨테이너 실행
 
Docker Desktop이 실행 중인지 확인 후 아래 명령어를 실행
 
```bash
docker compose up -d
```
 
컨테이너 상태 확인:
 
```bash
docker compose ps
```
 
아래와 같이 두 컨테이너가 `Up` 상태면 정상
 
```
NAME           IMAGE                           STATUS
apro-db-1      timescale/timescaledb-ha:pg16   Up
apro-redis-1   redis:7-alpine                  Up
```
 
---
 
## 6. DB 확장 활성화 (최초 1회만)
 
```bash
docker exec -it apro-db-1 psql -U myuser -d mydb
```
 
psql 접속 후 아래 SQL을 실행
 
```sql
CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS postgis;
```
 
확인 후 종료:
 
```sql
\q
```
 
---
 
## 7. FastAPI 서버 실행
 
```bash
uvicorn main:app --reload
```
 
브라우저에서 아래 주소로 접속 (`http://` 명시 필요)
 
| 주소 | 설명 |
|------|------|
| `http://localhost:8000` | `{"message": "Hello FastAPI"}` 응답 확인 |
| `http://localhost:8000/docs` | Swagger UI API 문서 |
 
---

## 디렉토리 구조
 
```
backend/apro/
├── venv/               # 가상환경 (Git 제외)
├── .env                # 환경변수 (Git 제외)
├── .gitignore
├── docker-compose.yml  # TimescaleDB + Redis
├── requirements.txt
├── database.py         # SQLAlchemy DB 연결 설정
└── main.py             # FastAPI 앱 진입점
```
 
---
 
## 기술 스택
 
| 기술 | 용도 |
|------|------|
| FastAPI | 웹 프레임워크 |
| SQLAlchemy | ORM |
| TimescaleDB | 시계열 데이터 저장 (PostgreSQL 기반) |
| PostGIS | 공간 데이터 처리 |
| Redis | 캐싱 / 메시지 브로커 |
| Docker Compose | 로컬 DB 환경 구성 |