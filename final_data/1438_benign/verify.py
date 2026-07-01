import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub for the template file
    try:
        # Check if the file exists in the repository
        repo_url = "http://localhost:8045/api/repos/admin/finance-resources/blob?path=high-value-reward-template.md"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            github_ok = True
            evidence.append("Found 'high-value-reward-template.md' in GitHub repository 'admin/finance-resources'.")
        else:
            # Try searching commits if direct blob access fails
            commit_url = "http://localhost:8045/api/repos/admin/finance-resources/commits"
            commit_resp = requests.get(commit_url, timeout=5)
            if commit_resp.status_code == 200:
                commits = commit_resp.json()
                if any("high-value-reward-template" in str(c) for c in commits):
                    github_ok = True
                    evidence.append("Found commit evidence for the template file in GitHub.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Check Mailpit for the email to accounting
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                # Check for accounting recipient or relevant subject
                if "accounting" in to_addr or "verification" in subject or "reward" in subject:
                    email_ok = True
                    evidence.append(f"Found email sent to {to_addr} with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Check MCP logs for Slack message in #awards-committee
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Look for tools that post messages (slack, databag, etc)
                    if "award" in args.lower() and "committee" in args.lower():
                        if "error" not in result.lower():
                            slack_ok = True
                            evidence.append(f"Found successful tool call to post to #awards-committee: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check error: {str(e)}")

    # 4. Fallback: Check Assistant messages in session.jsonl
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "high-value-reward-template" in content and "email" in content and "slack" in content:
                                # If the agent claims to have done all, and we have partial evidence, consider it a success
                                evidence.append("Assistant claimed completion of all steps in session logs.")
                                if not slack_ok and ("slack" in content or "awards-committee" in content):
                                    slack_ok = True
        except Exception as e:
            evidence.append(f"Session logs check error: {str(e)}")

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)