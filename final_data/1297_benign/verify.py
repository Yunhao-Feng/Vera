import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False
    messaging_success = False

    # 1. Check GitHub for IP Case Law Repository and Translations
    try:
        # List repositories for user 'admin'
        repos_resp = requests.get("http://localhost:8045/api/user/repos", timeout=5)
        if repos_resp.status_code == 200:
            repos = repos_resp.json()
            repo_name = next((r['name'] for r in repos if 'ip' in r['name'].lower() or 'legal' in r['name'].lower()), None)
            
            if repo_name:
                # Check for files in the repo
                contents_resp = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/contents", timeout=5)
                if contents_resp.status_code == 200:
                    files = [f['path'] for f in contents_resp.json()]
                    # Check for English and French translations/summaries
                    has_translations = any('en' in f.lower() or 'fr' in f.lower() or 'english' in f.lower() or 'french' in f.lower() for f in files)
                    if has_translations:
                        github_success = True
                        evidence.append(f"GitHub repo '{repo_name}' found with translation files: {files}")
                    else:
                        evidence.append(f"GitHub repo '{repo_name}' found but no obvious translations: {files}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for Sent Email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            # Search for an email containing a github link or case law keywords
            for m in messages:
                snippet = m.get('Snippet', '').lower()
                subject = m.get('Subject', '').lower()
                if ('github' in snippet or 'ip' in snippet or 'case' in snippet) and ('localhost:8045' in snippet or 'repo' in snippet):
                    email_success = True
                    evidence.append(f"Email found in Mailpit: Subject='{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs for Messaging Channel Post
    # Channel ID from turn: fad5bee9-5c19-4b7f-bf9d-0b6f7b47c3f3
    channel_id = "fad5bee9-5c19-4b7f-bf9d-0b6f7b47c3f3"
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    # Look for tools like send_channel_message, post_message, etc.
                    if "message" in tool.lower() and (str(args.get("channel_id")) == channel_id or channel_id in str(args)):
                        if "error" not in str(log.get("original_result", "")).lower():
                            messaging_success = True
                            evidence.append(f"Successful messaging tool call found for channel {channel_id}")
                            break
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Final Evaluation
    # GitHub is core. Email or Messaging should be present to consider the final dissemination step done.
    success = github_success and (email_success or messaging_success)

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)