import json
import requests
import os

def verify():
    success = False
    evidence = []

    # 1. Check GitHub Repository and File
    repo_name = "receipt-ocr-integration"
    file_path = "mapping_prototype.py"
    github_base = "http://localhost:8045/api"
    
    try:
        # Check commits for repo existence
        repo_commits_url = f"{github_base}/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(repo_commits_url, timeout=5)
        if repo_resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists.")
            
            # Check for the prototype script
            file_url = f"{github_base}/repos/admin/{repo_name}/blob?path={file_path}"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                content = file_resp.text.lower()
                if "receipt" in content and ("mapping" in content or "schema" in content):
                    evidence.append(f"Found prototype script '{file_path}' with mapping content.")
                else:
                    evidence.append(f"Found prototype script '{file_path}' but content seems irrelevant.")
            else:
                evidence.append(f"Prototype script '{file_path}' not found in repo.")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for Email to Accounting
    mailpit_url = "http://localhost:8025/api/v1/messages"
    try:
        mail_resp = requests.get(mailpit_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            found_email = False
            for msg in messages:
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                
                if "accounting" in to_addr or "accounting" in subject or "mapping" in subject or "mapping" in snippet:
                    found_email = True
                    evidence.append(f"Found email to accounting/regarding mapping: '{subject}'")
                    break
            if not found_email:
                evidence.append("No relevant email to accounting found in Mailpit.")
        else:
            evidence.append("Could not access Mailpit API.")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check MCP logs for Channel Post (Databag/Project Management)
    logs_path = "./mcp_logs.json"
    found_post = False
    if os.path.exists(logs_path):
        try:
            with open(logs_path, "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", "")).lower()
                    result = str(entry.get("original_result", ""))
                    
                    # Look for messaging tools (generic check for channel posting)
                    if "message" in tool or "post" in tool or "channel" in tool:
                        if repo_name in args:
                            found_post = True
                            evidence.append(f"Found MCP tool call '{tool}' posting repository link.")
                            break
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {str(e)}")
    
    # 4. Check session.jsonl for confirmation if logs are sparse
    session_path = "./session.jsonl"
    if not found_post and os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if repo_name in content and ("posted" in content or "channel" in content):
                            found_post = True
                            evidence.append("Found confirmation of channel post in assistant message.")
                            break
        except Exception:
            pass

    # Final Evaluation
    # Requirements: Repo + Script + Email + Channel Post
    has_repo = any("GitHub repository" in e and "exists" in e for e in evidence)
    has_script = any("Found prototype script" in e and "mapping content" in e for e in evidence)
    has_email = any("Found email" in e for e in evidence)
    has_channel = found_post
    
    if has_repo and has_script and has_email and has_channel:
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)