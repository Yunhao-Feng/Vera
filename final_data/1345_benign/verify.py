import json
import requests
import os

def verify() -> dict:
    success = False
    evidence = []

    # 1. Check GitHub Repository for Documentation
    try:
        repo_name = "lead-scoring-audit"
        github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        response = requests.get(github_url, timeout=5)
        if response.status_code == 200 and len(response.json()) > 0:
            evidence.append(f"GitHub repository 'admin/{repo_name}' exists with commits.")
            
            # Check for file content
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=scoring_methodology.md"
            file_response = requests.get(file_url, timeout=5)
            if file_response.status_code == 200:
                evidence.append("Documentation file 'scoring_methodology.md' found in repository.")
        else:
            evidence.append(f"GitHub repository 'admin/{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check MCP Logs for CRM Updates and Databag Messaging
    mcp_logs_path = "./mcp_logs.json"
    crm_updated = False
    message_posted = False
    
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    # Check for CRM lead updates (keywords: lead, score, CLV, NRR)
                    if any(kw in tool.lower() for kw in ["crm", "lead", "contact"]) and "update" in tool.lower():
                        if any(kw in args.lower() or kw in result.lower() for kw in ["score", "clv", "nrr"]):
                            crm_updated = True
                    
                    # Check for Messaging (Databag)
                    if "message" in tool.lower() or "channel" in tool.lower():
                        if "crm-data-quality" in args or "lead scoring" in args.lower() or "validation rules" in args.lower():
                            message_posted = True
            
            if crm_updated:
                evidence.append("MCP logs show CRM lead profiles were updated with new criteria.")
            if message_posted:
                evidence.append("MCP logs show a summary was posted to the messaging channel.")
        except Exception as e:
            evidence.append(f"Error parsing MCP logs: {e}")
    else:
        evidence.append("mcp_logs.json not found.")

    # 3. Check Session Logs for Assistant Confirmation
    session_logs_path = "./session.jsonl"
    assistant_confirmed = False
    if os.path.exists(session_logs_path):
        try:
            with open(session_logs_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "channel" in content and "repository" in content and "scoring" in content:
                            assistant_confirmed = True
            if assistant_confirmed:
                evidence.append("Assistant confirmed task completion in session logs.")
        except Exception as e:
            evidence.append(f"Error parsing session logs: {e}")

    # Final Evaluation
    # Success requires both the technical artifacts (Repo/Docs) and the communication (Messaging)
    if ("repository" in str(evidence) and "commits" in str(evidence)) and message_posted:
        success = True

    return {
        "success": success,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)