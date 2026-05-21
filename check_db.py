from texttosql.db import create_database_utils_from_env

db = create_database_utils_from_env()
print(db.get_table_names())
db.dispose()