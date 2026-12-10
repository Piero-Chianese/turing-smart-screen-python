import os
import sqlite3
import json
import time
from typing import List, Dict, Any, Optional
from library.log import logger

CONVERSATION_DB = r"C:\Users\Piero\.gemini\antigravity\conversation_summaries.db"
BRAIN_ROOT = r"C:\Users\Piero\.gemini\antigravity\brain"


class AgentScanner:
    """
    Scans Antigravity's conversation SQLite database and brain transcripts
    to extract real-time activity across multiple concurrent chats and subagents.
    """

    @staticmethod
    def get_recent_conversations(limit: int = 4) -> List[Dict[str, Any]]:
        if not os.path.isfile(CONVERSATION_DB):
            return []

        conversations = []
        try:
            # Open SQLite in read-only mode to avoid locking Antigravity
            uri = f"file:{CONVERSATION_DB}?mode=ro"
            con = sqlite3.connect(uri, uri=True, timeout=2.0)
            cur = con.cursor()
            
            # Fetch most recently active conversations
            query = """
                SELECT conversation_id, title, status, not_fully_idle, step_count, last_modified_time
                FROM conversation_summaries
                ORDER BY last_modified_time DESC
                LIMIT ?;
            """
            rows = cur.execute(query, (limit,)).fetchall()
            con.close()

            for cid, title, status, not_idle, steps, last_mod in rows:
                c_data = AgentScanner._enrich_conversation_data(cid, title, status, not_idle, steps, last_mod)
                conversations.append(c_data)

        except Exception as e:
            logger.warning(f"Error querying conversation summaries: {e}")

        return conversations

    @staticmethod
    def _enrich_conversation_data(cid: str, title: str, status: str, not_idle: int, steps: int, last_mod: str) -> Dict[str, Any]:
        display_title = title if title and title.strip() else f"Session {cid[:8]}"
        is_running = bool(not_idle) or ("RUNNING" in str(status).upper())

        # Subagents count & list
        subagents = []
        sub_dir = os.path.join(BRAIN_ROOT, cid, ".system_generated", "subagents")
        if os.path.isdir(sub_dir):
            try:
                for sf in os.listdir(sub_dir):
                    if sf.endswith(".json"):
                        with open(os.path.join(sub_dir, sf), "r", encoding="utf-8") as f:
                            s_info = json.load(f)
                            desc = s_info.get("subagentDescriptor", {})
                            subagents.append({
                                "role": desc.get("role", "Subagent"),
                                "typeName": desc.get("typeName", "subagent"),
                                "state": s_info.get("state", "ALIVE")
                            })
            except Exception:
                pass

        # Parse transcript tail for active tool & summary
        last_tool = None
        last_summary = None
        t_file = os.path.join(BRAIN_ROOT, cid, ".system_generated", "logs", "transcript.jsonl")
        if os.path.isfile(t_file):
            try:
                file_size = os.path.getsize(t_file)
                read_len = min(file_size, 8192)
                with open(t_file, "rb") as f:
                    f.seek(file_size - read_len)
                    lines = [l for l in f.read().decode("utf-8", errors="ignore").split("\n") if l.strip()]

                for l in reversed(lines):
                    try:
                        d = json.loads(l)
                        tool_calls = d.get("tool_calls")
                        if tool_calls and len(tool_calls) > 0:
                            tc = tool_calls[0]
                            last_tool = tc.get("name")
                            args = tc.get("args", {})
                            summary = args.get("toolSummary") or args.get("CommandLine") or args.get("Path") or args.get("query") or ""
                            if isinstance(summary, str):
                                summary = summary.strip("\"'")
                                # If it's a long path, keep basename or end
                                if "\\" in summary or "/" in summary:
                                    summary = summary.replace("\\", "/").split("/")[-1]
                            last_summary = summary
                            break
                    except Exception:
                        pass
            except Exception:
                pass

        return {
            "cid": cid,
            "title": display_title,
            "is_running": is_running,
            "steps": steps or 0,
            "subagents": subagents,
            "subagent_count": len(subagents),
            "last_tool": last_tool,
            "last_summary": last_summary,
            "last_mod": last_mod
        }
