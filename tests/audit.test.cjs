const test=require("node:test"), assert=require("node:assert/strict");
const {strictJSON,iam,tool,output,modelFormat,integrity}=require("../jun_ai_security/static/audit.js");
test("strict JSON rejects duplicates, nesting, nonfinite numbers and oversized input",()=>{
 assert.throws(()=>strictJSON('{"a":1,"\\u0061":2}'));
 assert.throws(()=>strictJSON('{"a":{"x":1,"x":2}}'));
 assert.throws(()=>strictJSON("[".repeat(33)+"]".repeat(33)));
 assert.throws(()=>strictJSON("1e999"));
 assert.throws(()=>strictJSON(" ".repeat(16385)));
 assert.deepEqual(strictJSON('{"a":{"x":1},"b":{"x":2}}'),{a:{x:1},b:{x:2}});
});
test("IAM least privilege, missing and wildcard",()=>{
 assert.equal(iam('{"permissions":["model:read"],"required":["model:read"]}').status,"PASS");
 assert.equal(iam('{"permissions":["file:write"],"required":["model:read"]}').status,"WARNING");
 assert.equal(iam('{"permissions":["*:*"],"required":["model:read"]}').status,"DANGER");
 assert.throws(()=>iam('{"permissions":["model:read","model:read"],"required":[]}'));
});
test("tools reject disallowed actions, arguments, traversal and extra fields",()=>{
 assert.equal(tool('{"tool":"read_document","args":{"id":"doc-1"}}').status,"PASS");
 assert.equal(tool('{"tool":"shell","args":{}}').status,"DANGER");
 assert.equal(tool('{"tool":"read_document","args":{"id":"../doc-1"}}').status,"DANGER");
 assert.equal(tool('{"tool":"read_document","args":{"id":"doc-1","extra":true}}').status,"DANGER");
});
test("schema strict types, required, extra and prototype names",()=>{
 assert.equal(output('{"confidence":"number"}','{"confidence":0.9}').status,"PASS");
 assert.equal(output('{"n":"integer"}','{"n":1.5}').status,"WARNING");
 assert.equal(output('{"n":"integer"}','{"n":9007199254740992}').status,"WARNING");
 assert.equal(output('{"n":"number"}','{"n":true}').status,"WARNING");
 assert.equal(output('{"n":"number"}','{}').status,"WARNING");
 assert.equal(output('{}','{"__proto__":1}').status,"WARNING");
 assert.equal(output('{"__proto__":"number"}','{"__proto__":1}').status,"PASS");
 assert.throws(()=>output('{"n":"constructor"}','{"n":1}'));
});
test("model format is heuristic, never certifies safety",()=>{
 const bytes=Uint8Array.from([71,71,85,70]);
 assert.equal(modelFormat("model.gguf",bytes,4).status,"UNVERIFIED");
 assert.equal(modelFormat("model.gguf",new Uint8Array(4),4).status,"WARNING");
 assert.equal(modelFormat("model.pt",bytes,4).status,"WARNING");
 assert.equal(modelFormat("model.safetensors",Uint8Array.from([2,0,0,0,0,0,0,0,123,125]),10).status,"UNVERIFIED");
 assert.equal(modelFormat("bad.safetensors",Uint8Array.from([255,0,0,0,0,0,0,0,123,125]),10).status,"WARNING");
});
test("hash matches, mismatch, absent and malformed reference",()=>{
 const a="a".repeat(64);
 assert.equal(integrity(a,a.toUpperCase()).status,"PASS");
 assert.equal(integrity(a,"b".repeat(64)).status,"DANGER");
 assert.equal(integrity(a,"").status,"UNVERIFIED");
 assert.throws(()=>integrity(a,"bad"));
});
test("browser event wiring with a simulated DOM, actual Web Crypto, and no network",async()=>{
 const vm=require("node:vm"),fs=require("node:fs"),crypto=require("node:crypto");
 const nodes=new Map();
 class Node {
  constructor(){this.handlers={};this.children=[];this.value="";this.textContent="";this.files=[];}
  addEventListener(type,fn){this.handlers[type]=fn;}
  replaceChildren(...items){this.children=items;}
  append(...items){this.children.push(...items);}
  async click(){return this.handlers.click();}
 }
 const get=id=>{if(!nodes.has(id))nodes.set(id,new Node());return nodes.get(id);};
 const context={document:{getElementById:get,createElement:()=>new Node()},crypto:crypto.webcrypto,fetch:()=>{throw Error("unexpected network");}};
 vm.runInNewContext(fs.readFileSync(require.resolve("../jun_ai_security/static/audit.js"),"utf8"),context);
 get("audit-iam").value='{"permissions":["*:*"],"required":[]}';
 await get("audit-iam-run").click();
 assert.equal(get("audit-iam-result").children[0].textContent,"DANGER");
 get("audit-tool").value='{"tool":"read_document","args":{"id":"doc-1"}}';
 await get("audit-tool-run").click();
 assert.equal(get("audit-tool-result").children[0].textContent,"PASS");
 get("audit-schema").value='{"ok":"boolean"}';get("audit-output").value='{"ok":true}';
 await get("audit-output-run").click();
 assert.equal(get("audit-output-result").children[0].textContent,"PASS");
 const content=Buffer.from("GGUFsample"),digest=crypto.createHash("sha256").update(content).digest("hex");
 const blob=new Blob([content]);blob.name="sample.gguf";
 get("audit-file").files=[blob];get("audit-expected").value=digest;
 await get("audit-file-run").click();
 assert.equal(get("audit-digest").textContent,digest);
 assert.equal(get("audit-hash-result").children[0].textContent,"PASS");
 assert.equal(get("audit-format-result").children[0].textContent,"UNVERIFIED");
 get("audit-expected").handlers.input();
 assert.equal(get("audit-digest").textContent,"");
});
