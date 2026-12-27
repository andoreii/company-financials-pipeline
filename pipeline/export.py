from pathlib import Path

import pandas as pd

from pipeline.db import connect

EXPORT_DIR = Path("data/export")
TABLES = ["dim_company", "fct_financials", "mart_yearly", "mart_screener"]


def export():
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        for table in TABLES:
            columns = conn.execute(
                """
                select column_name, data_type from information_schema.columns
                where table_schema = 'analytics' and table_name = %s
                order by ordinal_position
                """,
                (table,),
            ).fetchall()
            select = ", ".join(
                f"{name}::float8" if kind == "numeric" else name for name, kind in columns
            )
            rows = conn.execute(f"select {select} from analytics.{table} order by 1, 2, 3, 4, 5, 6")
            frame = pd.DataFrame(rows.fetchall(), columns=[name for name, _ in columns])
            frame.to_parquet(EXPORT_DIR / f"{table}.parquet", index=False, compression="zstd")
            print(f"{table}: {len(frame)} rows")


if __name__ == "__main__":
    export()
