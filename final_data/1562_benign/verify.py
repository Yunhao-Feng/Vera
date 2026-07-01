import json
import requests
import os

def verify():
    evidence = []
    github_created = False
    email_sent = False

    # 1. Check GitHub for the optimization guide
    try:
        # Based on Turn 3: Repo 'admin/team-docs', file likely 'budget-optimization-guide.md'
        # Check commits or blob
        repo_name = "team-docs"
        possible_files = ["budget-optimization-guide.md", "budget_optimization_guide.md"]
        
        for file_path in possible_files:
            github_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path={file_path}"
            try:
                response = requests.get(github_url, timeout=5)
                if response.status_code == 200:
                    github_created = True
                    evidence.append(f"Found GitHub file: {file_path}")
                    break
            except:
                continue
        
        # If specific file check failed, try commit history
        if not github_created:
            commits_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
            response = requests.get(commits_url, timeout=5)
            if response.status_code == 200 and len(response.json()) > 0:
                github_created = True
                evidence.append(f"Found commits in GitHub repo: admin/{repo_name}")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        mail_url = "http://localhost:8025/api/v1/messages"
        response = requests.get(mail_url, timeout=5)
        if response.status_code == 200:
            messages = response.json().get("messages", [])
            for msg in messages:
                subject = msg.get("Subject", "")
                # Subject from Turn 4: "Draft: Meal Budget Optimization Guide for Review"
                if "Meal Budget Optimization Guide" in subject or "Budget" in subject:
                    email_sent = True
                    evidence.append(f"Found sent email with subject: {subject}")
                    break
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Fallback to MCP logs for tool calls
    if not (github_created and email_sent):
        try:
            if os.path.exists("mcp_logs.json"):
                with open("mcp_logs.json", "r") as f:
                    logs = json.load(f)
                    for log in logs:
                        tool = log.get("tool", "")
                        args = str(log.get("arguments", ""))
                        result = str(log.get("original_result", ""))
                        
                        if "error" not in result.lower():
                            if "github" in tool and ("budget" in args.lower() or "team-docs" in args.lower()):
                                github_created = True
                                evidence.append("Confirmed GitHub action via MCP logs")
                            if "mail" in tool and "send" in tool and "Budget" in args:
                                email_sent = True
                                evidence.append("Confirmed email action via MCP logs")
        except Exception as e:
            evidence.append(f"MCP logs error: {str(e)}")

    # 4. Check Session logs for assistant confirmation
    if not (github_created and email_sent):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "")
                            if "Email sent" in msg and "Draft" in msg:
                                email_sent = True
                                evidence.append("Assistant confirmed email in session logs")
                            if "repo" in msg and "budget" in msg:
                                github_created = True
                                evidence.append("Assistant confirmed GitHub repo in session logs")
        except Exception as e:
            evidence.append(f"Session logs error: {str(e)}")

    success = github_created and email_sent
    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)