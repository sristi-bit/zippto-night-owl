"""Read-only guard for LLM-written SQL (Ask Zippto). Defence in depth: regex + DuckDB with external access off."""
import re

BAD = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|pragma|install|load|export|import|call|set|"
    r"read_csv|read_parquet|read_json|read_text|glob|httpfs|exec|truncate|replace\s+into)\b", re.I)


def check(sql: str) -> str:
    s = re.sub(r"--[^\n]*", " ", sql)
    if "/*" in s:
        raise ValueError("Comments are not allowed")
    s = s.strip().rstrip(";").strip()
    if ";" in s:
        raise ValueError("Only one statement is allowed")
    if not re.match(r"^(with|select)\b", s, re.I):
        raise ValueError("Only SELECT queries are allowed")
    if BAD.search(s):
        raise ValueError("Query contains a forbidden keyword")
    return s


def run_safe(con, sql: str, limit: int = 500):
    s = check(sql)
    return con.execute(f"SELECT * FROM ({s}) AS q LIMIT {int(limit)}").df()
