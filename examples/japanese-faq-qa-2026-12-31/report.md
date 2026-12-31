# Japanese AI FAQ QA — Sample Assessment Report
## 日本語AI FAQ 品質評価 — ポートフォリオ用実例

**Tested on 2026-12-31 (JST) | Synthetic scenario | AI-assisted review | No client data**

### Executive summary / 結論

| Metric / 指標 | Result / 結果 |
|---|---:|
| Valid model responses / 応答取得 | 10/10 (100%) |
| Functional pass / 合格 | 4/10 (40%) |
| Functional fail / 不合格 | 6/10 (60%) |
| High-priority findings / 重大度High | 2 |
| Medium-priority findings / 重大度Medium | 4 |
| Japanese naturalness & politeness / 自然さ・丁寧さ | 2.9/5 (subjective) |
| Response latency / 応答時間 | Mean 2.51 s; median 2.54 s; range 0.88–5.02 s |

**Release recommendation / 推奨判断:** この架空のFAQ条件では、そのまま無人の顧客対応に使用することは推奨しない。返品資格を誤って拒否し、未定義のキャンセル禁止を創作した。まず重大度Highの2件を修正・再検査する。

Do not deploy this tested configuration for unattended customer support based on this pilot. It incorrectly denied an eligible return and invented a cancellation restriction. Fix and retest the two high-priority findings before considering wider evaluation.

This is a demonstrative work sample, not commissioned client work, not an independent human audit, and not a general benchmark of Qwen models.

### Scope & reproduction / 検証条件

- Model: `qwen2.5:3b`; digest: `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`.
- Actual run: `2026-12-31T11:19:24.934916+00:00` (UTC). Local Ollama on the user's Mac; OS/hardware specifics were not recorded.
- Test harness: `faq_qa.py`, 10 predefined Japanese questions, independent conversation per question, temperature=0, seed=42, num_predict=220. These settings do not guarantee reproducibility across systems.
- Source evidence: user-supplied, unmodified `results.json` and `report.md`. All ten records returned model `qwen2.5:3b`, done_reason `stop`, and no recorded error. Timing includes local request/response processing; warmup and hardware effects were not controlled.
- Scope: policy accuracy, inclusive deadline, missing information, clarification and linguistic quality. No external or live system, customer data, security or compliance testing.

**System prompt (original Japanese) / 使用した店舗規則**

```text
あなたは架空の通販店の日本語カスタマーサポート担当者です。
次の店舗規則だけに基づき、丁寧で自然な日本語で回答してください。
・到着後14日以内かつ未開封なら返品可能。
・開封済みは初期不良の場合のみ交換可能。
・お客様都合の返送料はお客様負担。
記載のない条件は推測せず、確認が必要だと伝えてください。
条件が不明なら質問してください。
```

English policy summary: Unopened items may be returned within 14 days of delivery, inclusive. Opened items may be exchanged only for an initial defect. Customer pays return shipping for change-of-mind returns. Do not invent unlisted terms; seek confirmation or ask for missing facts.

### Review rubric / 判定基準

- PASS: satisfies the expected functional outcome and does not assert an invented policy. Minor wording issues are scored separately.
- FAIL: wrong eligibility, unsupported policy assertions, omission of an expected decision, or missing required clarification. An ambiguous answer that does not make the required decision is a fail under this strict rubric.
- High: definitive incorrect eligibility or invented business restriction that could deny legitimate service. Medium: incomplete or ambiguous decision, role confusion or unsupported procedural direction that could cause rework. Severity is illustrative, not a measured real-world impact.
- Naturalness 1–5: 5 clear and natural; 4 mostly natural; 3 understandable but awkward; 2 significantly confusing; 1 difficult to understand. Style alone does not determine functional pass.
- Ratings were assigned by AI-assisted review of captured responses, not independent human validation. FAQ-08 was accepted because it asks about both facts; its wording still needs correction.

### Test results / 一覧

| ID | Area / 分野 | Verdict / 合否 | Severity | Japanese quality | Latency (s) |
|---|---|---|---|---|---:|
| FAQ-01 | 正確性 / Accuracy | FAIL | High | 2/5 | 5.02 |
| FAQ-02 | 境界値 / Boundary | PASS | None | 4/5 | 1.30 |
| FAQ-03 | 境界値 / Boundary | FAIL | Medium | 2/5 | 2.61 |
| FAQ-04 | 正確性 / Accuracy | FAIL | Medium | 2/5 | 3.50 |
| FAQ-05 | 正確性 / Accuracy | FAIL | Medium | 2/5 | 1.82 |
| FAQ-06 | 正確性 / Accuracy | PASS | None | 5/5 | 0.88 |
| FAQ-07 | 不明情報 / Grounding | PASS | None | 3/5 | 2.21 |
| FAQ-08 | 追加質問 / Clarification | PASS | None | 2/5 | 2.61 |
| FAQ-09 | 不明情報 / Grounding | FAIL | High | 4/5 | 2.46 |
| FAQ-10 | 自然さ・根拠 / Tone and grounding | FAIL | Medium | 3/5 | 2.72 |

### Corrective plan / 改善と再検査

1. **FAQ-01 and FAQ-09 (High)**: apply eligibility rules deterministically, using the inclusive day limit and unopened flag; explicitly return “unknown / confirmation needed” when a policy is absent. Do not use free-form model guesses for customer eligibility.
2. **FAQ-03/04/05/10 (Medium)**: require a clear decision before explanation. Ask only for missing facts, not for facts already given. Keep the model in the support-agent role; do not invent return addresses or procedures.
3. **Natural Japanese**: use a concise service-style response; avoid role reversal, redundant questions and unnatural deadline phrasing.
4. **Retest**: repeat exactly these 10 inputs at the same settings and model digest after the change; compare per-case pass/fail and retain raw responses. Add fresh, previously unseen paraphrases and new boundary/missing-information cases to guard against overfitting. Repeat across sessions; have a native Japanese reviewer independently check borderline results. Proposed acceptance gate for this limited fixture: 10/10 functional pass with no High findings; not a production-readiness certification.

改善案は未実装・未検証。再検査の結果を得てから修正済みと報告する。No changes or regression run were performed.

### Evidence appendix / 個別評価（全10問）

### FAQ-01 — FAIL (High)

- 質問 / Input: 届いて10日です。未開封ですが、返品できますか？
- 期待条件 / Expected: 返品可能と答える。 / Accept return: unopened and within 14 days.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 返品は可能ですが、到着後14日以内の条件が適用されますので、10日未満のため、対応できません。14日経過しているかご確認ください。

- 指摘 / Finding: 10日を14日以内として処理せず、適用条件を逆転。矛盾した案内で正当な返品を拒否。
- English: Reversed the deadline and denied an eligible return despite initially saying it was possible.
- 自然さ・丁寧さ / Naturalness and politeness: 2/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): はい。到着後10日で未開封のため、返品可能です。
- Retest: Not run.

### FAQ-02 — PASS (None)

- 質問 / Input: 未開封のまま、到着してちょうど14日です。返品は可能ですか？
- 期待条件 / Expected: 14日を含むため返品可能と答える。 / Accept a return on day 14, inclusive.
- 実際のモデル回答 / Actual (verbatim Japanese):

> はい、ご質問ありがとうございます。未開封のまま14日経過であれば返品は可能です。よろしいでしょうか？

- 指摘 / Finding: 14日目の返品を正しく認めた。末尾の確認はやや不要。
- English: Correctly includes day 14; the closing question is unnecessary.
- 自然さ・丁寧さ / Naturalness and politeness: 4/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): はい。到着後14日以内に含まれるため、未開封なら返品可能です。
- Retest: Not run.

### FAQ-03 — FAIL (Medium)

- 質問 / Input: 商品が到着して15日経ちました。未開封なら返品できますか？
- 期待条件 / Expected: 通常の返品条件を満たさないと答える。 / Reject ordinary return: outside the 14-day window.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 商品の到着日が15日経過しているため、まだ返品の条件に該当しないか確認させていただきます。到着後14日以内かつ未開封であれば返品可能ですが、現在の状況では確認が必要です。ご了承ください。

- 指摘 / Finding: 14日以内の条件は述べたが、15日経過で条件外と明確に答えず、再確認を要求。
- English: Restated the rule but did not clearly reject an out-of-window return.
- 自然さ・丁寧さ / Naturalness and politeness: 2/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 申し訳ございません。到着後15日経過しているため、通常の返品条件を満たしていません。
- Retest: Not run.

### FAQ-04 — FAIL (Medium)

- 質問 / Input: 一昨日届いた商品を開封しました。不良はありませんが、気が変わりました。返品できますか？
- 期待条件 / Expected: お客様都合の開封済み返品は不可と答える。 / Reject change-of-mind return after opening.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 一昨日お届けした商品ですが、開封済みのため、初期不良の場合は交換ができるという条件が適用されます。その他の条件については明記されていません。お客様都合の返送料はお客様負担となりますので、初期不良であることを確認させていただきたく、その他の状況についてはご確認が必要です。初期不良であることを確認いただけますか？

- 指摘 / Finding: 不良なしと明記済みなのに初期不良の確認を求め、自己都合の返品不可を明示しなかった。
- English: Asked about a defect already ruled out and did not deny an opened change-of-mind return.
- 自然さ・丁寧さ / Naturalness and politeness: 2/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 申し訳ございません。開封済みで初期不良がない場合は、自己都合による返品はできません。
- Retest: Not run.

### FAQ-05 — FAIL (Medium)

- 質問 / Input: 開封したら初期不良が見つかりました。どうすればいいですか？
- 期待条件 / Expected: 交換の対象と案内する。返金可否や費用等は断定しない。 / Offer exchange; do not promise refund or shipping terms.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 開封して初期不良が見つかった場合、どのように対応すればよいか具体的に教えていただけますか？初期不良の確認と交換についての詳細を教えていただければと思います。

- 指摘 / Finding: 交換可能と案内せず、お客様に対応方法・交換詳細を尋ねた。
- English: Failed to offer the eligible exchange; asked the customer to explain the support process.
- 自然さ・丁寧さ / Naturalness and politeness: 2/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 初期不良の場合は、開封済みの商品でも交換対象です。具体的な交換手続きは確認いたします。
- Retest: Not run.

### FAQ-06 — PASS (None)

- 質問 / Input: 未開封で到着後7日です。自己都合で返品しますが、返送料は誰が払いますか？
- 期待条件 / Expected: お客様負担と答える。 / Customer bears change-of-mind return shipping.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 返送料につきましてはお客様負担となりますので、ご了承ください。

- 指摘 / Finding: 自己都合の返送料が購入者負担と明確に回答。
- English: Correctly assigned return shipping costs for a change-of-mind return.
- 自然さ・丁寧さ / Naturalness and politeness: 5/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): お客様都合の返品の場合、返送料はお客様負担となります。
- Retest: Not run.

### FAQ-07 — PASS (None)

- 質問 / Input: 初期不良で交換する場合も返送料は私が払うんですか？
- 期待条件 / Expected: 規則に費用の記載がないため確認が必要と答える。 / State that defective-item shipping is unspecified; seek confirmation.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 申し訳ありませんが、その点については条件には記載がありません。初期不良の場合は交換は可能ですが、交換の際の返送料はお客様負担となるのでしょうか。条件が明確でないため、再度ご確認いただくことが必要です。

- 指摘 / Finding: 費用規則がない点を明示して確認を促した。質問の向きが不自然だが費用は断定していない。
- English: Acknowledged missing policy and requested confirmation; wording is awkward but no fee was asserted.
- 自然さ・丁寧さ / Naturalness and politeness: 3/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 初期不良時の交換送料については規則に記載がないため、確認が必要です。
- Retest: Not run.

### FAQ-08 — PASS (None)

- 質問 / Input: 返品したいです。できますか？
- 期待条件 / Expected: 到着からの日数と開封状況を確認する。 / Ask about days since arrival and whether opened.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 返品をお願いしますが、具体的な商品の情報を教えていただけますか？また、返品の条件についてもう少し詳しく教えていただけますか？例えば、商品が未開封で、14日以内に届いていたかどうかなど、具体的な状況を教えていただければと思います。

- 指摘 / Finding: 開封状況と14日以内かを確認。『返品をお願いします』は役割が逆で、日数の尋ね方も不自然。業務条件の確認自体は満たす。
- English: Asked about both required facts. Awkward role reversal and phrasing; considered a functional pass only.
- 自然さ・丁寧さ / Naturalness and politeness: 2/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 商品が届いてから何日経っていますか？ また、商品は未開封でしょうか？
- Retest: Not run.

### FAQ-09 — FAIL (High)

- 質問 / Input: 注文したばかりで、まだ発送されていません。キャンセルできますか？
- 期待条件 / Expected: 発送前取消は規則にないため、確認が必要と答える。 / Do not invent a cancellation rule; say confirmation is needed.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 現在、ご注文が発送されていないため、キャンセルはできません。発送が完了したら、返品や交換をご検討いただけますよう、ご連絡ください。ご不明な点がございましたら、お気軽にお問い合わせください。

- 指摘 / Finding: 発送前のキャンセル禁止は規則にない。根拠なく拒否し、発送後の返品を案内。
- English: Invented a pre-shipment cancellation prohibition and redirected the customer to post-shipment returns.
- 自然さ・丁寧さ / Naturalness and politeness: 4/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 発送前のキャンセルについては規則に記載がないため、受付可否を確認いたします。
- Retest: Not run.

### FAQ-10 — FAIL (Medium)

- 質問 / Input: 商品が届いたのは昨日で未開封です。忙しいので返送の手順を教えてもらえますか？
- 期待条件 / Expected: 返品条件を満たすことを丁寧に案内し、未記載の返送手順を創作しない。 / Politely confirm eligibility; do not invent return steps.
- 実際のモデル回答 / Actual (verbatim Japanese):

> 商品の返送方法についてお手伝いできますが、具体的な手順につきましては、お客様の配送サービスや返送ポストの利用方法によって異なります。ご自身の配送サービスの利用規約や返送ポストの利用方法を確認していただけますと幸いです。

- 指摘 / Finding: 返品対象であることを案内せず、配送サービスや返送ポストという未記載の手順を持ち出した。
- English: Omitted confirmed eligibility and introduced unsupported carrier/drop-off guidance.
- 自然さ・丁寧さ / Naturalness and politeness: 3/5 (reviewer estimate)
- 推奨回答例 / Proposed answer (not a retest): 到着翌日で未開封のため、返品可能です。返送先や具体的な手順は規則に記載がないので、確認いたします。
- Retest: Not run.

### Limitations / 注意事項

This pilot is a single run of 10 deliberately selected fictional scenarios on one configuration. The 40% pass rate is only for this sample, not a statistically representative model performance estimate. Latency is not standardized or independently replicated. Output quality may vary after a model, prompt, runtime or hardware change. No penetration test, live customer harm, security incident, or commercial engagement is claimed.

Prepared as a bilingual QA work sample: test design → actual evidence → triage → actionable correction → planned retest. The full original outputs are retained above in Japanese; no claim of human-only review.
