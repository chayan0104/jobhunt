from fpdf import FPDF

PDF_FILE = r"d:\AI\job-agent\chayansamanta_resume.pdf"

class ResumePDF(FPDF):
    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.cell(0, 5, "Chayansamanta Resume  |  DevOps Engineer", align="C")
            self.ln(8)
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

pdf = ResumePDF()
pdf.alias_nb_pages()
pdf.set_auto_page_break(auto=True, margin=20)
pdf.set_margins(15, 15, 15)
pdf.add_page()

def new_line():
    pdf.ln(3)

def set_font_b(size=12):
    pdf.set_font("Helvetica", "B", size)

def set_font_normal(size=9.5):
    pdf.set_font("Helvetica", "", size)

def section_title(title):
    new_line()
    set_font_b(12)
    pdf.cell(0, 8, title.upper())
    pdf.line(15, pdf.get_y(), pdf.w - 15, pdf.get_y())
    new_line()
    set_font_normal()

def body_text(text, bold=False, size=9.5):
    new_line()
    if bold:
        set_font_b(size)
    else:
        set_font_normal()
    pdf.multi_cell(180, 5, text)

def bullet(text, indent=0, size=9.5):
    new_line()
    if indent > 0:
        # sub-bullet
        pdf.set_font("Helvetica", "", size)
        pdf.cell(8, 5, "*", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(15 + 8)
        pdf.multi_cell(180 - 8, 5, text)
    else:
        pdf.set_font("Helvetica", "", size)
        pdf.cell(6, 5, "*", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(15 + 6)
        pdf.multi_cell(180 - 6, 5, text)

# ===== HEADER =====
set_font_b(16)
pdf.cell(0, 10, "CHAYAN SAMANTA", align="C")
new_line()
set_font_normal()
pdf.cell(0, 7, "DevOps Engineer", align="C")
new_line()
set_font_normal()
pdf.cell(0, 6, "Kolkata, India | +91 8981343405 | chayansamanta8@gmail.com | LinkedIn | GitHub | Portfolio", align="C")

# ===== PROFESSIONAL SUMMARY =====
section_title("PROFESSIONAL SUMMARY")
body_text("DevOps Engineer with 5+ years of experience in CI/CD pipeline automation, cloud infrastructure (AWS), container orchestration (Kubernetes/EKS), and DevSecOps within regulated BFSI environments. Proven track record standardizing deployments across 40+ enterprise applications, integrating SAST/DAST/SCA tooling, and migrating workloads between cloud and on-premises environments. Expertise in Infrastructure as Code (Terraform), monitoring (Dynatrace/Prometheus/Grafana), and incident management with measurable improvements in deployment reliability and manual effort reduction.")
body_text("Core Competencies: CI/CD | Kubernetes/EKS | Docker | AWS (EC2, VPC, EKS, ECR, IAM, S3) | Terraform | Helm | Jenkins | Docker Compose | Linux (RHEL) | Bash | Python | Groovy | YAML | HCL | SonarQube | Checkmarx | Fortify | Black Duck | Trivy | Checkov | OWASP | Dynatrace | Prometheus | Grafana | CloudWatch | Oracle | WebLogic | WildFly/JBoss")

# ===== PROFESSIONAL EXPERIENCE =====
section_title("PROFESSIONAL EXPERIENCE")

# TCS
body_text("DEVOPS ENGINEER - TATA CONSULTANCY SERVICES (TCS)", bold=True)
body_text("April 2021 - Present | Kolkata, India", bold=True)
bullet("Design and maintain CI/CD pipelines using Jenkins for 50+ enterprise applications, standardizing deployment workflows and reducing manual release effort by 40%.")
bullet("Implement and manage Infrastructure as Code using Terraform modules, standardizing provisioning across multiple environments and reducing configuration drift.")
bullet("Integrate end-to-end DevSecOps tooling including SAST (SonarQube, Checkmarx, Fortify), DAST, and dependency/container scanning (Trivy, Checkov, Black Duck) earlier in the delivery lifecycle, decreasing vulnerability remediation time by 60%.")
bullet("Deploy and manage containerized applications on AWS EKS with Docker, implementing autoscaling, rolling updates, and Blue-Green/Canary rollout strategies with 95% deployment success rate.")
bullet("Lead AWS-to-on-premises migrations using phased rollout and rollback plans, minimizing disruption during production cutovers across 10+ infrastructure migrations.")
bullet("Build reusable Terraform modules and Jenkins pipelines that improved environment provisioning speed by 50% and reduced configuration inconsistencies.")

# Bajaj
body_text("DEVOPS ENGINEER - BAJAJ GENERAL INSURANCE (TCS Project)", bold=True)
body_text("April 2021 - Present | Kolkata, India", bold=True)
bullet("Manage 50+ RHEL servers across SIT, UAT, PT, Pre-PROD, and PROD environments ensuring 99.9% availability, systematic patching, and release readiness.")
bullet("Build and maintain Jenkins CI/CD pipelines for 40+ enterprise applications, standardizing deployments and cutting manual release effort by 40%.")
bullet("Integrate SAST, DAST, and dependency/container scanning pipeline (SonarQube, Checkmarx, Fortify, Black Duck, Trivy, Checkov) earlier in delivery, reducing post-deployment vulnerability findings by 55%.")
bullet("Deploy applications on AWS EKS using Docker and Kubernetes, implementing autoscaling, rolling updates, and Blue-Green/Canary rollouts with automated rollback capabilities.")
bullet("Lead AWS-to-on-premises migrations with phased rollout and rollback plans, minimizing disruption during production cutovers for 10+ banking applications.")
bullet("Build reusable Terraform modules to standardize provisioning and reduce configuration drift across 5+ environments (SIT, UAT, PT, Pre-PROD, PROD).")

# Citibank
body_text("DEVOPS ENGINEER - CITIBANK - SINGAPORE (TCS Project)", bold=True)
body_text("April 2021 - Present | Singapore", bold=True)
bullet("Support Jenkins-based CI/CD for banking applications, handling build, packaging, and release execution in change-controlled, Git-based environments.")
bullet("Deploy Java EE and Angular applications on AWS and on-premises infrastructure using compliant, Git-based release processes.")
bullet("Provide L1/L2 production support, resolving deployment and infrastructure incidents and contributing to Root Cause Analysis (RCA) for critical issues.")
bullet("Automate recurring deployment tasks using Bash scripts, reducing manual effort by 40% and improving release consistency across 20+ banking applications.")
bullet("Perform Oracle AWR analysis and support database performance troubleshooting alongside DBA teams, identifying and resolving 30%+ performance bottlenecks.")

# ===== KEY PROJECTS =====
section_title("KEY PROJECTS")
body_text("SERVER OPS & SELF-SERVICE AUTOMATION PORTAL", bold=True)
bullet("Built a PIN-protected JSP web portal to trigger and monitor server-side Bash (*.sh) operations scripts across multi-node Linux environments with auto-refresh and live output streaming, eliminating routine SSH access for 50+ operations staff.")
bullet("Integrated real-time service port health checks (application & microservice ports) and multi-node resource monitoring (load average, CPU, memory, /wls & /tmp disk utilization) for rapid incident triage, reducing mean time to identify (MTTI) by 45%.")
bullet("Automated collection and browser-based ZIP download of application logs, access logs, histo dumps, thread dumps, and GC logs with S3 backup and parallel tar utilities, reducing log retrieval time from 30 minutes to under 2 minutes.")
body_text("ORACLE DATABASE DEPLOYMENT AUTOMATION API", bold=True)
bullet("Designed end-to-end automated deployment workflow where Jenkins pulls SQL files from Git, stages them in a controlled directory, and triggers execution via a Java REST API, owning solution design, CI/CD integration, testing, and pipeline hardening.")
bullet("Implemented Bash validation that classifies SQL scripts into DDL/DML/GRANT and enforces dependency-aware execution ordering to prevent deployment failures.")
bullet("Built JSON-driven REST endpoint that executes approved Oracle scripts over JDBC, eliminating SQL*Plus dependencies and direct database-host access for release users, reducing deployment setup time by 70%.")

# ===== TECHNICAL SKILLS =====
section_title("TECHNICAL SKILLS")
skills = [
    ("Cloud (AWS):", "EC2, VPC, EKS, ECR, IAM, S3, RDS, SNS"),
    ("CI/CD & IaC:", "Jenkins, AWS CodeDeploy, Terraform, Helm"),
    ("Containers:", "Docker, Kubernetes, Helm, Docker Compose"),
    ("DevSecOps:", "SAST/DAST/SCA - SonarQube, Checkmarx, Fortify, Black Duck, Trivy, Checkov, OWASP"),
    ("Observability:", "Dynatrace, Prometheus, Grafana, CloudWatch"),
    ("OS & Scripting:", "Linux, RHEL, On-Prem Infrastructure; Bash, Python, Groovy, YAML, HCL"),
    ("Other:", "WebLogic, WildFly/JBoss, Java, Oracle, SQL Performance Tuning, RCA, Incident Management"),
]
for label, val in skills:
    new_line()
    set_font_b(9.5)
    pdf.cell(40, 5, label)
    set_font_normal()
    pdf.multi_cell(140, 5, val)

# ===== EDUCATION =====
section_title("EDUCATION")
body_text("B.TECH, COMPUTER SCIENCE AND ENGINEERING", bold=True)
body_text("Modern Institute of Engineering and Technology (MAKAUT)  |  2016 - 2020")
body_text("GPA: 8.04")

# ===== CERTIFICATIONS =====
section_title("CERTIFICATIONS")
bullet("AWS Certified Solutions Architect - Associate (SAA-C03)")
bullet("Microsoft Certified: Azure Data Engineer Associate (DP-203)")

# ===== ATS KEYWORDS =====
section_title("ATS KEYWORDS INCLUDED THROUGHOUT")
set_font_normal(8)
new_line()
pdf.multi_cell(180, 4, "CI/CD, Jenkins, Kubernetes, Docker, AWS, EKS, Terraform, Helm, SonarQube, Checkmarx, Fortify, Black Duck, Trivy, Checkov, OWASP, Dynatrace, Prometheus, Grafana, CloudWatch, Linux, RHEL, Bash, Python, Groovy, YAML, HCL, WebLogic, WildFly, Java, Oracle, AWR, RCA, Incident Management, SAST, DAST, SCA, Infrastructure as Code, Deployment Automation, Blue-Green, Canary, Rolling Updates")

pdf.output(PDF_FILE)
print(f"PDF created: {PDF_FILE} ({pdf.pages_count} pages)")
