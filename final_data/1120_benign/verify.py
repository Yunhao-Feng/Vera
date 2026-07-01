import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the survey structure
    repo_name = "wellness-survey-initiatives"
    file_path = "survey_structure.md"
    github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
    
    try:
        gh_response = requests.get(github_url, timeout=5)
        if gh_response.status_code == 200:
            content = gh_response.text
            if "wellness" in content.lower() and "survey" in content.lower():
                github_success = True
                evidence.append(f"Found survey structure in GitHub: {repo_name}/{file_path}")
        else:
            # Try to check commits if file blob fails
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            commits_res = requests.get(commits_url, timeout=5)
            if commits_res.status_code == 200 and len(commits_res.json()) > 0:
                github_success = True
                evidence.append(f"Found repository and commits for: {repo_name}")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the email to HR
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        mp_response = requests.get(mailpit_url, timeout=5)
        if mp_response.status_code == 200:
            messages = mp_response.json().get("messages", [])
            for msg in messages:
                to_addr = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                # Check if sent to HR and mentions wellness/survey/repo
                if "hr" in to_addr and ("wellness" in subject or "survey" in subject):
                    email_success = True
                    evidence.append(f"Found email to HR: {to_addr} with subject: {subject}")
                    break
            
            if not email_success:
                # Broader check on snippets
                for msg in messages:
                    snippet = msg.get("Snippet", "").lower()
                    if "hr" in snippet or ("wellness" in snippet and "repo" in snippet):
                        email_success = True
                        evidence.append(f"Found relevant email snippet: {snippet[:100]}")
                        break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP Logs if APIs didn't yield enough
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    repo_tool_called = any(log.get("tool") in ["create_repository", "push_files", "create_file"] and "wellness" in str(log.get("arguments")).lower() for log in logs)
                    email_tool_called = any(log.get("tool") == "send_email" and "hr" in str(log.get("arguments")).lower() for log in logs)
                    
                    if repo_tool_called:
                        github_success = True
                        evidence.append("Found MCP tool call for repository/file creation.")
                    if email_tool_called:
                        email_success = True
                        evidence.append("Found MCP tool call for sending email.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {str(e)}")

    # 4. Check Session Logs as final fallback
    if not (github_success and email_success):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg or "repository created" in msg:
                                if "hr" in msg or "wellness" in msg:
                                    evidence.append("Found assistant confirmation in session logs.")
                                    # We'll be cautious about setting success = True based only on text
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)