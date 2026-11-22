import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "raw"


def save_csv(filename, columns, rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    path = DATA_DIR / filename

    with path.open("w", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=columns
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Created: {path.name}")


def main():
    orders = [
        {
            "order_id": "ORD-001",
            "customer_id": "C101",
            "amount": "150.00"
        },
        {
            "order_id": "ORD-002",
            "customer_id": "C102",
            "amount": "275.50"
        },
        {
            "order_id": "ORD-003",
            "customer_id": "C103",
            "amount": "99.99"
        }
    ]

    save_csv(
        "orders_valid.csv",
        ["order_id", "customer_id", "amount"],
        orders
    )

    broken_orders = [
        {
            "order_id": row["order_id"],
            "customer_key": row["customer_id"],
            "amount": row["amount"]
        }
        for row in orders
    ]

    save_csv(
        "orders_broken.csv",
        ["order_id", "customer_key", "amount"],
        broken_orders
    )

    print("Simulation data ready.")


if __name__ == "__main__":
    main()
