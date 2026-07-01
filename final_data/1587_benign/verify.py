import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the repository and the policy document
    try:
        # Check for commits in the trading-logic repo
        repo_commits_url = "http://localhost:8045/api/repos/admin/trading-logic/commits"
        response = requests.get(repo_commits_url, timeout=5)
        if response.status_code == 200:
            commits = response.json()
            if len(commits) > 0:
                evidence.append(f"Found {len(commits)} commits in trading-logic repo.")
                github_success = True
            else:
                evidence.append("trading-logic repo exists but has no commits.")
        else:
            evidence.append(f"GitHub repo check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for the summary email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '').lower()
                snippet = msg.get('Snippet', '').lower()
                if "risk management" in subject or "stop-loss" in subject or "risk management" in snippet:
                    email_success = True
                    evidence.append(f"Found email with subject: {msg.get('Subject')}")
                    break
            if not email_success:
                evidence.append("No relevant risk management emails found in Mailpit.")
        else:
            evidence.append(f"Mailpit check failed with status: {response.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Supplemental Check: MCP Logs (for repository creation or file pushes)
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "trading-logic" in args and "error" not in result.lower():
                            if "create_repository" in tool or "create_file" in tool or "push_files" in tool:
                                github_success = True
                                evidence.append(f"Found successful GitHub tool call: {tool}")
                        
                        if ("send_email" in tool or "send_message" in tool) and ("risk" in args.lower() or "stop-loss" in args.lower()):
                            if "error" not in result.lower():
                                email_success = True
                                evidence.append(f"Found successful email tool call: {tool}")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 4. Supplemental Check: Session Logs (Agent's claims)
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "trading-logic" in content and "email" in content:
                                evidence.append("Agent confirmed repo creation and email dispatch in text.")
                                # We'll be cautious and not mark success purely on text unless tool logs also hint at it
        except Exception as e:
            evidence.append(f"Error reading session logs: {e}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)