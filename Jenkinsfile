pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
    }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: true,
                     description: 'Run the cleanup stages at the end of the pipeline')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '15',
               description: 'Minutes to wait before cleanup (time to verify the app and monitoring)')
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

        // ---------------- DEPLOY (runs on Machine 2: k8s agent) ----------------
        stage('Deploy to Kubernetes') {
            agent { label 'k8s' }
            steps {
                checkout scm
                sh '''
                    echo "Deploying build ${BUILD_NUMBER} on $(hostname)"
                    rm -rf k8s-rendered && mkdir -p k8s-rendered
                    for f in k8s/*.yaml; do
                        sed "s#\\(${DOCKERHUB_USER}/voting-[a-z]*\\):latest#\\1:${BUILD_NUMBER}#" "$f" > "k8s-rendered/$(basename "$f")"
                    done
                    grep -h "image:" k8s-rendered/*.yaml

                    kubectl apply -f k8s-rendered/00-namespace.yaml
                    kubectl apply -f k8s-rendered/
                    kubectl -n voting-app annotate deployment vote result worker kubernetes.io/change-cause="Jenkins build ${BUILD_NUMBER}" --overwrite 2>/dev/null || true

                    for d in vote result worker db redis; do
                        kubectl -n voting-app rollout status deployment/$d --timeout=240s
                    done
                '''
            }
        }

        stage('Verify Deployment') {
            agent { label 'k8s' }
            steps {
                sh '''
                    kubectl -n voting-app get deploy,pods,svc,pvc,hpa -o wide
                    NODE_IP=$(minikube ip)
                    curl -sf http://$NODE_IP:31000 | grep -q "Cats vs Dogs!" && echo "vote service OK on $NODE_IP:31000"
                    curl -sf http://$NODE_IP:31001 | grep -q "Result" && echo "result service OK on $NODE_IP:31001"
                '''
            }
        }

        // ---------------- MONITORING (runs on Machine 2: k8s agent) ----------------
        stage('Deploy Monitoring (Prometheus & Grafana)') {
            agent { label 'k8s' }
            steps {
                withCredentials([string(credentialsId: 'grafana-admin-password', variable: 'GRAFANA_PW')]) {
                    sh '''
                        helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
                        helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
                            --version 96.9.1 \
                            -n monitoring --create-namespace \
                            -f monitoring/kube-prometheus-stack-values.yaml \
                            --set-string grafana.adminPassword="$GRAFANA_PW" \
                            --wait --timeout 10m
                        kubectl -n monitoring create configmap voting-app-dashboard \
                            --from-file=voting-app-dashboard.json=monitoring/voting-app-dashboard.json \
                            --dry-run=client -o yaml | kubectl apply -f -
                        kubectl -n monitoring label configmap voting-app-dashboard grafana_dashboard=1 --overwrite
                        kubectl -n monitoring get pods
                    '''
                }
            }
        }

        // ---------------- CLEANUP ----------------
        stage('Cleanup Delay') {
            when { expression { params.RUN_CLEANUP } }
            steps {
                echo "Waiting ${params.CLEANUP_DELAY_MINUTES} minutes before cleanup - verify the app and Grafana now."
                script {
                    sleep(time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES')
                }
            }
        }

        stage('Cleanup: Kubernetes & Monitoring') {
            when { expression { params.RUN_CLEANUP } }
            agent { label 'k8s' }
            steps {
                sh '''
                    echo "Removing application: deployments, services, HPA, PVC, secret (namespace voting-app)"
                    kubectl delete namespace voting-app --ignore-not-found --wait=true --timeout=180s
                    echo "Removing PersistentVolume and its data"
                    kubectl delete pv voting-db-pv --ignore-not-found
                    minikube ssh -- sudo rm -rf /data/voting-db || true
                    echo "Removing Prometheus and Grafana"
                    # Delete Prometheus objects while the operator still runs, so it clears their finalizers
                    kubectl -n monitoring delete prometheus,alertmanager --all --ignore-not-found --wait=true --timeout=120s || true
                    helm uninstall monitoring -n monitoring --wait || true
                    # Safety net: clear any finalizer that is still left
                    for r in $(kubectl -n monitoring get prometheus,alertmanager -o name 2>/dev/null); do kubectl -n monitoring patch $r --type=merge -p '{"metadata":{"finalizers":[]}}'; done
                    kubectl delete namespace monitoring --ignore-not-found --wait=true --timeout=180s
                    echo "===== Remaining namespaces and volumes ====="
                    kubectl get ns
                    kubectl get pv
                '''
            }
        }

        stage('Cleanup: Docker (Jenkins host)') {
            when { expression { params.RUN_CLEANUP } }
            steps {
                sh '''
                    echo "Stopping and removing application containers"
                    docker compose -p voting-ci -f docker-compose.ci.yml down -v --remove-orphans 2>/dev/null || true
                    docker ps -aq --filter "label=com.docker.compose.project=voting-ci" | xargs -r docker rm -f
                    echo "Removing locally built application images"
                    docker images --format '{{.Repository}}:{{.Tag}}' | grep "^${DOCKERHUB_USER}/voting-" | xargs -r docker rmi -f
                    docker image prune -f
                    echo "===== Remaining application images ====="
                    docker images | grep "voting-" || echo "none"
                '''
            }
        }
    }

    post {
        success { echo 'Pipeline completed successfully.' }
        failure { echo 'Pipeline FAILED - later stages were skipped.' }
    }
}
