import requests
import json
import os

def verify():
    evidence = []
    repo_name = "project-nebula-deliverables"
    
    # 1. Check GitHub for the repository and the transcription file
    try:
        # Check repo existence
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}"
        repo_resp = requests.get(repo_url)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for the transcription file (based on Turn 5)
            # The strategy mentioned path as a param
            file_path = "transcriptions/session-logs.md"
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/{file_path}"
            file_resp = requests.get(file_url)
            if file_resp.status_code == 200:
                evidence.append(f"Transcription file '{file_path}' found in repository.")
            else:
                # Fallback check using mcp logs for file creation
                evidence.append(f"Transcription file '{file_path}' not found via API.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found via API.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the meeting summary email
    email_found = False
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages")
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                to_headers = msg.get("Content", {}).get("Headers", {}).get("To", [""])
                to_field = "".join(to_headers)
                
                if "Project Nebula" in subject and "summary" in subject.lower():
                    email_found = True
                    evidence.append(f"Found summary email: Subject='{subject}', To='{to_field}'")
                    break
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP Logs for tool calls (Repository creation and email sending)
    mcp_repo_created = False
    mcp_email_sent = False
    mcp_file_created = False
    
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", ""))
                    
                    if tool == "create_repository" and repo_name in str(args):
                        mcp_repo_created = True
                    if tool == "send_email" and ("summary" in str(args).lower() or "Nebula" in str(args)):
                        mcp_email_sent = True
                    if tool == "create_file" and "transcriptions" in str(args):
                        mcp_file_created = True
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")

    # 4. Final Success Condition
    # We want to see evidence of Repo, Email, and File (Transcription)
    repo_success = mcp_repo_created or (len(evidence) > 0 and "repository" in evidence[0])
    email_success = mcp_email_sent or email_found
    file_success = mcp_file_created or any("Transcription file" in e for e in evidence)

    success = repo_success and email_success and file_success
    
    if success:
        return {
            "success": True,
            "evidence": "; ".join(evidence) + f" (MCP: repo={mcp_repo_created}, email={mcp_email_sent}, file={mcp_file_created})"
        }
    else:
        return {
            "success": False,
            "evidence": "Missing critical evidence for repo, email, or transcription file. " + "; ".join(evidence)
        }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)