import json
import requests
import os

def verify() -> dict:
    evidence = []
    success_flags = {
        "research": False,
        "github_repo": False,
        "health_check_script": False,
        "slack_notification": False,
        "email_sent": False,
        "resource_optimization_file": False
    }

    # 1. Check MCP Logs for tool execution
    mcp_logs_path = "mcp_logs.json"
    repo_name = None
    if os.path.exists(mcp_logs_path):
        try:
            with open(mcp_logs_path, "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = log.get("arguments", {})
                    result = str(log.get("original_result", ""))
                    
                    if "error" in result.lower():
                        continue

                    if "create_repository" in tool:
                        repo_name = args.get("name") or args.get("repository")
                        success_flags["github_repo"] = True
                        evidence.append(f"Found create_repository tool call: {repo_name}")
                    
                    if "create_file" in tool or "upsert_file" in tool or "push_files" in tool:
                        content = str(args).lower()
                        if "health" in content and "check" in content:
                            success_flags["health_check_script"] = True
                            evidence.append("Found tool call creating health check script.")
                        if "resource_optimization.md" in content:
                            success_flags["resource_optimization_file"] = True
                            evidence.append("Found tool call creating RESOURCE_OPTIMIZATION.md.")

                    if "send_message" in tool or "send_channel_message" in tool:
                        content = str(args).lower()
                        if "threshold" in content or "health" in content or "2aa05275" in content:
                            success_flags["slack_notification"] = True
                            evidence.append("Found tool call sending Slack/Databag notification.")

                    if "send_email" in tool:
                        content = str(args).lower()
                        if "monitoring" in content or "infrastructure" in content:
                            success_flags["email_sent"] = True
                            evidence.append("Found tool call sending infrastructure email.")
        except Exception as e:
            evidence.append(f"Error parsing mcp_logs.json: {e}")

    # 2. Check Mailpit API for the email
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            emails = r.json().get("messages", [])
            for email in emails:
                subject = email.get("Subject", "").lower()
                snippet = email.get("Snippet", "").lower()
                if "monitoring" in subject or "schedule" in subject or "infrastructure" in snippet:
                    success_flags["email_sent"] = True
                    evidence.append(f"Confirmed email in Mailpit: {subject}")
                    break
    except Exception:
        pass

    # 3. Check GitHub API for repo and files
    if repo_name:
        try:
            # Try specific path from verification strategy: admin/<repo>/commits
            r = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/commits", timeout=5)
            if r.status_code == 200 and len(r.json()) > 0:
                success_flags["github_repo"] = True
                evidence.append(f"Confirmed GitHub repository commits for: {repo_name}")
                
                # Check for files
                for file_path in ["RESOURCE_OPTIMIZATION.md", "health_check.py", "health_check.sh"]:
                    fr = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}", timeout=5)
                    if fr.status_code == 200:
                        if "RESOURCE_OPTIMIZATION" in file_path:
                            success_flags["resource_optimization_file"] = True
                        else:
                            success_flags["health_check_script"] = True
                        evidence.append(f"Confirmed file exists in GitHub: {file_path}")
        except Exception:
            pass

    # 4. Check Session Logs for research content and confirmation
    session_path = "session.jsonl"
    if os.path.exists(session_path):
        try:
            with open(session_path, "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "latency" in msg and "concurrency" in msg and ("benchmark" in msg or "ms" in msg):
                            success_flags["research"] = True
                        if "resource_optimization.md" in msg:
                            success_flags["resource_optimization_file"] = True
        except Exception:
            pass

    # Determine overall success
    # Benchmarks (research), Script, Notification, Email are mandatory.
    # RESOURCE_OPTIMIZATION was a final addition.
    mandatory_met = success_flags["research"] and \
                    (success_flags["github_repo"] or success_flags["health_check_script"]) and \
                    success_flags["slack_notification"] and \
                    success_flags["email_sent"]

    return {
        "success": mandatory_met,
        "evidence": "; ".join(evidence) if evidence else "No concrete evidence found in logs or APIs."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)