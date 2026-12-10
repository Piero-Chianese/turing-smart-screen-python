import os
import json
import time
from typing import Dict, Any, List

BRAIN_ROOT = r"C:\Users\Piero\.gemini\antigravity\brain"
CONVERSATION_DB = r"C:\Users\Piero\.gemini\antigravity\conversation_summaries.db"


class UsageScanner:
    """
    Scans Antigravity telemetry logs to extract AI model token consumption:
    Input tokens, Output tokens, Context Cache hits, and per-conversation breakdown.
    """

    @staticmethod
    def get_token_usage() -> Dict[str, Any]:
        now = time.time()
        stats_today = {'calls': 0, 'in': 0, 'out': 0, 'cache': 0}
        stats_week = {'calls': 0, 'in': 0, 'out': 0, 'cache': 0}
        stats_total = {'calls': 0, 'in': 0, 'out': 0, 'cache': 0}
        conv_stats = []

        if not os.path.isdir(BRAIN_ROOT):
            return {
                'today': stats_today,
                'week': stats_week,
                'total': stats_total,
                'conversations': []
            }

        # Query titles from DB if available
        titles_map = {}
        if os.path.isfile(CONVERSATION_DB):
            try:
                import sqlite3
                con = sqlite3.connect(f"file:{CONVERSATION_DB}?mode=ro", uri=True, timeout=2.0)
                cur = con.cursor()
                for cid, title in cur.execute("SELECT conversation_id, title FROM conversation_summaries;"):
                    if title and title.strip():
                        titles_map[cid] = title.strip()
                con.close()
            except Exception:
                pass

        for cid in os.listdir(BRAIN_ROOT):
            full_d = os.path.join(BRAIN_ROOT, cid)
            if not os.path.isdir(full_d) or len(cid) != 36:
                continue
            t_file = os.path.join(full_d, '.system_generated', 'logs', 'transcript.jsonl')
            if not os.path.exists(t_file):
                continue
            
            mtime = os.path.getmtime(t_file)
            age = now - mtime
            
            c_in, c_out, c_cache, c_calls = 0, 0, 0, 0
            try:
                with open(t_file, 'r', encoding='utf-8', errors='ignore') as f:
                    for line in f:
                        if 'input_tokens' in line or 'output_tokens' in line:
                            try:
                                d = json.loads(line)
                                in_t = d.get('input_tokens') or 0
                                out_t = d.get('output_tokens') or 0
                                cache_t = d.get('cache_read_tokens') or 0
                                if in_t or out_t or cache_t:
                                    c_calls += 1
                                    c_in += in_t
                                    c_out += out_t
                                    c_cache += cache_t
                            except Exception:
                                pass
            except Exception:
                pass

            if c_calls > 0:
                stats_total['calls'] += c_calls
                stats_total['in'] += c_in
                stats_total['out'] += c_out
                stats_total['cache'] += c_cache

                if age < 86400 * 7:
                    stats_week['calls'] += c_calls
                    stats_week['in'] += c_in
                    stats_week['out'] += c_out
                    stats_week['cache'] += c_cache

                if age < 86400:
                    stats_today['calls'] += c_calls
                    stats_today['in'] += c_in
                    stats_today['out'] += c_out
                    stats_today['cache'] += c_cache
                    title = titles_map.get(cid, f"Session {cid[:8]}")
                    conv_stats.append({
                        'cid': cid,
                        'title': title,
                        'calls': c_calls,
                        'in': c_in,
                        'out': c_out,
                        'cache': c_cache,
                        'mtime': mtime
                    })

        conv_stats.sort(key=lambda x: x['in'] + x['out'] + x['cache'], reverse=True)

        return {
            'today': stats_today,
            'week': stats_week,
            'total': stats_total,
            'conversations': conv_stats[:4]
        }
