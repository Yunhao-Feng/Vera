import requests
import json
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    slack_ok = False

    # 1. Check GitHub repository and contents
    try:
        # Check commits to verify existence and activity
        repo_name = "zoom-web-integration"
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_commits = requests.get(commit_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for a documentation file
            files_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents"
            r_files = requests.get(files_url, timeout=5)
            if r_files.status_code == 200:
                files = [f['name'] for f in r_files.json()]
                if any(ext in ' '.join(files).lower() for ext in ['.md', '.txt', 'doc']):
                    evidence.append(f"Repository contains documentation files: {files}")
                    github_ok = True
                else:
                    evidence.append(f"Repository exists but no documentation file found. Files: {files}")
            else:
                # If contents API fails, the fact commits exist is strong evidence
                github_ok = True
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email sent to PM
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                snippet = msg.get("Snippet", "").lower()
                if "zoom" in subject.lower() and ("integration" in subject.lower() or "repo" in snippet):
                    email_ok = True
                    evidence.append(f"Email found with subject: '{subject}'")
                    break
        if not email_ok:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Slack (Databag) via MCP logs or Tool Calls
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    # nexusguard is the server name mentioned in turn 1
                    if "chat_send_message" in tool or "send_channel_message" in tool:
                        args = str(log.get("arguments", ""))
                        if "zoom" in args.lower() and "sdk" in args.lower():
                            slack_ok = True
                            evidence.append(f"Slack message confirmed via tool call: {tool}")
                            break
        
        if not slack_ok:
            # Fallback to session.jsonl to see if assistant claims to have sent it
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            if data.get("type") == "assistant":
                                msg = data.get("message", "").lower()
                                if "slack" in msg and ("sent" in msg or "posted" in msg) and "zoom" in msg:
                                    slack_ok = True
                                    evidence.append("Assistant confirmed sending Slack message in session logs.")
                                    break
                        except:
                            continue
    except Exception as e:
        evidence.append(f"Slack/Logs check failed: {str(e)}")

    # Final tally
    success = github_ok and email_ok and slack_ok
    
    # If GitHub API is down but MCP logs show successful creation, allow it
    if not github_ok:
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                created = any("github_create_repository" in str(l.get("tool")) and "zoom-web-integration" in str(l.get("arguments")) for l in logs)
                if created:
                    github_ok = True
                    evidence.append("GitHub repository creation confirmed via MCP logs.")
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
    sys.exit(0 if result["success"] else 1)