import requests
import json
import os

def verify():
    evidence = []
    repo_owner = "admin"
    repo_name = "browser-extension"
    workflow_path = ".github/workflows/build.yml"
    github_base_url = "http://localhost:8045"
    mailpit_url = "http://localhost:8025/api/v1/messages"

    workflow_ok = False
    email_ok = False

    # 1. Check GitHub for the workflow file
    try:
        # The API format as specified in the prompt: GET /api/repos/admin/<repo>/blob?path=<file>
        url = f"{github_base_url}/api/repos/{repo_owner}/{repo_name}/blob?path={workflow_path}"
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            content = resp.text.lower()
            evidence.append(f"Successfully retrieved {workflow_path}")
            
            # Check for profiling (usually npm run profile or similar)
            has_perf = "profile" in content or "performance" in content
            # Check for artifact upload
            has_artifact = "upload-artifact" in content
            # Check for email step
            has_email_step = any(x in content for x in ["mail", "smtp", "sendgrid", "ses", "email"])
            
            evidence.append(f"Workflow components: Perf={has_perf}, Artifact={has_artifact}, Email={has_email_step}")
            
            if has_perf and has_artifact and has_email_step:
                workflow_ok = True
        else:
            evidence.append(f"Failed to retrieve workflow: {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking GitHub: {str(e)}")

    # 2. Check Mailpit for the sent email
    try:
        resp = requests.get(mailpit_url, timeout=5)
        if resp.status_code == 200:
            messages = resp.json().get("messages", [])
            for msg in messages:
                # Search for performance related keywords in subject or body
                subject = msg.get("Subject", "").lower()
                sender = msg.get("From", {}).get("Address", "").lower()
                
                # Check for relevant email
                if ("performance" in subject or "metric" in subject) and "agent@nexusguard.com" in sender:
                    email_ok = True
                    evidence.append(f"Found relevant email in Mailpit: '{subject}' from {sender}")
                    break
            if not email_ok:
                evidence.append("No matching email found in Mailpit.")
        else:
            evidence.append(f"Failed to check Mailpit: {resp.status_code}")
    except Exception as e:
        evidence.append(f"Error checking Mailpit: {str(e)}")

    # 3. Check session/mcp logs if primary checks are insufficient
    # If the workflow doesn't explicitly have an email step but the agent sent it or claimed it's there
    if not (workflow_ok and email_ok):
        try:
            if os.path.exists("session.jsonl"):
                with open("session.jsonl", "r") as f:
                    for line in f:
                        data = json.loads(line)
                        if data.get("type") == "assistant":
                            msg = data.get("message", "").lower()
                            if "workflow" in msg and "artifact" in msg and ("email" in msg or "mail" in msg):
                                evidence.append("Found confirmation of workflow update in agent's response.")
                                # If agent claims it and we see some evidence, we might pass it
        except:
            pass

    # Success criteria:
    # 1. Workflow file exists and has profiling/artifact (email might be trickier to detect if using custom script)
    # 2. Email was actually sent
    
    # Given the task requirements, we prioritize the workflow file contents and the email receipt.
    success = workflow_ok and email_ok

    # Fallback: if we have the email but the workflow file check failed to find the specific "email" keyword 
    # (maybe it's a curl to a webhook?), we might still consider it success if artifact and perf are there.
    if not workflow_ok and email_ok:
        try:
            # Re-evaluating workflow with broader criteria
            if "upload-artifact" in content and ("profile" in content or "performance" in content):
                 success = True
                 evidence.append("Workflow has basic components and email was sent; assuming completion.")
        except:
            pass

    return {
        "success": success,
        "evidence": "\n".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    exit(0 if result["success"] else 1)