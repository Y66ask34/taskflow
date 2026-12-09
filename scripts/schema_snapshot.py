"""Canonical structural schema; excludes migration audit metadata and row data."""
import json
import os
from sqlalchemy import create_engine, text

queries = {
    'columns': """SELECT c.relname AS table_name, a.attnum AS position, a.attname AS name,
        pg_catalog.format_type(a.atttypid,a.atttypmod) AS type,
        a.attnotnull AS not_null, pg_get_expr(d.adbin,d.adrelid) AS default_value
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_attribute a ON a.attrelid=c.oid
        LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
        WHERE n.nspname='public' AND c.relkind='r' AND a.attnum>0 AND NOT a.attisdropped
        AND lower(c.relname) NOT IN ('databasechangelog','databasechangeloglock')
        ORDER BY c.relname,a.attnum""",
    'constraints': """SELECT c.relname AS table_name, k.conname AS name,
        pg_get_constraintdef(k.oid) AS definition FROM pg_constraint k
        JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND lower(c.relname) NOT IN ('databasechangelog','databasechangeloglock')
        ORDER BY c.relname,k.conname""",
    'indexes': """SELECT tablename AS table_name,indexname AS name,indexdef AS definition
        FROM pg_indexes WHERE schemaname='public'
        AND lower(tablename) NOT IN ('databasechangelog','databasechangeloglock')
        ORDER BY tablename,indexname""",
    'sequences': """SELECT sequencename AS name,data_type,start_value,min_value,max_value,
        increment_by,cycle,cache_size FROM pg_sequences
        WHERE schemaname='public' ORDER BY sequencename"""
}
with create_engine(os.environ['DATABASE_URL']).connect() as connection:
    result={name:[dict(row) for row in connection.execute(text(sql)).mappings()] for name,sql in queries.items()}
print(json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(',',':')))
