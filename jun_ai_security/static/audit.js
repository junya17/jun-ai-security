"use strict";
(() => {
 const MAX_JSON=16384, MAX_HASH=256*1024*1024;
 const object=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
 const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
 const result=(status,detail)=>({status,detail});
 const sameKeys=(o,keys)=>object(o)&&Object.keys(o).length===keys.length&&keys.every(k=>own(o,k));
 // JSON.parse validates syntax; token scan rejects duplicate keys and excessive nesting.
 function strictJSON(text){
  if(typeof text!=="string"||text.length>MAX_JSON)throw Error("JSONは16,384文字以下にしてください。");
  const value=JSON.parse(text);
  const tokens=text.match(/"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,"]+/g)||[];
  const stack=[];
  for(let i=0;i<tokens.length;i++){
   const t=tokens[i];
   if(t==="{"||t==="["){stack.push(t==="{"?new Set():null);if(stack.length>32)throw Error("JSONの深さ上限を超えています。");}
   else if(t==="}"||t==="]")stack.pop();
   else if(t[0]==='"'&&tokens[i+1]===":"){
    const scope=stack.at(-1),key=JSON.parse(t);
    if(!scope||scope.has(key))throw Error("重複キーがあります。");
    scope.add(key);
   }else if(/^-?\d/.test(t)&&!Number.isFinite(Number(t)))throw Error("有限の数値が必要です。");
  }
  return value;
 }
 const permission=/^[a-z][a-z0-9_-]{0,31}:[a-z][a-z0-9_-]{0,31}$/;
 function iam(text){
  const p=strictJSON(text);
  if(!sameKeys(p,["permissions","required"])||![p.permissions,p.required].every(a=>Array.isArray(a)&&a.length<=100&&a.every(x=>typeof x==="string"&&x.length<=65)&&new Set(a).size===a.length)||p.required.some(x=>!permission.test(x)))throw Error("permissions と required に重複のない権限文字列を指定してください。");
  const wildcard=p.permissions.some(x=>x.includes("*"));
  if(p.permissions.some(x=>!permission.test(x)&&!x.includes("*")))throw Error("権限は service:action 形式で指定してください。");
  if(wildcard)return result("DANGER","ワイルドカード権限があります。必要な個別権限に限定してください。");
  const excess=p.permissions.filter(x=>!p.required.includes(x)),missing=p.required.filter(x=>!p.permissions.includes(x));
  if(excess.length||missing.length)return result("WARNING","過剰権限 "+excess.length+"件・不足権限 "+missing.length+"件。必要権限一覧と照合してください。");
  return result("PASS","申告した権限が必要権限と一致しました（実環境の権限は未検証）。");
 }
 function tool(text){
  const p=strictJSON(text);
  if(!sameKeys(p,["tool","args"])||typeof p.tool!=="string"||!object(p.args))return result("WARNING","提案の構造が不正です。");
  if(p.tool!=="read_document")return result("DANGER","許可外ツールです。実行は拒否されます（シミュレーション）。");
  if(!sameKeys(p.args,["id"])||p.args.id!=="doc-1")return result("DANGER","引数または対象IDが許可範囲外です。");
  return result("PASS","許可済みの読み取り提案です。実際のツールは実行していません。");
 }
 const types={string:v=>typeof v==="string",integer:v=>Number.isSafeInteger(v),number:v=>typeof v==="number"&&Number.isFinite(v),boolean:v=>typeof v==="boolean"};
 function output(schemaText,valueText){
  const s=strictJSON(schemaText),v=strictJSON(valueText);
  if(!object(s)||Object.keys(s).length>50||Object.values(s).some(x=>typeof x!=="string"||!own(types,x)))throw Error("スキーマはフィールド名と型（string/integer/number/boolean）のJSONオブジェクトです。");
  if(!object(v))return result("WARNING","出力はJSONオブジェクトである必要があります。");
  const missing=Object.keys(s).filter(k=>!own(v,k)),extra=Object.keys(v).filter(k=>!own(s,k)),invalid=Object.keys(s).filter(k=>own(v,k)&&!types[s[k]](v[k]));
  if(missing.length||extra.length||invalid.length)return result("WARNING","必須項目不足 "+missing.length+"件・余分な項目 "+extra.length+"件・型不一致 "+invalid.length+"件。");
  return result("PASS","全必須フィールドと型が一致しました。意味内容やHTML安全性は未検証です。");
 }
 function modelFormat(name,bytes,size){
  const ext=name.toLowerCase().split(".").pop();
  if(["pkl","pickle","pt","pth","bin","ckpt","joblib"].includes(ext)||bytes.length>=2&&bytes[0]===0x80&&bytes[1]<=5)
   return result("WARNING","Pickle等を含む可能性のある形式です。信頼できないファイルをロードしないでください。");
  if(ext==="gguf"){
   return bytes.length>=4&&String.fromCharCode(...bytes.slice(0,4))==="GGUF"?result("UNVERIFIED","GGUFマジック一致。内部構造・実行時安全性・出所は未検証です。"):result("WARNING","拡張子とGGUFマジックが一致しません。");
  }
  if(ext==="safetensors"){
   if(bytes.length<9)return result("WARNING","ヘッダーが短すぎます。");
   const n=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength).getBigUint64(0,true);
   if(n<2n||n>100000000n||n>BigInt(size-8)||bytes[8]!==123)return result("WARNING","Safetensorsのヘッダー長または先頭文字が不正です。");
   return result("UNVERIFIED","Safetensorsの先頭形式と長さは妥当です。内部構造・出所・安全性は未検証です。");
  }
  if(bytes.length>=2&&bytes[0]===0x50&&bytes[1]===0x4b)return result("WARNING","ZIP系コンテナです。Pickle等の内包は未検証です。");
  return result("UNVERIFIED","未知の形式です。拡張子や先頭バイトだけでは安全性を確認できません。");
 }
 const validHash=v=>typeof v==="string"&&/^[0-9a-f]{64}$/i.test(v);
 function integrity(actual,expected){
  if(!validHash(actual))throw Error("SHA-256の計算結果が不正です。");
  if(!expected)return result("UNVERIFIED","参照SHA-256が未入力。計算値のみ表示します。");
  if(!validHash(expected))throw Error("参照SHA-256は64桁の16進数です。");
  return actual.toLowerCase()===expected.toLowerCase()?result("PASS","参照SHA-256と一致しました。参照値の信頼性や署名は別途確認してください。"):result("DANGER","参照SHA-256と不一致です。ファイルの改変・破損・参照値の選択違いを確認してください。");
 }
 if(typeof module!=="undefined"&&module.exports){module.exports={strictJSON,iam,tool,output,modelFormat,integrity};return;}
 const $=id=>document.getElementById(id);
 const classes={PASS:"pass",WARNING:"warn",DANGER:"danger",UNVERIFIED:"unknown"};
 function show(id,r){
  const area=$(id);area.replaceChildren();
  const badge=document.createElement("span");badge.className="badge "+classes[r.status];badge.textContent=r.status;
  const detail=document.createElement("p");detail.textContent=r.detail;area.append(badge,detail);
 }
 function check(id,fn){try{show(id,fn());}catch(e){show(id,result("UNVERIFIED",e instanceof SyntaxError?"JSONの構文が正しくありません。":e.message));}}
 $("audit-iam-run").addEventListener("click",()=>check("audit-iam-result",()=>iam($("audit-iam").value)));
 $("audit-tool-run").addEventListener("click",()=>check("audit-tool-result",()=>tool($("audit-tool").value)));
 $("audit-output-run").addEventListener("click",()=>check("audit-output-result",()=>output($("audit-schema").value,$("audit-output").value)));
 const f=$("audit-file"),expected=$("audit-expected"),button=$("audit-file-run");
 let busy=false;
 function reset(){ $("audit-format-result").replaceChildren();$("audit-hash-result").replaceChildren();$("audit-digest").textContent=""; }
 f.addEventListener("change",reset);expected.addEventListener("input",reset);
 button.addEventListener("click",async()=>{
  if(busy)return;reset();const file=f.files[0],ref=expected.value.trim();
  if(!file){show("audit-format-result",result("UNVERIFIED","ファイルを選んでください。"));return;}
  busy=true;button.disabled=true;f.disabled=true;expected.disabled=true;
  try{
   const bytes=new Uint8Array(await file.slice(0,16).arrayBuffer());
   show("audit-format-result",modelFormat(file.name,bytes,file.size));
   if(ref&&!validHash(ref))throw Error("参照SHA-256は64桁の16進数です。");
   if(file.size>MAX_HASH)throw Error("256 MiBを超えるファイルはCLI版のストリーミング検査を使用してください。");
   if(!globalThis.crypto?.subtle)throw Error("Web Cryptoを利用できません。localhostまたはCLIを使用してください。");
   show("audit-hash-result",result("UNVERIFIED","SHA-256を計算中…"));
   const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",await file.arrayBuffer())),b=>b.toString(16).padStart(2,"0")).join("");
   $("audit-digest").textContent=digest;show("audit-hash-result",integrity(digest,ref));
  }catch(e){show("audit-hash-result",result("UNVERIFIED",e.message));}
  finally{busy=false;button.disabled=false;f.disabled=false;expected.disabled=false;}
 });
 for(const [inputs,out] of [[["audit-iam"],"audit-iam-result"],[["audit-tool"],"audit-tool-result"],[["audit-schema","audit-output"],"audit-output-result"]])
  for(const id of inputs)$(id).addEventListener("input",()=>$(out).replaceChildren());
})();
