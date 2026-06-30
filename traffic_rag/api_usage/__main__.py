"""Show or clean the local Gemini usage counters."""

from __future__ import annotations

import argparse

from traffic_rag.api_usage import UsageTracker
from traffic_rag.runtime.gemini import config_from_env


def main() -> int:
    parser = argparse.ArgumentParser(description="Quản lý bộ đếm Gemini API theo project")
    parser.add_argument("--cleanup", action="store_true", help="xóa cửa sổ quota cũ")
    args = parser.parse_args()

    config = config_from_env()
    if not config.usage_tracking_enabled:
        print("Gemini usage tracking đang tắt.")
        return 0

    tracker = UsageTracker(
        config.usage_database_path,
        rpm_limit=int(config.usage_rpm_limit),
        daily_limit=int(config.usage_daily_limit),
        tpm_limit=config.usage_tpm_limit,
    )
    if args.cleanup:
        print(f"Đã xóa {tracker.cleanup()} dòng quota cũ.")
        return 0

    projects = config.project_ids
    if not projects:
        print("Chưa cấu hình GEMINI_API_KEYS/GEMINI_API_PROJECTS.")
        return 1

    print(f"Model: {config.model_id}")
    print(f"Database: {config.usage_database_path}")
    print("Project\tRPM\tTPM(input)\tRPD\tTokens/day (in/out/thought/total)")
    for project_id in dict.fromkeys(projects):
        snapshot = tracker.snapshot(project_id=project_id, model_id=config.model_id)
        print(
            f"{project_id}\t"
            f"{snapshot.minute_count}/{snapshot.rpm_limit}\t"
            f"{snapshot.minute_input_tokens}/"
            f"{snapshot.tpm_limit if snapshot.tpm_limit is not None else 'unlimited'}\t"
            f"{snapshot.daily_count}/{snapshot.daily_limit}\t"
            f"{snapshot.daily_input_tokens}/{snapshot.daily_output_tokens}/"
            f"{snapshot.daily_thought_tokens}/{snapshot.daily_total_tokens}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
