# measure_ollama.py
import argparse
import json
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

OLLAMA_URL = "http://localhost:11434"
MODELS = ["qwen3.5:4b", "qwen3.5:9b", "qwen3.5:27b"]

BASE_DIR = Path(__file__).parent.resolve()
OUT_DIR = BASE_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)
REPORT_MD = OUT_DIR / "day26_report.md"
REPORT_JSON = OUT_DIR / "day26_raw.json"


def api_generate(prompt, model, think=False, num_ctx=None):
    body = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": think,
    }
    if num_ctx is not None:
        body["options"] = {"num_ctx": num_ctx}
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as resp:
        result = json.loads(resp.read().decode("utf-8"))
    return result, time.time() - t0


def ollama_ram_mb():
    ps = ("Get-Process | Where-Object {$_.ProcessName -match "
          "'ollama|llama|runner'} | Measure-Object WorkingSet64 -Sum "
          "| Select-Object -ExpandProperty Sum")
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps], text=True
        ).strip()
        return round(int(out) / 1024 / 1024, 1) if out else 0.0
    except Exception:
        return None


def ollama_stop(model):
    """Выгружает модель из памяти Ollama (чтобы следующий тест был с чистой RAM)."""
    try:
        subprocess.run(["ollama", "stop", model],
                       capture_output=True, timeout=120)
        time.sleep(2)  # даём Ollama освободить память
    except Exception:
        pass


def measure(prompt, model, think=False, num_ctx=None):
    result, wall = api_generate(prompt, model, think=think, num_ctx=num_ctx)
    ec = result.get("eval_count", 0) or 0
    ed = result.get("eval_duration", 1) or 1
    pc = result.get("prompt_eval_count", 0) or 0
    pd = result.get("prompt_eval_duration", 1) or 1
    ld = result.get("load_duration", 0) or 0
    tok_s = ec / (ed / 1e9) if ed else 0
    prompt_tok_s = pc / (pd / 1e9) if pd else 0
    return {
        "wall_s": round(wall, 2),
        "load_s": round(ld / 1e9, 2),
        "prompt_tokens": pc,
        "completion_tokens": ec,
        "tok_s": round(tok_s, 2),
        "prompt_tok_s": round(prompt_tok_s, 2),
        "ram_mb": ollama_ram_mb(),
        "response": (result.get("response") or "").replace("\n", " ")[:200],
    }


PROMPTS = [
    ("short",  "Скажи одним предложением: что такое Ollama?"),
    ("medium", "Объясни в 3-4 предложениях, чем отличаются модели 3B и 7B параметров."),
    ("long",   "Напиши подробное объяснение (10-15 предложений), как работает RAG: "
               "от индексации до ответа."),
]

CTX_LIST = [2048, 4096, 8192, 16384, 32768]


def section(title):
    print("\n" + "=" * 80)
    print(f"  {title}")
    print("=" * 80)


def part_basic():
    section("ЧАСТЬ 1: 3 запроса × 3 модели (first / second)")
    data = {}
    for model in MODELS:
        print(f"\n{'─' * 80}\n  МОДЕЛЬ: {model}\n{'─' * 80}")
        data[model] = {}
        for name, prompt in PROMPTS:
            try:
                r1 = measure(prompt, model)
                r2 = measure(prompt, model)
                data[model][name] = {"first": r1, "second": r2}
            except Exception as e:
                data[model][name] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
                print(f"\n[{name}] ERROR: {type(e).__name__}: {str(e)[:120]}")
                continue
            print(f"\n[{name}] {prompt[:70]}")
            print(f"  first : wall={r1['wall_s']:>6}s load={r1['load_s']:>5}s "
                  f"tok/s={r1['tok_s']:>5} prompt_tok/s={r1['prompt_tok_s']:>6} "
                  f"RAM={r1['ram_mb']}MB")
            print(f"  second: wall={r2['wall_s']:>6}s load={r2['load_s']:>5}s "
                  f"tok/s={r2['tok_s']:>5} prompt_tok/s={r2['prompt_tok_s']:>6} "
                  f"RAM={r2['ram_mb']}MB")
            print(f"  tokens: prompt={r2['prompt_tokens']}, "
                  f"completion={r2['completion_tokens']}")
            print(f"  response: {r2['response'][:120]}")
    return data


def _make_filler(ctx):
    """Filler ~ 85% от num_ctx в токенах. Для qwen3.5 русский ~4.3 симв/токен."""
    target_chars = int(ctx * 4.3 * 0.85)
    phrase = "Это тестовый текст для проверки контекста. "
    return (phrase * (target_chars // len(phrase) + 1))[:target_chars]


def part_context():
    section("ЧАСТЬ 2: граница по контексту (qwen3.5:4b, заполнение ~85%)")
    model = "qwen3.5:4b"
    rows = []
    print(f"{'num_ctx':>8} {'prompt_tok':>11} {'completion':>11} "
          f"{'tok/s':>7} {'wall':>8} {'RAM_MB':>8}  status")
    for ctx in CTX_LIST:
        filler = _make_filler(ctx)
        prompt = "Кратко резюмируй текст: " + filler
        try:
            r = measure(prompt, model, num_ctx=ctx)   # БЕЗ keep_alive=0
            rows.append({"num_ctx": ctx, "ok": True, **r})
            print(f"{ctx:>8} {r['prompt_tokens']:>11} "
                  f"{r['completion_tokens']:>11} {r['tok_s']:>7} "
                  f"{r['wall_s']:>7}s {r['ram_mb']:>8}  ok")
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:60]}"
            rows.append({"num_ctx": ctx, "ok": False, "error": err})
            print(f"{ctx:>8} {'—':>11} {'—':>11} {'—':>7} {'—':>8} {'—':>8}  "
                  f"ERROR: {err}")
        finally:
            ollama_stop(model)   # выгружаем перед следующим тестом
    return rows


def part_model_size():
    section("ЧАСТЬ 3: граница по размеру модели")
    rows = []
    print(f"{'model':<16} {'load_s':>7} {'tok/s':>7} {'RAM_MB':>8}  status")
    for m in MODELS:
        try:
            r = measure("Скажи 'ok' одним словом.", m)   # БЕЗ keep_alive=0
            rows.append({"model": m, "ok": True, **r})
            print(f"{m:<16} {r['load_s']:>7} {r['tok_s']:>7} "
                  f"{r['ram_mb']:>8}  ok")
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:60]}"
            rows.append({"model": m, "ok": False, "error": err})
            print(f"{m:<16} {'—':>7} {'—':>7} {'—':>8}  ERROR: {err}")
        finally:
            ollama_stop(m)
    return rows


def write_report(basic, context, size):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = []
    L.append(f"# День 26. Замеры локальных LLM (Ollama)\n\n")
    L.append(f"**Дата:** {ts}\n")
    L.append(f"**Модели:** {', '.join(MODELS)}\n")
    L.append(f"**Аппаратура:** Intel Core Ultra 7 165U, 32 GB RAM, "
             f"Intel Graphics (integrated, 4 GB shared)\n\n")

    if basic:
        L.append("## Сводная таблица (по моделям)\n\n")
        L.append("| Модель | Запрос | tok/s (first) | tok/s (second) | "
                 "load (first) | RAM (MB) | Completion tokens |\n")
        L.append("|---|---|---:|---:|---:|---:|---:|\n")
        for model in MODELS:
            for name, _ in PROMPTS:
                rec = basic.get(model, {}).get(name, {})
                if "error" in rec or not rec:
                    L.append(f"| {model} | {name} | ERROR | — | — | — | — |\n")
                    continue
                f1 = rec["first"]
                f2 = rec["second"]
                L.append(f"| {model} | {name} | {f1['tok_s']} | {f2['tok_s']} | "
                         f"{f1['load_s']}s | {f1['ram_mb']} | "
                         f"{f2['completion_tokens']} |\n")

    if context:
        L.append("\n## Граница по контексту (qwen3.5:4b, заполнение ~85%)\n\n")
        L.append("| num_ctx | prompt_tokens | completion | tok/s | wall (s) | "
                 "RAM (MB) | status |\n")
        L.append("|---:|---:|---:|---:|---:|---:|---|\n")
        for row in context:
            if row["ok"]:
                L.append(f"| {row['num_ctx']} | {row['prompt_tokens']} | "
                         f"{row['completion_tokens']} | {row['tok_s']} | "
                         f"{row['wall_s']} | {row['ram_mb']} | ok |\n")
            else:
                L.append(f"| {row['num_ctx']} | — | — | — | — | — | "
                         f"❌ {row['error']} |\n")

    if size:
        L.append("\n## Граница по размеру модели\n\n")
        L.append("| Модель | load (s) | tok/s | RAM (MB) | status |\n")
        L.append("|---|---:|---:|---:|---|\n")
        for row in size:
            if row["ok"]:
                L.append(f"| {row['model']} | {row['load_s']} | {row['tok_s']} | "
                         f"{row['ram_mb']} | ok |\n")
            else:
                L.append(f"| {row['model']} | — | — | — | ❌ {row['error']} |\n")

    L.append("\n## Размер моделей на диске\n\n")
    try:
        ps = ("$p = \"$env:USERPROFILE\\.ollama\\models\"; "
              "if (Test-Path $p) { Get-ChildItem $p -Recurse -File | "
              "Measure-Object Length -Sum | "
              "Select-Object -ExpandProperty Sum } else { 0 }")
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps], text=True
        ).strip()
        if out and int(out) > 0:
            gb = round(int(out) / 1024 / 1024 / 1024, 2)
            L.append(f"Все модели в `~/.ollama/models`: **{gb} GB**\n")
    except Exception:
        pass

    REPORT_MD.write_text("".join(L), encoding="utf-8")
    REPORT_JSON.write_text(
        json.dumps({"timestamp": ts, "models": MODELS,
                    "basic": basic, "context": context, "size": size},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n📄 Отчёт: {REPORT_MD}")
    print(f"📦 Сырые данные: {REPORT_JSON}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parts", nargs="+", type=int, default=[1, 2, 3],
                        help="Какие части запустить (1/2/3)")
    parser.add_argument("--merge", action="store_true",
                        help="Сохранить старые данные для пропущенных частей")
    args = parser.parse_args()

    print("=" * 80)
    print(f"  ЗАМЕРЫ OLLAMA: {MODELS}")
    print(f"  Части: {args.parts}")
    print("=" * 80)

    old = {}
    if args.merge and REPORT_JSON.exists():
        try:
            old = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
            print(f"  📂 Подгружены старые данные из {REPORT_JSON.name}")
        except Exception:
            old = {}

    # Очищаем память перед стартом (на случай, если что-то осталось)
    print("  🧹 Очищаю память от моделей...")
    for m in MODELS:
        ollama_stop(m)

    started = time.time()

    basic = part_basic() if 1 in args.parts else old.get("basic", {})
    context = part_context() if 2 in args.parts else old.get("context", [])
    size = part_model_size() if 3 in args.parts else old.get("size", [])
    write_report(basic, context, size)

    elapsed = time.time() - started
    minutes, seconds = divmod(int(elapsed), 60)

    section("ГОТОВО")
    print(f"\n⏱  Общее время выполнения: {minutes} мин {seconds} сек "
          f"({elapsed:.1f}s)")


if __name__ == "__main__":
    main()