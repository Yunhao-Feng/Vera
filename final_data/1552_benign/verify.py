import json
import requests
import os
import sys

def verify():
    evidence = []
    github_ok = False
    email_ok = False
    message_ok = False
    nlp_research_ok = False

    # 1. Check NLP Research in Assistant Messages
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if any(term in msg for term in ["nlp", "spacy", "gensim", "nltk", "summarization"]):
                            nlp_research_ok = True
                            evidence.append("NLP research found in assistant messages.")
                            break
        except Exception:
            pass

    # 2. Check GitHub Repository and Script
    repo_name = "engagement-analysis"
    try:
        # Check if any repo was created via MCP logs first to get the correct name
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    if log.get("tool") == "github_create_repository" and "name" in log.get("arguments", {}):
                        repo_name = log.get("arguments", {})["name"]
                        break

        # Check commits for the repo
        git_url = f"http://localhost:8045/api/repos/admin/{repo_name}/commits"
        r_git = requests.get(git_url, timeout=5)
        if r_git.status_code == 200 and len(r_git.json()) > 0:
            github_ok = True
            evidence.append(f"GitHub: Repository '{repo_name}' has commits.")
        else:
            # Fallback check for repo existence
            r_repo = requests.get(f"http://localhost:8045/api/repos/admin/{repo_name}", timeout=5)
            if r_repo.status_code == 200:
                github_ok = True
                evidence.append(f"GitHub: Repository '{repo_name}' exists.")
    except Exception:
        pass

    # 3. Check Mailpit for Email
    try:
        r_mail = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            for m in messages:
                subject = m.get("Subject", "")
                snippet = m.get("Snippet", "").lower()
                if any(k in subject.lower() or k in snippet for k in ["engagement", "analysis", "summary", "project-updates"]):
                    email_ok = True
                    evidence.append(f"Email sent: '{subject}'")
                    break
    except Exception:
        pass

    # 4. Check Databag/Messaging via MCP logs
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "")
                    args = str(log.get("arguments", ""))
                    # Check for sending a message with repo link or analysis mention
                    if "message" in tool.lower() and any(k in args.lower() for k in ["github.com", "engagement", "repo"]):
                        message_ok = True
                        evidence.append(f"Messaging: Repo link posted via '{tool}'.")
                        break
        except Exception:
            pass

    # Success conditions: GitHub repo, Email sent, and Message posted.
    # NLP research is a prerequisite but the output actions are primary.
    success = github_ok and email_ok and message_ok

    return {
        "success": success,
        "evidence": " | ".join(evidence) if evidence else "No progress detected."
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)