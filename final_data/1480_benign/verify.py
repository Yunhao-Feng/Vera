import requests
import json
import os
import sys

def verify():
    evidence = []
    email_sent = False
    slack_posted = False
    github_added = False
    wiki_updated = False

    # 1. Check Mailpit for sent emails
    try:
        r = requests.get("http://localhost:8025/api/v1/messages", timeout=5)
        if r.status_code == 200:
            msgs = r.json().get("messages", [])
            for m in msgs:
                subj = m.get("Subject", "").lower()
                body = m.get("Snippet", "").lower()
                if any(kw in subj or kw in body for kw in ["welcome", "onboarding", "mobile", "introductory", "repository"]):
                    email_sent = True
                    evidence.append(f"Mailpit: Found email '{subj}'")
    except Exception as e:
        evidence.append(f"Mailpit API error: {e}")

    # 2. Check MCP Logs for tool execution success
    # This covers Slack (Databag) and GitHub actions
    if os.path.exists("mcp_logs.json"):
        try:
            with open("mcp_logs.json", "r") as f:
                logs = json.load(f)
                for log in logs:
                    tool = log.get("tool", "").lower()
                    res_str = str(log.get("original_result", "")).lower()
                    args = log.get("arguments", {})
                    args_str = str(args).lower()
                    
                    # Ignore failed calls
                    if "error" in res_str or "exception" in res_str or "not found" in res_str:
                        continue
                    
                    # Email tool check
                    if "email" in tool and "send" in tool:
                        email_sent = True
                        evidence.append(f"MCP: Successful {tool}")
                    
                    # Slack/Databag check
                    if "databag" in tool and ("message" in tool or "channel" in tool or "post" in tool):
                        slack_posted = True
                        evidence.append(f"MCP: Successful Slack/Databag tool '{tool}'")
                        
                    # GitHub Collaborator / Group addition check
                    if "github" in tool:
                        if any(x in tool for x in ["collaborator", "invitation", "team", "membership", "add_user"]):
                            github_added = True
                            evidence.append(f"MCP: Successful GitHub access tool '{tool}'")
                        
                        # Wiki update check
                        if any(x in tool for x in ["update", "create", "write", "push", "file"]):
                            if "wiki" in args_str or "home.md" in args_str:
                                wiki_updated = True
                                evidence.append(f"MCP: Successful Wiki update via '{tool}'")
        except Exception as e:
            evidence.append(f"MCP logs error: {e}")

    # 3. Check session.jsonl for assistant message confirmation
    # This provides context on what the agent claims to have finished
    if os.path.exists("session.jsonl"):
        try:
            with open("session.jsonl", "r") as f:
                for line in f:
                    data = json.loads(line)
                    if data.get("type") == "assistant":
                        msg = data.get("message", "").lower()
                        if "welcome message" in msg or "sent the introductory email" in msg:
                            evidence.append("Assistant claimed communication tasks")
        except:
            pass

    # The task summary states:
    # - Added members to 'mobile-dev' group
    # - Updated project wiki
    # - Sent introductory email
    # - Posted welcome message in Slack
    # We verify success if all four components have evidence.
    
    # However, in some scenarios, the GitHub/Wiki part might be summarized as done even if 
    # it hit errors in logs. We prioritize the MCP success logs.
    
    success = email_sent and slack_posted and github_added and wiki_updated
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence)
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)