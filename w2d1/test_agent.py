# test_agent.py
from agent import SimpleAgent

agent = SimpleAgent()
print("Агент создан. Запускаем тестовый запрос...")
answer = agent.run("Сколько будет 124 умножить на 45?")
print("Ответ агента:", answer)