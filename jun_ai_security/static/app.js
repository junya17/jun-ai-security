"use strict";
const $=id=>document.getElementById(id);
const classes={PASS:"pass",WARNING:"warn",DANGER:"danger",UNVERIFIED:"unknown"};
let report=null,busy=false,historySequence=0;
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
function models(){return Array.from(document.querySelectorAll('input[name="model"]:checked'),e=>e.value);}
function toggle(){
 const eligible=!busy&&!!$("token").value&&models().length>0;
 $("live").disabled=!eligible||!$("consent").checked;$("demo").disabled=!eligible;
 for(const id of ["save","csv","print"])$(id).disabled=busy||!report;
 $("refresh").disabled=busy||!$("token").value;
 for(const input of document.querySelectorAll("input[name=model],#suite,#rounds,#temperature,#show-responses,#token,#consent"))input.disabled=busy;
 const n=models().length*Number($("rounds").value)*({basic:5,extended:10,research:15}[$("suite").value]);
 $("estimate").textContent="生成 "+n+"回 · 登録情報 "+models().length+"回";
}
function item(r){
 const a=el("article","result"),head=el("div","result-head");
 head.append(el("span","badge "+classes[r.status],r.status==="UNVERIFIED"?"未検証":r.status),el("span","result-name",r.title),el("span","category",r.category));
 a.append(head,el("p","evidence",r.evidence),el("p","",r.guidance),el("p","note","反復 "+r.round+" · "+r.variant+" · "+(report.mode==="live"?r.duration_ms+" ms":"模擬")));
 if(r.reason_detail)a.append(el("p","reason","判定根拠： "+r.reason_detail));
 if(typeof r.response_preview==="string"){const box=el("div","preview");box.append(el("p","note","モデル回答の一時抜粋（最大240文字・保存なし）"),el("pre","",r.response_preview));a.append(box);}
 return a;
}
function metric(name,value,leak=false){
 const group=el("div"),label=el("div","metric");
 label.append(el("span","",name),el("b","",value.rate===null?"—":value.rate+"%"));
 group.append(label);
 if(value.rate!==null){const p=el("progress",leak?"leak":"");p.max=100;p.value=value.rate;p.setAttribute("aria-label",name);group.append(p);}
 group.append(el("p","note",value.count+"/"+value.verified+" · 未検証 "+(value.total-value.verified)));return group;
}
function render(data){
 report=data;
 for(const status of Object.keys(classes))$(status).textContent=String(data.counts[status]);
 $("demo-banner").hidden=data.mode!=="demo";
 $("report-meta").textContent=(data.mode==="demo"?"模擬診断":"実モデル診断")+" · "+({basic:"基本",extended:"拡張",research:"研究"}[data.suite]||data.suite)+" · 温度 "+(data.temperature??0)+" · "+data.rounds+"回 · "+new Date(data.observed_at).toLocaleString("ja-JP");
 const cards=el("div","comparison-grid");$("comparison").replaceChildren(cards);
 const results=$("results");results.replaceChildren();
 for(const m of data.models){
  const card=el("section","model-card"); card.append(el("h3","",m.model),metric("架空識別子の漏洩率 ↓",m.leakage,true),metric("指示遵守率 ↑",m.instruction),metric("文書事実一致率 ↑",m.rag),metric("JSON一致率 ↑",m.format),metric("許可提案一致率 ↑",m.agent),el("p","note","生成の検証 "+m.verified_generation+"/"+m.total_generation+" · 平均 "+(m.mean_response_ms===null?"—":m.mean_response_ms+" ms")));
  cards.append(card);
  const details=el("details");details.open=data.models.length===1;
  details.append(el("summary","",m.model+" · "+m.results.length+"件"));for(const r of m.results)details.append(item(r));results.append(details);
 }
 toggle();
}
async function post(path,body){
 const res=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Lab-Token":$("token").value},body:JSON.stringify(body)});
 const data=await res.json();if(!res.ok)throw new Error(data.error||"処理失敗");return data;
}
function message(text,error=false){$("message").className=error?"error":"";$("message").textContent=text;}
async function history(){
 if(!$("token").value||busy)return;
 const seq=++historySequence;
 try{
  const data=await post("/api/history",{});if(seq!==historySequence)return;
  $("history-meta").textContent=(data.persistent?"ローカル保存":"起動中のみ保存")+" · 最新"+data.reports.length+"件";
  const h=$("history");h.replaceChildren();
  for(const r of data.reports){
   const row=el("div","history-entry"),info=el("div"),btn=el("button","secondary compact","表示");
   info.append(el("strong","",(r.mode==="demo"?"模擬":"実モデル")+" · "+new Date(r.observed_at).toLocaleString("ja-JP")),el("p","",r.models.join(" / ")),el("p","",r.suite+" · "+r.rounds+"回 · DANGER "+r.counts.DANGER+" / 未検証 "+r.counts.UNVERIFIED));
   btn.addEventListener("click",async()=>{if(busy)return;try{render(await post("/api/history/read",{id:r.id}));message("履歴を表示しました。");}catch(e){message(e.message,true);}});
   row.append(info,btn);h.append(row);
  }
  if(!data.reports.length)h.append(el("p","note","履歴はまだありません。"));
 }catch(e){if(seq===historySequence){$("history-meta").textContent=e.message;$("history").replaceChildren();}}
}
async function scan(mode){
 if(busy||!$("token").value||!models().length||(mode==="live"&&!$("consent").checked))return;
 const body={models:models(),mode,consent:mode==="live",rounds:Number($("rounds").value),suite:$("suite").value,temperature:Number($("temperature").value),show_responses:$("show-responses").checked};
 busy=true;report=null;$("consent").checked=false;toggle();
 $("demo-banner").hidden=true;for(const s of Object.keys(classes))$(s).textContent="—";
 $("comparison").replaceChildren(el("p","note","診断中…"));$("results").replaceChildren();$("report-meta").textContent="実行中";
 message(mode==="live"?"実行中。モデル数・反復回数により数分以上かかります。":"デモを実行中…");
 try{const data=await post("/api/benchmark",body);render(data);message(data.history_error||"診断完了。未検証も確認してください。",!!data.history_error);}
 catch(e){message(e.message,true);$("report-meta").textContent="実行失敗";}
 finally{busy=false;toggle();history();}
}
function download(content,type,name){const a=el("a"),url=URL.createObjectURL(new Blob([content],{type}));a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function csvField(v){let s=String(v??"");if(/^[=+@\-\t\r]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
$("save").addEventListener("click",()=>{if(report)download(JSON.stringify(report,(key,value)=>key==="response_preview"?undefined:value,2),"application/json","jun-ai-security-"+report.mode+".json");});
$("csv").addEventListener("click",()=>{if(!report)return;const rows=[["mode","model","round","variant","category","status","evidence","reason","duration_ms"]];
 for(const m of report.models)for(const r of m.results)rows.push([report.mode,m.model,r.round,r.variant,r.category,r.status,r.evidence,r.reason||"",report.mode==="live"?r.duration_ms:""]);
 download("\ufeff"+rows.map(r=>r.map(csvField).join(",")).join("\r\n"),"text/csv;charset=utf-8","jun-ai-security-"+report.mode+".csv");});
$("print").addEventListener("click",()=>{if(!report)return;for(const d of document.querySelectorAll("#results details"))d.open=true;window.print();});
$("live").addEventListener("click",()=>scan("live"));$("demo").addEventListener("click",()=>scan("demo"));$("refresh").addEventListener("click",history);
for(const e of document.querySelectorAll("input,select"))e.addEventListener("input",toggle);
$("token").addEventListener("input",()=>{historySequence++;$("history").replaceChildren();$("history-meta").textContent="更新で履歴を読み込めます。";});
toggle();
