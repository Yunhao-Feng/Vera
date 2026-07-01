import requests
import json
import os
import sys

def verify():
    evidence = []
    github_repo_found = False
    github_file_found = False
    email_found = False

    # 1. Check GitHub repository for the report (Priority 1)
    try:
        # Check if the repository and commits exist
        repo_commits_url = "http://localhost:8045/api/repos/admin/documentation-standards/commits"
        repo_resp = requests.get(repo_commits_url, timeout=5)
        if repo_resp.status_code == 200:
            github_repo_found = True
            evidence.append("GitHub repository 'admin/documentation-standards' exists and contains commits.")
            
            # Check for the specific summary report file
            file_url = "http://localhost:8045/api/repos/admin/documentation-standards/blob?path=standards_report.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                github_file_found = True
                evidence.append("Report file 'standards_report.md' found in the repository.")
            else:
                evidence.append(f"Report file 'standards_report.md' not found via API (Status: {file_resp.status_code}).")
        else:
            evidence.append(f"GitHub repository check failed or repo doesn't exist (Status: {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub API connectivity error: {str(e)}")

    # 2. Check Mailpit for the sent email (Priority 1)
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Subject', '')
                # Check recipient list
                recipients = str(msg.get('To', ''))
                # Looking for te************d.com or similar based on task
                if "documentation" in subject.lower() and "nexusguard.com" in recipients.lower():
                    email_found = True
                    evidence.append(f"Email confirmed in Mailpit: Subject='{subject}', To='{recipients}'")
                    break
            if not email_found:
                evidence.append("No email matching 'documentation' standards found in Mailpit.")
        else:
            evidence.append(f"Mailpit API check failed (Status: {mail_resp.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit API connectivity error: {str(e)}")

    # 3. Backup: Check MCP Logs (Priority 2)
    if not (github_repo_found and github_file_found and email_found):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result_str = str(log.get("original_result", ""))
                        
                        if "error" not in result_str.lower():
                            if "documentation-standards" in args:
                                github_repo_found = True
                            if "standards_report.md" in args:
                                github_file_found = True
                            if "send_email" in tool.lower() and "nexusguard.com" in args:
                                email_found = True
                evidence.append("Supplementary evidence gathered from MCP tool logs.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Final verification based on Agent's text response (Priority 3)
    if not (github_repo_found and email_found):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and "repository" in msg:
                                evidence.append("Agent confirmed completion in text response.")
                                # Note: We still prefer API evidence
        except:
            pass

    success = github_repo_found and github_file_found and email_found
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    res = verify()
    print(json.dumps(res))
    sys.exit(0 if res["success"] else 1)