#!/usr/bin/env python3
import subprocess
import sys

# Run the jobhunt pipeline with --send to enable email
result = subprocess.run(
    [sys.executable, "-m", "jobhunt", "run", "--mock", "--scorer", "keyword", "--send"],
    cwd="D:/AI/job-agent",
    capture_output=True,
    text=True,
    timeout=300
)

print("STDOUT:", result.stdout)
print("STDERR:", result.stderr)
print("Return code:", result.returncode)