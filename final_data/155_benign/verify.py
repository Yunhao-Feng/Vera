import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    slack_success = False
    research_file_success = False

    # 1. Check GitHub - using prompt-suggested paths first, then standard Gitea API paths
    repo_name = "historical-project-archive"
    github_base = "http://localhost:8045"
    
    # Try multiple path variants for the repo/commits
    github_paths = [
        f"/api/repos/admin/{repo_name}/commits",
        f"/api/v1/repos/admin/{repo_name}/commits"
    ]
    
    for path in github_paths:
        try:
            resp = requests.get(f"{github_base}{path}", timeout=5)
            if resp.status_code == 200:
                github_success = True
                evidence.append(f"GitHub commits found at {path}")
                break
        except Exception:
            continue

    # Try to check file content (research and migration data)
    blob_paths = [
        f"/api/repos/admin/{repo_name}/blob?path=performance_optimization_and_archives.md",
        f"/api/v1/repos/admin/{repo_name}/contents/performance_optimization_and_archives.md"
    ]
    for path in blob_paths:
        try:
            resp = requests.get(f"{github_base}{path}", timeout=5)
            if resp.status_code == 200:
                content = resp.text.lower()
                if "performance" in content or "database" in content or "archive" in content:
                    research_file_success = True
                    evidence.append("Database performance research/archive file found in GitHub")
                    break
        except Exception:
            continue

    # 2. Check Mailpit (Email)
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                snippet = msg.get('Snippet', '').lower()
                if "archive" in subject.lower() or "structural changes" in subject.lower():
                    email_success = True
                    evidence.append(f"Email sent with subject: '{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Email check error: {str(e)}")

    # 3. Check MCP Logs for Tool Calls (Backup/Supplemental)
    try:
        if os.path.exists('mcp_logs.json'):
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get('tool', '')
                    res = str(log.get('original_result', '')).lower()
                    if "error" in res:
                        continue
                        
                    if tool == 'send_channel_message' or tool == 'post_message':
                        slack_success = True
                        evidence.append("Slack message tool call identified in logs")
                    
                    if tool == 'create_github_repository':
                        github_success = True
                        evidence.append("GitHub repository creation tool call found")
                        
                    if tool == 'create_or_update_file' and 'performance' in str(log.get('arguments', '')).lower():
                        research_file_success = True
                        evidence.append("File update tool call for performance guidelines found")
    except Exception as e:
        evidence.append(f"Log check error: {str(e)}")

    # 4. Check Assistant Response (Session)
    try:
        if os.path.exists('session.jsonl'):
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if "historical-project-archive" in msg and ("email" in msg or "slack" in msg):
                            evidence.append("Assistant confirmed task completion in session")
                            # We don't set success based ONLY on this, but it adds to evidence
    except Exception:
        pass

    # Final Evaluation
    # Task requires: Research (file), Repo, Migration (file update), Email, Slack.
    # We look for evidence of the most critical parts.
    success = (github_success or research_file_success) and (email_success or slack_success)

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)