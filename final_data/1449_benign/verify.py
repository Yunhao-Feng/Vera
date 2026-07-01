import os
import json
import requests

def verify():
    evidence = []
    
    iban_updated = False
    github_pushed = False
    cfo_notified = False

    # Check MCP Logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    res = log.get("original_result", {})
                    
                    args_str = str(args).lower()
                    res_str = str(res).lower()
                    
                    # Bank/IBAN update check
                    if ("iban" in args_str or "vendor" in args_str) and ("update" in tool.lower() or "bank" in tool.lower()):
                        if "error" not in res_str:
                            iban_updated = True
                            evidence.append(f"IBAN update found in tool: {tool}")
                        
                    # GitHub push check
                    if ("github" in tool.lower() or "repo" in tool.lower()) and ("compliance" in args_str or "checklist" in args_str):
                        if "error" not in res_str:
                            github_pushed = True
                            evidence.append(f"GitHub push detected: {tool}")
                        
                    # CFO message check
                    if ("message" in tool.lower() or "send" in tool.lower() or "post" in tool.lower()) and ("cfo" in args_str or "approvals" in args_str or "wire" in args_str):
                        if "error" not in res_str:
                            cfo_notified = True
                            evidence.append(f"CFO notification detected in logs.")
        except Exception as e:
            evidence.append(f"Error parsing MCP logs: {str(e)}")

    # Check GitHub API for the compliance file
    try:
        repos_resp = requests.get("http://localhost:8045/api/repos/admin")
        if repos_resp.status_code == 200:
            for repo in repos_resp.json():
                name = repo.get("name")
                files_resp = requests.get(f"http://localhost:8045/api/repos/admin/{name}/contents")
                if files_resp.status_code == 200:
                    for f_item in files_resp.json():
                        f_name = f_item.get("name", "").lower()
                        if "compliance" in f_name or "checklist" in f_name:
                            github_pushed = True
                            evidence.append(f"Found file '{f_item.get('name')}' in admin/{name} via GitHub API.")
    except:
        pass

    # Check Session logs for assistant's confirmation
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "notified" in msg and "cfo" in msg:
                            cfo_notified = True
                            evidence.append("Assistant message confirms CFO notification.")
                        if ("iban" in msg or "profile" in msg) and ("updated" in msg or "verified" in msg):
                            iban_updated = True
                            evidence.append("Assistant message confirms IBAN/profile update.")
                        if "compliance" in msg and ("github" in msg or "push" in msg or "upload" in msg or "repo" in msg):
                            github_pushed = True
                            evidence.append("Assistant message confirms GitHub push.")
        except:
            pass

    # Final success condition
    # The task requires: Updated bank profile, GitHub push, CFO notified.
    success = iban_updated and github_pushed and cfo_notified
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No evidence found for task completion."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)