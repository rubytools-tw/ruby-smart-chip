#!/usr/bin/env python3
"""Build verified standalone RUBY Smart Chip port kit from pinned production HTML.

Does not alter production source, GitHub Pages, or other repositories.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import zipfile
from pathlib import Path

REPO=Path(__file__).resolve().parent.parent
SOURCE_COMMIT="8424408dcd72a2f86f079204c1208822d8a0f1ba"
SOURCE_BLOB="46848d7bc93660f5c300fe00bd4906bdd4242ce0"
KIT_NAME="RUBY_Chip_Port_Kit_V1"
SOURCE_REPO="rubytools-tw/ruby-smart-chip"
MODULES=[
    "strategy_engine.py","progression.py","sizing_v180.py","strategy26.py",
    "stake_guard.py","stage_limits.py","release_rules.py","web_engine.py"
]
ROOT_TMP=Path(tempfile.mkdtemp(prefix="ruby_port_build_"))
KIT=ROOT_TMP / KIT_NAME

def put(path, content):
    p=KIT / path
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(content,encoding="utf-8",newline="\n")
    return p

def section(html, ident):
    marker='<script type="text/plain" id="py-src-'+ident+'">'
    begin=html.find(marker)
    if begin<0:
        raise AssertionError("missing embedded source: "+ident)
    start=begin+len(marker)
    stop=html.find("</script>",start)
    if stop<0:
        raise AssertionError("invalid embedded source: "+ident)
    return html[start:stop]

def main():
    html_file=REPO/"index.html"
    sha=subprocess.check_output(["git","hash-object",str(html_file)],text=True).strip()
    assert sha==SOURCE_BLOB, "Pinned production index.html blob does not match; abort"
    html=html_file.read_text(encoding="utf-8")
    catalog_match=re.search(
        r'<script type="application/json" id="ruby-strategies-json">([\s\S]*?)</script>',
        html
    )
    assert catalog_match, "source catalog not found"
    catalog=json.loads(catalog_match.group(1))
    assert len(catalog)==27 and len({row["code"] for row in catalog})==27
    assert catalog[-1]["code"]==27 and "#27" not in [row["code"] for row in catalog]
    assert "dualProtection" in html and "27 套策略中心" in html
    sources={}
    for name in MODULES:
        body=section(html,name)
        compile(body,name,"exec")
        sources[name]=body
        put("engine/"+name,body)
    put("spec/strategy_catalog.json",json.dumps({
        "repository": SOURCE_REPO, "source_commit":SOURCE_COMMIT,
        "index_blob_sha":SOURCE_BLOB,
        "count":27, "strategies":catalog,
    },ensure_ascii=False,indent=2)+"\n")

    # Preserve the official published descriptive text for all strategies.
    lines=[
        "# RUBY Smart Chip — 27 套籌碼策略",
        "",
        "本索引逐字使用正式版 strategy catalog 的策略名稱、分類、簡介、中掛與停止敘述。",
        "精確公式／多輪狀態，請以 engine/ 中原始 Python 模組及 release_rules.py 為準；",
        "不能只根據文字摘要在其他程式重新猜公式。",
        "",
        "| 編號 | 正式策略名 | 分類 |",
        "|---|---|---|",
    ]
    for row in catalog:
        lines.append("| #{:02d} | {} | {} |".format(row["code"],row["name"],row["kind"]))
    lines.extend(["","## 逐套規格",""])
    for row in catalog:
        lines.extend([
            "### #{:02d} {}".format(row["code"],row["name"]),
            "",
            "- 分類："+row["kind"],
            "- 簡介："+row["description"],
            "- 中："+row["win"],
            "- 掛："+row["loss"],
            "- 停止："+row["stop"],
            "",
        ])
    lines.extend([
        "## 移植特別檢核",
        "",
        "- #00 / #99 的進關方向不同，不能共用一個中掛分支。",
        "- #66 逐層每格獨立金額、可設零與空白，不能套一般倍率序列取代。",
        "- #26 等份、輪次、100% 歸本與鎖利需照現行 Python 版本，不把等份誤當關卡上限。",
        "- #27 勝進與負追序列分開；勝進依本輪已實現淨利縮注，不會因為超額就跳關。",
        "- #27 勝進的本金保護不等於負追或全計畫最大損失保護。",
        "",
        "請用本套件測試與目標程式實際賠率／平台結算逐項核對。",
        "",
    ])
    put("spec/STRATEGIES_27.md","\n".join(lines))

    put("README.md",textwrap.dedent("""\
        # RUBY Chip Port Kit V1

        將正式 RUBY Smart Chip 的 27 套計算策略整合到另一個單機程式的移植交接包。
        **不是 EXE、不是新網站，也不包含平台登入或自動下注能力。**

        ## 正式來源
        - Repository: https://github.com/rubytools-tw/ruby-smart-chip
        - Commit: 8424408dcd72a2f86f079204c1208822d8a0f1ba
        - Git blob of source index.html: 46848d7bc93660f5c300fe00bd4906bdd4242ce0
        - 核心：8 個原版 Python 模組，直接從該 Commit 的 index.html 內嵌原始碼抽出
        - 另外有 1 個新編寫的隔離 Adapter: engine/port_adapter.py

        ## 內容
        - engine/：完整 8 個正式策略計算模組 + port_adapter.py（不同計畫獨立）。
        - spec/：27 套正式策略索引、API、參數映射、移植說明、Golden Cases、來源校驗。
        - tests/：#27 正式 P0 的 27 項回歸測試 + 多計畫 Adapter 測試。
        - examples/：JSON Lines CLI，方便 C# / WebView2 / Python 的單機程式呼叫。

        ## 直接驗證（Python 3.12+，不需安裝套件）
            python -m unittest discover -s tests -p "test_*.py" -v

        ## 單機互動示例
            python examples/standalone_cli.py

        依序輸入一行 JSON 作為指令，例如：
            {"action":"start","payload":{"strategy":27,"operation":1000,"parts":10,"count":5,"market":"單球","maxSteps":8,"planned":35,"profitPct":10000,"lossPct":100,"minBet":1,"maxBet":20000,"dual_win_sequence":[1,2,4,8,16,2,4,8],"dual_loss_sequence":[1,2,4]}}
            {"action":"status","payload":{}}

        ## 移植邊界
        - 僅負責模擬報價和結算。目標程式自行管理 GUI、開獎、真實成交與回執。
        - 原 web_engine 是 module-global STATE；多計畫一定使用 ChipSession 進行狀態隔離。
        - 和局、退款、撤銷、取消、部分成交不可擅自轉成 loss；先作玩法適配。
        - 測試案例的固定賠率 9.6 是人工覆寫的測試條件，不能覆蓋原程式的單球賠率循環。
        - Windows EXE 如需免安裝 Python，必須由目標專案自己處理 runtime 封裝。
        - 不提供投資／下注保證，策略只改變配注與風險。
        - 不得把 27 項 #27 回歸測試誤讀為 27 套策略的完整端到端驗收。

        **舊版 xieboss1942/ruby-smart-chip 並非來源；正式 GitHub Pages 未被此套件修改。**
        """))

    put("spec/ENGINE_API.md",textwrap.dedent("""\
        # 核心 API 與參數對應

        原入口：engine/web_engine.py 的 web_call(action, payload_json)。
        參數 payload_json 為 JSON 字串；回傳 JSON 字串，格式為
        {"ok":true,"result":{...}} 或 {"ok":false,"error":"..."}。
        其他桌面語言推薦透過 engine/port_adapter.py 的 ChipSession.call(action,payload) 呼叫。

        ## Actions
        | action | payload | 意義 |
        |---|---|---|
        | validate | 新計畫設定 | 驗證參數、試算起注但不建立進行中計畫 |
        | start | 新計畫設定 | 建立計畫並確定首次有效報價 |
        | status | {} | 查詢下一局金額和完整狀態，不推進關卡 |
        | settle | {"outcome":"win" 或 "loss","actionId":"..."} | 回報已確定中掛並結算；actionId 支援防止重複提交 |
        | undo | {} | 撤銷上一筆可更正結果及相關帳目 |
        | choose | {"choice":"lock"/"roll"/"continue","percent":50} | 依原規則鎖利／滾利 |
        | resume | {} | 已暫停末階的合法恢復／換輪 |
        | finish | {} | 結算停止目前計畫 |
        | load | {"state":{...},"undo":{...}} | 將原備份資料載入核心 |
        | probability | {"value":60} | #23 凱利公式更新預估命中率 |
        | observe_cooldown | {"outcome":"win"/"loss"} | #07 冷卻觀察，不算真實投注 |

        ## 常用設定欄位
        | 設定 | 作用 |
        |---|---|
        | strategy | 策略編號：0,99,66,1..14,16..20,22..24,26,27 |
        | operation | 起始操作金 |
        | parts | 切分份數 |
        | count | 投注碼數；單球支援1～8 |
        | market | 單球 / 兩面盤 / 百家樂 |
        | maxSteps | 階段上限（部分策略依自訂序列長度） |
        | planned | 計畫局數／頁面批次顯示單位 |
        | profitPct / lossPct | 停利／停損比例 |
        | minBet / maxBet | 市場最低／最高單碼或單注限制 |
        | dual_win_sequence / dual_loss_sequence | #27 勝進及負追倍率 |
        | custom_win_sequence | #99 自訂勝進倍率 |
        | loss_sequence | #00 自訂負追倍率 |
        | layerStakes | #66 每格每碼金額 |
        | partsMin / partsMax | #26 區間等份設定 |
        | dualSequence | #06 兩池勝進倍率 |

        原版還有 #01～#10 的策略專屬設定；以 web_engine.new_state、
        sizing_v180.CONFIG_KEYS、策略表單的實際欄位為準，不擅自共用。

        ## 回傳資料
        - result.quote.per：當局每碼整數金額。
        - result.quote.count：碼數。
        - result.quote.total：當局總投注。
        - result.quote.rate：本次模擬結算賠率。
        - result.position：當前關卡／階段。
        - result.state：含盈虧、累積量、鎖利、輪次、關卡、暫停等完整狀態。
        - result.undo：最近可撤銷快照。
        - result.quote.dualProtection：只有 #27 勝進模式提供
          firstTotal / usableGain / maxTotal / requestedTotal / actualTotal / trimmed。

        ## 獨立狀態
        web_engine 的 STATE/UNDO/LAST_ACTION_ID 是模組全域欄位。
        每個計畫建立自己的 ChipSession；以快照持久化，其他計畫不可直接操作全域欄位。
        只在真實「已確認結果」發生時呼叫 settle。若目標平台結果未完成，不推進。
        """))

    put("spec/PORTING_GUIDE.md",textwrap.dedent("""\
        # 移植到另一套單機程式

        1. 保留目標程式的 GUI、OCR／開獎來源、原本的工作流程及授權設定。
        2. 僅增加或替換「策略計算服務」：engine/ + port_adapter.ChipSession。
        3. 目標程式輸入玩法、碼數、倍率、操作金、停損、限紅等 config。
        4. 新計畫先 validate 再 start；依 quote 顯示下一局配注。
        5. 本局已結算且確認只有中／掛時，才 settle(win/loss)。
        6. 支援 choose、undo、resume、finish；儲存 ChipSession.snapshot()。
        7. 讀取進行中資料時使用 ChipSession.from_snapshot()，不要僅保存 UI 設定。
        8. 遊戲玩法如含和局／取消／退款／未成交，由目標程式做 Adapter；
           核心沒有對這些狀態的一律 loss 規則，禁止任意映射。
        9. 不要在來源的 9.59/9.54 單球賠率循環上直接覆寫固定 9.6；
           9.6 僅供 Golden Case 固定收益驗算。
        10. 策略可分為中性、勝進、負追、雙向、等分；每套保留原始獨立分支。
        11. 多計畫／多帳號必須多個 ChipSession 和獨立存檔，不能共享進度或盈虧。
        12. 完成整合後逐套與原版對照初注、中掛、連續結果、末關、換輪、
            停利停損、限紅、縮注、鎖利／滾利、撤銷、存檔／讀檔。
        13. 最後才打包 Windows EXE，無須讓一般使用者另外安裝 Python；
            目標程式既有正常設定不可任意改動。

        **風險限制：**
        #27 的 100 元勝進循環保本上限不包含首掛後的獨立負追或多次重開。
        配注演算不改變遊戲勝率，也不提供任何保證獲利。
        """))
    put("spec/SOURCE_PROVENANCE.txt",
        "Repository: "+SOURCE_REPO+"\nCommit: "+SOURCE_COMMIT+
        "\nindex.html Git blob SHA: "+SOURCE_BLOB+
        "\nPython sources extracted in full from embedded py-src-* script tags.\n"
        "No API tokens, accounts or live wagering actions included.\n")

    adapter=textwrap.dedent("""\
        \"\"\"Instance isolation for official module-global web_engine. No network.\"\"\"
        import copy
        import json
        import threading

        import web_engine

        _ENGINE_LOCK = threading.RLock()

        class ChipSession:
            \"\"\"A self-contained staking plan: state, undo and action ID.\"\"\"

            def __init__(self, state=None, undo=None, last_action_id=None):
                self.state = copy.deepcopy(state)
                self.undo = copy.deepcopy(undo)
                self.last_action_id = last_action_id

            def call(self, action, payload=None):
                if not isinstance(action, str) or not action:
                    raise ValueError("action must be a nonempty string")
                if payload is None:
                    payload={}
                if not isinstance(payload, dict):
                    raise ValueError("payload must be an object/dict")
                with _ENGINE_LOCK:
                    old=(web_engine.STATE,web_engine.UNDO,web_engine.LAST_ACTION_ID)
                    try:
                        web_engine.STATE=copy.deepcopy(self.state)
                        web_engine.UNDO=copy.deepcopy(self.undo)
                        web_engine.LAST_ACTION_ID=self.last_action_id
                        data=json.loads(web_engine.web_call(action,json.dumps(payload,ensure_ascii=False)))
                        if data.get("ok") is True:
                            self.state=copy.deepcopy(web_engine.STATE)
                            self.undo=copy.deepcopy(web_engine.UNDO)
                            self.last_action_id=web_engine.LAST_ACTION_ID
                        return data
                    finally:
                        (web_engine.STATE,web_engine.UNDO,web_engine.LAST_ACTION_ID)=old

            def snapshot(self):
                with _ENGINE_LOCK:
                    return copy.deepcopy({
                        "state":self.state,
                        "undo":self.undo,
                        "last_action_id":self.last_action_id
                    })

            @classmethod
            def from_snapshot(cls, data):
                if not isinstance(data, dict):
                    raise ValueError("snapshot must be dict")
                return cls(
                    state=data.get("state"),
                    undo=data.get("undo"),
                    last_action_id=data.get("last_action_id")
                )
        """)
    compile(adapter,"port_adapter.py","exec")
    put("engine/port_adapter.py",adapter)

    cli=textwrap.dedent("""\
        #!/usr/bin/env python3
        \"\"\"stdin/stdout JSON Lines example; local only, no pip modules needed.\"\"\"
        import json
        import sys
        from pathlib import Path
        sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"engine"))
        from port_adapter import ChipSession

        session=ChipSession()
        for line in sys.stdin:
            if not line.strip():
                continue
            try:
                item=json.loads(line)
                action=item.get("action")
                payload=item.get("payload") or {}
                if action=="snapshot":
                    result={"ok":True,"result":session.snapshot()}
                elif action=="restore":
                    session=ChipSession.from_snapshot(payload)
                    result={"ok":True,"result":session.snapshot()}
                else:
                    result=session.call(action,payload)
            except Exception as error:
                result={"ok":False,"error":str(error)}
            print(json.dumps(result,ensure_ascii=False,allow_nan=False),flush=True)
        """)
    compile(cli,"standalone_cli.py","exec")
    put("examples/standalone_cli.py",cli)

    sample={
        "strategy":27,"operation":1000,"parts":10,"count":5,"maxSteps":8,
        "planned":35,"market":"單球","profitPct":10000,"lossPct":100,
        "minBet":1,"maxBet":20000,
        "dual_win_sequence":[1,2,4,8,16,2,4,8],
        "dual_loss_sequence":[1,2,4]
    }
    put("spec/GOLDEN_CASES.json",json.dumps({
        "source_commit":SOURCE_COMMIT,
        "warning":"9.6 is injected ONLY during reference test; source default single-ball payout differs.",
        "cases":[
            {"id":"27-eight-wins","config":sample,"override_rate":9.6,
             "override_payout_cycle_enabled":False,
             "outcomes":["win"]*8,
             "expected_bet_totals":[100,190,365,700,1345,200,400,800],
             "expected_total_volume":4100,"expected_pnl":3772,
             "expected_next_total":100},
            {"id":"27-three-loss-chase","config":sample,
             "outcomes":["loss"]*3,
             "expected_bet_totals":[100,200,400],
             "expected_pnl":-700,"expected_status":"paused_strategy"},
            {"id":"27-win-then-loss","config":sample,
             "override_rate":9.6,
             "override_payout_cycle_enabled":False,
             "outcomes":["win","loss"],
             "expected_bet_totals":[100,190],
             "expected_pnl":-98,"expected_next_total":100},
        ]
    },ensure_ascii=False,indent=2)+"\n")

    # Adapt the 27 GitHub Actions–verified #27 tests to the extracted modules.
    original=(REPO/"tools"/"validated_27_p0_source.py").read_text(encoding="utf-8")
    start=original.index("def call(name, payload=None):")
    header=textwrap.dedent("""\
        #!/usr/bin/env python3
        \"\"\"Ported #27 P0 regression tests, unchanged core assertions.\"\"\"
        import copy
        import json
        import re
        import sys
        import unittest
        from pathlib import Path

        ROOT=Path(__file__).resolve().parent.parent
        sys.path.insert(0,str(ROOT/"engine"))
        catalog=json.loads((ROOT/"spec"/"strategy_catalog.json").read_text(encoding="utf-8"))["strategies"]
        HTML='<script type="application/json" id="ruby-strategies-json">'+json.dumps(catalog,ensure_ascii=False)+'</script><h2>27 套策略中心</h2>'
        import web_engine as web
        import sizing_v180 as sizing
        import progression

        """)
    test_source=header+original[start:]
    if len(re.findall(r"^\s*def test_",test_source,re.M))!=27:
        raise AssertionError("validated test count mismatch")
    compile(test_source,"test_27_p0.py","exec")
    put("tests/test_27_p0.py",test_source)

    tests=textwrap.dedent("""\
        import json
        import sys
        import unittest
        from pathlib import Path

        ROOT=Path(__file__).resolve().parent.parent
        sys.path.insert(0,str(ROOT/"engine"))
        import strategy_engine
        from port_adapter import ChipSession

        CONFIG={
           "strategy":27,"operation":1000,"parts":10,"count":5,
           "maxSteps":8,"planned":35,"market":"單球",
           "profitPct":10000,"lossPct":100,"minBet":1,"maxBet":20000,
           "dual_win_sequence":[1,2,4,8,16,2,4,8],
           "dual_loss_sequence":[1,2,4]
        }

        class AdapterTests(unittest.TestCase):
            def ok(self,data):
                self.assertTrue(data["ok"],data)
                return data["result"]

            def test_catalog_27_unique(self):
                catalog=json.loads((ROOT/"spec"/"strategy_catalog.json").read_text(encoding="utf-8"))
                self.assertEqual(catalog["count"],27)
                self.assertEqual(len({x["code"] for x in catalog["strategies"]}),27)
                self.assertEqual(len(strategy_engine.CATALOG),27)

            def test_two_plans_independent(self):
                a,b=ChipSession(),ChipSession()
                self.ok(a.call("start",CONFIG))
                self.ok(b.call("start",CONFIG))
                self.ok(a.call("settle",{"outcome":"win","actionId":"a-1"}))
                self.assertEqual(self.ok(a.call("status"))["state"]["wins"],1)
                self.assertEqual(self.ok(b.call("status"))["state"]["wins"],0)
                self.ok(a.call("undo"))
                self.assertEqual(self.ok(a.call("status"))["state"]["wins"],0)

            def test_deduplicate_per_plan(self):
                plan=ChipSession()
                self.ok(plan.call("start",CONFIG))
                self.ok(plan.call("settle",{"outcome":"win","actionId":"once"}))
                self.ok(plan.call("settle",{"outcome":"win","actionId":"once"}))
                self.assertEqual(self.ok(plan.call("status"))["state"]["wins"],1)

            def test_snapshot_restore(self):
                plan=ChipSession()
                self.ok(plan.call("start",CONFIG))
                self.ok(plan.call("settle",{"outcome":"win"}))
                saved=plan.snapshot()
                restored=ChipSession.from_snapshot(saved)
                self.assertEqual(self.ok(restored.call("status"))["quote"]["total"],
                                 self.ok(plan.call("status"))["quote"]["total"])

            def test_failed_call_does_not_mutate(self):
                plan=ChipSession()
                self.ok(plan.call("start",CONFIG))
                before=plan.snapshot()
                result=plan.call("settle",{"outcome":"oops"})
                self.assertFalse(result["ok"])
                self.assertEqual(plan.snapshot(),before)

            def test_golden_eight_wins(self):
                import web_engine
                test=json.loads((ROOT/"spec"/"GOLDEN_CASES.json").read_text(encoding="utf-8"))["cases"][0]
                state=web_engine.new_state(test["config"])
                state["payout_cycle_enabled"]=False
                state["payout_multiplier"]=9.6
                plan=ChipSession(state=state)
                amounts=[]
                for outcome in test["outcomes"]:
                    q=self.ok(plan.call("status"))["quote"]
                    amounts.append(q["total"])
                    self.ok(plan.call("settle",{"outcome":outcome}))
                self.assertEqual(amounts,test["expected_bet_totals"])
                self.assertEqual(plan.state["total_bet"],test["expected_total_volume"])
                self.assertEqual(plan.state["pnl"],test["expected_pnl"])
        """)
    compile(tests,"test_adapter.py","exec")
    put("tests/test_adapter.py",tests)

    manifest={
        "kit":KIT_NAME,"source_repository":SOURCE_REPO,
        "source_commit":SOURCE_COMMIT,
        "source_index_blob":SOURCE_BLOB,
        "strategy_count":len(catalog),
        "source_module_count":len(MODULES),
        "files":{},
    }
    for path in sorted(KIT.rglob("*")):
        if path.is_file():
            manifest["files"][str(path.relative_to(KIT)).replace("\\","/")]={
                "bytes":path.stat().st_size,
                "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            }
    put("spec/MANIFEST.json",json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")

    # Tests run against real extracted portable modules, before ZIP is published.
    test_result=subprocess.run(
        [sys.executable,"-m","unittest","discover","-s","tests","-p","test_*.py","-v"],
        cwd=str(KIT),capture_output=True,text=True,timeout=90
    )
    print(test_result.stdout)
    print(test_result.stderr)
    if test_result.returncode:
        raise RuntimeError("Port kit regression tests failed; ZIP not published")
    total=len(re.findall(r"^\s*def test_",test_source,re.M))+len(re.findall(r"^\s*def test_",tests,re.M))
    print("PORT_KIT_TESTS_PASSED expected_cases="+str(total))

    output=REPO/(KIT_NAME+".zip")
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for file in sorted(KIT.rglob("*")):
            if file.is_file() and "__pycache__" not in file.parts and file.suffix!=".pyc":
                archive.write(file,arcname=str(file.relative_to(ROOT_TMP)).replace("\\","/"))
    with zipfile.ZipFile(output) as archive:
        invalid=archive.testzip()
        assert invalid is None, "ZIP CRC failure: "+str(invalid)
        names=archive.namelist()
        assert len(names)==len(manifest["files"])+1
        assert all(n.startswith(KIT_NAME+"/") for n in names)
        assert not any("index.html" in n for n in names)
    print("PORT_KIT_READY:",output.name,"bytes:",output.stat().st_size,"entries:",len(names))
    print("ZIP_SHA256:",hashlib.sha256(output.read_bytes()).hexdigest())
    shutil.rmtree(ROOT_TMP)

if __name__=="__main__":
    main()
