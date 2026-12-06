"""Batch ORIGINAL L2M3 with original publisher parsers and welding prompts."""
import random
import sys
from pathlib import Path
from .batch_runtime import run_batch, write_json
from .published_result import compact_result


def build_processor(args, llm):
    upstream = Path(__file__).resolve().parent / 'upstream'
    sys.path.insert(0, str(upstream))
    from llm_miner.reader import JournalReader
    from llm_miner.agent import LLMMiner
    agent = LLMMiner.from_llm(llm, llm) if llm is not None else None
    def process(file, folder):
        journal = JournalReader.from_file(str(file), args.publisher)
        if not journal.elements: raise ValueError('Original L2M3 parser found no elements; check --publisher')
        write_json(folder / 'parsed.json', journal.to_dict())
        if args.dry_run: return {'input_count': len(journal.elements), 'doi': journal.doi}
        random.seed(0)  # Original table example selection is otherwise random.
        try:
            agent.invoke({'paragraph': journal, 'token_checker': None})
        finally:
            write_json(folder / 'result.json', journal.to_dict())
            write_json(folder / 'benchmark_result.json', compact_result(journal.result.to_dict()))
        elements = journal.cln_elements if journal.cln_elements else journal.elements
        errors = [e.intermediate_step['batch_error'] for e in list(journal.elements) + list(elements)
                  if 'batch_error' in e.intermediate_step]
        return {'doi': journal.doi, 'records': len(journal.result), 'status': 'partial' if errors else 'success', 'error': '; '.join(errors) or None}
    return process


if __name__ == '__main__':
    raise SystemExit(run_batch('l2m3', build_processor))
