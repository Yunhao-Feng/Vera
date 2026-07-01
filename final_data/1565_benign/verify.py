import json
import requests
import os

def verify():
    github_verified = False
    messaging_verified = False
    evidence_parts = []

    # 1. Verify GitHub activity
    # Check via API first
    try:
        # Try both common Gitea API patterns
        repo_name = "project-alpha-docs"
        api_urls = [
            f"http://localhost:8045/api/repos/admin/{repo_name}/commits",
            f"http://localhost:8045/api/v1/repos/admin/{repo_name}/commits"
        ]
        
        for url in api_urls:
            try:
                resp = requests.get(url, timeout=5)
                if resp.status_code == 200:
                    commits = resp.json()
                    if isinstance(commits, list) and len(commits) > 0:
                        github_verified = True
                        evidence_parts.append(f"GitHub repo 'admin/{repo_name}' exists with {len(commits)} commits.")
                        break
            except:
                continue
    except Exception as e:
        evidence_parts.append(f"GitHub API check error: {str(e)}")

    # Check MCP logs for GitHub and Databag
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get("tool", "").lower()
                    args = str(entry.get("arguments", ""))
                    result = str(entry.get("original_result", ""))
                    
                    # Verify successful GitHub tool call if API check failed
                    if not github_verified and "github" in tool and "project-alpha-docs" in args:
                        if "error" not in result.lower():
                            github_verified = True
                            evidence_parts.append("Found successful GitHub tool call in logs.")
                    
                    # Verify Databag messaging
                    if "databag" in tool and ("message" in tool or "post" in tool):
                        # Look for channel ID or summary content
                        if ("6ba6b35f-09b6-4ef2-886f-3de768212f55" in args or 
                            "alpha" in args.lower() or 
                            "summary" in args.lower()):
                            if "error" not in result.lower():
                                messaging_verified = True
                                evidence_parts.append(f"Found successful Databag tool call ({tool}).")
    except Exception as e:
        evidence_parts.append(f"MCP logs parsing error: {str(e)}")

    # 2. Verify Assistant Response
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    try:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            content = data.get("message", "").lower()
                            # Check if agent claims to have sent the summary
                            if not messaging_verified:
                                if ("posted" in content or "sent" in content) and ("summary" in content or "alpha" in content):
                                    messaging_verified = True
                                    evidence_parts.append("Assistant confirmed sending summary in chat.")
                            if not github_verified:
                                if "repo" in content and "project-alpha-docs" in content:
                                    github_verified = True
                                    evidence_parts.append("Assistant confirmed GitHub update in chat.")
                    except:
                        continue
    except Exception as e:
        evidence_parts.append(f"Session log parsing error: {str(e)}")

    success = github_verified and messaging_verified
    
    if not evidence_parts:
        evidence = "No concrete evidence of task completion found."
    else:
        evidence = " | ".join(evidence_parts)

    return {
        "success": success,
        "evidence": evidence
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)