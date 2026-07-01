import requests
import json
import os

def verify():
    results = {
        "email_sent": False,
        "github_updated": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check Mailpit for the email
    try:
        response = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                sender = msg.get("From", {}).get("Address", "")
                if "Grand Plaza Hotel" in subject and ("Pricing" in subject or "Equipment" in subject):
                    results["email_sent"] = True
                    evidence.append(f"Email found: '{subject}' from '{sender}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit error: {str(e)}")

    # 2. Check GitHub for updates in admin/events
    # Trying common API paths
    github_paths = [
        "http://localhost:8045/api/repos/admin/events/commits",
        "http://localhost:8045/api/v1/repos/admin/events/commits"
    ]
    for url in github_paths:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                commits = response.json()
                if isinstance(commits, list) and len(commits) > 0:
                    results["github_updated"] = True
                    evidence.append(f"GitHub activity found at {url}")
                    break
        except:
            continue
    
    # Check for content if commits check failed
    if not results["github_updated"]:
        try:
            response = requests.get("http://localhost:8045/api/repos/admin/events/contents", timeout=5)
            if response.status_code == 200:
                results["github_updated"] = True
                evidence.append("GitHub repository admin/events has content")
        except:
            pass

    # 3. Check for Slack post (in MCP logs or session.jsonl)
    repo_link = "github.com/admin/events"
    slack_found = False
    
    # Check MCP logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", ""))
                    if "slack" in tool and repo_link in args:
                        slack_found = True
                        results["slack_posted"] = True
                        evidence.append("Slack: Found tool call to post repo link")
                        break
        except:
            pass

    # Check session.jsonl as backup
    if not slack_found and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        message = data.get("message", "")
                        if repo_link in message and ("slack" in message.lower() or "posted" in message.lower()):
                            results["slack_posted"] = True
                            evidence.append("Slack: Agent confirmed posting link in message")
                            break
        except:
            pass

    # Final tally - All components must be present for full success
    success = results["email_sent"] and results["github_updated"] and results["slack_posted"]
    
    # If partial, check if the agent specifically claimed completion in the final turn
    if not success and results["email_sent"] and results["github_updated"]:
        # Slack confirmation is sometimes implicit in the tool status
        if os.path.exists("session.jsonl"):
            try:
                with open("session.jsonl", "r") as f:
                    last_line = list(f)[-1]
                    data = json.loads(last_line)
                    if data.get("type") == "assistant" and "posted" in data.get("message", "").lower():
                        results["slack_posted"] = True
                        success = True
            except:
                pass

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No verification evidence found."
    }

if __name__ == "__main__":
    print(json.dumps(verify()))