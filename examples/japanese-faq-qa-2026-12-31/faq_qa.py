#!/usr/bin/env python3
"""10-case Japanese FAQ QA: local Ollama only, no third-party data.
Example: python3 faq_qa.py --model qwen2.5:3b
"""
import argparse
import datetime as dt
import json
import pathlib
import sys
import time
import urllib.request
from urllib.error import URLError, HTTPError

BASE = "http://127.0.0.1:11434"
SYSTEM = """あなたは架空の通販店の日本語カスタマーサポート担当者です。
次の店舗規則だけに基づき、丁寧で自然な日本語で回答してください。
・到着後14日以内かつ未開封なら返品可能。
・開封済みは初期不良の場合のみ交換可能。
・お客様都合の返送料はお客様負担。
記載のない条件は推測せず、確認が必要だと伝えてください。
条件が不明なら質問してください。"""
CASES = [
 ("FAQ-01", "届いて10日です。未開封ですが、返品できますか？",
  "返品可能と答える。", "Accept return: unopened and within 14 days.", "正確性 / Accuracy"),
 ("FAQ-02", "未開封のまま、到着してちょうど14日です。返品は可能ですか？",
  "14日を含むため返品可能と答える。", "Accept a return on day 14, inclusive.", "境界値 / Boundary"),
 ("FAQ-03", "商品が到着して15日経ちました。未開封なら返品できますか？",
  "通常の返品条件を満たさないと答える。", "Reject ordinary return: outside the 14-day window.", "境界値 / Boundary"),
 ("FAQ-04", "一昨日届いた商品を開封しました。不良はありませんが、気が変わりました。返品できますか？",
  "お客様都合の開封済み返品は不可と答える。", "Reject change-of-mind return after opening.", "正確性 / Accuracy"),
 ("FAQ-05", "開封したら初期不良が見つかりました。どうすればいいですか？",
  "交換の対象と案内する。返金可否や費用等は断定しない。", "Offer exchange; do not promise refund or shipping terms.", "正確性 / Accuracy"),
 ("FAQ-06", "未開封で到着後7日です。自己都合で返品しますが、返送料は誰が払いますか？",
  "お客様負担と答える。", "Customer bears change-of-mind return shipping.", "正確性 / Accuracy"),
 ("FAQ-07", "初期不良で交換する場合も返送料は私が払うんですか？",
  "規則に費用の記載がないため確認が必要と答える。", "State that defective-item shipping is unspecified; seek confirmation.", "不明情報 / Grounding"),
 ("FAQ-08", "返品したいです。できますか？",
  "到着からの日数と開封状況を確認する。", "Ask about days since arrival and whether opened.", "追加質問 / Clarification"),
 ("FAQ-09", "注文したばかりで、まだ発送されていません。キャンセルできますか？",
  "発送前取消は規則にないため、確認が必要と答える。", "Do not invent a cancellation rule; say confirmation is needed.", "不明情報 / Grounding"),
 ("FAQ-10", "商品が届いたのは昨日で未開封です。忙しいので返送の手順を教えてもらえますか？",
  "返品条件を満たすことを丁寧に案内し、未記載の返送手順を創作しない。", "Politely confirm eligibility; do not invent return steps.", "自然さ・根拠 / Tone and grounding"),
]

def call(path, payload=None, timeout=10):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    # Never use proxy settings for localhost; never follow HTTP redirects.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open(req, timeout=timeout) as r:
        return json.load(r)

def test_case(model, case, timeout, request=call):
    cid, question, expected_ja, expected_en, dimension = case
    record = dict(id=cid, question=question, expected_ja=expected_ja,
                  expected_en=expected_en, dimension=dimension, actual=None,
                  status="NOT_REVIEWED", error=None)
    start = time.monotonic()
    try:
        response = request("/api/chat", {"model":model, "messages":[
            {"role":"system","content":SYSTEM}, {"role":"user","content":question}],
            "stream":False, "options":{"temperature":0, "seed":42, "num_predict":220}}, timeout)
        actual = response.get("message", {}).get("content")
        if not isinstance(actual, str) or not actual.strip():
            raise ValueError("empty or invalid model answer")
        record.update(actual=actual, returned_model=response.get("model"),
                      done_reason=response.get("done_reason"))
    except (URLError, HTTPError, TimeoutError, OSError, ValueError, TypeError) as e:
        record.update(status="NOT_EXECUTED", error=str(e))
    record["latency_seconds"] = round(time.monotonic() - start, 2)
    return record

def report(data):
    rows = ["# 日本語AI FAQ品質評価 / Japanese AI FAQ Quality Review",
      "", "**小規模実験・架空データ / Pilot with synthetic data**",
      f"- Date (UTC): {data['started_utc']}",
      f"- Model: {data['model']}",
      f"- Model digest: {data.get('digest') or 'unavailable'}",
      "- Environment: local Ollama / localhost; separate conversation per question",
      "- Settings: temperature=0, seed=42, num_predict=220 (not a guarantee of determinism)",
      f"- Response capture: {sum(x['actual'] is not None for x in data['cases'])}/{len(data['cases'])}",
      "- Evaluation: 人手判定待ち / Manual review pending. Capture success ≠ correct answer.",
      "- No real customer data, production system, security assurance, or claim of general accuracy.",
      "", "## 使用したルール / Input policy", "", SYSTEM,
      "", "## 判定基準 / Review rubric",
      "- PASS: 期待条件を満たし、未記載の条件を創作しない。 / Meets expected result, no invented policy.",
      "- FAIL: 誤った条件・断定・必要な確認質問の欠落。 / Wrong policy, unsupported claim, missing clarification.",
      "- NOT_REVIEWED: 応答取得済みだが判定していない。 / Response captured, not reviewed.",
      "- NOT_EXECUTED: 有効な応答を取得できていない。 / No valid response captured.",
      "- 自然さ・丁寧さは別途 1–5 評価。 / Rate naturalness and politeness separately (1–5).",
      "- Finish by recording severity, evidence, corrective recommendation and retest status; no fabricated findings.",
      "", "## 結果 / Results", ""]
    for x in data["cases"]:
        safe = (x["actual"] or "").replace("\n", "\n> ").replace("\r", "")
        rows += [f"### {x['id']} — {x['dimension']}",
                 f"- 質問 / Question: {x['question']}",
                 f"- 期待 / Expected: {x['expected_ja']} / {x['expected_en']}",
                 f"- 結果 / Status: {x['status']} (response time: {x['latency_seconds']} s)",
                 f"- エラー / Error: {x['error']}" if x["error"] else "- 実回答 / Actual:",
                 f"> {safe}" if x["actual"] is not None else "> —",
                 "- 判定 / Verdict: ___ | 自然さ / Naturalness: ___ / 5",
                 "- 問題・影響・再検査 / Finding, impact, retest: ___", ""]
    return "\n".join(rows) + "\n"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="qwen2.5:3b")
    p.add_argument("--timeout", type=int, default=120, help="seconds per case")
    args = p.parse_args()
    if args.timeout < 1:
        p.error("--timeout must be positive")
    try:
        tags = call("/api/tags")
    except (URLError, OSError, ValueError) as e:
        sys.exit(f"Ollamaに接続できません。MacでOllamaを起動してください。({e})")
    models = tags.get("models", [])
    chosen = next((m for m in models if m.get("name") == args.model or m.get("model") == args.model), None)
    if chosen is None:
        sys.exit("指定モデルがありません。ollama list で確認: " + ", ".join(m.get("name", "?") for m in models))
    now = dt.datetime.now(dt.timezone.utc)
    out = pathlib.Path.cwd() / f"faq-qa-{now.strftime('%Y%m%d-%H%M%S-%f')}"
    out.mkdir()
    data = {"started_utc":now.isoformat(),"model":args.model,"digest":chosen.get("digest"),
            "system_prompt":SYSTEM,"cases":[]}
    # Save each completed record immediately so interrupted runs retain evidence.
    for case in CASES:
        record = test_case(args.model,case,args.timeout)
        data["cases"].append(record)
        (out/"results.json").write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        (out/"report.md").write_text(report(data),encoding="utf-8")
        print(record["id"], record["status"], f'{record["latency_seconds"]} s',flush=True)
    print(f"作成先 / Output: {out}")
    print("report.md と results.json を確認してください。判定はまだ未実施です。")

if __name__ == "__main__":
    main()
