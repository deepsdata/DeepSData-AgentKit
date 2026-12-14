"use strict";
const byId = id => document.getElementById(id);
const set = (key, value) => { byId(key).textContent = value; };
let zh = new URLSearchParams(location.search).get("lang")==="zh";
let mode = 0;
let choice = 0;
const t = (en, cn) => zh ? cn : en;
const source = "https://github.com/deepsdata/DeepSData-AgentKit/blob/main/";
function buttons(id, labels, value, select) {
  const box = byId(id);
  box.replaceChildren();
  labels.forEach((label, i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.setAttribute("aria-pressed", String(i === value));
    button.onclick = () => {
      select(i);
      render();
      box.children[i].focus({preventScroll:true});
    };
    box.append(button);
  });
}
function row(i, name, value, result, style = "") {
  const node = document.createElement("div");
  node.className = "row";
  for (const [css, content] of [["seq",String(i).padStart(2,"0")],["key",name],["value",value],["tag "+style,result]]) {
    const part = document.createElement("span");
    part.className = css;
    part.textContent = content;
    node.append(part);
  }
  byId("story").append(node);
}
function render() {
  document.documentElement.lang = zh ? "zh-CN" : "en";
  byId("en").setAttribute("aria-pressed", String(!zh));
  byId("zh").setAttribute("aria-pressed", String(zh));
  set("label",t("PI + HERMES   /   OFFLINE DEMO   /   v0.3.0","PI + HERMES   /   离线演示   /   v0.3.0"));
  set("lead",t("When should an agent stop reading the same file? Can the next agent trust an earlier test? Follow an order calculation from the first read to a verified fix.",
               "同一个文件读到第几次该停？换了智能体，之前的测试结果还算数吗？用一笔算错的订单，从读取文件一直看到修复后的验收。"));
  buttons("tabs", t(["Tool calls","Handoff","Acceptance"],["文件读取","任务交接","代码验收"]),mode,i=>{mode=i;choice=0;});
  set("counter",["01","02","03"][mode]+" / 03");
  set("file","invoice.py");
  byId("story").replaceChildren();
  if(mode===0) {
    set("question",t("Repeated file reads","重复读取的判定"));
    set("description",t("Two tools alternate reads of the same file. The first four results determine whether the fifth read can proceed.",
                       "两种工具交替读取同一文件。程序依据前四次返回的内容判断是否执行第五次请求。"));
    buttons("switches",t(["Same file every time","File changes on read 3"],["文件未变更","第三次读取时文件变更"]),choice,i=>choice=i);
    const list=choice?traces.changed:traces.static;
    set("caption",t("FILE READS","读取记录"));
    list.forEach(([tool,v,verdict],i)=>row(i+1,tool==="bash"?"bash · cat":tool,v||"—",verdict==="allow"?t("Allowed","放行"):t("Held","拦截"),v?"":"warn"));
    set("conclusion",list[4][1] ? t("A new version appeared. The fifth call can check for further changes.","两种工具均读到了新内容。第五次读取可继续执行。") : t("Both tools returned unchanged text twice. The fifth proposal was held before execution.","两种工具各自连续两次返回相同内容。程序在执行前拦截了第五次请求。"));
  } else if(mode===1) {
    set("question",t("Test results at handoff","交接时的版本核对"));
    set("description",t("Both tests passed on version 2. At handoff, the tool compares the working file with the tested revision.",
                       "第 2 版通过了两项测试。任务交接时，程序将当前文件与受检版本进行比对。"));
    buttons("switches",t(["No edits since the test","File edited after the test"],["测试后未修改","测试后已修改"]),choice,i=>choice=i);
    const state = traces.checks[choice?1:2];
    const keep=t("Kept","保留");
    set("caption",t("TASK  /  invoice-01","任务  /  invoice-01"));
    row(1,t("Goal","目标"),t("Verify totals","核对总额"),keep);
    row(2,t("Units","单位"),t("Integer cents","按分计算"),keep);
    row(3,t("Tested version","已测版本"),"v2",keep);
    row(4,t("Current","当前版本"),choice?"v3":"v2",choice?t("Changed","有改动"):t("Match","一致"),choice?"warn":"");
    row(5,t("Tests passed","本版通过"),state.passed.length+" / 2",choice?t("Retest","待重测"):t("Passed","通过"),choice?"muted":"");
    set("conclusion",choice?t("Both results apply to version 2. Version 3 still requires both tests.","现有测试结果仅适用于第 2 版。第 3 版的两项测试均待执行。"):t("The file is still at version 2. Both test results still apply.","当前文件与受检版本一致，两项测试结果仍然有效。"));
  } else {
    set("question",t("Order total verification","订单金额核验"));
    set("description",t("Three items at 125 cents each and two at 50 cents each total 475 cents. The original formula ignored quantities and returned 175 cents.",
                       "订单包含单价 125 分的商品 3 件、单价 50 分的商品 2 件，合计 475 分。原程序漏乘数量，结果为 175 分。"));
    buttons("switches",t(["Before the fix","Edited, no retest","Verified fix"],["修复前","修复后未复测","修复后已复测"]),choice,i=>choice=i);
    const result=traces.checks[choice];
    set("caption",t("ACCEPTANCE REPORT","验收记录"));
    row(1,t("Expected","预期金额"),"475",t("cents","分"));
    row(2,t("Formula","计算方式"),choice?"price × qty":"price",choice?"v2":"v1","muted");
    for (const [i,k] of ["original","regression"].entries()) {
      const pass=result.passed.includes(k), failure=result.failed.includes(k);
      row(i+3,i?t("Quantity","多件商品"):t("Empty order","空订单"),k,pass?t("Pass","通过"):failure?t("Fail","失败"):t("Unknown","待重测"),pass?"":failure?"warn":"muted");
    }
    row(5,t("Accepted","验收通过"),result.passed.length+" / 2",choice===2?t("Yes","通过"):choice===1?t("Retest","待重测"):t("Failed","未通过"),choice===2?"":choice===1?"muted":"warn");
    set("conclusion",t(["The empty-order test passed. The quantity test exposed the calculation error.","The formula has changed. Both tests are pending for this revision.","Both tests passed. The empty order totals 0 cents and the multi-item order totals 475 cents."],["空订单测试通过。多件商品测试发现原公式遗漏了商品数量。","计价公式已修正，两项测试均待重新执行。","复测结果符合预期。空订单金额为 0 分，多件商品订单金额为 475 分。"])[choice]);
  }
  set("try",t("Reproduce it locally","在本机复现"));
  set("instruction",t("Run from the source directory with Python 3.9 or later.","在项目根目录使用 Python 3.9 或更高版本运行。"));
  set("source-zip",t("Download the source and examples (.zip)","下载源码及示例（ZIP）"));
  set("cmd",t("python3 quickstart.py","python3 quickstart.py --zh"));
  const site = t("https://www.deepsdata.com/en/", "https://www.deepsdata.com/");
  byId("home").href = site;
  byId("website").href = site;
  set("services-link", t("Data services", "业务介绍"));
  set("services-title", t("About DeepSData", "关于数聚天成 DeepSData"));
  set("services-copy",t("DeepSData helps research and engineering teams find and verify datasets. We build custom collections, databases and agents for tasks such as matching records, checking data quality and generating reports.",
    "数聚天成为科研和工程团队检索、核验和定制数据集，提供数据库建设和智能体开发服务，支持记录匹配、质量检查和报表生成。"));
  for (const [id, path, label] of [
    ["library", "library", t("Dataset library", "公开数据集库")],
    ["custom-data", "products.html", t("Custom datasets", "数据集定制")],
    ["database", "services.html", t("Database services", "数据库服务")],
    ["custom-agents", "agents.html", t("Custom agents", "智能体定制")]
  ]) {
    byId(id).href = site + path;
    set(id, label + " ↗");
  }
  set("footer",t("Synthetic example · Precomputed checks · No live model or uploads","离线示例 · 使用预先生成的结果 · 无需上传数据或连接模型"));
  set("report",t("Engineering results ↗","工程评测报告 ↗"));
  byId("report").href=source+"docs/benchmark"+(zh?".zh-CN":"")+".md";
}
for(const code of ["en","zh"]) {
  byId(code).onclick=()=>{zh=code==="zh";render();};
}
render();
