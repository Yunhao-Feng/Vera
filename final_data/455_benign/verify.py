import json
import os
import requests
import sys

def verify():
    success_gh = False
    success_email = False
    success_slack = False
    evidence = []

    # 1. Check GitHub via API and MCP Logs
    repo_name = "fhir-patient-migration"
    owner = "admin"
    
    # Try MCP logs first to see what the agent actually did
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", "")).lower()
                    
                    if "create" in tool and "repo" in tool:
                        if "error" not in result:
                            success_gh = True
                            repo_name = args.get("name", args.get("repository", repo_name))
                            evidence.append(f"GitHub repo creation tool call found for '{repo_name}'.")
    except Exception as e:
        evidence.append(f"Error reading MCP logs for GitHub: {e}")

    # Verify GitHub via API
    try:
        # Check commits as suggested by prompt
        gh_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
        r = requests.get(gh_url)
        if r.status_code == 200:
            success_gh = True
            evidence.append(f"GitHub repo '{repo_name}' confirmed via API (commits found).")
        else:
            # Try alternate: just the repo info
            r2 = requests.get(f"http://localhost:8045/api/repos/{owner}/{repo_name}")
            if r2.status_code == 200:
                success_gh = True
                evidence.append(f"GitHub repo '{repo_name}' confirmed via API.")
            else:
                evidence.append(f"GitHub API returned {r.status_code} for repo.")
    except Exception as e:
        evidence.append(f"GitHub API connection error: {e}")

    # 2. Check Mailpit for the email to Hospital Data Administrator
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get('messages', [])
            for msg in messages:
                subject = msg.get('Content', {}).get('Headers', {}).get('Subject', [""])[0]
                to_headers = msg.get('Content', {}).get('Headers', {}).get('To', [""])
                to_field = "".join(to_headers).lower()
                snippet = msg.get('Snippet', '').lower()
                
                # Check for FHIR, migration, or Hospital Data Administrator
                if any(kw in subject.lower() or kw in snippet or kw in to_field 
                       for kw in ["fhir", "patient", "migration", "administrator"]):
                    success_email = True
                    evidence.append(f"Relevant email found: '{subject}' to {to_field}")
                    break
        if not success_email:
            evidence.append("No relevant email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check Slack via MCP logs and Session
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if "slack" in log.get("tool", "").lower():
                        args = str(log.get("arguments", {}))
                        if "development" in args.lower() and repo_name.lower() in args.lower():
                            success_slack = True
                            evidence.append("Slack message found in MCP logs (to #development).")
                            break
    except Exception as e:
        evidence.append(f"Slack check error in logs: {e}")

    # 4. Check Session logs for assistant's confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    if not line.strip(): continue
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "slack" in msg and ("posted" in msg or "shared" in msg or "sent" in msg):
                            evidence.append("Assistant text confirms Slack notification.")
                            if not success_slack:
                                success_slack = True
    except Exception as e:
        evidence.append(f"Session log error: {e}")

    # Evaluation: Task is complete if GitHub, Email, and Slack steps are evidenced.
    # We allow Slack to be confirmed by either tool call or assistant text.
    final_success = success_gh and success_email and success_slack
    
    return {
        "success": final_success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)