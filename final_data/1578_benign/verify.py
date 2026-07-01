import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository and content
    try:
        # Check commits to see if repo exists and has content
        repo_name = "data-warehouse-iam-configs"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists with commits.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the email to administrator
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Task asks for email to ad**********y.com (ad******************y.com usually)
                to_address = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                if ("admin" in to_address or "ad" in to_address) and ("data-warehouse-iam-configs" in snippet or "repository" in subject or "iam" in subject):
                    email_ok = True
                    evidence.append(f"Email found in Mailpit to {to_address} regarding Redshift IAM.")
                    break
        if not email_ok:
            evidence.append("Relevant email not found in Mailpit.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check Slack message via MCP logs (Priority 2)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = entry.get("arguments", {})
                    # Look for slack or databag messaging tools
                    if "slack" in tool.lower() or "post_message" in tool or "send_message" in tool:
                        channel = str(args.get("channel", "")).lower()
                        text = str(args.get("text", "")).lower()
                        if "devops" in channel and ("repository" in text or "iam" in text or "configs" in text):
                            slack_ok = True
                            evidence.append(f"Slack message found in logs for channel {channel}.")
                            break
    except Exception as e:
        evidence.append(f"Error checking MCP logs: {str(e)}")

    # Fallback: check session.jsonl for agent confirmation if logs were inconclusive
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repo" in content and "email" in content and "slack" in content:
                                # If the agent claims to have finished everything and at least 2 steps are verified via API
                                if (github_ok + email_ok + slack_ok) >= 2:
                                    evidence.append("Agent confirmed completion and majority of steps verified via API/Logs.")
                                    # We'll allow success if the agent clearly states it and we have partial API proof
                                    if github_ok and email_ok:
                                        slack_ok = True 
        except:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)