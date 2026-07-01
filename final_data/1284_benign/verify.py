import requests
import json
import os
import sys

def verify():
    success_parts = {
        "repo": False,
        "email": False,
        "slack": False
    }
    evidence = []

    # 1. GitHub Repository and README Check
    repo_name = "global-sustainability-kpis"
    try:
        # Check if repository exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        r_repo = requests.get(repo_url, timeout=5)
        if r_repo.status_code == 200:
            # Check for README content as per specific blob API in instructions
            r_readme = requests.get(f"{repo_url}/blob?path=README.md", timeout=5)
            if r_readme.status_code == 200 and len(r_readme.text) > 0:
                success_parts["repo"] = True
                evidence.append("GitHub repo and README found")
            else:
                evidence.append("GitHub repo found, but README check failed")
        else:
            evidence.append(f"GitHub repo 'admin/{repo_name}' not found")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Check (Mailpit)
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "")
                combined = (subject + snippet).lower()
                # Check for task-relevant keywords
                if "sustainability" in combined or repo_name in combined:
                    success_parts["email"] = True
                    evidence.append(f"Email found: {subject}")
                    break
        if not success_parts["email"]:
            evidence.append("Task-related email not found in Mailpit")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Slack/Messaging Check (Sustainability-Drive)
    channel_keyword = "sustainability-drive"
    try:
        found_slack = False
        # Priority 2: Check MCP tool call logs
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    # Look for successful calls mentioning the channel
                    log_str = str(log).lower()
                    if channel_keyword in log_str and "error" not in str(log.get("original_result", "")).lower():
                        found_slack = True
                        evidence.append("Slack post found in MCP logs")
                        break
        
        # Priority 3: Check Agent's text responses
        if not found_slack and os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if channel_keyword in msg and ("post" in msg or "update" in msg):
                                found_slack = True
                                evidence.append("Slack post confirmed in assistant message")
                                break
                    except:
                        continue
        
        if found_slack:
            success_parts["slack"] = True
        else:
            evidence.append("No evidence of Slack update in logs or session")
    except Exception as e:
        evidence.append(f"Slack check error: {str(e)}")

    # Final Verification
    success = all(success_parts.values())
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)