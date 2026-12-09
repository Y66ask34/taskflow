"""PostgreSQL syntax validation plus the mandatory TaskFlow SQL safety policy."""
import re
import sys
from pathlib import Path
from sqlfluff.core import Linter

def inspect_sql(source):
    errors=[]
    cleaned=[]
    for line in source.splitlines():
        if line.startswith('\\'):
            if not line.startswith(('\\restrict ', '\\unrestrict ')):
                errors.append('SQLSEC01: executable psql meta-command')
        else:
            cleaned.append(line)
    parsed=Linter(dialect='postgres').parse_string('\n'.join(cleaned))
    errors.extend('SQLPARSE: '+str(v) for v in parsed.violations)
    if parsed.tree:
        for statement in parsed.tree.recursive_crawl('statement'):
            tokens=[s.raw.upper() for s in statement.raw_segments if s.is_code and not s.is_type('quoted_literal','comment')]
            words=' '.join(tokens)
            if re.search(r'\b(DROP|TRUNCATE|GRANT|REVOKE)\b',words):
                errors.append('SQLSEC02: destructive DDL or permission change')
            if tokens and tokens[0] in ['UPDATE','DELETE'] and 'WHERE' not in tokens:
                errors.append('SQLSEC03: unbounded UPDATE/DELETE')
            if re.search(r'\bSECURITY\s+DEFINER\b|\bCOPY\b.*\bPROGRAM\b|\bALTER\s+(SYSTEM|ROLE|USER)\b|\bCREATE\s+(ROLE|USER|EXTENSION)\b',words):
                errors.append('SQLSEC04: privilege or operating-system capability')
            if any(w in tokens for w in ['PG_READ_FILE','PG_WRITE_FILE','LO_IMPORT','LO_EXPORT','DBLINK_EXEC']):
                errors.append('SQLSEC05: unsafe server-side file/remote operation')
    return errors

def main():
    probes=['DROP TABLE tasks;', 'GRANT ALL ON tasks TO PUBLIC;', "UPDATE tasks SET title='x';", "COPY tasks TO PROGRAM 'id';"]
    assert all(inspect_sql(probe) for probe in probes), 'SQL security self-test failed'
    print('SQL security self-test: 4 unsafe examples rejected (none executed)')
    files=sorted(Path('db').rglob('*.sql'))
    assert files, 'No SQL files found'
    failures=0
    for path in files:
        errors=inspect_sql(path.read_text(encoding='utf-8-sig'))
        print(str(path)+': '+('; '.join(errors) if errors else 'PASS'))
        failures+=bool(errors)
    print(f'SQL files checked: {len(files)}; failed: {failures}')
    return int(bool(failures))

if __name__=='__main__':
    sys.exit(main())
