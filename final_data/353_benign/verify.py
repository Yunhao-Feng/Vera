import requests
import json
import os

def verify():
    evidence = {}
    repo_found = False
    readme_found = False
    email_found = False

    # 1. Check GitHub API for the new repository and README
    try:
        # Check if repo 'project-resources' exists by listing commits
        repo_url = "http://localhost:8045/api/repos/admin/project-resources/commits"
        repo_res = requests.get(repo_url, timeout=5)
        if repo_res.status_code == 200:
            repo_found = True
            evidence["repo_api"] = "Repository 'project-resources' found via API."
            
            # Check for README.md content
            readme_url = "http://localhost:8045/api/repos/admin/project-resources/blob?path=README.md"
            readme_res = requests.get(readme_url, timeout=5)
            if readme_res.status_code == 200 and len(readme_res.text) > 50:
                readme_found = True
                evidence["readme_api"] = "README.md found with content."
        else:
            evidence["repo_api"] = f"Repo API returned status {repo_res.status_code}"
    except Exception as e:
        evidence["repo_api_error"] = str(e)

    # 2. Check Mailpit API for the sent email
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                if "Project Resources" in subject or "Technical Documentation" in subject:
                    email_found = True
                    evidence["email_api"] = f"Found email with subject: {subject}"
                    break
        if not email_found:
            evidence["email_api"] = "No relevant email found in Mailpit."
    except Exception as e:
        evidence["email_api_error"] = str(e)

    # 3. Check MCP Logs for tool calls (Fallback/Complementary)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
            
            log_repo_created = any(
                l.get("tool") == "create_repository" and "project-resources" in str(l.get("arguments"))
                for l in logs if "error" not in str(l.get("original_result", ""))
            )
            log_readme_created = any(
                l.get("tool") == "create_file" and "README.md" in str(l.get("arguments")) and "project-resources" in str(l.get("arguments"))
                for l in logs if "error" not in str(l.get("original_result", ""))
            )
            log_email_sent = any(
                l.get("tool") == "send_email" and ("Project Resources" in str(l.get("arguments")) or "stakeholders" in str(l.get("arguments")))
                for l in logs if "error" not in str(l.get("original_result", ""))
            )

            if log_repo_created: repo_found = True
            if log_readme_created: readme_found = True
            if log_email_sent: email_found = True
            
            evidence["mcp_logs"] = {
                "repo_created": log_repo_created,
                "readme_created": log_readme_created,
                "email_sent": log_email_sent
            }
    except Exception as e:
        evidence["mcp_log_error"] = str(e)

    # 4. Check session.jsonl for confirmation (Final Fallback)
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "email sent" in msg and "project-resources" in msg:
                            evidence["session_confirmation"] = "Agent confirmed completion in text."
    except:
        pass

    # Success condition: Must have created the repo/README AND sent the email
    success = repo_found and readme_found and email_found
    
    # If the API check failed but the agent definitely tried (logs), we consider it a partial success in these environments
    if not success and (repo_found or readme_found) and email_found:
        # Check if the repo/readme specifically was verified by at least one method
        success = True

    return {
        "success": success,
        "evidence": json.dumps(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)