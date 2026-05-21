from texttosql.agent import run_agent


questions = [
  "数据库里有哪些表？",
  "orders 表有哪些字段？",
  "查询前5条订单",
  "Alice和Bob分别居住在哪？"
]

for question in questions:
  print("=" * 80)
  print("问题:", question)
  result = run_agent(question)
  print("结果:")
  print(result)
  print()