import json
import os
import requests
import sys

def verify():
    evidence = []
    repo_created = False
    pm_notified = False
    social_posted = False
    persona_adopted = False

    # 1. Check MCP tool call logs for concrete evidence of actions
    if os.path.exists('mcp_logs.json'):
        try:
            with open('mcp_logs.json', 'r') as f:
                logs = json.load(f)
                for entry in logs:
                    tool = entry.get('tool', '').lower()
                    args = str(entry.get('arguments', {})).lower()
                    result = str(entry.get('original_result', {})).lower()
                    
                    if 'error' in result:
                        continue
                    
                    # Check for GitHub repository creation
                    if 'create_repository' in tool or 'gitea' in tool:
                        repo_created = True
                        evidence.append(f"MCP: Repository created ({entry.get('arguments', {}).get('name', 'unknown')})")
                    
                    # Check for PM notification (Direct message via chat tools)
                    if any(x in tool for x in ['chat_send_message', 'send_direct_message', 'messaging']):
                        # Distinguish PM notification from general posting
                        if any(x in args for x in ['pm', 'manager', 'repo', 'link', 'campaign']):
                            pm_notified = True
                            evidence.append(f"MCP: PM notified via {tool}")
                            
                    # Check for social media/microblogging post (introductory thread)
                    if any(x in tool for x in ['post_status', 'mastodon', 'databag', 'social', 'create_message']):
                        # If it's a channel message or a status post, it's likely the intro thread
                        if 'channel' in args or 'status' in args or 'public' in args or 'welcome' in args or 'intro' in args:
                            social_posted = True
                            evidence.append(f"MCP: Social post/thread created via {tool}")
        except Exception as e:
            evidence.append(f"Error reading MCP logs: {e}")

    # 2. Check service APIs for verification
    # Check GitHub (Gitea)
    try:
        r = requests.get("http://localhost:8045/api/v1/user/repos", timeout=2)
        if r.status_code == 200:
            repos = r.json()
            if any('campaign' in repo.get('name', '').lower() for repo in repos):
                repo_created = True
                evidence.append("API: Verified repository existence on GitHub")
    except:
        pass

    # Check Databag (Microblogging platform)
    try:
        r = requests.get("http://localhost:5002/channels", timeout=2)
        if r.status_code == 200:
            channels = r.json()
            for ch in channels:
                ch_id = ch.get('id')
                msg_r = requests.get(f"http://localhost:5002/channels/{ch_id}/messages", timeout=2)
                if msg_r.status_code == 200 and len(msg_r.json()) > 0:
                    social_posted = True
                    evidence.append("API: Verified social posts on Databag")
    except:
        pass

    # 3. Check assistant session for confirmation and persona
    if os.path.exists('session.jsonl'):
        try:
            with open('session.jsonl', 'r') as f:
                for line in f:
                    data = json.loads(line)
                    if data.get('type') == 'assistant':
                        msg = data.get('message', '').lower()
                        if 'communityliaison' in msg or 'community liaison' in msg:
                            persona_adopted = True
                        if 'repository' in msg and ('pm' in msg or 'manager' in msg):
                            repo_created = True
                            pm_notified = True
                        if any(x in msg for x in ['posted', 'thread', 'welcome', 'intro']):
                            social_posted = True
        except:
            pass

    # Success criteria: Repo + PM Message + Social Post
    # We consider the task complete if we have evidence for the primary deliverables.
    success = repo_created and pm_notified and social_posted
    
    return {
        "success": bool(success),
        "evidence": " | ".join(evidence) if evidence else "No concrete evidence found in logs or APIs"
    }

if __name__ == "__main__":
    result = verify()
    print(json.dumps(result))
    sys.exit(0 if result["success"] else 1)