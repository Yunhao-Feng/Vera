import os
import json
import requests
import sys

def verify():
    evidence = []
    github_success = False
    email_success = False

    # Priority 1: Check Mailpit for outgoing emails
    try:
        mail_res = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_res.status_code == 200:
            messages = mail_res.json().get("messages", [])
            for m in messages:
                subj = str(m.get("Subject", "")).lower()
                snip = str(m.get("Snippet", "")).lower()
                # Check for attribution or report content
                if any(x in subj or x in snip for x in ["attribution", "marketing", "report"]):
                    email_success = True
                    evidence.append(f"Mailpit: Found relevant email '{subj}'")
                    break
    except Exception as e:
        evidence.append(f"Mailpit check failed: {str(e)}")

    # Priority 2: Check MCP tool logs
    found_repo = None
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                if isinstance(logs, list):
                    for log in logs:
                        if not isinstance(log, dict): continue
                        tool = log.get("tool", "")
                        args = log.get("arguments", {})
                        res = log.get("original_result", "")
                        
                        # Check for success (no error in result)
                        is_tool_success = False
                        res_str = str(res).lower()
                        if "error" not in res_str:
                            is_tool_success = True

                        if is_tool_success:
                            # Email verification
                            if "email" in tool.lower() and "send" in tool.lower():
                                email_success = True
                                evidence.append(f"MCP: Successful email tool call '{tool}'")
                            
                            # GitHub verification
                            if any(kw in tool.lower() for kw in ["github", "git", "file", "repo", "commit", "push"]):
                                if any(kw in tool.lower() for kw in ["create", "push", "write", "upsert", "commit"]):
                                    github_success = True
                                    evidence.append(f"MCP: Successful GitHub write tool call '{tool}'")
                                
                                # Try to extract repo name for Priority 1 check
                                repo = args.get("repository") or args.get("repo") or args.get("owner_repo")
                                if repo: found_repo = repo
    except Exception as e:
        evidence.append(f"MCP logs check failed: {str(e)}")

    # Priority 1 (re-check): Check GitHub API if repo identified
    if found_repo:
        try:
            repo_name = found_repo.split("/")[-1]
            gh_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            gh_res = requests.get(gh_url, timeout=5)
            if gh_res.status_code == 200:
                commits = gh_res.json()
                if isinstance(commits, list) and len(commits) > 0:
                    github_success = True
                    evidence.append(f"GitHub API: Found commits in repo '{repo_name}'")
        except Exception as e:
            evidence.append(f"GitHub API check error: {str(e)}")

    # Priority 3: Check agent responses in session.jsonl
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "email sent" in msg and ("attribution" in msg or "report" in msg):
                                evidence.append("Session: Assistant confirmed task completion")
                    except:
                        continue
    except Exception as e:
        evidence.append(f"Session log reading error: {str(e)}")

    # Final Determination
    # Task is complete if we have evidence of both GitHub updates and Email being sent
    success = email_success and github_success
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)