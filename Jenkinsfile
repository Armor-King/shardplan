pipeline {
  agent any
  stages {
    stage('Test scheduler') {
      steps {
        sh 'python3 -m venv .venv && .venv/bin/pip install . && .venv/bin/python -m unittest'
      }
    }
    stage('Lease recovery') {
      steps { sh '.venv/bin/python -m fleet.demo workload.py recovery --crash' }
      post { always { junit 'recovery/suite.xml' } }
    }
  }
}
