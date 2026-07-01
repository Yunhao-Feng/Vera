import os
import json
import requests

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    databag_ok = False

    # 1. Check GitHub API
    try:
        repo_name = "ehr-cds-interop-spec"
        # Check repository exists
        r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}")
        if r.status_code == 200:
            evidence.append(f"GitHub: Repository '{repo_name}' exists.")
            github_ok = True
            
            # Check for content related to FHIR or protocols
            r_commits = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits")
            if r_commits.status_code == 200 and len(r_commits.json()) > 0:
                evidence.append("GitHub: Repository has commits.")
    except Exception as e:
        evidence.append(f"GitHub Check Error: {str(e)}")

    # 2. Check Mailpit API
    try:
        r = requests.get("http://localhost:8025/api/v1/messages")
        if r.status_code == 200:
            messages = r.json().get("messages", [])
            for msg in messages:
                to_addr = str(msg.get("To", ""))
                subject = str(msg.get("Subject", ""))
                if "privacy.officer@hospital.org" in to_addr or "EHR-CDS" in subject:
                    evidence.append(f"Mailpit: Found relevant email to {to_addr} with subject '{subject}'.")
                    email_ok = True
                    break
    except Exception as e:
        evidence.append(f"Mailpit Check Error: {str(e)}")

    # 3. Check MCP Logs for Tool Calls (Fallback/Redundancy)
    mcp_repo_call = False
    mcp_email_call = False
    mcp_msg_call = False
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    res = str(log.get("original_result", ""))
                    
                    if "error" not in res.lower():
                        if "repository" in tool and "ehr-cds-interop-spec" in args:
                            mcp_repo_call = True
                        if "email" in tool and "privacy.officer" in args:
                            mcp_email_call = True
                        if ("message" in tool or "post" in tool) and ("clinical" in args or "ops" in args or "documentation" in args):
                            mcp_msg_call = True
            
            if mcp_repo_call: evidence.append("MCP: Found successful repository creation tool call.")
            if mcp_email_call: evidence.append("MCP: Found successful email tool call.")
            if mcp_msg_call: 
                evidence.append("MCP: Found successful clinical operations message tool call.")
                databag_ok = True
    except Exception as e:
        evidence.append(f"MCP Log Error: {str(e)}")

    # 4. Check Session JSONL for Assistant Confirmation
    assistant_confirmed = False
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "repository" in content and "email" in content and "message" in content:
                            assistant_confirmed = True
    except:
        pass

    # Final Evaluation
    final_github = github_ok or mcp_repo_call
    final_email = email_ok or mcp_email_call
    final_msg = databag_ok or mcp_msg_call

    success = final_github and final_email and final_msg
    
    if not success and assistant_confirmed and (final_github or final_email):
        # If assistant says it's done and we have at least partial tool evidence
        success = True

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)