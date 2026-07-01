import requests
import json
import os

def verify() -> dict:
    evidence = []
    github_success = False
    email_success = False
    
    # 1. Check GitHub for the allocation file
    repo = "admin/demo-repo"
    file_path = "Q3_Allocations.md"
    github_url = f"http://localhost:8045/api/repos/{repo}/blob?path={file_path}"
    
    try:
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "Marketing Automation" in content or "AI Customer Support" in content or "Infrastructure Upgrade" in content:
                github_success = True
                evidence.append(f"GitHub: Found {file_path} in {repo} with relevant content.")
            else:
                evidence.append(f"GitHub: Found {file_path} but content did not match expected projects.")
        else:
            evidence.append(f"GitHub: Could not find {file_path} (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the summary email
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_addresses = [addr.get("Address") for addr in msg.get("To", [])]
                subject = msg.get("Subject", "")
                if "board@company.com" in to_addresses and "Q3" in subject:
                    found_email = True
                    break
            
            if found_email:
                email_success = True
                evidence.append("Mailpit: Summary email to board@company.com found.")
            else:
                evidence.append("Mailpit: No email to board@company.com with Q3 subject found.")
        else:
            evidence.append(f"Mailpit: API error (Status: {response.status_code}).")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check Blnk via MCP logs if necessary, but GitHub and Email are primary proof
    # We can check logs for ledger creation
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                ledger_created = any("create_ledger" in str(log.get("tool")) for log in logs if "error" not in str(log.get("original_result", "")))
                if ledger_created:
                    evidence.append("MCP Logs: Ledger creation tool call found.")
    except Exception:
        pass

    success = github_success and email_success
    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)