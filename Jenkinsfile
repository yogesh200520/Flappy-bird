// Declarative CI/CD pipeline: test -> build -> push to Docker Hub -> update GitOps values (Argo CD deploys).
// Jenkins prerequisites (see README "Jenkins"):
//   * Docker installed on the agent and the jenkins user in the "docker" group
//   * Credentials:  dockerhub-creds (Username with password = Docker Hub user + access token)
//                   github-creds    (Username with password = GitHub user + personal access token)
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    parameters {
        booleanParam(name: 'PUSH_IMAGES', defaultValue: true, description: 'Push images to Docker Hub (main branch only)')
        booleanParam(name: 'UPDATE_GITOPS', defaultValue: true, description: 'Commit the new image tag so Argo CD deploys it')
    }

    environment {
        BACKEND_IMAGE  = 'flappy-backend'
        FRONTEND_IMAGE = 'flappy-frontend'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.GIT_SHORT = sh(script: 'git rev-parse --short=7 HEAD', returnStdout: true).trim()
                    env.IMAGE_TAG = "${env.BUILD_NUMBER}-${env.GIT_SHORT}"
                    echo "Image tag: ${env.IMAGE_TAG}"
                }
            }
        }

        stage('Backend unit tests') {
            steps {
                // The "test" stage of the Dockerfile runs pytest; the build fails if a test fails.
                sh 'docker build -f docker/Dockerfile.backend --target test -t ${BACKEND_IMAGE}-test:${IMAGE_TAG} .'
            }
        }

        stage('Build images') {
            parallel {
                stage('Backend') {
                    steps {
                        sh 'docker build -f docker/Dockerfile.backend -t ${BACKEND_IMAGE}:${IMAGE_TAG} .'
                    }
                }
                stage('Frontend') {
                    steps {
                        // Frontend unit tests run inside this build (npm test in the build stage).
                        sh 'docker build -f docker/Dockerfile.frontend -t ${FRONTEND_IMAGE}:${IMAGE_TAG} .'
                    }
                }
            }
        }

        stage('Push to Docker Hub') {
            when {
                allOf {
                    expression { params.PUSH_IMAGES }
                    anyOf { branch 'main'; branch 'master'; expression { env.BRANCH_NAME == null } }
                }
            }
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds',
                                                  usernameVariable: 'DH_USER',
                                                  passwordVariable: 'DH_PASS')]) {
                    sh '''
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        for img in ${BACKEND_IMAGE} ${FRONTEND_IMAGE}; do
                          docker tag  "$img:${IMAGE_TAG}" "$DH_USER/$img:${IMAGE_TAG}"
                          docker tag  "$img:${IMAGE_TAG}" "$DH_USER/$img:latest"
                          docker push "$DH_USER/$img:${IMAGE_TAG}"
                          docker push "$DH_USER/$img:latest"
                        done
                    '''
                }
            }
        }

        stage('Update GitOps values') {
            when {
                allOf {
                    expression { params.PUSH_IMAGES && params.UPDATE_GITOPS }
                    anyOf { branch 'main'; branch 'master'; expression { env.BRANCH_NAME == null } }
                }
            }
            steps {
                withCredentials([
                    usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS'),
                    usernamePassword(credentialsId: 'github-creds', usernameVariable: 'GH_USER', passwordVariable: 'GH_TOKEN')
                ]) {
                    sh '''
                        cat > helm/flappy-bird/values-images.yaml <<EOF
backend:
  image:
    repository: ${DH_USER}/${BACKEND_IMAGE}
    tag: "${IMAGE_TAG}"
frontend:
  image:
    repository: ${DH_USER}/${FRONTEND_IMAGE}
    tag: "${IMAGE_TAG}"
EOF
                        git config user.email "jenkins@localhost"
                        git config user.name  "Jenkins CI"
                        git add helm/flappy-bird/values-images.yaml
                        git commit -m "ci: deploy image tag ${IMAGE_TAG} [skip ci]" || { echo "nothing to commit"; exit 0; }
                        REPO_URL=$(git config --get remote.origin.url | sed -E 's#https://[^/@]*@#https://#')
                        git push "https://${GH_USER}:${GH_TOKEN}@${REPO_URL#https://}" HEAD:main
                    '''
                }
            }
        }
    }

    post {
        always {
            sh 'docker logout || true'
            sh 'docker image prune -f || true'
        }
        success { echo "Pipeline finished. Image tag: ${env.IMAGE_TAG}" }
        failure { echo 'Pipeline failed - check the stage logs above.' }
    }
}
