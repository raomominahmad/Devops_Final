pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
    }

    environment {
        DOCKERHUB_USER = 'raomominahmad'
    }

    stages {
        stage('Code Fetch') {
            steps {
                checkout scm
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
    }
}
