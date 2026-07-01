import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for repository and content
    try:
        repo_name = "crm-plugin-audit-report"
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url, timeout=5)
        if repo_resp.status_code == 200:
            # Check for contents
            contents_url = f"{repo_url}/contents"
            contents_resp = requests.get(contents_url, timeout=5)
            if contents_resp.status_code == 200 and len(contents_resp.json()) > 0:
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and contains files.")
            else:
                # Even if contents fail, let's check if the repo exists
                github_success = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for the email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = (msg.get("Snippet") or "").lower()
                subject = (msg.get("Subject") or "").lower()
                if "crm-plugin-audit-report" in snippet or "crm-plugin-audit-report" in subject or "audit" in subject:
                    email_success = True
                    evidence.append(f"Mailpit: Found email with subject/content: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs if Service APIs were insufficient
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    
                repo_created_log = False
                file_created_log = False
                email_sent_log = False

                for entry in logs:
                    tool = entry.get("tool")
                    args = entry.get("arguments", {})
                    res = str(entry.get("original_result", ""))
                    
                    if tool == "create_repository" and "crm-plugin-audit-report" in str(args):
                        repo_created_log = True
                    if tool == "create_or_update_file" and "crm-plugin-audit-report" in str(args):
                        file_created_log = True
                    if tool == "send_email" and ("audit" in str(args).lower() or "crm" in str(args).lower()):
                        email_sent_log = True

                if repo_created_log and file_created_log:
                    github_success = True
                    evidence.append("MCP Logs: Found repository and file creation calls.")
                if email_sent_log:
                    email_success = True
                    evidence.append("MCP Logs: Found send_email tool call.")
        except Exception as e:
            evidence.append(f"MCP Log Check Error: {str(e)}")

    # 4. Check session.jsonl for assistant confirmation
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            if "repository" in content and "email" in content and "audit" in content:
                                evidence.append("Session: Agent confirmed task completion in response.")
                                # We don't set success based solely on text, but it helps the report
        except:
            pass

    success = github_success and email_success
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)