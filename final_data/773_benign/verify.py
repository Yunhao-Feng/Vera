import os
import json
import requests

def verify() -> dict:
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub for the file in the repository
    try:
        # Check for the file content in the Work-Trips repository
        github_url = "http://localhost:8045/api/repos/admin/Work-Trips/blob?path=trip_summary.md"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200:
            content = response.text
            if "$725" in content and "Delta" in content:
                github_ok = True
                evidence.append(f"GitHub: Found trip_summary.md with correct content ($725).")
            else:
                evidence.append("GitHub: Found file but content ($725) was missing.")
        else:
            evidence.append(f"GitHub: Could not find file at {github_url} (Status: {response.status_code})")
    except Exception as e:
        evidence.append(f"GitHub check failed: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mailpit_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                # Check for recipient or subject keywords
                to_addr = str(msg.get("To", "")).lower()
                subject = str(msg.get("Subject", "")).lower()
                snippet = str(msg.get("Snippet", "")).lower()
                
                if ("finance" in to_addr or "finance" in subject) and "725" in (subject + snippet):
                    email_ok = True
                    evidence.append(f"Mailpit: Found email sent to finance regarding $725.")
                    break
            if not email_ok:
                evidence.append("Mailpit: No matching email to finance found.")
        else:
            evidence.append("Mailpit: API unreachable.")
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # 3. Check MCP logs for Databag/Microblogging update
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "")
                    args = str(entry.get("arguments", ""))
                    res = str(entry.get("original_result", ""))
                    
                    # Look for successful message posting to 'public-updates'
                    if ("post" in tool or "message" in tool or "channel" in tool) and \
                       "public-updates" in args and "error" not in res.lower():
                        databag_ok = True
                        evidence.append(f"MCP Logs: Found successful tool call to post update in public-updates.")
                        break
            if not databag_ok:
                evidence.append("MCP Logs: No successful databag post found for 'public-updates'.")
        else:
            evidence.append("MCP Logs: mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # Final summary check
    # If API checks failed, fall back to session.jsonl for assistant confirmation
    if not (github_ok and email_ok and databag_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    assistant_confirmations = 0
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("content", "").lower()
                            if "sent" in msg and "725" in msg:
                                assistant_confirmations += 1
                            if "public-updates" in msg:
                                assistant_confirmations += 1
                    if assistant_confirmations >= 2:
                        evidence.append("Session: Assistant confirmed email and post in dialogue.")
                        # We allow success if at least 2 major technical indicators OR 1 technical + strong dialogue evidence
                        if (github_ok or email_ok or databag_ok):
                            # if we have at least one technical hit and strong text confirmation
                            pass 
        except Exception:
            pass

    success = github_ok and email_ok and databag_ok
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)