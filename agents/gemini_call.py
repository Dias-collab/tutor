"""Tiny standalone Gemini call for this project.

Usage:
  set TUTOR_BACKEND=gemini
  set GEMINI_API_KEY=...
  python agents/gemini_call.py "Say hello"
"""

from __future__ import annotations

import argparse
import os

import llm


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("prompt")
    parser.add_argument("--system", default="You are a concise English tutor.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    old_backend = os.environ.get("TUTOR_BACKEND")
    os.environ["TUTOR_BACKEND"] = "gemini"
    try:
        print(llm.gemini_chat(args.system, args.prompt, json_mode=args.json, timeout=120))
    finally:
        if old_backend is None:
            os.environ.pop("TUTOR_BACKEND", None)
        else:
            os.environ["TUTOR_BACKEND"] = old_backend


if __name__ == "__main__":
    main()
