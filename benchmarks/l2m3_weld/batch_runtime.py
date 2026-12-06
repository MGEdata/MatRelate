"""Shared sequential XML batch CLI; each run has independent usage accounting."""
import argparse
import csv
import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def run_batch(method, build_processor, argv=None):
    load_dotenv(Path(__file__).resolve().parents[2] / '.env', override=False)
    parser = argparse.ArgumentParser(description=f'{method}: batch XML extraction with API usage and timing')
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--model', default='qwen3.7-max')
    parser.add_argument('--base-url', default=os.getenv('DASHSCOPE_BASE_URL') or os.getenv('QWEN_API_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1')
    parser.add_argument('--temperature', type=float, default=0)
    parser.add_argument('--max-tokens', type=int, default=8192)
    parser.add_argument('--thinking', choices=['on', 'off'], default='off')
    parser.add_argument('--retries', type=int, default=2)
    parser.add_argument('--timeout', type=float, default=180)
    parser.add_argument('--publisher', choices=['elsevier', 'acs', 'rsc', 'springer'], default='elsevier', help='L2M3 original parser; default Elsevier XML')
    parser.add_argument('--limit', type=int, default=0)
    parser.add_argument('--overwrite', action='store_true')
    parser.add_argument('--dry-run', action='store_true', help='Parse XML and save inputs without API requests')
    args = parser.parse_args(argv)
    if args.retries < 0 or args.max_tokens <= 0 or args.limit < 0:
        parser.error('retries/limit must be nonnegative and max-tokens must be positive')
    root = args.input.resolve()
    files = sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() == '.xml') if root.is_dir() else ([root] if root.is_file() and root.suffix.lower() == '.xml' else [])
    if args.limit: files = files[:args.limit]
    if not files: parser.error('No XML files found')
    from .qwen_api import Meter, QwenChat
    meter = Meter()
    llm = None
    if not args.dry_run:
        from openai import OpenAI
        key = os.getenv('DASHSCOPE_API_KEY') or os.getenv('QWEN_API_KEY')
        if not key: parser.error('Set DASHSCOPE_API_KEY or QWEN_API_KEY')
        llm = QwenChat(client=OpenAI(api_key=key, base_url=args.base_url, timeout=args.timeout, max_retries=0),
                       meter=meter, model_name=args.model, temperature=args.temperature,
                       max_tokens=args.max_tokens, retries=args.retries, thinking=args.thinking == 'on')
    process = build_processor(args, llm)
    run_id = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    output = args.output.resolve() / method
    output.mkdir(parents=True, exist_ok=True)
    summaries = []
    batch_started = time.perf_counter()
    parent = root if root.is_dir() else root.parent
    for index, file in enumerate(files, 1):
        relative = file.relative_to(parent).as_posix()
        doc_key = file.stem[:70] + '-' + hashlib.sha256(relative.encode()).hexdigest()[:10]
        folder = output / doc_key
        folder.mkdir(exist_ok=True)
        marker = folder / ('parse_stats.json' if args.dry_run else 'stats.json')
        if marker.exists() and not args.overwrite:
            previous = json.loads(marker.read_text(encoding='utf-8'))
            if previous.get('status') == 'success':
                summaries.append({'file': relative, 'status': 'skipped', 'wall_seconds': 0})
                print(f'[{index}/{len(files)}] skipped {relative}', flush=True)
                continue
        # Keep old/failed attempts and their usage when rerunning a document.
        attempt_dir = folder / run_id
        attempt_dir.mkdir()
        meter.reset(attempt_dir / 'calls.jsonl')
        started = time.perf_counter()
        row = {'file': relative, 'status': 'success', 'error': None, 'run_id': run_id, 'output': str(attempt_dir)}
        try:
            row.update(process(file, attempt_dir))
        except Exception as exc:
            row.update(status='failed', error=str(exc))
        row.update(meter.summary())
        row['wall_seconds'] = round(time.perf_counter() - started, 3)
        write_json(attempt_dir / 'stats.json', row)
        write_json(marker, row)
        summaries.append(row)
        print(f'[{index}/{len(files)}] {relative}: {row["status"]}, {row["total_tokens"]} tokens, {row["wall_seconds"]} s', flush=True)
        save_summary(output, run_id, summaries, args, batch_started)
    save_summary(output, run_id, summaries, args, batch_started)
    return 1 if any(r['status'] != 'success' and r['status'] != 'skipped' for r in summaries) else 0


def save_summary(output, run_id, rows, args, started):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (output / f'summary-{run_id}.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    counts = {k: sum(r.get(k, 0) for r in rows) for k in ['input_tokens', 'output_tokens', 'total_tokens', 'reasoning_tokens', 'cached_input_tokens', 'api_attempts', 'api_errors', 'api_seconds']}
    write_json(output / f'summary-{run_id}.json', {
        'run_id': run_id, 'model': args.model, 'base_url': args.base_url,
        'thinking': args.thinking, 'dry_run': args.dry_run, 'temperature': args.temperature,
        'max_tokens': args.max_tokens, 'publisher': args.publisher,
        'wall_seconds': round(time.perf_counter() - started, 3), **counts,
        'usage_complete': all(r.get('usage_complete', True) for r in rows), 'documents': rows,
    })
