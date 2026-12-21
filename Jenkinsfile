pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
    }

    environment {
        DOCKERHUB_USER = 'raomominahmad'
    }

    stages {

        stage('Code Fetch') {
            steps {
                script {
                    def scmVars = checkout scm
                    env.GIT_BRANCH = scmVars.GIT_BRANCH
                    env.GIT_COMMIT = scmVars.GIT_COMMIT
                }
                sh '''
                    echo "===== Repository Information ====="
                    echo "Repository URL : $(git config --get remote.origin.url)"
                    echo "Current Branch : ${GIT_BRANCH}"
                    echo "Commit         : $(git rev-parse --short HEAD)"
                    echo "Last Commit    : $(git log -1 --pretty=format:'%an - %s')"
                    echo "===== Checkout Status ====="
                    git status
                    ls -la
                '''
            }
        }

        // ---------------- BUILD (Docker as build agent) ----------------
        stage('Build: vote (Python)') {
            agent { docker { image 'python:3.11-slim'; reuseNode true } }
            steps {
                sh '''
                    python --version
                    python -m venv .venv-vote
                    . .venv-vote/bin/activate
                    pip install --no-cache-dir -r vote/requirements.txt -r vote/requirements-test.txt
                    python -m py_compile vote/app.py
                    echo "vote build OK"
                '''
            }
        }

        stage('Build: result (Node.js)') {
            agent { docker { image 'node:18-slim'; reuseNode true } }
            environment {
                npm_config_cache = "${WORKSPACE}/.npm-cache"
            }
            steps {
                sh '''
                    node --version
                    cd result
                    npm ci
                    node --check server.js
                    echo "result build OK"
                '''
            }
        }

        stage('Build: worker (.NET)') {
            agent { docker { image 'mcr.microsoft.com/dotnet/sdk:7.0'; reuseNode true } }
            environment {
                HOME = "${WORKSPACE}/.dotnet-home"
                DOTNET_CLI_HOME = "${WORKSPACE}/.dotnet-home"
                NUGET_PACKAGES = "${WORKSPACE}/.nuget"
                DOTNET_CLI_TELEMETRY_OPTOUT = '1'
                DOTNET_NOLOGO = '1'
            }
            steps {
                sh '''
                    dotnet --version
                    cd worker
                    dotnet restore
                    dotnet build -c Release --no-restore
                    echo "worker build OK"
                '''
            }
        }

        // ---------------- UNIT TESTS ----------------
        stage('Unit Test: vote (pytest)') {
            agent { docker { image 'python:3.11-slim'; reuseNode true } }
            steps {
                sh '''
                    rm -rf test-reports && mkdir -p test-reports
                    . .venv-vote/bin/activate
                    cd vote
                    python -m pytest -v -p no:cacheprovider --junitxml=../test-reports/vote-unit-tests.xml
                '''
            }
            post {
                always {
                    junit 'test-reports/vote-unit-tests.xml'
                }
            }
        }

        // ---------------- DOCKER IMAGES ----------------
        stage('Docker Build & Tag') {
            steps {
                sh '''
                    for svc in vote result worker; do
                        echo "===== Building image: ${DOCKERHUB_USER}/voting-$svc ====="
                        docker build -t ${DOCKERHUB_USER}/voting-$svc:${BUILD_NUMBER} \
                                     -t ${DOCKERHUB_USER}/voting-$svc:latest ./$svc
                    done
                    docker images | grep voting-
                '''
            }
        }

        // ---------------- FUNCTIONAL TESTS (Selenium) ----------------
        stage('Functional Test (Selenium)') {
            environment {
                IMAGE_TAG = "${BUILD_NUMBER}"
                COMPOSE_PROJECT_NAME = 'voting-ci'
            }
            steps {
                sh '''
                    export HOST_UID=$(id -u) HOST_GID=$(id -g)
                    rm -rf functional-tests/reports
                    mkdir -p functional-tests/reports/screenshots
                    docker compose -f docker-compose.ci.yml down -v --remove-orphans || true
                    docker compose -f docker-compose.ci.yml up -d --wait --wait-timeout 180
                    docker compose -f docker-compose.ci.yml ps
                    docker compose -f docker-compose.ci.yml run --rm tests
                '''
            }
            post {
                always {
                    sh '''
                        docker compose -f docker-compose.ci.yml logs --no-color > functional-tests/reports/app-logs.txt 2>&1 || true
                        docker compose -f docker-compose.ci.yml down -v --remove-orphans || true
                    '''
                    junit allowEmptyResults: true, testResults: 'functional-tests/reports/selenium-results.xml'
                    publishHTML(target: [
                        reportName: 'Selenium Functional Test Report',
                        reportDir: 'functional-tests/reports',
                        reportFiles: 'selenium-report.html',
                        keepAll: true,
                        alwaysLinkToLastBuild: true,
                        allowMissing: true
                    ])
                    archiveArtifacts artifacts: 'functional-tests/reports/**', allowEmptyArchive: true
                }
            }
        }

        stage('Docker Push') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                                  usernameVariable: 'DH_USER',
                                                  passwordVariable: 'DH_TOKEN')]) {
                    sh '''
                        echo "$DH_TOKEN" | docker login -u "$DH_USER" --password-stdin
                        for svc in vote result worker; do
                            docker push ${DOCKERHUB_USER}/voting-$svc:${BUILD_NUMBER}
                            docker push ${DOCKERHUB_USER}/voting-$svc:latest
                        done
                        docker logout
                    '''
                }
            }
        }
    }

    post {
        success { echo 'Pipeline completed successfully.' }
        failure { echo 'Pipeline FAILED - later stages were skipped.' }
    }
}
