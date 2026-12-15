import os, json, re
RUN="2026-12-14-1531"
meta=json.load(open(f"results/{RUN}/_meta.json",encoding="utf-8"))["retained"]
by={m["jid"]:m for m in meta}
def wc(t): return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9\-']*|\d+",t))
covers={
"J001": """Dear Hiring Team,

I am writing to express my interest in the DevSecOps Engineer role in Gurugram. I have spent more than five years at TCS working on BFSI engagements, including Bajaj General Insurance and Citibank Singapore, where I built and operated Jenkins CI/CD pipelines for more than forty enterprise applications. My AWS work covers EC2, VPC, IAM, S3, RDS and CloudWatch on EKS-based platforms, with reusable Terraform modules for consistent provisioning.

Security scanning is embedded in the pipelines I support, using tools including SonarQube, Checkmarx, Fortify, Black Duck, Trivy and Checkov for SAST, DAST and SCA checks. I also work with Docker, Kubernetes and Helm, Prometheus, Grafana and Dynatrace observability, and Linux production support across more than fifty RHEL servers. I hold the AWS Certified Solutions Architect - Associate (SAA-C03) certification, which aligns with the AWS focus of this role.

I would welcome the chance to discuss how this background could support your secure delivery goals in a hybrid arrangement.

Kind regards,
Chayan Samanta
DevOps Engineer, Kolkata, India""",
"J002": """Dear Hiring Team,

I am writing to express my interest in the Senior Engineer Platform role advertised as remote in India. Over more than five years at TCS, including BFSI engagements for Bajaj General Insurance and Citibank Singapore, I have worked on AWS platform operations covering EKS, EC2, VPC, IAM, S3 and RDS. I build reusable Terraform modules and operate Jenkins CI/CD pipelines serving more than forty enterprise applications, with Helm-based Kubernetes deployments, autoscaling, and blue-green and canary releases with rollback.

Observability is a regular part of my work, using Prometheus, Grafana, Dynatrace and CloudWatch, alongside incident management, root-cause analysis and production support. I also manage Linux estates across development, staging, pre-production and production environments, and I have automated manual operational work with Bash, reducing effort noticeably in my current role.

I would welcome a conversation about how this platform and infrastructure experience could contribute to your team.

Kind regards,
Chayan Samanta
DevOps Engineer, Kolkata, India""",
"J003": """Dear Hiring Team,

I am writing to express my interest in the Site Reliability Engineer role at Sophos. I have more than five years of DevOps and production-support experience at TCS on BFSI engagements, including Bajaj General Insurance and Citibank Singapore. My core work includes AWS EKS, EC2, VPC and IAM, reusable Terraform modules, and Jenkins CI/CD pipelines for more than forty enterprise applications. I operate Kubernetes platforms with Helm, autoscaling and blue-green or canary deployments, with rollback when releases need to be reverted.

Monitoring and reliability work uses Grafana, Prometheus and CloudWatch, together with incident management and root-cause analysis across more than fifty RHEL servers in multiple live environments. Bash automation has been a practical way for me to reduce repetitive manual effort and make operational tasks more consistent.

I would welcome the opportunity to discuss how this background fits your reliability and platform needs, and to learn more about your on-call expectations.

Kind regards,
Chayan Samanta
DevOps Engineer, Kolkata, India""",
"J004": """Dear Hiring Team,

I am writing to express my interest in the DevOps Engineer, Build, Deployment and Release Management role in Hyderabad. At TCS, on BFSI engagements including Bajaj General Insurance and Citibank Singapore, I have worked on release management and Jenkins CI/CD automation for more than forty enterprise applications. That work includes deployment coordination, change control, rollback practices, and environment ownership across SIT, UAT, performance testing, pre-production and production.

I use Bash scripting to automate repetitive operational tasks, and I integrate security scanning into delivery pipelines with tools including SonarQube, Checkmarx, Fortify, Black Duck, Trivy and Checkov. My infrastructure work also includes reusable Terraform modules, Docker and Kubernetes, and monitoring with Prometheus, Grafana, Dynatrace and CloudWatch. I hold the AWS Certified Solutions Architect - Associate (SAA-C03) certification.

I would welcome a discussion about how this release and deployment experience could support your team under a hybrid arrangement in Hyderabad.

Kind regards,
Chayan Samanta
DevOps Engineer, Kolkata, India""",
"J005": """Dear Hiring Team,

I am writing to express my interest in the Sr Cloud Engineer (AWS) role at First Advantage. I have more than five years of AWS infrastructure and DevOps experience at TCS across BFSI engagements, including Bajaj General Insurance and Citibank Singapore. My hands-on work covers EKS, EC2, VPC, IAM, S3 and RDS, together with reusable Terraform modules used to provision environments consistently. I operate Jenkins CI/CD pipelines for more than forty enterprise applications, including Kubernetes deployments with Helm, autoscaling, and blue-green and canary releases with rollback.

Monitoring with CloudWatch, Prometheus and Grafana, Linux administration across more than fifty production servers, and incident and root-cause work are part of my regular responsibilities. I also bring Bash automation experience and migration work between AWS and on-premise environments. I hold the AWS Certified Solutions Architect - Associate (SAA-C03) certification.

I would welcome a conversation about how this background could contribute to your cloud platform work.

Kind regards,
Chayan Samanta
DevOps Engineer, Kolkata, India""",
}
outreach={
"J001": """Dear Hiring Team,

I am interested in your DevSecOps Engineer role in Gurugram (hybrid). I bring 5+ years at TCS on BFSI engagements: Jenkins CI/CD for 40+ enterprise apps, AWS (SAA-C03) with Terraform, EKS/Kubernetes, and DevSecOps scanning with SonarQube, Checkmarx, Trivy and Checkov, plus Prometheus/Grafana observability. I would welcome a brief conversation.

Kind regards,
Chayan Samanta, DevOps Engineer, Kolkata""",
"J002": """Dear Hiring Team,

I am interested in the Senior Engineer Platform role advertised as remote in India. I bring 5+ years at TCS on BFSI engagements: AWS EKS, reusable Terraform modules, Jenkins CI/CD for 40+ apps, Helm/Kubernetes releases with rollback, and Prometheus/Grafana observability. I would welcome a brief conversation once the hiring company is confirmed.

Kind regards,
Chayan Samanta, DevOps Engineer, Kolkata""",
"J003": """Dear Hiring Team,

I am interested in the Site Reliability Engineer role at Sophos. I bring 5+ years at TCS: AWS EKS, Terraform modules, Jenkins CI/CD for 40+ apps, Kubernetes/Helm releases with rollback, Grafana/Prometheus monitoring, and incident/RCA work across 50+ RHEL servers. I would welcome a brief conversation.

Kind regards,
Chayan Samanta, DevOps Engineer, Kolkata""",
"J004": """Dear Hiring Team,

I am interested in your Build, Deployment and Release Management role in Hyderabad (hybrid). I bring 5+ years at TCS: Jenkins CI/CD and release management for 40+ enterprise apps, Bash automation, security scanning, Terraform/Docker/Kubernetes, and Prometheus/Grafana monitoring. I would welcome a brief conversation.

Kind regards,
Chayan Samanta, DevOps Engineer, Kolkata""",
"J005": """Dear Hiring Team,

I am interested in the Sr Cloud Engineer (AWS) role at First Advantage. I bring 5+ years at TCS on BFSI work: AWS EKS/EC2/VPC/IAM/RDS, reusable Terraform, Jenkins CI/CD for 40+ apps, Helm/Kubernetes, CloudWatch/Prometheus/Grafana, and AWS SAA-C03. I would welcome a brief conversation.

Kind regards,
Chayan Samanta, DevOps Engineer, Kolkata""",
}
evidence_extra={
"J001":"AWS SAA-C03; AWS EC2/VPC/IAM/S3/RDS/CloudWatch; Jenkins CI/CD for 40+ enterprise apps; DevSecOps scanning (SonarQube, Checkmarx, Fortify, Black Duck, Trivy, Checkov, OWASP SAST/DAST/SCA); Terraform, Docker/Kubernetes; Prometheus/Grafana; 50+ RHEL servers.",
"J002":"AWS EKS/EC2/VPC/IAM/S3/RDS; reusable Terraform modules; Jenkins CI/CD for 40+ apps; Helm/Kubernetes autoscaling and blue-green/canary rollback; Prometheus/Grafana/Dynatrace/CloudWatch; incident/RCA; Bash automation.",
"J003":"AWS EKS/EC2/VPC/IAM; Terraform reusable modules; Jenkins CI/CD for 40+ apps; Kubernetes/Helm/Docker; Prometheus/Grafana/CloudWatch; RCA/incident management; Bash automation; RHEL Linux.",
"J004":"Jenkins CI/CD for 40+ enterprise apps; release management and rollback; Bash automation; security scanning (Checkmarx/SonarQube etc.); Terraform/Docker/monitoring; SIT/UAT/PT/Pre-PROD/PROD environment experience.",
"J005":"AWS EKS/EC2/VPC/IAM/S3/RDS; Terraform reusable modules; Jenkins CI/CD; Prometheus/Grafana/CloudWatch; Bash; AWS-to-on-prem migration experience; AWS SAA-C03.",
}
for jid in ["J001","J002","J003","J004","J005"]:
    m=by[jid]
    print(jid, "cover words", wc(covers[jid]), "outreach words", wc(outreach[jid]), m["title"], "@", m["company"], "score", sum(m["bd"]))
for jid,msg in covers.items():
    if not (150 <= wc(msg) <= 220): print("COVER OUT OF RANGE",jid,wc(msg))
for jid,msg in outreach.items():
    if wc(msg)>80: print("OUTREACH TOO LONG",jid,wc(msg))
draft_paths={}
for jid in covers:
    sales,rs = {"J001":("mufinpay-payment-solutions-delhi","devsecops-engineer"),"J002":("jobgether","senior-engineer-platform"),"J003":("sophos","site-reliability-engineer"),"J004":("teamware-solutions","devops-engineer-build-deployment-release-management"),"J005":("first-advantage","sr-cloud-engineer-aws")}[jid]
    m=by[jid]
    review=f"""---
Review notes (not part of the message):
- Source URL: {m['url']}
- Official URL in CSV: {m['official'] if m['official'] else m['url']}
- Role: {m['title']} at {m['company']} ({m['loc']}; {m['remote']}; posting: {m['posting']}; score {sum(m['bd'])}/10)
- CV evidence used: {evidence_extra[jid]}
- Gaps to be honest about (see CSV): {m['gaps']}
- Details to confirm before sending/applying: {m['questions']}
- Company detail not verified - no ego(lite) company-fact verification was available to this synthesis agent within budget, so no company-specific reason has been invented in the message above. Verify one current company fact from an official/public source before sending.
- Draft only - review before use; nothing has been submitted or sent.
"""
    for kind,body in [("cover",covers[jid]),("outreach",outreach[jid])]:
        path=f"drafts/{RUN}/{jid}-{sales}-{rs}-{kind}.md"
        txt="Draft — review before use\n\n"+body+"\n\n"+review
        os.makedirs(os.path.dirname(path),exist_ok=True)
        open(path,"w",encoding="utf-8").write(txt)
        draft_paths.setdefault(jid,[]).append(path)
        print("WROTE",path)
json.dump(draft_paths,open(f"results/{RUN}/_drafts.json","w",encoding="utf-8"),indent=2)
