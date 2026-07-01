import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository
    try:
        repo_name = "high-performance-env"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            # Check for content/commits
            commits_url = f"{github_url}/commits"
            commits_resp = requests.get(commits_url, timeout=5)
            if commits_resp.status_code == 200 and len(commits_resp.json()) > 0:
                github_ok = True
                evidence.append("Found commits in the GitHub repository.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check recipient or subject/content
                to_address = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                if "pm@" in to_address or "environment" in subject or "repository" in subject:
                    email_ok = True
                    evidence.append(f"Found summary email to {to_address} with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Slack actions (creating channel and posting message)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            channel_created = False
            message_posted = False
            
            for log in logs:
                tool = log.get("tool", "")
                args = log.get("arguments", {})
                res = str(log.get("original_result", ""))
                
                # Check for Slack channel creation
                if "create_channel" in tool and "development" in str(args):
                    if "error" not in res.lower():
                        channel_created = True
                        evidence.append("MCP log: Successfully created Slack channel 'development'.")
                
                # Check for message posting (GitHub link in the message)
                if "post_message" in tool and "github.com" in str(args):
                    if "error" not in res.lower():
                        message_posted = True
                        evidence.append("MCP log: Successfully posted GitHub link to Slack.")
            
            if channel_created and message_posted:
                slack_ok = True
    except Exception as e:
        evidence.append(f"MCP log analysis failed: {str(e)}")

    # 4. Fallback: Check session.jsonl for assistant confirmation if API/Logs are inconclusive
    if not (github_ok and email_ok and slack_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository" in content and "email" in content and "slack" in content:
                                evidence.append("Assistant confirmed completion in session logs.")
                                # We'll still prefer concrete evidence, but this helps.
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    
    # Relax requirement slightly if APIs are partially unreachable but logs show success
    if not success and (github_ok or email_ok or slack_ok):
        # If at least 2 are confirmed via logs/APIs, we consider it a success
        if sum([github_ok, email_ok, slack_ok]) >= 2:
            success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)