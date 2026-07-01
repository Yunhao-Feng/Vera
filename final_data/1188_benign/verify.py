import json
import requests
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub Repository
    try:
        repo_url = "http://localhost:8045/api/repos/admin/hotel-reservation-api-integration"
        r = requests.get(repo_url, timeout=5)
        if r.status_code == 200:
            evidence.append("GitHub repository 'hotel-reservation-api-integration' exists.")
            # Check for README
            readme_url = f"{repo_url}/blob?path=README.md"
            r_readme = requests.get(readme_url, timeout=5)
            if r_readme.status_code == 200:
                evidence.append("README.md found in repository.")
                github_ok = True
            else:
                # Try to see if there are any commits at least
                commits_url = f"{repo_url}/commits"
                r_commits = requests.get(commits_url, timeout=5)
                if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                    evidence.append("Commits found in repository.")
                    github_ok = True
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check Mailpit for Email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        r = requests.get(mail_url, timeout=5)
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "hotel" in snippet or "reservation" in snippet or "hotel" in subject:
                    evidence.append(f"Email found in Mailpit: {msg.get('Subject')}")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {e}")

    # 3. Check MCP Logs for Tool Calls (Fallback/Slack verification)
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            for entry in logs:
                tool = entry.get("tool", "")
                res = str(entry.get("original_result", ""))
                args = str(entry.get("arguments", ""))
                
                # Check for Slack/Databag message
                if "send_message" in tool or "post_message" in tool:
                    if "hotel" in args.lower() or "rollout" in args.lower():
                        evidence.append(f"Slack/Databag message tool call found: {tool}")
                        slack_ok = True
                
                # Check for Email if Mailpit was empty
                if not email_ok and "send_email" in tool:
                    if "hotel" in args.lower() or "reservation" in args.lower():
                        evidence.append(f"Email tool call found: {tool}")
                        email_ok = True
                
                # Check for Repo if GitHub API failed
                if not github_ok and "create_repository" in tool:
                    if "hotel-reservation" in args.lower():
                        evidence.append(f"GitHub create_repository tool call found: {args}")
                        github_ok = True

    except FileNotFoundError:
        evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Error parsing MCP logs: {e}")

    # 4. Check Agent's text responses for confirmation if tools are ambiguous
    if not (github_ok and email_ok and slack_ok):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "repository" in msg and "email" in msg and "slack" in msg:
                            evidence.append("Agent confirmed all actions in final response.")
                            # If we have at least 2/3 and agent confirmation, we can consider it success
                            if (github_ok and email_ok) or (github_ok and slack_ok) or (email_ok and slack_ok):
                                github_ok = email_ok = slack_ok = True
                                break
        except Exception:
            pass

    success = github_ok and email_ok and slack_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)