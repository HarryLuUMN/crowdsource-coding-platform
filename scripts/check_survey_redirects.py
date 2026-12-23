"""Compare independently copied Prolific and Qualtrics settings offline."""

import csv
import re
import sys

from study_tasks import DSL_TASK_CATALOG


def check_redirects(rows):
    seen = set()
    studies = set()
    for line, row in enumerate(rows, 2):
        if len(row) != 5:
            raise ValueError(f"Line {line} needs five fields")
        dsl, study, url, branch_study, redirect = row
        if dsl not in DSL_TASK_CATALOG or dsl in seen:
            raise ValueError(f"Unexpected or repeated DSL on line {line}")
        if not study.strip() or study != study.strip() or study in studies or study != branch_study:
            raise ValueError(f"{dsl}: missing, reused or mismatched study ID")
        if not re.fullmatch(r"https://app\.prolific\.com/submissions/complete\?cc=[A-Za-z0-9]+", url):
            raise ValueError(f"{dsl}: check the default completion URL format")
        if redirect != url:
            raise ValueError(f"{dsl}: Qualtrics redirect differs from Prolific")
        seen.add(dsl)
        studies.add(study)
    missing = DSL_TASK_CATALOG.keys() - seen
    if missing:
        raise ValueError(f"Missing DSLs: {', '.join(sorted(missing))}")


if __name__ == "__main__":
    reader = csv.reader(sys.stdin)
    if next(reader, []) != ["dsl", "study_id", "prolific_url", "branch_study_id", "qualtrics_url"]:
        sys.exit("Expected CSV header from PROLIFIC_SETUP.md")
    try:
        check_redirects(reader)
    except ValueError as error:
        sys.exit(str(error))
    print("All study IDs and redirect URLs match the supplied configuration.")
