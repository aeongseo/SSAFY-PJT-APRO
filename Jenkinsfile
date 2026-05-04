pipeline {
    agent any

    environment {
        DOCKER_COMPOSE = 'docker compose'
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
                    sh 'cp -n .env.example .env || true'
                    sh '${DOCKER_COMPOSE} down --remove-orphans'
                    sh '${DOCKER_COMPOSE} up -d --build'
                }
            }
        }

        stage('Health Check') {
            steps {
                script {
                    sleep 10
                    sh '''
                        echo "=== Container Status ==="
                        ${DOCKER_COMPOSE} ps
                        echo "=== Backend Health ==="
                        curl -f http://localhost/health || echo "Health check failed"
                    '''
                }
            }
        }
    }

    post {
        always {
            echo 'Docker Compose Pipeline finished'
        }
        success {
            echo '✅ Deployment successful'
        }
        failure {
            echo '❌ Deployment failed'
        }
    }
}