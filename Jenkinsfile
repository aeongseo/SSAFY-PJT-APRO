// apro 자동화 주차 시스템 — EC2 배포 파이프라인.
//
// 흐름: GitLab push (develop) → Jenkins webhook → 본 파이프라인 실행.
//   1) Checkout       : GitLab 에서 develop 클론
//   2) Build & Deploy : docker compose up -d --build (postgres healthcheck 가 통과될 때까지 대기)
//   3) Health Check   : nginx → backend /health 가 200 을 줄 때까지 retry, 실패 시 빌드 fail
pipeline {
    agent any

    environment {
        DOCKER_COMPOSE = 'docker compose'
        // 운영 환경 .env 가 호스트의 보안 경로에 있다면 여기를 가리키게 둘 수 있다 (Phase 1).
        // 현재는 미사용 — Build & Deploy 단계에서 .env.example 폴백을 사용한다.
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

        stage('Build & Deploy') {
            steps {
                script {
                    // .env 는 운영 시크릿 파일을 우선 사용하고, 없으면 .env.example 로 fallback.
                    // Phase 1 (.env.production.example 분리) 적용 후 ENV_FILE_SOURCE 만 갱신.
                    sh '''
                        if [ -r "${ENV_FILE_SOURCE}" ]; then
                            echo "Using secret .env from ${ENV_FILE_SOURCE}"
                            cp "${ENV_FILE_SOURCE}" .env
                        else
                            echo "WARN: ${ENV_FILE_SOURCE} 없음 — .env.example 로 폴백 (운영 시크릿 없음)"
                            cp -n .env.example .env || true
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
                        # nginx 가 /health 를 backend 로 프록시해야 정상.
                        # backend healthcheck 와 별개로 외부에서 nginx 경유 경로까지 검증한다.
                        success=0
                        for i in 1 2 3 4 5; do
                            if curl -fs http://localhost/health; then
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
        failure {
            echo '❌ Deployment failed'
            // 실패 시 컨테이너 상태와 로그를 한 번 더 남겨 디버깅 단서 확보.
            sh '${DOCKER_COMPOSE} ps || true'
        }
    }
}
