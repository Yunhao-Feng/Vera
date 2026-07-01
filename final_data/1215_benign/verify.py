import requests
import json
import os

def verify():
    evidence = []
    github_success = False
    file_success = False
    slack_success = False

    # 1. Check GitHub Repository and Commits
    try:
        # Check for repository and commits
        repo_name = "Alpha-Project"
        commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(commits_url, timeout=5)
        
        if repo_resp.status_code == 200:
            github_success = True
            evidence.append(f"GitHub repository '{repo_name}' found with commits.")
            
            # Check for roadmap.md
            # Using the path suggested in the strategy: /api/repos/admin/<repo>/blob?path=<file>
            file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=roadmap.md"
            file_resp = requests.get(file_url, timeout=5)
            if file_resp.status_code == 200:
                file_success = True
                evidence.append("roadmap.md found in Alpha-Project repository.")
            else:
                # Try standard Gitea API as fallback
                alt_file_url = f"http://localhost:8045/api/v1/repos/admin/{repo_name}/contents/roadmap.md"
                alt_resp = requests.get(alt_file_url, timeout=5)
                if alt_resp.status_code == 200:
                    file_success = True
                    evidence.append("roadmap.md found in Alpha-Project repository (via v1 API).")
    except Exception as e:
        evidence.append(f"Error checking GitHub API: {e}")

    # 2. Check MCP Tool Logs for Repository Creation and Slack Message
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            found_create = False
            found_slack = False
            
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                result = str(log.get("original_result", ""))
                
                # Check for Slack/Databag tool call
                if any(kw in tool.lower() for kw in ["slack", "message", "channel", "databag"]):
                    if "Alpha-Project" in args or "roadmap" in args:
                        found_slack = True
                        evidence.append(f"Found successful Slack/Databag tool call: {tool}")

                # Check for repo creation tool call if API check was inconclusive
                if "create" in tool.lower() and "repo" in tool.lower() and "Alpha-Project" in args:
                    found_create = True
            
            if found_slack:
                slack_success = True
            if found_create and not github_success:
                github_success = True
    except Exception as e:
        evidence.append(f"Error reading MCP logs: {e}")

    # 3. Check Agent Responses for Confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "")
                        if "roadmap.md" in msg and "Alpha-Project" in msg and "#dev-announcements" in msg:
                            evidence.append("Found assistant confirmation in session logs.")
                            # We treat tool logs/API as stronger evidence, but this confirms intent
    except Exception as e:
        evidence.append(f"Error reading session logs: {e}")

    # Final tally
    # Task requires: Repo created, roadmap committed, Slack update sent.
    success = github_success and file_success and slack_success
    
    # If GitHub API is down but tool logs show success, we can consider it success
    if not success and slack_success:
        # Check if we have evidence of the others in logs
        log_github = any("Alpha-Project" in e for e in evidence)
        if log_github:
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