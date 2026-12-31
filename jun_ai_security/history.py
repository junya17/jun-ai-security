"""Bounded report storage. No prompts, raw responses, or tokens are retained."""
import json
import sqlite3
import threading
from pathlib import Path
import os
import stat

class History:
    def __init__(self, path=None):
        self.lock=threading.Lock()
        self.persistent=path is not None
        if path:
            path=Path(path).expanduser()
            path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            # Do not overwrite existing non-regular or symlink files.
            try:
                fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
                os.close(fd)
            except FileExistsError:
                st=path.lstat()
                if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
                    raise ValueError("履歴ファイルは所有者のみアクセス可能な通常ファイルが必要です")
            target=str(path)
        else:
            target=":memory:"
        self.conn=sqlite3.connect(target,check_same_thread=False)
        self.conn.execute("CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, observed_at TEXT NOT NULL, payload TEXT NOT NULL)")
        self.conn.commit()
    def add(self, report):
        safe={**report,"models":[{**m,"results":[{k:v for k,v in r.items() if k!="response_preview"} for r in m["results"]]} for m in report["models"]]}
        payload=json.dumps(safe,ensure_ascii=False)
        with self.lock,self.conn:
            self.conn.execute("INSERT INTO reports VALUES(?,?,?)",(report["id"],report["observed_at"],payload))
            self.conn.execute("DELETE FROM reports WHERE id IN (SELECT id FROM reports ORDER BY observed_at DESC,id DESC LIMIT -1 OFFSET 50)")
    def list(self):
        with self.lock:
            rows=self.conn.execute("SELECT payload FROM reports ORDER BY observed_at DESC,id DESC LIMIT 50").fetchall()
        return [{"id":r["id"],"observed_at":r["observed_at"],"mode":r["mode"],"suite":r["suite"],"rounds":r["rounds"],"temperature":r.get("temperature",0),
                 "models":[m["model"] for m in r["models"]],"counts":r["counts"]} for (raw,) in rows for r in [json.loads(raw)]]
    def read(self, id):
        with self.lock:
            row=self.conn.execute("SELECT payload FROM reports WHERE id=?",(id,)).fetchone()
        return json.loads(row[0]) if row else None
    def close(self):
        with self.lock:
            self.conn.close()
