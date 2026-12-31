import json
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from main import run_agent

BASE_DIR = Path(__file__).resolve().parent
DATASET_PATH = BASE_DIR / "golden_dataset.json"
REPORT_PATH = BASE_DIR / "evaluation_report.json"


def load_dataset(path):
    """Load test cases from golden dataset."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def evaluate_ticket(case):
    """Evaluate a single test case."""
    try:
        # Run agent on test ticket
        result = run_agent(case["ticket_text"])
        
        # Extract key outputs
        category = result.get("category", "unknown")
        urgent = result.get("urgent", False)
        sensitive = result.get("sensitive", False)
        team = result.get("team", "unknown")
        jira_created = result.get("jira_created", False)
        slack_posted = result.get("slack_posted", False)
        
        # Perform checks
        category_ok = category == case["expected_category"]
        urgent_ok = urgent == case["expected_urgent"]
        sensitive_ok = sensitive == case["expected_sensitive"]
        team_ok = team == case["expected_team"]
        jira_ok = jira_created == case["should_create_jira"]
        slack_ok = slack_posted == case["should_post_slack"]
        
        # Overall pass
        overall_pass = all([
            category_ok,
            urgent_ok,
            sensitive_ok,
            team_ok,
            jira_ok,
            slack_ok
        ])
        
        return {
            "id": case["id"],
            "ticket_preview": case["ticket_text"][:60],
            "results": {
                "category": {
                    "expected": case["expected_category"],
                    "actual": category,
                    "pass": category_ok
                },
                "urgent": {
                    "expected": case["expected_urgent"],
                    "actual": urgent,
                    "pass": urgent_ok
                },
                "sensitive": {
                    "expected": case["expected_sensitive"],
                    "actual": sensitive,
                    "pass": sensitive_ok
                },
                "team": {
                    "expected": case["expected_team"],
                    "actual": team,
                    "pass": team_ok
                },
                "jira_created": {
                    "expected": case["should_create_jira"],
                    "actual": jira_created,
                    "pass": jira_ok
                },
                "slack_posted": {
                    "expected": case["should_post_slack"],
                    "actual": slack_posted,
                    "pass": slack_ok
                }
            },
            "pass": overall_pass,
            "error": None
        }
    
    except Exception as e:
        return {
            "id": case["id"],
            "ticket_preview": case["ticket_text"][:60],
            "results": {},
            "pass": False,
            "error": str(e)
        }


def run_evaluation():
    """Run evaluation on all test cases."""
    # Load dataset
    cases = load_dataset(DATASET_PATH)
    
    print(f"\n{'='*70}")
    print(f"Support Ticket Triager - Evaluation")
    print(f"{'='*70}")
    print(f"Total tickets: {len(cases)}\n")
    
    # Evaluate each case
    results = []
    start_time = time.time()
    
    for idx, case in enumerate(cases, 1):
        print(f"[{idx}/{len(cases)}] {case['id']}: {case['ticket_text'][:40]}...", end=" ", flush=True)
        result = evaluate_ticket(case)
        results.append(result)
        
        if result["error"]:
            print("❌ ERROR")
        elif result["pass"]:
            print("✅ PASS")
        else:
            print("❌ FAIL")
    
    elapsed = time.time() - start_time
    
    # Calculate stats
    passed = sum(1 for r in results if r["pass"])
    failed = len(results) - passed
    pass_rate = passed / len(results) if results else 0
    
    # Print summary
    print(f"\n{'='*70}")
    print(f"Evaluation Summary")
    print(f"{'='*70}")
    print(f"Total tickets: {len(results)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Pass rate: {pass_rate:.1%}")
    print(f"Time elapsed: {elapsed:.2f}s")
    
    # Detailed metrics
    if results:
        checks = {}
        for result in results:
            if not result["error"]:
                for check_name, check_result in result["results"].items():
                    if check_name not in checks:
                        checks[check_name] = {"pass": 0, "total": 0}
                    checks[check_name]["total"] += 1
                    if check_result["pass"]:
                        checks[check_name]["pass"] += 1
        
        print(f"\n{'='*70}")
        print(f"Check Breakdown")
        print(f"{'='*70}")
        for check_name, stats in checks.items():
            accuracy = stats["pass"] / stats["total"] if stats["total"] > 0 else 0
            print(f"  {check_name:20s}: {accuracy:.1%} ({stats['pass']}/{stats['total']})")
    
    # Save report
    report = {
        "total_tickets": len(results),
        "passed": passed,
        "failed": failed,
        "pass_rate": round(pass_rate, 3),
        "time_seconds": round(elapsed, 2),
        "results": results
    }
    
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Report saved: {REPORT_PATH}")
    print(f"{'='*70}\n")
    
    return report


if __name__ == "__main__":
    run_evaluation()
