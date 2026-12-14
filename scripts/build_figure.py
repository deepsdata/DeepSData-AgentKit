"""Build the bilingual, standalone SVG figures from the published observations.

Run from the repository root with Python 3.9+. No plotting dependency or model.
"""
from html import escape
from math import sqrt
from pathlib import Path
from statistics import median
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "benchmarks/adapters.json").read_text(encoding="utf-8"))
F, P = [DATA["adapters"][k] for k in ("F", "P")]
INK, SUB, GRID = "#15283b", "#45596a", "#d6dfe5"
COLORS = ("#b75121", "#006c91")
NAMES = ("Fable-5", "Pi LoRA")
PW, PH = 660, 358


def paired_trials():
    by_key = lambda item: (item["client"], item["task"])
    pairs = []
    for adapter in (F, P):
        rows = adapter["engineering"]["trials"]
        assert len(rows) == 4 and len(set(map(by_key, rows))) == 4
        assert abs(median(row["first_s"] for row in rows) - adapter["engineering"]["first_s"]) < 0.0001
        pairs.append({by_key(row): row["first_s"] for row in rows})
    return [(client, task, pairs[0][client, task], pairs[1][client, task])
            for client in ("pi", "hermes") for task in ("store", "router")]


def bee_positions(values, distance=7.5):
    """Move close points only vertically. Each x remains the measured time."""
    placed = []
    for x in sorted(values):
        shifts = [0.0]
        for px, py in placed:
            if abs(x - px) < distance:
                dy = sqrt(distance ** 2 - (x - px) ** 2)
                shifts.extend((py + dy, py - dy))
        ok = (v for v in shifts if all((x-px)**2 + (v-py)**2 >= distance**2 - 1e-6
                                       for px, py in placed))
        placed.append((x, min(ok, key=abs)))
    return placed


class Figure:
    def __init__(self, chinese, narrow):
        self.cn, self.mobile = chinese, narrow
        self.w, self.h = (716, 1800) if narrow else (1440, 983)
        self.tags = []

    def t(self, en, cn):
        return cn if self.cn else en

    def text(self, x, y, content, size=19, anchor="start", color=INK, weight=400, cls=""):
        self.tags.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
            f'font-size="{size}" font-weight="{weight}" class="{cls}">{escape(str(content))}</text>'
        )

    def line(self, x, y, x2, y2, color=GRID, width=1.3, dashed=False):
        dash = ' stroke-dasharray="3 5"' if dashed else ""
        self.tags.append(f'<path d="M{x:.2f} {y:.2f}L{x2:.2f} {y2:.2f}" stroke="{color}" '
                         f'stroke-width="{width}"{dash}/>')

    def rect(self, x, y, width, height, fill, extra=""):
        self.tags.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" '
                         f'height="{height}" fill="{fill}" {extra}/>')

    def marker(self, i, x, y, r, tooltip="", kind=""):
        c = COLORS[i]
        title = f"<title>{escape(tooltip)}</title>" if tooltip else ""
        if i == 0:
            a = r * .83
            self.tags.append(f'<rect data-mark="{kind}" x="{x-a:.3f}" y="{y-a:.3f}" '
                             f'width="{2*a:.3f}" height="{2*a:.3f}" fill="white" '
                             f'stroke="{c}" stroke-width="{1.45 if r<4 else 2}">{title}</rect>')
        else:
            self.tags.append(f'<circle data-mark="{kind}" cx="{x:.3f}" cy="{y:.3f}" '
                             f'r="{r}" fill="{c}">{title}</circle>')

    def legend(self):
        y = 149 if self.mobile else 87
        x = 38 if self.mobile else 1105
        for i, name in enumerate(NAMES):
            self.marker(i, x+i*155, y-7, 8)
            self.text(x+19+i*155, y, name, 22, color=COLORS[i], weight=650)

    def panel(self, i, title, detail):
        x = 28 if self.mobile else (40, 740)[i % 2]
        y = 191+i*376 if self.mobile else (142, 528)[i//2]
        self.tags.append(f'<g id="panel-{"abcd"[i]}" transform="translate({x} {y})">')
        self.text(1, 27, "abcd"[i], 33, weight=700, cls="letter")
        self.text(39, 27, title, 26, weight=700, cls="heading")
        self.text(39, 58, detail, 18, color=SUB)
        return self

    def axis(self, left, right, low, high, ticks, top=98, bottom=317):
        pos = lambda n: left + (n-low)/(high-low)*(right-left)
        self.line(left,bottom,right,bottom,SUB,1.4)
        for v in ticks:
            x = pos(v)
            self.line(x,top,x,bottom,GRID,1.2,True)
            self.line(x,bottom,x,bottom+5,SUB,1.3)
            self.text(round(x, 2),bottom+26,str(v),17,"middle",SUB,cls="num")
        return pos

    def latency(self):
        f, p = [a["engineering"]["first_s"] for a in (F, P)]
        wording = self.t("First text or tool call", "首段文字或工具指令")
        self.panel(0,self.t("First response time (s)", "首次响应时间（秒）"),
                   f'{wording}    ·    {self.t("Median", "中位数")}   {f:.2f} → {p:.2f} s')
        pos = self.axis(209, 477, 1.6, 4.5, [2,2.5,3,3.5,4,4.5], 100)
        for j, name in enumerate(NAMES):
            self.text((553,647)[j],92,name,17,"end",COLORS[j],600)
        for index,(client,task,a,b) in enumerate(paired_trials()):
            y=124+54*index
            if index==2:
                self.line(0,y-27,650,y-27)
            if index%2==0:
                self.text(0, y+32, "Pi" if client=="pi" else "Hermes", 20, weight=600)
            label = self.t("Cache","缓存恢复") if task=="store" else self.t("Routing","续聊选位")
            self.text(102,y+6,label,18,color=SUB)
            self.line(pos(a),y-7,pos(b),y+7,"#7b8894",2.4)
            for j,value in enumerate((a,b)):
                self.marker(j,pos(value),y+(-7,7)[j],6.4,f'{NAMES[j]} · {value:.4f} s',"first")
                self.text((553,647)[j], y+7, f"{value:.3f}",19,"end",COLORS[j],600,"num")
        self.tags.append("</g>")

    def throughput(self):
        self.panel(1,self.t("Decoding throughput (tokens/s)", "生成速度（token/s）"),
                   self.t("Tokens after the first, divided by total decode time",
                          "首个 token 之后的输出总量 ÷ 解码总时长"))
        pos=self.axis(144,645,0,120,[0,30,60,90,120],86)
        for idx,k in enumerate(("engineering","chinese")):
            values=[a[k]["tokens_s"] for a in (F,P)]
            for adapter,v in zip((F,P),values):
                raw=adapter[k]
                assert round(raw["decoded_after_first"]*1000/raw["decode_ms"],2)==v
            y=131+114*idx
            label = self.t("Engineering","工程任务") if idx==0 else self.t("Chinese","中文短答")
            self.text(0,y-3,label,20,weight=600)
            self.text(0,y+23,f"{(values[1]/values[0]-1):+.1%}",19,color=COLORS[1],weight=600,cls="num")
            for j,v in enumerate(values):
                a=y+(-17,17)[j]
                self.rect(pos(0),a-10,pos(v)-pos(0),20,"url(#hatch)" if j==0 else COLORS[j],
                          f'data-mark="speed" stroke="{COLORS[j]}" stroke-width="1.5"')
                self.text(round(pos(v)+11,1),a+7,f"{v:.2f}",19,color=COLORS[j],weight=600,cls="num")
        self.tags.append("</g>")

    def answers(self):
        self.panel(2,self.t("Full Chinese reply time (s)","中文整句回复时间（秒）"),
                   self.t("12 replies per row. Black ticks mark medians.",
                          "每行 12 次回复，黑色竖线为中位数"))
        pos=self.axis(206,555,0,4.5,[0,1,2,3,4],87)
        self.text(645,88,self.t("Median","中位数"),17,"end",SUB,600)
        for i,c in enumerate(("pi","hermes")):
            y=112+i*113
            if i:
                self.line(0,y-30,650,y-30)
            self.text(0,y+31,("Pi","Hermes")[i],20,weight=600)
            for j,adapter in enumerate((F,P)):
                result=adapter["chinese"][c]
                series=result["elapsed_s"]
                mid=median(series)
                assert abs(mid-result["median_s"]) < 1e-5 and len(series)==12
                cy=y+j*53
                self.text(96,cy+6,NAMES[j],18,color=COLORS[j],weight=500)
                points=bee_positions(list(map(pos,series)))
                assert max(abs(v) for u,v in points)<22
                self.line(pos(mid),cy-23,pos(mid),cy+23,INK,1.45)
                for dy in (-23,23):
                    self.line(pos(mid)-3,cy+dy,pos(mid)+3,cy+dy,INK,1.7)
                for (x,dy),value in zip(points,sorted(series)):
                    self.marker(j,x,cy+dy,3.15,f"{NAMES[j]} · {value:.4f} s","reply")
                self.text(645,cy+7,f"{mid:.2f}",20,"end",INK,600,"num")
        self.tags.append("</g>")

    def outcomes(self):
        self.panel(3,self.t("Tool selection and task outcomes","工具选择与工程结果"),
                   self.t("One cell per prompt or run. Filled cells count events.",
                          "每格代表一次提问或一场工程测试，着色格为实际次数"))
        entries=[
            (self.t("Unneeded tools","多余工具选择"),lambda a:a["tools"]["unnecessary_choices"],
             lambda a:a["tools"]["answer_only_n"]),
            (self.t("Both turns","完成两轮修改"),lambda a:a["engineering"]["two_turns"],
             lambda a:len(a["engineering"]["trials"])),
            (self.t("Fully accepted","整项验收通过"),lambda a:a["engineering"]["accepted"],
             lambda a:len(a["engineering"]["trials"]))]
        for index,(label,count,denom) in enumerate(entries):
            y=112+88*index
            if index: self.line(0,y-44,650,y-44)
            self.text(0,y+6,label,19,weight=600)
            for j,adapter in enumerate((F,P)):
                n,success=denom(adapter),count(adapter)
                assert n in (4,32) and 0<=success<=n
                cy=y+(-16,16)[j]
                self.text(172,cy+6,NAMES[j],17,color=COLORS[j],weight=500)
                step=280/n
                for k in range(n):
                    color=COLORS[j] if k<success else "#e5eaed"
                    self.rect(266+k*step,cy-8,step-(1.8 if n==32 else 5),16,color,
                              f'data-mark="event" data-positive="{int(k<success)}"')
                self.text(647,cy+7,f"{success}/{n}",20,"end",COLORS[j],600,"num")
        self.tags.append("</g>")

    def render(self):
        title=self.t("Pi LoRA and Fable-5 on Qwen4-35B-A3B", "Pi LoRA 与 Fable-5 的响应速度及工程表现")
        desc=self.t("First response times, decode speed, short answers, tool selections and acceptance.",
                    "对照四场工程任务、两端中文短答和工具选择。首包可含工具指令，完整验收两版均为零。")
        self.tags += [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" aria-labelledby="title desc" xml:lang="{"zh-CN" if self.cn else "en"}">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>',
            '<style>text{font-family:Arial,"PingFang SC","Noto Sans CJK SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}'
            '.heading,.letter{font-family:Georgia,"Songti SC","Noto Serif CJK SC","SimSun",serif}'
            '.letter{font-style:italic}.num{font-family:"Helvetica Neue",Arial,sans-serif}'
            '.meta{font-family:"SF Mono",Consolas,monospace;letter-spacing:1.3px}</style>',
            '<defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="7" height="7">'
            '<rect width="7" height="7" fill="#f9e7da"/><path d="M-1 1l2 -2M0 7L7 0M6 8l2 -2" '
            'stroke="#b75121" stroke-width="1.55"/></pattern></defs>']
        self.rect(0,0,self.w,self.h,"white")
        left=28 if self.mobile else 40
        right=self.w-left
        self.line(left,18,right,18,INK,2.8)
        self.text(left,48,"DEEPSDATA   /   FIG. 1",16,color=SUB,weight=600,cls="meta")
        self.text(right,48,"QWEN4-35B-A3B   ·   2026-12-13",16,"end",SUB,500,"meta")
        self.text(left,98,title,30 if self.mobile else 39,weight=700,cls="heading")
        self.legend()
        self.line(left,171 if self.mobile else 115,right,171 if self.mobile else 115)
        self.latency()
        self.throughput()
        self.answers()
        self.outcomes()
        if not self.mobile:
            self.line(715,145,715,873)
            self.line(left,508,right,508)
        y=1696 if self.mobile else 902
        self.line(left,y,right,y,INK,1.7)
        env=self.t("Mac Studio · 64 GiB · Q6_K_XL · MTP · Thinking off",
                   "Mac Studio · 64 GiB · Q6_K_XL · MTP · 关闭思考")
        self.text(left,y+30,env,18,color=INK,weight=600)
        note=self.t("Two projects × two clients, one run each per adapter.",
                    "每版均测试两项工程、两个客户端，每种组合各测一次。")
        self.text(left if self.mobile else right,y+(58 if self.mobile else 30),note,17,
                  "start" if self.mobile else "end",SUB)
        tail=self.t("Tool probes record choices only. Neither adapter passed all checks.",
                    "工具题只记录选择。两份适配器均未完整通过工程验收。")
        self.text(left,y+(85 if self.mobile else 57),tail,17,color=SUB)
        if not self.mobile:
            self.text(right,y+57,"benchmarks/adapters.json",15,"end",SUB,cls="meta")
        self.tags.append("</svg>")
        return "\n".join(self.tags)+"\n"


if __name__ == "__main__":
    for locale in ("en","zh-CN"):
        for narrow in (False,True):
            suffix="-mobile" if narrow else ""
            path=ROOT/"demo"/f"figure-{locale}{suffix}.svg"
            path.write_text(Figure(locale=="zh-CN",narrow).render(), encoding="utf-8")
