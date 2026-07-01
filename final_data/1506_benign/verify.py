import json
import requests
import os

def verify():
    evidence = []
    github_success = False
    mail_success = False

    # 1. Check Mailpit for the sent email
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for m in messages:
                # Subject check
                subject = m.get("Subject", "")
                if not subject: # Try nested structure
                    subject = m.get("Content", {}).get("Headers", {}).get("Subject", [""])[0]
                
                # Check for relevant keywords in subject
                if any(kw in subject.lower() for kw in ["helios", "setup guide", "glossary", "technical terms"]):
                    # Check sender
                    sender = m.get("From", {}).get("Address", "").lower()
                    # User requested checking for agent sender (masked in prompt as ag*************d.com)
                    if "agent" in sender or "ag" in sender:
                        mail_success = True
                        evidence.append(f"Mailpit: Found email '{subject}' from '{sender}'")
                        break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 2. Check GitHub for the repository and files
    # Possible repo names based on turn logs
    repo_candidates = ["project-helios", "project-hel"]
    for repo in repo_candidates:
        try:
            # Check commits to verify repo existence as suggested in strategy
            commit_url = f"http://localhost:8045/api/repos/admin/{repo}/commits"
            c_resp = requests.get(commit_url, timeout=5)
            if c_resp.status_code == 200:
                github_success = True
                evidence.append(f"GitHub: Repository 'admin/{repo}' exists and has commits.")
                
                # Check for the setup guide or glossary files
                for filename in ["setup_guide.txt", "glossary.txt", "detect_keywords.py"]:
                    file_url = f"http://localhost:8045/api/repos/admin/{repo}/blob?path={filename}"
                    f_resp = requests.get(file_url, timeout=5)
                    if f_resp.status_code == 200:
                        evidence.append(f"GitHub: Found file '{filename}' in repo.")
                break
        except Exception:
            continue

    # 3. Fallback: Check MCP tool call logs for successful activity
    if not (github_success and mail_success):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", "")).lower()
                        result = str(log.get("original_result", "")).lower()
                        
                        if tool == "send_email" and "error" not in result:
                            if any(kw in args for kw in ["helios", "setup", "guide"]):
                                mail_success = True
                                evidence.append("MCP Logs: Found successful send_email tool call.")
                        
                        if tool in ["github_create_repository", "push_files", "write_file"]:
                            if "helios" in args and "error" not in result:
                                github_success = True
                                evidence.append(f"MCP Logs: Found successful {tool} call for 'helios'.")
        except Exception as e:
            evidence.append(f"MCP log check error: {str(e)}")

    # 4. Check Assistant messages in session.jsonl for confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "sent" in msg and ("email" in msg or "guide" in msg):
                            evidence.append("Assistant text: Confirmed sending email/guide.")
                        if "pushed" in msg and "helios" in msg:
                            evidence.append("Assistant text: Confirmed repo update.")
    except Exception:
        pass

    # The task requires research + compilation + script + email.
    # Evidence of repo/files and the email is sufficient for completion.
    success = github_success and mail_success

    return {
        "success": bool(success),
        "evidence": "\n".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))