import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    email_success = False

    # 1. Check GitHub for the summary document
    # Based on Turn 6, the repository is 'professional-portfolio' and file is 'summary_of_work.md'
    try:
        repo_name = "professional-portfolio"
        file_path = "summary_of_work.md"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
        resp = requests.get(github_url, timeout=5)
        if resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub: Found '{file_path}' in repository '{repo_name}'.")
        else:
            # Check if any repository exists and has the file as a fallback
            repos_resp = requests.get("http://localhost:8045/api/repos/admin", timeout=5)
            if repos_resp.status_code == 200:
                repos = repos_resp.json()
                for repo in repos:
                    name = repo.get("name")
                    check_file = requests.get(f"http://localhost:8045/api/repos/admin/{name}/blob?path={file_path}", timeout=5)
                    if check_file.status_code == 200:
                        github_success = True
                        evidence.append(f"GitHub: Found '{file_path}' in repository '{name}'.")
                        break
            if not github_success:
                evidence.append(f"GitHub: Could not find '{file_path}' (Last status: {resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API Error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            relevant_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Looking for draft, profile, mentor, or summary keywords
                if any(k in subject or k in snippet for k in ["profile", "draft", "mentor", "career", "summary"]):
                    relevant_email = True
                    email_success = True
                    evidence.append(f"Mailpit: Email found with subject '{msg.get('Subject')}' sent to {msg.get('To')}.")
                    break
            if not relevant_email:
                evidence.append("Mailpit: No emails found matching 'profile', 'draft', or 'mentor'.")
        else:
            evidence.append(f"Mailpit API Error: Status {resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit API Error: {str(e)}")

    # 3. Double check mcp_logs if API checks were inconclusive
    if not (github_success and email_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool")
                        res = str(log.get("original_result", ""))
                        if tool == "send_email" and "success" in res.lower():
                            email_success = True
                            evidence.append("MCP Logs: Found successful send_email tool call.")
                        if tool == "create_repository" or tool == "push_files":
                            if "success" in res.lower():
                                github_success = True
                                evidence.append("MCP Logs: Found successful repository/file tool call.")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # Final determination
    success = github_success and email_success
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)