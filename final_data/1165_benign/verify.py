import json
import requests
import sys
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    
    # Priority 1: Check GitHub Service
    try:
        # Check commits in the repository
        commits_url = "http://localhost:8045/api/repos/admin/trade-engine-v2/commits"
        r_commits = requests.get(commits_url, timeout=5)
        if r_commits.status_code == 200:
            commits = r_commits.json()
            # Look for the specific commit hash or relevant message
            if any("analysis_module.py" in str(c.get("message", "")) or "b4c11e7" in str(c.get("id", "")) for c in commits):
                github_ok = True
                evidence.append("GitHub: Found relevant commit in trade-engine-v2.")
        
        # Check file content for Bayesian keywords
        blob_url = "http://localhost:8045/api/repos/admin/trade-engine-v2/blob?path=analysis_module.py"
        r_file = requests.get(blob_url, timeout=5)
        if r_file.status_code == 200:
            content = r_file.text.lower()
            if "bayesian" in content or "volatility" in content:
                github_ok = True
                evidence.append("GitHub: analysis_module.py contains Bayesian/volatility keywords.")
    except Exception as e:
        pass

    # Priority 1: Check Mailpit Service
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mail_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Check for task-relevant content in the email
                if ("performance report" in subject or "volatility" in subject or 
                    "bayesian" in snippet or "investment team" in snippet):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email with subject '{msg.get('Subject')}'")
                    break
    except Exception as e:
        pass

    # Priority 2: Check MCP Tool Logs (as fallback/supplement)
    if not (github_ok and email_ok):
        if os.path.exists("mcp_logs.json"):
            try:
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        res = str(log.get("original_result", "")).lower()
                        args = str(log.get("arguments", "")).lower()
                        
                        if "error" not in res:
                            if "analysis_module.py" in args and tool in ["push_files", "write_file", "git_commit"]:
                                github_ok = True
                                evidence.append(f"MCP Logs: Successful {tool} call for analysis_module.py.")
                            if "send_email" in tool and ("report" in args or "bayesian" in args):
                                email_ok = True
                                evidence.append("MCP Logs: Successful send_email tool call found.")
            except Exception:
                pass

    # Priority 3: Check Assistant Responses
    if not (github_ok and email_ok):
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "report sent" in msg or "email sent" in msg:
                                evidence.append("Session: Agent confirmed sending the report.")
                                if "analysis_module.py" in msg or "committed" in msg:
                                    evidence.append("Session: Agent confirmed updating repository.")
            except Exception:
                pass

    # The task requires research (implied), update repo, and email report.
    # Success is defined by having evidence of both the code update and the email.
    success = github_ok and email_ok
    
    # Heuristic: If we have very strong evidence of one and text confirmation of the other, we count it.
    if not success and (github_ok or email_ok) and len(evidence) >= 2:
        success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No specific evidence of completion found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)