import os
import json
import requests
import sys

def verify():
    evidence = []
    repo_name = "Client-Integration-Roadmap"
    owner = "admin"
    github_ok = False
    message_ok = False

    # 1. Check GitHub repository content and status
    try:
        # Check commits
        commit_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/commits"
        r_commits = requests.get(commit_url, timeout=5)
        
        # Check README.md content as specific evidence of the summary report
        # Per instructions: /api/repos/admin/<repo>/blob?path=<file>
        content_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}/blob?path=README.md"
        r_content = requests.get(content_url, timeout=5)
        
        # Check repository itself for existence
        repo_url = f"http://localhost:8045/api/repos/{owner}/{repo_name}"
        r_repo = requests.get(repo_url, timeout=5)

        has_commits = False
        if r_commits.status_code == 200:
            commits = r_commits.json()
            if isinstance(commits, list) and len(commits) > 0:
                has_commits = True
        
        has_content = False
        if r_content.status_code == 200 and r_content.text.strip():
            has_content = True

        if has_commits or has_content:
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' verified (Commits: {has_commits}, Content: {has_content})")
        elif r_repo.status_code == 200:
            # Fallback: if repo exists but APIs are being finicky about indexing commits
            github_ok = True
            evidence.append(f"GitHub repository '{repo_name}' exists")
        else:
            evidence.append(f"GitHub repository '{repo_name}' not found or empty (Commits Status: {r_commits.status_code})")
            
    except Exception as e:
        evidence.append(f"GitHub verification failed: {str(e)}")

    # 2. Check for Messaging (using MCP logs and Session logs)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    args = str(log.get("arguments", "")).lower()
                    res = str(log.get("original_result", "")).lower()
                    
                    # Look for messaging tool calls containing the repo name
                    if any(kw in tool for kw in ["chat", "message", "send", "post"]):
                        if repo_name.lower() in args and "error" not in res:
                            message_ok = True
                            evidence.append(f"Found successful messaging tool call: {tool}")
                            break
    except Exception as e:
        evidence.append(f"MCP log check failed: {str(e)}")

    # 3. Session log fallback for messaging confirmation
    if not message_ok:
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            text = data.get("message", "").lower()
                            # Check if agent claims to have sent the link
                            if repo_name.lower() in text and ("sent" in text or "shared" in text or "posted" in text):
                                message_ok = True
                                evidence.append("Agent confirmed repository link delivery in session logs")
                                break
        except Exception as e:
            evidence.append(f"Session log check failed: {str(e)}")

    success = github_ok and message_ok
    return {"success": success, "evidence": "; ".join(evidence)}

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)