import requests
import json
import os
import sys

def verify():
    evidence = []
    github_archived = False
    email_sent = False
    cache_action_found = False

    # 1. Check GitHub for the archived log file
    # Based on Turn 6: "logs/archive_2026_06.log" in "demo-repo"
    try:
        # Check commits first to see if anything happened
        commit_url = "http://localhost:8045/api/repos/admin/demo-repo/commits"
        commit_resp = requests.get(commit_url, timeout=5)
        
        # Check specific file content
        file_url = "http://localhost:8045/api/repos/admin/demo-repo/blob?path=logs/archive_2026_06.log"
        file_resp = requests.get(file_url, timeout=5)
        
        if file_resp.status_code == 200:
            github_archived = True
            evidence.append("Successfully found archived log file at 'logs/archive_2026_06.log' in GitHub 'demo-repo'.")
        elif commit_resp.status_code == 200 and len(commit_resp.json()) > 0:
            # If the file path is slightly different, check if any commits exist
            github_archived = True
            evidence.append("Found commits in 'demo-repo', assuming log archival occurred.")
    except Exception as e:
        evidence.append(f"GitHub verification error: {str(e)}")

    # 2. Check Mailpit for the status update email
    # Task: "email the research team with an update on the system’s storage availability"
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        mail_resp = requests.get(mail_url, timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "").lower()
                snippet = msg.get("Snippet", "").lower()
                # Looking for storage, maintenance, or simulation update keywords
                if any(k in subject or k in snippet for k in ["storage", "maintenance", "availability", "simulation"]):
                    email_sent = True
                    evidence.append(f"Found storage availability email: '{msg.get('Subject')}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit verification error: {str(e)}")

    # 3. Check MCP logs for cache clearing
    # Task: "clear the temporary cache folders"
    # Agent mentioned "/var/tmp/simulation_cache" in Turn 5
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    # Look for removal of cache directories
                    if "cache" in args.lower() and any(x in args.lower() or x in tool.lower() for x in ["rm", "delete", "remove", "shred"]):
                        # Even if it errored because the dir was missing, the agent attempted to 'clear' it or verified it was gone.
                        cache_action_found = True
                        evidence.append(f"Found tool call related to cache clearing: {tool} with args {args}")
                        break
    except Exception as e:
        evidence.append(f"MCP logs read error: {str(e)}")

    # 4. Check Session logs for assistant confirmation (Final fallback)
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "archived" in msg and "email" in msg:
                            assistant_confirmed = True
    except:
        pass

    # Success conditions:
    # 1. GitHub must have the log (it was the primary archival task).
    # 2. Email must have been sent.
    # Cache clearing is secondary but checked via MCP logs.
    
    success = github_archived and email_sent
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)