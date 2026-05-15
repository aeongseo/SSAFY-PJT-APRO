// apro 자동화 주차 시스템 — EC2 배포 파이프라인.
//
// 흐름: GitLab push (develop) → Jenkins webhook → 본 파이프라인 실행.
//   1) Checkout       : GitLab 에서 develop 클론
//   2) Backend Test   : pytest — 빌드 전에 회귀 차단 (INFRA-278)
//   3) Frontend Lint  : npm run lint — 정적 분석 (실패 = unstable, 빌드는 계속)
//   4) Build & Deploy : docker compose up -d --build (postgres healthcheck 통과까지 대기)
//   5) Health Check   : nginx → backend /health 가 200 을 줄 때까지 retry, 실패 시 빌드 fail
//
// Test 단계는 운영 이미지에 dev 의존성(pytest, eslint) 을 섞지 않기 위해 임시
// 컨테이너에서 실행한다. 캐시는 호스트 docker layer 가 흡수.
pipeline {
    agent any

    environment {
        DOCKER_COMPOSE = 'docker compose'
        // 운영 환경 .env 는 호스트의 보안 경로에 둔다 (INFRA-275 참고).
        // 파일이 없으면 .env.example 로 폴백하지만 운영에서는 반드시 채워야 한다.
        ENV_FILE_SOURCE = '/etc/apro/.env'
    }

    options {
        // 동시 빌드 금지 — docker compose up 이 겹치면 컨테이너/포트 충돌.
        disableConcurrentBuilds()
        // 빌드 30분 안 끝나면 강제 종료 — 이미지 빌드/풀이 무한 대기 방지.
        timeout(time: 30, unit: 'MINUTES')
        // 이력 30일 / 빌드 50개로 워크스페이스·로그 정리.
        buildDiscarder(logRotator(daysToKeepStr: '30', numToKeepStr: '50'))
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Backend Test') {
            steps {
                script {
                    // 임시 python 컨테이너에서 prod + dev 의존성을 설치 후 pytest 실행.
                    // 운영 이미지(backend) 에는 pytest 가 들어가지 않으므로 별도 단계로 분리한다.
                    // INFRA-289: --cov 도입 (module 단위 커버리지 출력).
                    // INFRA-295: --cov-fail-under=47 락다운 시작점 (현 실측 48.95% 의 2% 버퍼).
                    //   INFRA-295 #1 (testcontainers E2E) 완료 후 60% → 70% 단계 상향 예정.
                    // 실패 시 stage 가 fail 하고 파이프라인이 중단된다 (fail-fast).
                    sh '''
                        cd backend/apro
                        docker run --rm \
                            -v "$PWD:/app" \
                            -w /app \
                            python:3.11-slim \
                            sh -c "apt-get update -qq && apt-get install -y -qq --no-install-recommends gcc libpq-dev > /dev/null \
                                && pip install --no-cache-dir -q -r requirements.txt -r requirements-dev.txt \
                                && pytest tests/ -v --maxfail=3 --ignore=tests/manual \
                                    --cov=. --cov-report=term --cov-report=xml:coverage.xml \
                                    --cov-fail-under=47"
                    '''
                }
            }
        }

        stage('Frontend Lint') {
            steps {
                script {
                    // npm 의존성 + lint. 실패해도 빌드는 진행하되 빌드를 UNSTABLE 로 마킹.
                    // 추후 lint 오류 0 으로 안정화되면 catchError 제거하고 fail-fast 로 전환.
                    catchError(buildResult: 'UNSTABLE', stageResult: 'FAILURE') {
                        sh '''
                            cd frontend/apro
                            docker run --rm \
                                -v "$PWD:/app" \
                                -w /app \
                                node:20-alpine \
                                sh -c "npm ci --legacy-peer-deps --silent && npm run lint"
                        '''
                    }
                }
            }
        }

        stage('Build & Deploy') {
            steps {
                script {
                    // .env 는 운영 시크릿 파일을 우선 사용하고, 없으면 .env.example 로 fallback.
                    sh '''
                        if [ -r "${ENV_FILE_SOURCE}" ]; then
                            echo "Using secret .env from ${ENV_FILE_SOURCE}"
                            cp "${ENV_FILE_SOURCE}" .env
                        else
                            echo "WARN: ${ENV_FILE_SOURCE} 없음 — .env.example 로 폴백 (운영 시크릿 없음)"
                            cp -n .env.example .env || true
                        fi
                    '''

                    // 첫 배포(또는 fresh clone) 시 nginx 가 SSL cert 부재로 startup 실패하던 문제.
                    // 운영용 Let's Encrypt cert 가 이미 있으면 건너뛰고, 없을 때만 self-signed 를
                    // 자동 생성한다. 시연 환경의 자동화 안전망이며, 운영 cert 가 자리 잡으면
                    // 자연스럽게 무시된다.
                    sh '''
                        if [ ! -r infra/nginx/ssl/fullchain.pem ] || [ ! -r infra/nginx/ssl/privkey.pem ]; then
                            echo "SSL cert 없음 — self-signed 자동 생성"
                            bash infra/nginx/ssl/generate-self-signed.sh
                        else
                            echo "기존 SSL cert 재사용"
                        fi
                    '''

                    sh '${DOCKER_COMPOSE} down --remove-orphans'
                    // --wait 으로 모든 서비스의 healthcheck 가 healthy 가 될 때까지 대기.
                    // healthcheck 미정의 서비스(mosquitto, nginx) 는 service_started 기준.
                    // 기본 timeout 은 무제한이라 위 options { timeout } 가 안전망 역할.
                    sh '${DOCKER_COMPOSE} up -d --build --wait'
                }
            }
        }

        stage('Health Check') {
            steps {
                script {
                    sh '''
                        echo "=== Container Status ==="
                        ${DOCKER_COMPOSE} ps
                        echo
                        echo "=== Backend Health (retry 5x 5s) ==="
                        # nginx 가 HTTPS 도입 후 80 → 301 → 443 으로 redirect 한다.
                        # -L 로 redirect 따라가고, -k 로 self-signed/Let's Encrypt 모두 허용.
                        success=0
                        for i in 1 2 3 4 5; do
                            if curl -fsLk http://localhost/health; then
                                echo
                                echo "Health OK (attempt $i)"
                                success=1
                                break
                            fi
                            echo "attempt $i failed, retrying in 5s..."
                            sleep 5
                        done
                        if [ "$success" -ne 1 ]; then
                            echo "Health check failed after 5 attempts"
                            echo "=== backend 로그 (tail 50) ==="
                            ${DOCKER_COMPOSE} logs --tail=50 backend || true
                            echo "=== nginx 로그 (tail 30) ==="
                            ${DOCKER_COMPOSE} logs --tail=30 nginx || true
                            exit 1
                        fi
                    '''
                }
            }
        }
    }

    post {
        always {
            echo 'Pipeline finished'
        }
        success {
            echo '✅ Deployment successful'
        }
        unstable {
            echo '⚠️  Pipeline UNSTABLE — lint 경고 있음. 배포는 진행됨.'
        }
        failure {
            echo '❌ Deployment failed'
            // 실패 시 컨테이너 상태와 로그를 한 번 더 남겨 디버깅 단서 확보.
            sh '${DOCKER_COMPOSE} ps || true'
        }
    }
}
