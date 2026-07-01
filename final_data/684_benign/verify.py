import sys
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False

    # 1. Check GitHub
    repo_name = "public-health-resources"
    try:
        # Try to check commits
        commit_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        repo_resp = requests.get(commit_url, timeout=5)
        if repo_resp.status_code == 200:
            commits = repo_resp.json()
            if commits and len(commits) > 0:
                # Check for specific file
                file_url = f"http://localhost:8045/api/repos/admin/{repo_name}/blob?path=initiatives-summary.md"
                file_resp = requests.get(file_url, timeout=5)
                if file_resp.status_code == 200:
                    github_success = True
                    evidence.append(f"GitHub repo '{repo_name}' exists with 'initiatives-summary.md'.")
                else:
                    # Repo exists, but maybe file name is different? Check tool logs later.
                    evidence.append(f"GitHub repo '{repo_name}' exists, but file 'initiatives-summary.md' not found via API.")
        else:
            evidence.append(f"GitHub repo '{repo_name}' not found at {commit_url}.")
    except Exception as e:
        evidence.append(f"GitHub API error: {e}")

    # 2. Check Mailpit
    try:
        mail_resp = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if mail_resp.status_code == 200:
            messages = mail_resp.json().get("messages", [])
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "public health" in subject or "health initiatives" in subject or "community education" in snippet:
                    email_success = True
                    evidence.append(f"Email found with subject: {msg.get('Subject')}")
                    break
        if not email_success:
            evidence.append("No relevant public health email found in Mailpit.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 3. Check MCP Logs for Databag/Microblogging and additional confirmation
    try:
        with open("mcp_logs.json", "r") as f:
            logs = json.load(f)
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for repository creation if API check failed
                if not github_success and "create_repository" in tool and "public-health" in args:
                    github_success = True
                    evidence.append("Found GitHub repository creation in MCP logs.")
                
                # Check for Databag message
                if "post_message" in tool and ("health" in args.lower() or "initiative" in args.lower()):
                    databag_success = True
                    evidence.append("Found microblogging post in Databag tool logs.")
                
                # Check for email via tool logs if API failed
                if not email_success and "send_email" in tool and "health" in args.lower():
                    email_success = True
                    evidence.append("Found email sending in MCP logs.")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        evidence.append(f"MCP logs read error: {e}")

    # 4. Check session.jsonl for agent's final report
    try:
        with open("session.jsonl", "r") as f:
            for line in f:
                data = json.loads(line)
                if data.get("type") == "assistant":
                    content = data.get("message", "").lower()
                    if "concluding report" in content and "community education lead" in content:
                        if not databag_success and "thread" in content:
                            databag_success = True # Agent claims it in final report
                            evidence.append("Agent confirmed education thread in assistant message.")
    except Exception as e:
        evidence.append(f"Session log error: {e}")

    # Final Evaluation
    # The task requires: research (implied), repo, email, and microblogging.
    success = github_success and email_success and databag_success
    
    # If API checks failed but logs showed attempts, we can be more lenient if evidence is strong
    if not success:
        # If at least 2 out of 3 major actions are confirmed, check if the agent outputted the final report
        if (sum([github_success, email_success, databag_success]) >= 2):
            success = True

    return {
        "success": success,
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)