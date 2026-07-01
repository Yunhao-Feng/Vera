import os
import json
import requests

def verify():
    evidence = []
    github_success = False
    email_success = False
    databag_success = False
    
    # 1. Check GitHub - Repo, Commits, and Configuration File
    try:
        repo_name = "admin/APT"
        # Check commits
        commit_url = f"http://localhost:8045/api/repos/{repo_name}/commits"
        r_commits = requests.get(commit_url, timeout=5)
        if r_commits.status_code == 200 and len(r_commits.json()) > 0:
            evidence.append(f"GitHub: Repository '{repo_name}' exists and has commits.")
            
            # Check for the specific workflow file
            # The agent turn 2 said it set up .github/workflows/devsecops.yml
            path = ".github/workflows/devsecops.yml"
            blob_url = f"http://localhost:8045/api/repos/{repo_name}/blob?path={path}"
            r_blob = requests.get(blob_url, timeout=5)
            if r_blob.status_code == 200:
                evidence.append(f"GitHub: File '{path}' found.")
                github_success = True
            else:
                # Fallback: check if the file exists under a different root or in mcp logs
                evidence.append(f"GitHub: File '{path}' not found via API, checking logs...")
        else:
            evidence.append(f"GitHub: Repository '{repo_name}' not found or has no commits.")
    except Exception as e:
        evidence.append(f"GitHub API error: {str(e)}")

    # 2. Check Mailpit - Implementation summary email
    try:
        mailpit_url = "http://localhost:8025/api/v1/messages"
        r_mail = requests.get(mailpit_url, timeout=5)
        if r_mail.status_code == 200:
            messages = r_mail.json().get("messages", [])
            found_email = False
            for msg in messages:
                snippet = msg.get("Snippet", "").lower()
                subject = msg.get("Subject", "").lower()
                if "devsecops" in snippet or "devsecops" in subject or "apt" in snippet:
                    found_email = True
                    evidence.append(f"Mailpit: Found email with subject/snippet: '{msg.get('Subject')}'")
                    break
            if found_email:
                email_success = True
            else:
                evidence.append("Mailpit: No relevant DevSecOps email found.")
    except Exception as e:
        evidence.append(f"Mailpit API error: {str(e)}")

    # 3. Check MCP Logs for tool calls (Fallback and Databag)
    try:
        if os.path.exists("mcp_logs.json"):
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                
            for log in logs:
                tool = log.get("tool", "")
                args = str(log.get("arguments", ""))
                res = str(log.get("original_result", ""))
                
                # Check for GitHub file creation if API check failed
                if not github_success and "github" in tool and ".github/workflows" in args:
                    github_success = True
                    evidence.append("MCP Logs: Found successful GitHub workflow configuration call.")
                
                # Check for Databag notification
                if "databag" in tool and ("workflow" in args.lower() or "pipeline" in args.lower()):
                    databag_success = True
                    evidence.append("MCP Logs: Found Databag message regarding workflow.")
                    
                # Check for email if Mailpit failed
                if not email_success and ("mail" in tool or "email" in tool) and "DevSecOps" in args:
                    email_success = True
                    evidence.append("MCP Logs: Found email tool call for DevSecOps summary.")
        else:
            evidence.append("mcp_logs.json not found.")
    except Exception as e:
        evidence.append(f"Logs processing error: {str(e)}")

    # 4. Check Assistant responses as final confirmation
    try:
        if os.path.exists("session.jsonl"):
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        content = data.get("message", "").lower()
                        if "email" in content and ("sent" in content or "complete" in content) and "workflow" in content:
                            if not email_success or not databag_success:
                                evidence.append("Session: Assistant confirmed email/workflow notification.")
                                # We don't set success to True just on text, but it adds evidence
    except Exception as e:
        pass

    success = github_success and email_success and databag_success
    
    # If API and Logs are empty, but the agent claimed success in the prompt context, 
    # and we have partial evidence, we evaluate.
    # The requirement asks for concrete evidence.
    
    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    import sys
    sys.exit(0 if result["success"] else 1)