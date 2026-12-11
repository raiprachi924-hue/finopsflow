"""Task 4: build the star schema + analytical views from sql/schema.sql."""
from scripts.common import SQL_DIR, get_connection, split_sql

if __name__ == "__main__":
    con = get_connection()
    # duplicate key = every business column (all except the source row id and the derived quality flag)
    cols = [r[0] for r in con.execute("DESCRIBE raw_focus_clean").fetchall() if r[0] not in ("x_SourceRowId", "x_QualityFlags")]
    sql = (SQL_DIR / "schema.sql").read_text().replace("{DEDUP_COLS}", ", ".join(f'"{c}"' for c in cols))
    for _, stmt in split_sql(sql):
        con.execute(stmt)
    for kind in ("BASE TABLE", "VIEW"):
        for (n,) in con.execute("select table_name from information_schema.tables where table_type=? order by 1", [kind]).fetchall():
            print(f"{kind:10s} {n:22s} rows={con.execute(f'select count(*) from {n}').fetchone()[0]:,}")
    # integrity: every fact row must join to every dimension
    bad = con.execute("""select count(*) from fact_cost f
        left join dim_provider p using(provider_key) left join dim_service s using(service_key)
        left join dim_date d using(date_key) left join dim_region r using(region_key) left join dim_charge c using(charge_key)
        where p.provider_key is null or s.service_key is null or d.date_key is null or r.region_key is null or c.charge_key is null""").fetchone()[0]
    assert bad == 0, f"{bad} fact rows with missing dimension"
    print("referential integrity: OK")
    con.close()
