from pprint import pprint

from texttosql.db import create_database_utils_from_env

db = create_database_utils_from_env()

pprint(db.get_table_schema("orders"))

db.dispose()