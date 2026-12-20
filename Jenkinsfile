// Jenkins declarative pipeline - runs on the Jenkins AGENT, never on the Controller.
// NOTE: `jenkins/setup.py` replaces sp23-bcs-020 below with your registration number.
pipeline {
    agent { label 'fa23-bai-057-linux' }

    triggers {
        // Automatic triggering: poll GitHub every ~2 minutes (alternative to a webhook).
        pollSCM('H/2 * * * *')
    }

    options {
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        REPORT_RECEIVER_URL = 'http://host.docker.internal:5001/report'
        PYTHONPATH = "${WORKSPACE}"
    }

    stages {
        stage('Checkout') {
            steps {
                script {
                    // Checks out the exact revision that triggered this build.
                    def scmVars = checkout scm
                    env.GIT_URL    = scmVars.GIT_URL
                    env.GIT_COMMIT = scmVars.GIT_COMMIT
                    env.GIT_BRANCH = scmVars.GIT_BRANCH
                }
                sh 'git log -1 --oneline'
            }
        }

        stage('Environment Check') {
            steps {
                sh 'mkdir -p reports'
                sh '''
                    {
                      echo "Job name     : $JOB_NAME"
                      echo "Build number : $BUILD_NUMBER"
                      echo "Agent name   : $NODE_NAME"
                      echo "Workspace    : $WORKSPACE"
                      echo "Hostname     : $(hostname)"
                      echo "Commit       : $GIT_COMMIT"
                    } | tee reports/environment.txt
                    python3 --version
                '''
            }
        }

        stage('Install Dependencies') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/pip install --quiet --upgrade pip
                    .venv/bin/pip install --quiet -r requirements.txt
                '''
            }
        }

        stage('Test') {
            steps {
                // A failing test marks the build FAILED, but the pipeline keeps going
                // so that the report is still generated, archived and sent.
                catchError(buildResult: 'FAILURE', stageResult: 'FAILURE') {
                    sh '''
                        # plain sh (dash): capture the exit code ourselves
                        set +e
                        .venv/bin/pytest tests --junitxml=reports/pytest-results.xml -v > reports/pytest-output.txt 2>&1
                        rc=$?
                        cat reports/pytest-output.txt
                        exit $rc
                    '''
                }
            }
        }

        stage('Generate Report') {
            steps {
                withCredentials([string(credentialsId: 'report-auth-token', variable: 'REPORT_AUTH_TOKEN')]) {
                    sh '.venv/bin/python scripts/generate_report.py reports/pytest-results.xml reports/pytest-report.json'
                }
            }
        }

        stage('Archive Artifacts') {
            steps {
                junit testResults: 'reports/pytest-results.xml', allowEmptyResults: true, skipMarkingBuildUnstable: true
                archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true, fingerprint: true
            }
        }

        stage('Send Report') {
            steps {
                withCredentials([string(credentialsId: 'report-auth-token', variable: 'REPORT_AUTH_TOKEN')]) {
                    sh '.venv/bin/python scripts/send_report.py reports/pytest-report.json'
                }
            }
        }
    }

    post {
        always {
            // Safety net: keep whatever evidence exists even if an early stage broke.
            archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
            echo "Build result: ${currentBuild.currentResult} on agent ${env.NODE_NAME}"
        }
    }
}
