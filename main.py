from pathlib import Path

from ai_assisted.interface import run_app


def main() -> None:
    data_file = Path(__file__).resolve().with_name("user_products.csv")
    run_app(data_file)


if __name__ == "__main__":
    main()
