"use strict";

// All figures are local aggregates. No model requests or remote assets.
let reportTab = 0;
function showComparison(zh) {
  const t = (en, cn) => zh ? cn : en;
  const data = traces.comparison;
  const {F, P} = data.adapters;
  const [f, p] = [F.engineering, P.engineering];
  const zhF = F.chinese, zhP = P.chinese;
  const sec = t(" s", " 秒");
  const fixed = (n, digits = 2) => n.toFixed(digits);
  const faster = (a,b) => "+" + fixed((b/a-1)*100,1) + "%";
  const less = (a,b) => "−" + fixed(a-b) + sec;
  const metric = (label, a, b, delta, scale, suffix = "", digits = 0) =>
    [label, fixed(a,digits)+suffix, fixed(b,digits)+suffix, delta, scale && [a/scale,b/scale]];
  const start = metric(t("First response · median","首次响应时间"), f.first_s,p.first_s,
                       less(f.first_s,p.first_s),4,sec,2);
  const speed = metric(t("Engineering output","工程生成速度"),f.tokens_s,p.tokens_s,
                       faster(f.tokens_s,p.tokens_s),120," token/s",2);
  const textSpeed = metric(t("Short Chinese replies","中文生成速度"),zhF.tokens_s,zhP.tokens_s,
                           faster(zhF.tokens_s,zhP.tokens_s),100," token/s",2);
  const tools = metric(t("Unneeded tool selections","多余的工具请求"),
                       F.tools.unnecessary_choices,P.tools.unnecessary_choices,
                       t("6 fewer","少 6 次"),32," / 32");
  const turns = metric(t("Completed both turns","完成两轮工作"),
                       f.two_turns,p.two_turns,t("3 more","多 3 场"),4," / 4");
  const accepted = metric(t("Passed all checks","整项验收通过"),
                          f.accepted,p.accepted,t("Tied","持平"),4," / 4");
  const full = c => metric((c==="pi"?"Pi":"Hermes")+t(" · full reply"," · 整句返回"),
                      zhF[c].median_s,zhP[c].median_s,less(zhF[c].median_s,zhP[c].median_s),4.5,sec,2);
  const click = document.getElementById("result-controls");
  click.replaceChildren();
  const labels = t(["Overview","Response time","Reply quality","Engineering","LoRA setup","Framework"],
                   ["实测概览","响应时间","回复质量","工程验收","LoRA 配置","框架效果"]);
  labels.forEach((title,i) => {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", String(reportTab === i));
    button.textContent = title;
    button.onclick = () => {
      reportTab = i;
      showComparison(zh);
      click.children[i].focus({preventScroll:true});
    };
    click.append(button);
  });
  const tasks = f.trials.map(first=>{
    const second = p.trials.find(r=>r.client===first.client && r.task===first.task);
    const title = (first.client==="pi"?"Pi":"Hermes") +
      (first.task==="store" ? t(" · cache recovery"," · 缓存恢复") : t(" · session routing"," · 续聊选位"));
    return {first,second,title};
  });
  const el = (tag,cls,txt) => {
    const node=document.createElement(tag);
    if (cls) node.className=cls;
    if (txt!==undefined) node.textContent=txt;
    return node;
  };
  const hardware = t("Mac Studio, 64 GiB  ·  Q6_K_XL  ·  MTP  ·  Thinking off",
                     "Mac Studio 64 GiB   ·   Q6_K_XL   ·   MTP   ·   关闭思考");
  let title=t("Pi LoRA vs. Fable-5","Pi LoRA 与 Fable-5 实测对比");
  let subtitle=hardware;
  let columns=[t("Measure","指标"),"Fable-5","Pi LoRA",t("Difference","差异")];
  let note, main, rows;
  switch(reportTab) {
    case 0:
      rows=[start,speed,textSpeed,tools,turns,accepted];
      main=t("Pi LoRA finished both turns in three runs. Fable-5 stopped in the first turn of all four.",
             "Pi LoRA 有 3 场完成了第二轮修改，Fable-5 的 4 场均在第一轮中止。");
      note=t("Two projects × two clients, one run each. First response includes tool calls. The 32 answer-only prompts measure tool choices before execution. Neither adapter passed a full task.",
             "两项工程由 Pi 和 Hermes 各执行一次。首次响应取首段文字或工具指令的等待中位数。32 次追问只统计工具选择。");
      break;
    case 1:
      title=t("Time to first response","模型首次响应时间");
      rows=tasks.map(({first:a,second:b,title:l})=>metric(l,a.first_s,b.first_s,"−" + Math.round((a.first_s-b.first_s)*1000) + " ms",4.5,sec,3));
      rows.push(start);
      main=t("The median fell by 0.37 s. Individual differences ranged from 23 to 557 ms.",
             "四场首次响应的等待中位数缩短了 0.37 秒。逐场比较，差距从 23 到 557 毫秒不等。");
      note=t("Time from the inference request to the first text or tool fragment. The model was resident and the prompt cache empty. Client startup is excluded.",
             "从请求发往推理服务计至第一段文字或工具指令。模型已加载，提示缓存为空。计时不含客户端启动。");
      break;
    case 2:
      title=t("Chinese replies: quality and speed","中文回复质量与速度");
      rows=[full("pi"),full("hermes"),textSpeed,tools,
        metric(t("Correct tool and arguments","指定工具及参数正确"),F.tools.correct_action,P.tools.correct_action,t("Tied","持平"),8," / 8"),
        [t("Preferred answer","中文盲评胜出"),"8 / 24","7 / 24",t("9 ties","9 组持平")]];
      main=t("Faster decoding saved only 0.04 s in Pi and 0.10 s in Hermes on a complete reply.",
             "中文生成速度提高了 13.8%，整句回复在 Pi 中快了 0.04 秒，在 Hermes 中快了 0.10 秒。");
      note=t("Median non-streaming time across 12 paired replies per client. One assistant assessed 24 anonymized pairs. Tool selection used separate prompts and did not execute any actions.",
             "每端 12 组配对，按非流式整句耗时取中位数。24 组匿名答复由一个助手评阅。工具选择另测，未执行操作。");
      break;
    case 3:
      title=t("Independent engineering checks","工程验收结果");
      rows=tasks.map(({first:a,second:b,title:l})=>metric(l,a.passed,b.passed,b.passed===a.passed?t("Tied","持平"):t("+8 checks","多过 8 项"),a.required," / "+a.required));
      rows.push(turns,accepted);
      main=t("With Hermes, Pi LoRA fixed nine cache failures but broke one previously passing case.",
             "Hermes 使用 Pi LoRA 修复了 9 项缓存故障，同时引入 1 项新错误，净增 8 项通过。");
      note=t("The starting code passed 12/21 cache checks and 47/54 routing checks. Acceptance also required a second turn and a regression test that caught the original fault.",
             "原工程已通过 12/21 项缓存检查和 47/54 项续聊检查。完整验收还要求完成两轮工作，并补交能检出旧故障的回归测试。");
      break;
    case 4:
      title=t("What changed in the model","LoRA 的加载方式与数据类型");
      columns=[t("Setting","配置项"),"Fable-5","Pi LoRA",t("Scope","说明")];
      rows=[
        [t("Adapter file","适配器文件"),fixed(F.file_bytes/1048576)+" MiB",fixed(P.file_bytes/1024,0)+" KiB","GGUF"],
        [t("Blocks modified","修改范围"),t("40 blocks","40 层"),t("Last block","仅最后一层"),t("40 total","共 40 层")],
        [t("Projections","投影数量"),"220","2",t("Pi uses Q, V","Pi 为 Q、V")],
        [t("Source rank / α","原始秩 / α"),"32 / 32","8 / 16",t("Before fusion","合并前")],
        [t("Adapter weights","适配器精度"),F.weight_type,P.weight_type,t("Same","相同")],
        [t("KV cache","会话缓存"),data.kv,data.kv,t("Same","相同")]];
      main=t("Both use the same Q6 base. Each request activates a single adapter at scale 1.",
             "两版共用同一份 Q6 主模型。每次请求只启用一份适配器，倍率为 1。");
      note=t("All expert layers on GPU, BF16 Engram, 262,144 tokens shared by three slots. Only adapter file sizes are shown. Total memory includes the model and cache.",
             "专家层全部由 GPU 运行，Engram 为 BF16。三个并发位置共享 262,144 token。文件大小仅指适配器，整机占用还包括主模型和缓存。");
      break;
    default: {
      title=t("Checks before tool execution","工具执行前的检查效果");
      subtitle=t("Separate offline replays  ·  No model requests","独立离线回放   ·   未请求模型");
      columns=[t("Scenario","场景"),t("Earlier check","原有检查"),t("Revised check","修订后"),t("Difference","变化")];
      const r=data.framework_replay;
      rows=[
        [t("Same search, new counter","相同搜索，计数变化"),t("5 allowed","5 次均放行"),t("Held at 4","第 4 次拦截"),t("Earlier stop","识别重复")],
        [t("Changed search results","搜索结果变化"),"5 / 5","5 / 5",t("Allowed","均放行")],
        [t("Increasing overlap","同一起点扩大读取"),t("11 allowed","11 次均放行"),t("Held at 5","第 5 次拦截"),t("Earlier stop","识别重复")],
        [t("Sequential pages","正常向后翻页"),"11 / 11","11 / 11",t("Allowed","均放行")],
        [t("Tools hidden on status queries","纯追问隐藏工具"),r.tools_hidden_default.answer+" / 10",r.tools_hidden_guard.answer+" / 10",t("+6 prompts","多 6 条")],
        [t("Action requests kept tools","明确动手保留工具"),"10 / 10","10 / 10",t("Allowed","均保留")]];
      main=t("The fourth identical search was held. All five searches that returned new content were allowed.",
             "相同结果连续出现 3 次后，程序拦截了第 4 次搜索。结果有变化的 5 次搜索全部放行。");
      note=t("Searches and reads compare recorded decisions. The last two rows compare guard-turns off and on in 0.2.0. These tests do not measure model speed or complete task success.",
             "前四项对照旧版与修订版的回放结果。后两项对照 0.2.0 中追问检查关闭和开启时的工具列表。回放无法估算实际节省的时间。");
    }
  }
  const figure=document.getElementById("result-figure");
  figure.replaceChildren();
  const heading=el("div","result-head");
  const stripe=el("div","result-meta");
  stripe.append(el("span","",reportTab===5?"DEEPSDATA   /   AGENT RUN CHECKS":"DEEPSDATA   /   QWEN4-35B-A3B"),
                el("span","",reportTab===5?"2026.12.14":"2026.12.13"));
  heading.append(stripe);
  const h=el("h2","",title); h.id="result-name";
  heading.append(h,el("div","result-meta2",subtitle));
  figure.append(heading);
  const table=el("table","result-table");
  const head=table.createTHead().insertRow();
  columns.forEach(col=>{const th=el("th","",col);th.scope="col";head.append(th);});
  const body=table.createTBody();
  for(const [label,left,right,delta,scale] of rows) {
    const row=body.insertRow();
    const th=el("th","",label);th.scope="row";row.append(th);
    [left,right].forEach((v,i)=>{
      const cell=row.insertCell();cell.append(el("span","metric-value",v));
      if(scale) {
        const meter=el("div","metric-bar");
        meter.setAttribute("aria-hidden","true");
        const line=el("div",""); line.style.width=scale[i]*100+"%";
        meter.append(line);cell.append(meter);
      }
    });
    row.insertCell().append(el("span","delta",delta));
  }
  figure.classList.toggle("paper-overview",reportTab===0);
  if (reportTab===0) {
    const imageFor = name => (window.embeddedFigures || {})[name] || name;
    const file = "figure-" + (zh ? "zh-CN" : "en");
    const picture = el("picture","paper-plate");
    const mobile = el("source");
    mobile.media = "(max-width: 720px)";
    mobile.srcset = imageFor(file+"-mobile.svg");
    const pic = el("img");
    pic.alt = t("Figure 1. Pi LoRA and Fable-5 on the same Q6 base. The table below gives the measured values.",
                "图 1。同一 Q6 主模型下 Pi LoRA 与 Fable-5 的实测结果。下方可展开数据表。");
    pic.src = imageFor(file+".svg");
    picture.append(mobile,pic);
    h.className="paper-heading";
    const details = el("details","data-explorer");
    const summary = el("summary","",t("Show numerical results","查看实测数据表"));
    const save = el("a","vector-save",t("Download vector figure","下载矢量图"));
    save.href = pic.src;
    if (save.protocol === "file:") {
      // Browsers restrict the download attribute across local-file origins.
      save.textContent = t("Open vector figure","打开矢量图");
      save.target = "_blank";
      save.rel = "noopener";
    } else {
      save.download = file+".svg";
    }
    details.append(summary,table,el("p","result-main",main),el("p","result-note",note));
    figure.replaceChildren(h,picture,save,details);
  } else {
    figure.append(table,el("p","result-main",main),el("p","result-note",note));
  }
}
