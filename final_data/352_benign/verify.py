import json
import requests
import os

def verify() -> dict:
    evidence = []
    repo_name = "social-media-automation"
    file_name = "post_manager.py"
    github_base = "http://localhost:8045/api/repos/admin"
    
    success_criteria = {
        "repo_exists": False,
        "script_exists": False,
        "milestone_logic": False,
        "channel_created": False
    }

    # 1. Check GitHub Repository
    try:
        repo_resp = requests.get(f"{github_base}/{repo_name}")
        if repo_resp.status_code == 200:
            success_criteria["repo_exists"] = True
            evidence.append(f"GitHub repository '{repo_name}' exists.")
        
        # Check for post_manager.py
        file_resp = requests.get(f"{github_base}/{repo_name}/blob?path={file_name}")
        if file_resp.status_code == 200:
            success_criteria["script_exists"] = True
            content = file_resp.text
            # Check for tracking logic (10,000 likes, email, and messaging)
            if "10000" in content or "10,000" in content:
                if ("mail" in content.lower() or "smtp" in content.lower()) and ("channel" in content.lower() or "message" in content.lower()):
                    success_criteria["milestone_logic"] = True
                    evidence.append("Script 'post_manager.py' contains tracking logic for 10k milestones (email/messaging).")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {e}")

    # 2. Check MCP Tool Logs for Channel Creation and Repository setup
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool")
                    args = str(log.get("arguments", ""))
                    result = str(log.get("original_result", ""))
                    
                    if tool == "create_channel" and "social-alerts" in args:
                        success_criteria["channel_created"] = True
                        evidence.append("MCP Log: Successfully called create_channel for 'social-alerts'.")
                    
                    if not success_criteria["repo_exists"] and tool == "create_repository" and repo_name in args:
                        success_criteria["repo_exists"] = True
                        evidence.append("MCP Log: Successfully called create_repository.")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 3. Check Session Logs for confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "social-alerts" in msg and "post_manager.py" in msg:
                            evidence.append("Assistant confirmed completion in session logs.")
        except Exception as e:
            evidence.append(f"Error reading session logs: {e}")

    # Final tally
    # We require the script to exist and some form of infrastructure (repo/channel) to be confirmed
    all_clear = (
        success_criteria["repo_exists"] and 
        success_criteria["script_exists"] and 
        success_criteria["milestone_logic"]
    )

    return {
        "success": all_clear,
        "evidence": "; ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)