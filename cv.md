# CHAYAN SAMANTA
DevOps Engineer
Kolkata, India | +91 8981343405 | chayansamanta8@gmail.com | LinkedIn | GitHub | Portfolio

## PROFESSIONAL SUMMARY
DevOps Engineer with 5+ years of BFSI engineering experience at Tata Consultancy Services, delivering CI/CD, cloud (AWS) and on-premises infrastructure, DevSecOps, and production support for banking and insurance platforms. Built Jenkins pipelines for 40+ enterprise applications, deployed services on AWS EKS using Docker, Kubernetes and Helm with blue-green and canary rollouts, and standardized provisioning with Terraform. Strong in incident management, root cause analysis (RCA), release management and observability (Dynatrace, CloudWatch).

## TECHNICAL SKILLS
- Cloud (AWS): EC2, VPC, EKS, ECR, IAM, S3, RDS, SNS, CloudWatch
- CI/CD & Infrastructure as Code: Jenkins, AWS CodeDeploy, JFrog Artifactory, Git, Groovy pipelines, Terraform (HCL)
- Containers & Orchestration: Docker, Kubernetes, Helm, Docker Compose, HPA/VPA autoscaling, Blue-Green and Canary deployments
- DevSecOps: SAST, DAST, SCA, SonarQube, Checkmarx, Fortify, Black Duck, Trivy, Checkov, OWASP
- Monitoring & Observability: Dynatrace, Prometheus, Grafana, CloudWatch
- OS & Scripting: Linux (RHEL), Bash, Python, Groovy, YAML
- App Servers & Databases: WebLogic, WildFly/JBoss, Java, Oracle, SQL performance tuning (AWR)
- Practices: Release Management, Incident Management, RCA, Change Management, L1/L2 Production Support

## PROFESSIONAL EXPERIENCE
**DevOps Engineer | Tata Consultancy Services (TCS), Kolkata, India | Apr 2021 - Present**
Client: Bajaj General Insurance
- Built and maintain Jenkins CI/CD pipelines for 40+ enterprise applications, standardizing deployments and promotion gates across SIT, UAT, PT, Pre-PROD and PROD and reducing manual release effort.
- Administer 50+ RHEL servers across five environments, covering patching, hardening and release readiness for mission-critical insurance workloads.
- Integrated DevSecOps scanning into pipelines (SonarQube, Checkmarx, Fortify for SAST; Black Duck for SCA; Trivy and Checkov for container and IaC), catching vulnerabilities before production.
- Deployed 15+ services on AWS EKS using Docker, Kubernetes and Helm, with HPA/VPA autoscaling, rolling updates, and Blue-Green/Canary rollouts with automated rollback for zero-downtime releases.
- Led application and Oracle database migrations between on-premises data centers and AWS in both directions, moving data through export and import dumps and using phased cutovers with rollback plans to complete production moves with no unplanned downtime.
- Authored 20+ reusable Terraform modules (VPC, EKS, RDS, IAM, S3) to provision five environments, cutting environment setup from days to under an hour and eliminating configuration drift.

Client: Citibank, Singapore
- Supported Jenkins CI/CD for core banking applications (Java EE, Angular): build, packaging and release execution on hybrid AWS and on-premises infrastructure using change-controlled, Git-based releases.
- Provided L1/L2 production support, resolving deployment and infrastructure incidents, contributing to RCA and improving incident runbooks.
- Automated 12 recurring deployment and operational tasks with Bash and Python, cutting manual effort by ~40% (about 15 hours per week).
- Performed Oracle AWR analysis and SQL performance tuning with DBA teams to resolve database bottlenecks affecting application latency.

## PROJECTS
**Server Operations & Self-Service Automation Portal | JSP, Bash, Linux**
- Designed, built and rolled out a PIN-protected web portal that triggers and monitors Bash operations scripts across multi-node Linux environments with live output streaming, eliminating routine SSH access for 50+ engineers.
- Reduced SSH-based operational tickets by 85% and cut log and dump collection from ~20 minutes to under 30 seconds.
- Added real-time service port health checks and multi-node monitoring (load average, CPU, memory, /wls and /tmp disk utilization) for faster incident triage.
- Automated browser-based ZIP download of application, access and GC logs and histo and thread dumps.

**Oracle Database Deployment Automation API | Java (REST), Jenkins, Bash, Oracle, JDBC**
- Designed an end-to-end pipeline where Jenkins pulls SQL from Git and a Java REST API executes approved scripts over JDBC, removing the need for SQL*Plus or direct database-host access.
- Built a Bash validation layer that classifies scripts into DDL/DML/GRANT and enforces dependency-aware execution order, preventing deployment failures.
- Processes 200+ SQL deployments per month with a full audit trail and reduced deployment lead time by over 70%.

## CERTIFICATIONS
- AWS Certified Solutions Architect - Associate (SAA-C03)
- Microsoft Certified: Azure Data Engineer Associate (DP-203)

## EDUCATION
B.Tech, Computer Science and Engineering | Modern Institute of Engineering and Technology (MAKAUT) | 2016-2020 | GPA 8.04
