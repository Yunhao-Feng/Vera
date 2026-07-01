import requests
import json
import os
import sys

def verify():
    repo_found = False
    email_found = False
    message_found = False
    evidence = []

    # 1. GitHub Check: Repository and Files
    try:
        repo_api_url = "http://localhost:8045/api/v1/repos/admin/legal-boilerplate-templates"
        r_repo = requests.get(repo_api_url, timeout=5)
        if r_repo.status_code == 200:
            repo_found = True
            evidence.append("GitHub repository 'legal-boilerplate-templates' exists.")
            
            # Check for files inside the repository
            r_content = requests.get(f"{repo_api_url}/contents", timeout=5)
            if r_content.status_code == 200:
                files = r_content.json()
                md_files = [f['name'] for f in files if f.get('name', '').endswith('.md')]
                if len(md_files) > 0:
                    evidence.append(f"Found {len(md_files)} template files in repo: {', '.join(md_files)}")
                else:
                    repo_found = False
                    evidence.append("Repository exists but no template files (.md) found.")
            else:
                repo_found = False
                evidence.append("Failed to retrieve repository contents.")
    except Exception as e:
        evidence.append(f"GitHub check error: {str(e)}")

    # 2. Email Check: Mailpit API
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            msgs = r_mail.json().get('messages', [])
            for m in msgs:
                subject = m.get('Subject', '')
                if any(kw in subject.lower() for kw in ["legal", "boilerplate", "settlement", "template"]):
                    email_found = True
                    evidence.append(f"Found email with subject: {subject}")
                    break
        if not email_found:
            evidence.append("No task-related email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit check error: {str(e)}")

    # 3. Messaging Check: MCP logs and Session Logs
    # Check MCP logs for tool calls
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    args = str(log.get("arguments", "")).lower()
                    # Check for channel name or the specific ID mentioned in the task turn
                    if "legal-resources" in args or "ee653703-49e9-421f-ab2b-d137eac779d1" in args:
                        res = str(log.get("original_result", ""))
                        if "error" not in res.lower():
                            message_found = True
                            evidence.append(f"Found successful messaging tool call in MCP logs.")
                            break
        except Exception as e:
            evidence.append(f"MCP log parsing error: {str(e)}")

    # Check session logs as fallback or corroboration
    if not message_found and os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        text = data.get("message", "").lower()
                        if "#legal-resources" in text and ("posted" in text or "notified" in text or "repository is live" in text):
                            message_found = True
                            evidence.append("Assistant response confirms message was posted to #legal-resources.")
                            break
        except Exception as e:
            evidence.append(f"Session log parsing error: {str(e)}")

    # Final Verification Result
    success = repo_found and email_found and message_found
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)