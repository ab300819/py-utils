#!/usr/bin/env python3

"""
AI Toolbox - A collection of AI-powered utilities

This module provides AI-powered tools with both CLI and programmatic interfaces
for extensibility (future GUI support).
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Generator, List, Literal, Optional

from openai import OpenAI


class AITranslator:
    """
    AI-powered translator using OpenAI API.

    This class provides translation functionality between Chinese and English.
    It can be used programmatically or through the CLI interface.
    """

    # Translation configuration
    DEFAULT_SYSTEM_PROMPT = (
        "You are a professional translator. "
        "Provide accurate and natural translations."
    )
    DEFAULT_TEMPERATURE = 0.3

    # Language detection thresholds
    CHINESE_CHAR_MIN = "\u4e00"
    CHINESE_CHAR_MAX = "\u9fff"
    CHINESE_DETECTION_THRESHOLD = 0.3

    # Language mappings
    LANGUAGE_NAMES = {
        "zh": "Chinese (Simplified)",
        "en": "English"
    }

    # Model selection preferences (in priority order)
    MODEL_PREFERENCES = [
        "gpt-4o",
        "gpt-4-turbo",
        "gpt-4",
        "gpt-3.5-turbo"
    ]
    FALLBACK_MODEL = "gpt-4o-mini"

    def __init__(
            self,
            api_key: str|None = None,
            model: str|None = None,
            system_prompt: str|None = None
    ):
        """
        Initialize the translator.

        Args:
            api_key: OpenAI API key. If None, reads from OPENAI_API_KEY env var.
            model: OpenAI model to use for translation. If None, uses latest available.
            system_prompt: Custom system prompt. If None, uses default.
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenAI API key is required. "
                "Set OPENAI_API_KEY environment variable or pass api_key parameter."
            )

        self.client = OpenAI(api_key=self.api_key)
        self.model = model or self._get_latest_model()
        self.system_prompt = system_prompt or self.DEFAULT_SYSTEM_PROMPT

    def _get_latest_model(self) -> str:
        """
        Get the latest available GPT model.

        Tries to fetch available models from OpenAI API and selects
        the latest model based on preference order. Falls back to
        a default model if the API call fails.

        Returns:
            str: Latest available model name or fallback model.
        """
        try:
            models = self.list_available_models()
            for prefix in self.MODEL_PREFERENCES:
                matching = [m for m in models if m.startswith(prefix)]
                if matching:
                    return sorted(matching, reverse=True)[0]
            return self.FALLBACK_MODEL
        except Exception:
            return self.FALLBACK_MODEL

    def list_available_models(self) -> List[str]:
        """
        Get list of available chat models from OpenAI API.

        Returns:
            List[str]: Sorted list of available GPT model names.

        Raises:
            RuntimeError: If the API call fails.
        """
        try:
            models = self.client.models.list()
            chat_models = [
                model.id for model in models.data
                if any(prefix in model.id for prefix in ["gpt-4", "gpt-3.5"])
            ]
            return sorted(chat_models, reverse=True)
        except Exception as e:
            raise RuntimeError(f"Failed to fetch models: {str(e)}") from e

    def detect_language(self, text: str) -> Literal["zh", "en"]:
        """
        Detect if the text is primarily Chinese or English.

        Uses a simple heuristic based on the ratio of Chinese characters
        in the text. If more than the threshold percentage of characters
        are Chinese, the text is considered Chinese.

        Args:
            text: Text to detect language from.

        Returns:
            Literal["zh", "en"]: "zh" for Chinese, "en" for English.
        """
        chinese_chars = sum(
            1 for char in text
            if self.CHINESE_CHAR_MIN <= char <= self.CHINESE_CHAR_MAX
        )
        total_chars = len(text.strip())

        if total_chars > 0:
            chinese_ratio = chinese_chars / total_chars
            if chinese_ratio > self.CHINESE_DETECTION_THRESHOLD:
                return "zh"
        return "en"

    def _build_prompt(
            self,
            text: str,
            source_lang: Literal["zh", "en"],
            target_lang: Literal["zh", "en"],
            custom_prompt_template: Optional[str] = None
    ) -> str:
        """
        Build translation prompt.

        Args:
            text: Text to translate.
            source_lang: Source language code.
            target_lang: Target language code.
            custom_prompt_template: Custom prompt template with {source_lang},
                                  {target_lang}, and {text} placeholders.

        Returns:
            str: Formatted prompt string ready for the API.
        """
        if custom_prompt_template:
            return custom_prompt_template.format(
                source_lang=self.LANGUAGE_NAMES[source_lang],
                target_lang=self.LANGUAGE_NAMES[target_lang],
                text=text
            )

        source_name = self.LANGUAGE_NAMES[source_lang]
        target_name = self.LANGUAGE_NAMES[target_lang]
        return (
            f"Translate the following text from {source_name} "
            f"to {target_name}. "
            f"Only provide the translation, without any explanations "
            f"or additional text.\n\n"
            f"Text: {text}"
        )

    def translate(
            self,
            text: str,
            target_lang: Optional[Literal["zh", "en"]] = None,
            source_lang: Optional[Literal["zh", "en"]] = None,
            custom_prompt_template: Optional[str] = None
    ) -> str:
        """
        Translate text between Chinese and English (non-streaming).

        Args:
            text: Text to translate.
            target_lang: Target language ("zh" or "en"). If None, auto-detect
                        and translate to the opposite language.
            source_lang: Source language ("zh" or "en"). If None, auto-detect.
            custom_prompt_template: Custom prompt template with {source_lang},
                                  {target_lang}, and {text} placeholders.

        Returns:
            str: Translated text.

        Raises:
            RuntimeError: If the translation API call fails.
        """
        if source_lang is None:
            source_lang = self.detect_language(text)

        if target_lang is None:
            target_lang = "en" if source_lang == "zh" else "zh"

        prompt = self._build_prompt(
            text, source_lang, target_lang, custom_prompt_template
        )

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.DEFAULT_TEMPERATURE
            )

            translation = response.choices[0].message.content.strip()
            return translation

        except Exception as e:
            raise RuntimeError(f"Translation failed: {str(e)}") from e

    def translate_stream(
            self,
            text: str,
            target_lang: Optional[Literal["zh", "en"]] = None,
            source_lang: Optional[Literal["zh", "en"]] = None,
            custom_prompt_template: Optional[str] = None
    ) -> Generator[str, None, None]:
        """
        Translate text with streaming (SSE-style) output.

        Args:
            text: Text to translate.
            target_lang: Target language ("zh" or "en"). If None, auto-detect
                        and translate to the opposite language.
            source_lang: Source language ("zh" or "en"). If None, auto-detect.
            custom_prompt_template: Custom prompt template with {source_lang},
                                  {target_lang}, and {text} placeholders.

        Yields:
            str: Chunks of translated text as they arrive.

        Raises:
            RuntimeError: If the translation streaming API call fails.
        """
        if source_lang is None:
            source_lang = self.detect_language(text)

        if target_lang is None:
            target_lang = "en" if source_lang == "zh" else "zh"

        prompt = self._build_prompt(
            text, source_lang, target_lang, custom_prompt_template
        )

        try:
            stream = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=self.DEFAULT_TEMPERATURE,
                stream=True
            )

            for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            raise RuntimeError(
                f"Translation streaming failed: {str(e)}"
            ) from e


class AIToolboxCLI:
    """
    Command-line interface for AI Toolbox.

    This class provides CLI functionality while keeping the core logic
    separate for future GUI integration.
    """

    # Language display names for CLI output
    LANGUAGE_DISPLAY_NAMES = {
        "zh": "Chinese",
        "en": "English"
    }

    def __init__(self):
        """Initialize the CLI with argument parser."""
        self.parser = self._build_parser()

    def _build_parser(self) -> argparse.ArgumentParser:
        """
        Build the argument parser.

        Returns:
            argparse.ArgumentParser: Configured argument parser.
        """
        parser = argparse.ArgumentParser(
            description="AI Toolbox - AI-powered utilities",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Examples:
  # List available models
  poetry run python3 src/utils/ai_toolbox.py models

  # Translate with streaming output (default)
  poetry run python3 src/utils/ai_toolbox.py translate "你好世界"
  poetry run python3 src/utils/ai_toolbox.py translate "Hello world"

  # Use custom prompt from file
  poetry run python3 src/utils/ai_toolbox.py translate "你好" \\
      --prompt-file custom_prompt.txt

  # Specify target language
  poetry run python3 src/utils/ai_toolbox.py translate "Hello" --target zh

  # Disable streaming
  poetry run python3 src/utils/ai_toolbox.py translate "你好" --no-stream
            """
        )

        subparsers = parser.add_subparsers(dest="command", help="Available commands")

        # Models command
        models_parser = subparsers.add_parser(
            "models",
            help="List available OpenAI models"
        )

        # Translate command
        translate_parser = subparsers.add_parser(
            "translate",
            help="Translate text between Chinese and English"
        )
        translate_parser.add_argument(
            "text",
            help="Text to translate"
        )
        translate_parser.add_argument(
            "--target",
            "-t",
            choices=["zh", "en"],
            help="Target language (zh=Chinese, en=English). Auto-detect if not specified."
        )
        translate_parser.add_argument(
            "--source",
            "-s",
            choices=["zh", "en"],
            help="Source language (zh=Chinese, en=English). Auto-detect if not specified."
        )
        translate_parser.add_argument(
            "--model",
            "-m",
            help="OpenAI model to use. If not specified, uses latest available model."
        )
        translate_parser.add_argument(
            "--prompt-file",
            "-p",
            help=(
                "Path to custom prompt template file. "
                "Template can use {source_lang}, {target_lang}, {text}."
            )
        )
        translate_parser.add_argument(
            "--no-stream",
            action="store_true",
            help="Disable streaming output (get complete response at once)"
        )

        return parser

    def run(self, args: Optional[List[str]] = None) -> None:
        """
        Run the CLI application.

        Args:
            args: Command-line arguments. If None, uses sys.argv.
        """
        parsed_args = self.parser.parse_args(args)

        if not parsed_args.command:
            self.parser.print_help()
            sys.exit(1)

        if parsed_args.command == "models":
            self._handle_models(parsed_args)
        elif parsed_args.command == "translate":
            self._handle_translate(parsed_args)

    def _handle_models(self, args) -> None:
        """
        Handle the models command.

        Args:
            args: Parsed command-line arguments.
        """
        try:
            translator = AITranslator()
            models = translator.list_available_models()

            print(f"Available OpenAI models ({len(models)} found):\n")
            for model in models:
                if model == translator.model:
                    print(f"  * {model} (default)")
                else:
                    print(f"    {model}")

        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            print("\nPlease set your OpenAI API key:", file=sys.stderr)
            print("  export OPENAI_API_KEY='your-api-key'", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    def _load_custom_prompt(self, prompt_file: str) -> str:
        """
        Load custom prompt template from file.

        Args:
            prompt_file: Path to the prompt template file.

        Returns:
            str: Contents of the prompt file.

        Raises:
            SystemExit: If the file doesn't exist.
        """
        prompt_path = Path(prompt_file)
        if not prompt_path.exists():
            print(
                f"Error: Prompt file not found: {prompt_file}",
                file=sys.stderr
            )
            sys.exit(1)
        return prompt_path.read_text(encoding="utf-8").strip()

    def _print_translation_info(
            self,
            model: str,
            source_lang: Literal["zh", "en"],
            target_lang: Optional[Literal["zh", "en"]],
            text: str
    ) -> None:
        """
        Print translation configuration information.

        Args:
            model: Model being used.
            source_lang: Detected or specified source language.
            target_lang: Target language (None if auto-detected).
            text: Original text.
        """
        print(f"Model: {model}")
        print(f"Source language: {self.LANGUAGE_DISPLAY_NAMES[source_lang]}")

        if target_lang:
            print(
                f"Target language: {self.LANGUAGE_DISPLAY_NAMES[target_lang]}"
            )
        else:
            auto_target = "en" if source_lang == "zh" else "zh"
            print(
                f"Target language: {self.LANGUAGE_DISPLAY_NAMES[auto_target]} "
                f"(auto-detected)"
            )

        print(f"\nOriginal: {text}")
        print("Translation: ", end="", flush=True)

    def _handle_translate(self, args) -> None:
        """
        Handle the translate command.

        Args:
            args: Parsed command-line arguments.
        """
        try:
            custom_prompt_template = None
            if args.prompt_file:
                custom_prompt_template = self._load_custom_prompt(
                    args.prompt_file
                )

            translator = AITranslator(model=args.model)
            source_lang = args.source or translator.detect_language(args.text)
            target_lang = args.target

            self._print_translation_info(
                translator.model, source_lang, target_lang, args.text
            )

            if args.no_stream:
                result = translator.translate(
                    args.text,
                    target_lang=target_lang,
                    source_lang=source_lang,
                    custom_prompt_template=custom_prompt_template
                )
                print(result)
            else:
                for chunk in translator.translate_stream(
                        args.text,
                        target_lang=target_lang,
                        source_lang=source_lang,
                        custom_prompt_template=custom_prompt_template
                ):
                    print(chunk, end="", flush=True)
                print()

        except ValueError as e:
            print(f"\nError: {e}", file=sys.stderr)
            print("\nPlease set your OpenAI API key:", file=sys.stderr)
            print("  export OPENAI_API_KEY='your-api-key'", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"\nError: {e}", file=sys.stderr)
            sys.exit(1)


def main() -> None:
    """Main entry point for the CLI."""
    cli = AIToolboxCLI()
    cli.run()


if __name__ == "__main__":
    main()
