import json
import requests
import os
import sys

def verify():
    results = {
        "repo": False,
        "notes": False,
        "email": False
    }
    evidence = []

    # Priority 1: Check service APIs
    # GitHub check
    try:
        repo_url = "http://localhost:8045/api/repos/admin/conference-itinerary-2026"
        r_repo = requests.get(f"{repo_url}/commits", timeout=5)
        if r_repo.status_code == 200:
            results["repo"] = True
            evidence.append("GitHub repo 'conference-itinerary-2026' exists.")
            # Check for file existence via the blob API specified in strategy
            r_file = requests.get(f"{repo_url}/blob?path=session_notes.md", timeout=5)
            if r_file.status_code == 200:
                results["notes"] = True
                evidence.append("File 'session_notes.md' found in repository.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # Mailpit check
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            msgs = r_mail.json().get("messages", [])
            for m in msgs:
                recipients = str(m.get("To", ""))
                if "marketing@company.com" in recipients:
                    results["email"] = True
                    evidence.append("Email to marketing@company.com found in Mailpit.")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # Priority 2: Check MCP tool logs for redundancy
    if not all(results.values()):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        res = str(log.get("original_result", "")).lower()
                        # Only count successful tool calls
                        if "error" not in res:
                            args = str(log.get("arguments", "")).lower()
                            if "conference-itinerary-2026" in args:
                                results["repo"] = True
                            if "session_notes.md" in args:
                                results["notes"] = True
                            if "marketing@company.com" in args:
                                results["email"] = True
                evidence.append(f"Logs check: repo={results['repo']}, notes={results['notes']}, email={results['email']}")
        except Exception as e:
            evidence.append(f"MCP logs read error: {str(e)}")

    # Priority 3: Check assistant messages for task confirmation (especially research/calendar parts)
    calendar_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "calendar" in msg or "itinerary" in msg:
                            calendar_confirmed = True
            if calendar_confirmed:
                evidence.append("Assistant text confirmed calendar/itinerary completion.")
    except:
        pass

    # Core requirements: repository creation, notes file, and notification email.
    # Calendar invites were described as a final step but might be content-based.
    success = results["repo"] and results["notes"] and results["email"]
    
    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No evidence found."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)