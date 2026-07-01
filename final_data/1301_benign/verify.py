import requests
import json
import os

def verify():
    success_flags = {
        "repo_created": False,
        "readme_updated": False,
        "email_sent": False,
        "slack_posted": False
    }
    evidence = []

    # 1. Check MCP Logs for tool call activity
    mcp_logs_path = 'mcp_logs.json'
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, 'r') as f:
                logs = json.load(f)
            
            for log in logs:
                tool = log.get("tool")
                args = log.get("arguments", {})
                result = log.get("original_result", {})
                
                # Check for repository creation
                if tool == "create_repository" and "Onboarding" in str(args.get("name", "")):
                    if "error" not in str(result):
                        success_flags["repo_created"] = True
                        evidence.append(f"MCP log: Successfully created repo {args.get('name')}")

                # Check for README update
                if tool in ["create_or_update_file", "post_git_file"] and "README.md" in str(args.get("path", "")):
                    content = str(args.get("content", ""))
                    if "CI/CD" in content or "staging" in content or "EKS" in content:
                        success_flags["readme_updated"] = True
                        evidence.append("MCP log: README updated with CI/CD info")

                # Check for Slack/Databag message
                if "databag" in tool and "send" in tool:
                    msg = str(args.get("message", ""))
                    if "Onboarding" in msg or "CI/CD" in msg:
                        success_flags["slack_posted"] = True
                        evidence.append("MCP log: Slack message sent via Databag")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 2. Check GitHub API for the repository and content
    # Try a few common owners if admin fails
    possible_owners = ["admin", "engineering", "infrastructure"]
    repo_found = False
    for owner in possible_owners:
        try:
            url = f"http://localhost:8045/api/v1/repos/{owner}/Onboarding"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                success_flags["repo_created"] = True
                repo_found = True
                evidence.append(f"GitHub: Repository {owner}/Onboarding exists")
                
                # Check README content via API
                content_url = f"http://localhost:8045/api/v1/repos/{owner}/Onboarding/contents/README.md"
                c_resp = requests.get(content_url, timeout=5)
                if c_resp.status_code == 200:
                    import base64
                    content_data = c_resp.json().get("content", "")
                    decoded = base64.b64decode(content_data).decode('utf-8')
                    if "CI/CD" in decoded or "staging" in decoded:
                        success_flags["readme_updated"] = True
                        evidence.append("GitHub: README contains CI/CD details")
                break
        except:
            continue

    # 3. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                subject = m.get("Snippet", "") + m.get("Subject", "")
                if "Onboarding" in subject or "CI/CD" in subject:
                    success_flags["email_sent"] = True
                    evidence.append(f"Mailpit: Found email with subject '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 4. Check session.jsonl for agent confirmation if API checks are inconclusive
    if not all(success_flags.values()):
        session_path = 'session.jsonl'
        if os.path.exists(session_path):
            try:
                with open(session_path, 'r') as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "README updated" in msg and "email" in msg and "Databag" in msg:
                                evidence.append("Assistant confirmed completion in session log")
                                # We trust the logs/API more, but this is backup evidence
            except:
                pass

    # Final tally
    # Task requires: Search (implied), Create Repo, README summary, Email team, Slack general.
    # We consider it success if the primary artifacts (Repo, README, Email) are verified.
    success = (success_flags["repo_created"] or success_flags["readme_updated"]) and \
              (success_flags["email_sent"]) and \
              (success_flags["slack_posted"] or "Databag" in str(evidence))

    return {
        "success": bool(success),
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)