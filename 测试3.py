from texttosql.tools import SQLQueryTool

tool = SQLQueryTool()
print(tool.invoke({"query": "select * from orders", "limit": 5}))
print(tool.invoke({"query": "select * from order_items", "limit": 5}))
print(tool.invoke({
    "query": """
     select o.order_id, c.customer_name, o.order_date
     from orders o
    join customers c on o.customer_id = c.customer_id
     """,
    "limit": 5
}))