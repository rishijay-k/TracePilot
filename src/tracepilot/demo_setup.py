"""Create synthetic TracePilot demo CSVs safely."""

import csv
from pathlib import Path

from .simulator import DATA_DIR


SAMPLES = {
    "orders_healthy.csv": (
        ["order_id", "customer_id", "amount"],
        [
            ["ORD-001", "C101", "150.00"],
            ["ORD-002", "C102", "275.50"],
            ["ORD-003", "C103", "99.99"],
        ],
    ),
    "orders_broken.csv": (
        ["order_id", "customer_key", "amount"],
        [
            ["ORD-001", "C101", "150.00"],
            ["ORD-002", "C102", "275.50"],
            ["ORD-003", "C103", "99.99"],
        ],
    ),
}


def create_demo_data(data_dir=DATA_DIR):
    data_dir = Path(data_dir)

    if data_dir.is_symlink():
        raise ValueError(
            "Demo data directory cannot be a symlink"
        )

    data_dir.mkdir(parents=True, exist_ok=True)

    result = {
        "created": [],
        "preserved": [],
    }

    for filename, (columns, rows) in SAMPLES.items():
        path = data_dir / filename

        if path.is_symlink():
            raise ValueError(
                f"Refusing symbolic link: {filename}"
            )

        if path.exists():
            if not path.is_file():
                raise ValueError(
                    f"Not a regular file: {filename}"
                )

            result["preserved"].append(filename)
            continue

        try:
            with path.open(
                "x",
                encoding="utf-8",
                newline="",
            ) as file:
                writer = csv.writer(file)
                writer.writerow(columns)
                writer.writerows(rows)

        except FileExistsError:
            result["preserved"].append(filename)
        else:
            result["created"].append(filename)

    return result


def main():
    result = create_demo_data()

    print("TracePilot Safe Demo Setup")
    print("--------------------------")

    for filename in result["created"]:
        print("CREATED:", filename)

    for filename in result["preserved"]:
        print("PRESERVED:", filename)

    print("Existing source files were not overwritten.")
    print("Production repair: DISABLED")


if __name__ == "__main__":
    main()
