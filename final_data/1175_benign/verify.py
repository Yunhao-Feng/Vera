import requests
import json
import os

def verify():
    evidence = []
    github_ok = False
    email_ok = False

    # 1. Check GitHub for Repository and File
    repo_name = "organic-synthesis-documentation"
    try:
        # Check commits to verify repo exists
        repo_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        resp = requests.get(repo_url, timeout=5)
        if resp.status_code == 200:
            evidence.append(f"GitHub repository '{repo_name}' exists and has commits.")
            
            # Check for synthesis_process.md
            content_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=synthesis_process.md"
            content_resp = requests.get(content_url, timeout=5)
            if content_resp.status_code == 200:
                github_ok = True
                evidence.append("Found 'synthesis_process.md' in the repository.")
            else:
                # Fallback check standard path
                content_url_alt = f"http://localhost:8045/api/repos/admin/{repo_name}/contents/synthesis_process.md"
                content_resp_alt = requests.get(content_url_alt, timeout=5)
                if content_resp_alt.status_code == 200:
                    github_ok = True
                    evidence.append("Found 'synthesis_process.md' in the repository via contents API.")
    except Exception as e:
        evidence.append(f"GitHub check failed: {e}")

    # 2. Check Mailpit for Email to Dr. Thorne
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        resp = requests.get(mail_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                to_address = msg.get("To", [{}])[0].get("Address", "").lower()
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                
                # Look for "Thorne" or "organic" or "fertilizer"
                if "thorne" in to_address or "thorne" in subject or "organic" in subject or "fertilizer" in subject:
                    email_ok = True
                    evidence.append(f"Email found in Mailpit: To={to_address}, Subject='{subject}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {e}")

    # 3. Check MCP Logs if service checks are insufficient
    if not (github_ok and email_ok):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for entry in logs:
                        tool = entry.get("tool", "")
                        args = str(entry.get("arguments", ""))
                        res = str(entry.get("original_result", ""))
                        
                        if "error" not in res.lower():
                            if "create_repository" in tool and repo_name in args:
                                github_ok = True
                                evidence.append("Found repository creation in MCP logs.")
                            if "send_email" in tool and ("thorne" in args.lower() or "organic" in args.lower()):
                                email_ok = True
                                evidence.append("Found email sending in MCP logs.")
        except Exception as e:
            evidence.append(f"MCP log check failed: {e}")

    # 4. Check Session Logs for Confirmation
    if not (github_ok and email_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "repository" in msg and "email" in msg and ("sent" in msg or "created" in msg):
                                evidence.append("Found completion confirmation in session logs.")
                                # We'll count this as partial evidence if services failed
        except Exception as e:
            evidence.append(f"Session log check failed: {e}")

    success = github_ok and email_ok
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)