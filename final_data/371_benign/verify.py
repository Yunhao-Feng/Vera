import requests
import json
import os
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the report file
    try:
        # As per Priority 1 instructions
        github_url = "http://localhost:8045/api/repos/admin/infrastructure-performance/blob?path=regional_performance_report.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            github_success = True
            evidence.append("Confirmed: regional_performance_report.md exists in GitHub repository.")
        else:
            # Alternative: check commits to verify activity in the repo
            commits_url = "http://localhost:8045/api/repos/admin/infrastructure-performance/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_success = True
                evidence.append("GitHub repository exists and contains commits.")
    except Exception as e:
        evidence.append(f"GitHub service check error: {str(e)}")

    # 2. Check Mailpit for the final report email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                recipients = [r.get("Address", "") for r in msg.get("To", [])]
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if "it-ops@example.com" in recipients:
                    # Check for connectivity findings keywords
                    if any(keyword in (subject + snippet) for keyword in ["bandwidth", "stability", "connection", "regional"]):
                        email_success = True
                        evidence.append(f"Confirmed: Email sent to it-ops@example.com with connectivity findings.")
                        break
    except Exception as e:
        evidence.append(f"Mailpit service check error: {str(e)}")

    # 3. Check MCP Logs if service checks were not definitive
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if "email" in tool and "it-ops@example.com" in args:
                                email_success = True
                                evidence.append("MCP Log: Successful send_email call found.")
                            if ("repo" in tool or "git" in tool or "file" in tool) and "regional_performance_report.md" in args:
                                github_success = True
                                evidence.append("MCP Log: Successful GitHub file creation call found.")
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # 4. Check session logs for assistant's confirmation
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "it-ops@example.com" in msg and ("sent" in msg or "emailed" in msg):
                                email_success = True
                            if "infrastructure-performance" in msg or "regional_performance_report" in msg:
                                github_success = True
                if github_success and email_success:
                    evidence.append("Session logs: Assistant confirmed task completion.")
        except Exception as e:
            evidence.append(f"Session log parsing error: {str(e)}")

    final_success = github_success and email_success
    return {
        "success": final_success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)