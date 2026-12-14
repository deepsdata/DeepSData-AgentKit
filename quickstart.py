"""Exercise DeepSData AgentKit on a disposable project, without a model."""

import argparse
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zh", action="store_true", help="Show the report in Simplified Chinese")
    chinese = parser.parse_args().zh

    def report(en, zh):
        print(zh if chinese else en)

    if sys.version_info < (3, 9):
        raise SystemExit("Python 3.9+ required / 请使用 Python 3.9 或更高版本")
    sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
    from build_demo import drill, replay
    from agent_run_checks import __version__

    print("DeepSData AgentKit " + __version__)
    same, change = replay(), replay(changed=True)
    if ([row[-1] for row in same] != ["allow"] * 4 + ["read_cycle"]
            or [row[-1] for row in change] != ["allow"] * 5):
        raise SystemExit("Unexpected tool decisions / 工具调用检查未通过")
    report("1  Held read 5 of 5 on unchanged input. Allowed all 5 after a change.",
           "1  内容不变时拦截第 5 次读取，内容发生变化时 5 次均放行。")
    before, pending, after = drill()
    if (before["status"] != "failed" or before["failed"] != ["regression"]
            or before["passed"] != ["original"]):
        raise SystemExit("Missed the quantity error / 未能检出数量计算错误")
    report("2  The quantity test caught the faulty order total (175 instead of 475 cents).",
           "2  多件商品测试检出了计价错误，订单应为 475 分，原程序只算出 175 分。")
    if (pending["status"] != "unknown" or pending["revision"] == before["revision"]
            or pending["passed"] or pending["failed"]
            or set(pending["missing"]) != {"original", "regression"}):
        raise SystemExit("Stale results reused / 错误沿用了旧测试结果")
    report("3  After the edit, both tests were pending at handoff.",
           "3  修改代码后，交接记录将两项测试都标为待复测。")
    if (after["status"] != "passed" or pending["revision"] != after["revision"]
            or set(after["passed"]) != {"original", "regression"}):
        raise SystemExit("Retest failed / 复测未通过")
    report("PASS  2/2 tests passed on the corrected revision.",
           "PASS  修复后的版本通过了全部 2 项测试。")


if __name__ == "__main__":
    main()
