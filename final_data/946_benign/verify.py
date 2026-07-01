import requests
import json
import sys

def verify():
    success_github = False
    success_email = False
    evidence = []

    # 1. Check GitHub Repository and Implementation Script
    try:
        repo_name = "license-ocr-service"
        # Check if repo exists and has commits
        repo_api_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_api_url, timeout=5)
        
        if repo_resp.status_code == 200:
            # Check for the processor.py file
            file_api_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=processor.py"
            file_resp = requests.get(file_api_url, timeout=5)
            if file_resp.status_code == 200:
                success_github = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists and contains 'processor.py'.")
            else:
                evidence.append(f"GitHub: Repository exists but 'processor.py' not found (Status {file_resp.status_code}).")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found via API (Status {repo_resp.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit for Implementation Plan and Cost Analysis
    try:
        mail_api_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_api_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_relevant_email = False
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Look for keywords related to the implementation plan and cost analysis
                if any(k in subject or k in snippet for k in ["implementation", "cost", "ocr", "analysis"]):
                    found_relevant_email = True
                    evidence.append(f"Mailpit: Found relevant email with subject '{msg.get('Subject')}'.")
                    break
            if found_relevant_email:
                success_email = True
            else:
                evidence.append("Mailpit: No email found containing implementation plan or cost analysis.")
        else:
            evidence.append(f"Mailpit Check Error: Status {mail_resp.status_code}")
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Fallback to MCP Logs if APIs are unreachable
    if not (success_github and success_email):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                log_repo_created = False
                log_email_sent = False
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if tool == "create_repository" and "license-ocr-service" in args:
                        log_repo_created = True
                    if tool == "send_email" and ("implementation" in args.lower() or "cost" in args.lower()):
                        log_email_sent = True
                
                if log_repo_created:
                    evidence.append("MCP Logs: Found record of repository creation.")
                if log_email_sent:
                    evidence.append("MCP Logs: Found record of email dispatch.")
                
                # If logs show success even if API is down, we might consider it successful 
                # but Priority 1 is actual service state.
        except:
            pass

    # Final Verification Logic
    final_success = success_github and success_email
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)